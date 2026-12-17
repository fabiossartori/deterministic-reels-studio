/**
 * Deterministic frame-by-frame video renderer.
 * Serves scenes over a local loopback HTTP server, steps window.SCENE.frame(t)
 * inside headless Playwright Chromium (WebGL2), and pipes PNG frames directly to FFmpeg.
 *
 * Usage:
 *   node tools/render.mjs <scene-name> [--fps 30] [--scale 0.5] [--still 1.5] [--from 0] [--to 4] [--out file.mp4]
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { chromium } from 'playwright-core';

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.mp4': 'video/mp4',
  '.wav': 'audio/wav',
};

function parseArgs(argv) {
  const opts = { scene: argv[0], fps: null, scale: 1, still: null, from: 0, to: null, out: null };
  for (let i = 1; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--fps') opts.fps = parseFloat(argv[++i]);
    else if (k === '--scale') opts.scale = parseFloat(argv[++i]);
    else if (k === '--still') opts.still = parseFloat(argv[++i]);
    else if (k === '--from') opts.from = parseFloat(argv[++i]);
    else if (k === '--to') opts.to = parseFloat(argv[++i]);
    else if (k === '--out') opts.out = argv[++i];
  }
  return opts;
}

function startServer(rootDir) {
  const resolvedRoot = path.resolve(rootDir);
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
      const relative = urlPath === '/' ? 'index.html' : urlPath.replace(/^\/+/, '');
      let filePath = path.resolve(resolvedRoot, relative);
      if (!filePath.startsWith(resolvedRoot)) {
        res.writeHead(403);
        res.end('Forbidden');
        return;
      }
      if (fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
        filePath = path.join(filePath, 'index.html');
      }
      if (!fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}` });
    });
  });
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts.scene) {
    console.error('Usage: node tools/render.mjs <scene> [--fps 30] [--scale 0.5] [--still 1.5]');
    process.exit(1);
  }
  const rootDir = process.cwd();
  const outDir = path.join(rootDir, 'output', opts.scene);
  fs.mkdirSync(outDir, { recursive: true });

  const { server, url } = await startServer(rootDir);
  const browser = await chromium.launch({
    headless: true,
    args: ['--ignore-gpu-blocklist', '--use-angle=default', '--enable-webgl'],
  });

  try {
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
    await page.goto(`${url}/scenes/${opts.scene}/index.html`, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.READY === true, { timeout: 20000 });

    const meta = await page.evaluate(() => {
      const c = document.createElement('canvas');
      const gl = c.getContext('webgl2');
      const renderer = gl ? gl.getParameter(gl.RENDERER) : 'none';
      return {
        duration: window.SCENE.duration,
        fps: window.SCENE.fps || 30,
        width: window.SCENE.width || 1080,
        height: window.SCENE.height || 1920,
        webgl2: Boolean(gl),
        renderer,
      };
    });

    const W = Math.round((meta.width * opts.scale) / 2) * 2;
    const H = Math.round((meta.height * opts.scale) / 2) * 2;
    await page.setViewportSize({ width: W, height: H });
    console.log(`WebGL2: ${meta.webgl2} (${meta.renderer}) | Render: ${W}x${H}`);

    if (opts.still !== null) {
      await page.evaluate((t) => window.SCENE.frame(t), opts.still);
      const stillPath = opts.out || path.join(outDir, `still_${opts.still.toFixed(2)}s.png`);
      await page.screenshot({ path: stillPath, type: 'png' });
      console.log('Still saved to:', stillPath);
      return;
    }

    const fps = opts.fps || meta.fps;
    const tFrom = opts.from;
    const tTo = opts.to !== null ? Math.min(opts.to, meta.duration) : meta.duration;
    const totalFrames = Math.max(1, Math.round((tTo - tFrom) * fps));
    const finalPath = opts.out || path.join(outDir, opts.scale < 1 ? 'preview.mp4' : 'final.mp4');
    const tmpPath = finalPath + '.tmp.mp4';

    const ff = spawn(
      process.env.FFMPEG_BIN || 'ffmpeg',
      [
        '-y', '-v', 'error',
        '-f', 'image2pipe', '-vcodec', 'png', '-r', String(fps), '-i', 'pipe:0',
        '-c:v', 'libx264', '-crf', '16', '-preset', 'medium',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
        tmpPath,
      ],
      { stdio: ['pipe', 'inherit', 'inherit'] }
    );

    for (let i = 0; i < totalFrames; i++) {
      const t = tFrom + i / fps;
      await page.evaluate((sec) => window.SCENE.frame(sec), t);
      const buf = await page.screenshot({ type: 'png' });
      if (!ff.stdin.write(buf)) {
        await new Promise((r) => ff.stdin.once('drain', r));
      }
      if ((i + 1) % Math.max(1, Math.floor(totalFrames / 6)) === 0 || i === totalFrames - 1) {
        console.log(`  frames ${i + 1}/${totalFrames} (${Math.round(((i + 1) / totalFrames) * 100)}%)`);
      }
    }

    ff.stdin.end();
    const code = await new Promise((resolve) => ff.on('close', resolve));
    if (code !== 0) throw new Error(`ffmpeg exited with code ${code}`);
    fs.renameSync(tmpPath, finalPath);
    console.log('OK MP4 rendered:', finalPath);
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
