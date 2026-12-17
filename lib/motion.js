/**
 * Pure deterministic physics and easing library for frame(t) motion graphics.
 *
 * Guarantees: zero clock reads (Date.now / performance.now) and zero unseeded
 * Math.random(). Evaluating the same timestamp t always yields the exact same output.
 */

export function clamp(v, min = 0, max = 1) {
  return v < min ? min : v > max ? max : v;
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}

export function easeOutExpo(t) {
  const x = clamp(t, 0, 1);
  return x === 1 ? 1 : 1 - Math.pow(2, -10 * x);
}

export function easeInOutCubic(t) {
  const x = clamp(t, 0, 1);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

/**
 * Analytical closed-form damped harmonic spring:
 *   x(t) = 1 - exp(-z * w * t) * (cos(wd * t) + (z * w / wd) * sin(wd * t))
 *
 * @param {number} t Seconds elapsed since motion start
 * @param {number} f Natural frequency in Hz (heavy card: 0.9-1.2 | snappy UI: 2.0-2.6)
 * @param {number} z Damping ratio (heavy: 0.55-0.8 | snappy bounce: 0.38-0.5)
 */
export function spring(t, f = 1.6, z = 0.55) {
  if (t <= 0) return 0;
  const w = 2 * Math.PI * f;
  if (z < 1) {
    const wd = w * Math.sqrt(1 - z * z);
    const decay = Math.exp(-z * w * t);
    return 1 - decay * (Math.cos(wd * t) + ((z * w) / wd) * Math.sin(wd * t));
  }
  const decay = Math.exp(-w * t);
  return 1 - decay * (1 + w * t);
}

/**
 * Deterministic PRNG (Mulberry32) with fixed 32-bit seed.
 */
export function rng(seed) {
  let a = seed >>> 0;
  return function next() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let r = Math.imul(a ^ (a >>> 15), 1 | a);
    r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Smooth organic drift (deterministic sine superposition) bounded in [-1, 1].
 */
export function noise(seed, t) {
  const s = seed * 1.6180339;
  return (
    Math.sin(t * 1.13 + s) * 0.5 +
    Math.sin(t * 2.41 + s * 2.3) * 0.3 +
    Math.sin(t * 4.17 + s * 3.7) * 0.2
  );
}

/**
 * Shifted local timestamp for staggered sequences.
 */
export function stagger(t, index, gap = 0.06, start = 0) {
  return t - (start + index * gap);
}
