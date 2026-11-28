/**
 * State machine PERCLOS sesuai aturan produk:
 * - WARN  : PERCLOS >= 35% pada jendela 30 detik DAN mata tertutup >= 1,5 detik.
 * - ALARM : PERCLOS >= 50% ATAU mata tertutup terus >= 2,5 detik.
 * - Cooldown 5 detik untuk level yang sama; eskalasi WARN -> ALARM langsung.
 */

import type { AlertLevel, EyeState } from "../types";

export interface DrowsinessConfig {
  windowMs: number;
  warnPerclos: number;
  alarmPerclos: number;
  warnClosedMs: number;
  alarmClosedMs: number;
  cooldownMs: number;
}

export const DEFAULT_DROWSINESS_CONFIG: DrowsinessConfig = {
  windowMs: 30_000,
  warnPerclos: 0.35,
  alarmPerclos: 0.5,
  warnClosedMs: 1_500,
  alarmClosedMs: 2_500,
  cooldownMs: 5_000,
};

export interface DetectionTick {
  /** Level yang benar-benar boleh dicatat (sudah termasuk cooldown). */
  level: AlertLevel;
  /** Proporsi waktu mata tertutup dalam jendela. */
  perclos: number;
  /** Lama mata tertutup terus-menerus. */
  closedMs: number;
}

interface Sample {
  t: number;
  closed: boolean;
}

const URUTAN: Record<AlertLevel, number> = { NONE: 0, WARN: 1, ALARM: 2 };

export class DrowsinessDetector {
  private sampel: Sample[] = [];
  private closedStart: number | null = null;
  private closedMs = 0;
  private lastLevel: AlertLevel = "NONE";
  private lastAt = 0;
  private lastT: number | null = null;

  constructor(private readonly config: DrowsinessConfig = DEFAULT_DROWSINESS_CONFIG) {}

  update(t: number, eyeState: EyeState): DetectionTick {
    // Timestamp mundur (misal setelah refresh) dianggap episode baru.
    if (this.lastT !== null && t < this.lastT) this.reset();

    const dt = this.lastT === null ? 0 : Math.min(Math.max(t - this.lastT, 0), 1_000);
    const tertutup = eyeState === "closed";

    if (tertutup) {
      if (this.closedStart !== null) this.closedMs += dt;
      else this.closedStart = t;
    } else {
      this.closedStart = null;
      this.closedMs = 0;
    }

    this.sampel.push({ t, closed: tertutup });
    const batas = t - this.config.windowMs;
    while (this.sampel.length > 0 && this.sampel[0].t < batas) this.sampel.shift();

    let closedWindowMs = 0;
    for (let i = 1; i < this.sampel.length; i += 1) {
      if (this.sampel[i].closed) {
        closedWindowMs += Math.min(this.sampel[i].t - this.sampel[i - 1].t, 1_000);
      }
    }
    const span = this.sampel.length > 1 ? t - this.sampel[0].t : 0;
    const perclos = span > 0 ? Math.min(1, closedWindowMs / span) : 0;

    let kandidat: AlertLevel = "NONE";
    if (
      perclos >= this.config.alarmPerclos ||
      this.closedMs >= this.config.alarmClosedMs
    ) {
      kandidat = "ALARM";
    } else if (
      perclos >= this.config.warnPerclos &&
      this.closedMs >= this.config.warnClosedMs
    ) {
      kandidat = "WARN";
    }

    let level: AlertLevel = "NONE";
    if (kandidat !== "NONE") {
      const sama = kandidat === this.lastLevel;
      const cooldownSelesai = t - this.lastAt >= this.config.cooldownMs;
      if (URUTAN[kandidat] > URUTAN[this.lastLevel] || (sama && cooldownSelesai)) {
        level = kandidat;
      }
    }

    if (level !== "NONE") {
      this.lastLevel = level;
      this.lastAt = t;
    } else if (kandidat === "NONE") {
      // Pulih total -> episode berikutnya boleh memicu WARN lagi.
      this.lastLevel = "NONE";
    }

    this.lastT = t;
    return { level, perclos, closedMs: this.closedMs };
  }

  reset(): void {
    this.sampel = [];
    this.closedStart = null;
    this.closedMs = 0;
    this.lastLevel = "NONE";
    this.lastAt = 0;
    this.lastT = null;
  }
}
