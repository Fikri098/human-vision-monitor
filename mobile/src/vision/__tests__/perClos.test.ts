import assert from "node:assert/strict";
import test from "node:test";

import type { EyeState } from "../../types";
import { DEFAULT_DROWSINESS_CONFIG, DrowsinessDetector } from "../perClos";

interface Hasil {
  level: string;
  perclos: number;
  closedMs: number;
  at: number;
}

/** Kirim state mata pada interval tetap (ms), lalu ambil hanya event yang dipancarkan. */
function jalankan(
  detector: DrowsinessDetector,
  states: EyeState[],
  interval = 500,
): Hasil[] {
  return states
    .map((state, i) => ({ ...detector.update(i * interval, state), at: i * interval }))
    .filter((h) => h.level !== "NONE");
}

test("PERCLOS >= 50% langsung memicu ALARM", () => {
  const detector = new DrowsinessDetector();
  const event = jalankan(detector, ["closed", "closed"]);
  assert.equal(event.length, 1);
  assert.equal(event[0].level, "ALARM");
  assert.ok(event[0].perclos >= 0.5);
});

test("WARN memerlukan PERCLOS dan durasi tertutup secara bersamaan", () => {
  const config = {
    ...DEFAULT_DROWSINESS_CONFIG,
    // Nonaktifkan jalur ALARM agar periode WARN teramati.
    alarmPerclos: 2,
    alarmClosedMs: 999_999,
  };
  const detector = new DrowsinessDetector(config);

  const sebentar = jalankan(detector, ["closed", "closed", "closed", "open"]);
  assert.equal(sebentar.length, 0, "baru 1 detik tertutup, belum memenuhi 1,5 detik");

  const cukup = jalankan(detector, ["closed", "closed", "closed", "closed", "open"]);
  assert.equal(cukup[0].level, "WARN");
  assert.ok(cukup[0].closedMs >= 1500);

  const bergantian = new DrowsinessDetector(config);
  const fluktuatif = jalankan(
    bergantian,
    ["closed", "open", "closed", "open", "closed", "open", "closed", "open"],
  );
  assert.equal(fluktuatif.length, 0, "PERCLOS tinggi tanpa durasi tertutup tidak cukup");
});

test("cooldown 5 detik menahan pengulangan level yang sama", () => {
  const detector = new DrowsinessDetector();
  const states: EyeState[] = Array.from({ length: 20 }, () => "closed");
  const event = jalankan(detector, states);
  assert.ok(event.length >= 2);
  assert.ok(event[1].at - event[0].at >= 5000);
});

test("eskalasi WARN ke ALARM tidak menunggu cooldown", () => {
  const config = {
    ...DEFAULT_DROWSINESS_CONFIG,
    alarmPerclos: 2, // ALARM hanya lewat durasi tertutup 2,5 detik.
  };
  const detector = new DrowsinessDetector(config);
  const event = jalankan(detector, Array.from({ length: 8 }, () => "closed"));
  const warn = event.find((h) => h.level === "WARN");
  const alarm = event.find((h) => h.level === "ALARM");
  assert.ok(warn);
  assert.ok(alarm);
  assert.ok(alarm.at - warn.at < 5000);
});

test("reset menghapus jendela dan status episode", () => {
  const detector = new DrowsinessDetector();
  jalankan(detector, ["closed", "closed"]);
  detector.reset();
  const sesudah = detector.update(10_000, "open");
  assert.equal(sesudah.level, "NONE");
  assert.equal(sesudah.perclos, 0);
});
