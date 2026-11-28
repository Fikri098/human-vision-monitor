import assert from "node:assert/strict";
import test from "node:test";

import { MonitoringEngine } from "../engine";

test("engine menghasilkan frame metrik tanpa data mentah", () => {
  const engine = new MonitoringEngine();
  const hasil = engine.push({
    t: 1_700_000_000_000,
    left: 0.9,
    right: 0.88,
    yaw: 12.34,
    pitch: -4.56,
    roll: 1.11,
  });

  assert.equal(hasil.frame.frame_seq, 0);
  assert.equal(hasil.frame.eye_state, "open");
  assert.equal(hasil.frame.face_detected, true);
  assert.deepEqual(hasil.frame.head_pose, { yaw: 12.3, pitch: -4.6, roll: 1.1 });
  assert.equal(hasil.frame.eye_aspect_ratio, null);
  assert.equal(hasil.frame.captured_at, new Date(1_700_000_000_000).toISOString());
  assert.deepEqual(Object.keys(hasil.frame).sort(), [
    "captured_at",
    "expression",
    "expression_confidence",
    "eye_aspect_ratio",
    "eye_state",
    "face_detected",
    "frame_seq",
    "head_pose",
  ]);
});

test("wajah tidak terdeteksi tidak dihitung sebagai mata tertutup", () => {
  const engine = new MonitoringEngine();
  let level = "NONE";
  for (let i = 0; i < 8; i += 1) {
    level = engine.push({ t: i * 500, left: 0, right: 0, faceDetected: false }).level;
  }
  assert.equal(level, "NONE");
});

test("sequence dapat diselaraskan dengan server", () => {
  const engine = new MonitoringEngine();
  engine.push({ t: 0, left: 1, right: 1 });
  engine.setNextSeq(7);
  assert.equal(engine.push({ t: 500, left: 1, right: 1 }).frame.frame_seq, 7);
  engine.reset();
  assert.equal(engine.push({ t: 0, left: 1, right: 1 }).frame.frame_seq, 0);
});
