/**
 * Generates a timestamped QA contact sheet from an MP4 (1 frame every 0.4s in a 5x4 grid).
 * Usage:
 *   node tools/contact-sheet.mjs <video.mp4> [output.jpg]
 */

import { spawnSync } from 'node:child_process';
import path from 'node:path';

const FFMPEG = process.env.FFMPEG_BIN || 'ffmpeg';
const video = process.argv[2];
if (!video) {
  console.error('Usage: node tools/contact-sheet.mjs <video.mp4> [output.jpg]');
  process.exit(1);
}

const out =
  process.argv[3] ||
  path.join(path.dirname(video), `${path.basename(video, path.extname(video))}_contact_sheet.jpg`);
const vf =
  "fps=2.5,scale=360:-1,drawtext=text='%{pts\\:hms}':x=8:y=h-30:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.75,tile=5x4";

const r = spawnSync(FFMPEG, ['-y', '-i', video, '-vf', vf, '-frames:v', '1', '-q:v', '2', out], {
  stdio: 'inherit',
});
if (r.status === 0) console.log('Contact sheet generated:', out);
process.exit(r.status ?? 0);
