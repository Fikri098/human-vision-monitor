import assert from "node:assert/strict";
import test from "node:test";

import { eyeOpenness, nextEyeState } from "../eyeState";

test("probabilitas mata diambil dari nilai terkecil", () => {
  assert.equal(eyeOpenness(0.9, 0.2), 0.2);
  assert.equal(eyeOpenness(-1, 0.4), 0.4);
  assert.equal(eyeOpenness(-1, -1), null);
  assert.equal(eyeOpenness(undefined, undefined), null);
});

test("histeresis menahan status closed sampai mata benar-benar terbuka", () => {
  assert.equal(nextEyeState("open", 0.1), "closed");
  assert.equal(nextEyeState("closed", 0.3), "closed");
  assert.equal(nextEyeState("closed", 0.36), "squint");
  assert.equal(nextEyeState("closed", 0.45), "open");
});

test("data tidak valid tidak mengubah status terakhir", () => {
  assert.equal(nextEyeState("open", null), "open");
  assert.equal(nextEyeState("closed", null), "closed");
});
