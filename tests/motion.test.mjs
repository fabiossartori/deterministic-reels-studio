import test from 'node:test';
import assert from 'node:assert/strict';
import { clamp, easeInOutCubic, easeOutExpo, lerp, noise, rng, spring, stagger } from '../lib/motion.js';

test('clamp and lerp behave accurately', () => {
  assert.equal(clamp(-5, 0, 1), 0);
  assert.equal(clamp(0.4, 0, 1), 0.4);
  assert.equal(clamp(9, 0, 1), 1);
  assert.equal(lerp(10, 20, 0.25), 12.5);
});

test('easings start at 0 and finish at 1', () => {
  assert.equal(easeOutExpo(0), 0);
  assert.equal(easeOutExpo(1), 1);
  assert.equal(easeInOutCubic(0), 0);
  assert.equal(easeInOutCubic(0.5), 0.5);
  assert.equal(easeInOutCubic(1), 1);
});

test('analytical spring is zero before start, overshoots when underdamped, and converges to 1', () => {
  assert.equal(spring(-0.1), 0);
  assert.equal(spring(0), 0);
  const underdampedPeak = spring(0.35, 1.6, 0.4);
  assert.ok(underdampedPeak > 1.0, `Expected overshoot > 1, got ${underdampedPeak}`);
  const settled = spring(5.0, 1.6, 0.55);
  assert.ok(Math.abs(settled - 1.0) < 1e-4, `Expected settled ~1, got ${settled}`);
  // Determinism check
  assert.equal(spring(0.73, 1.4, 0.6), spring(0.73, 1.4, 0.6));
});

test('seeded rng is 100% reproducible and bounded in [0, 1)', () => {
  const r1 = rng(12345);
  const r2 = rng(12345);
  for (let i = 0; i < 20; i++) {
    const a = r1();
    const b = r2();
    assert.equal(a, b);
    assert.ok(a >= 0 && a < 1);
  }
});

test('noise stays in [-1, 1] and stagger offsets cleanly', () => {
  for (let t = 0; t <= 10; t += 0.25) {
    const v = noise(3, t);
    assert.ok(v >= -1.0001 && v <= 1.0001);
    assert.equal(v, noise(3, t));
  }
  assert.ok(Math.abs(stagger(1.0, 2, 0.1, 0.3) - 0.5) < 1e-9);
});
