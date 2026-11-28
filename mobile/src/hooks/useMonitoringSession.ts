/** Siklus sesi, antrean batch, dan pelaporan event drowsiness. */

import { useCallback, useRef, useState } from "react";

import { akuiEvent, catatEvent } from "../api/drowsiness";
import { kirimFrame, seqTerakhir } from "../api/monitoring";
import { buatSesi, daftarSesi, hentikanSesi } from "../api/sessions";
import { ApiError } from "../api/http";
import { BATCH_SIZE } from "../config";
import type { AlertLevel, FramePayload } from "../types";
import { MonitoringEngine, type FrameInput } from "../vision/engine";

type Fase = "menyiapkan" | "aktif" | "berhenti";

const pesanError = (error: unknown): string =>
  error instanceof ApiError ? error.message : "Terjadi kesalahan pada perangkat";

export function useMonitoringSession() {
  const [fase, setFase] = useState<Fase>("berhenti");
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [level, setLevel] = useState<AlertLevel>("NONE");
  const [alarmAktif, setAlarmAktif] = useState(false);
  const [perclos, setPerclos] = useState(0);
  const [closedMs, setClosedMs] = useState(0);
  const [totalDikirim, setTotalDikirim] = useState(0);
  const [eventId, setEventId] = useState<number | null>(null);

  const engine = useRef(new MonitoringEngine());
  const antrean = useRef<FramePayload[]>([]);
  const sedangKirim = useRef(false);
  const kirimTerakhir = useRef(0);
  const eventDiproses = useRef(false);
  const ackPending = useRef(false);

  const kirim = useCallback(async () => {
    const id = sessionId;
    if (sedangKirim.current || antrean.current.length === 0 || id === null) return;
    sedangKirim.current = true;
    const batch = antrean.current.splice(0, BATCH_SIZE);
    try {
      const hasil = await kirimFrame(id, batch);
      setTotalDikirim((n) => n + hasil.accepted);
      kirimTerakhir.current = Date.now();
      setError(null);
    } catch (e) {
      // Kembalikan batch ke depan antrean agar tidak ada metrik yang hilang.
      antrean.current = [...batch, ...antrean.current];
      setError(pesanError(e));
    } finally {
      sedangKirim.current = false;
    }
  }, [sessionId]);

  const mulai = useCallback(async () => {
    setFase("menyiapkan");
    setError(null);
    setAlarmAktif(false);
    setLevel("NONE");
    ackPending.current = false;
    try {
      const daftar = await daftarSesi();
      const aktif = daftar.sessions.find((s) => s.end_time === null);
      const sesi =
        aktif ??
        (await buatSesi(
          `Sesi Android ${new Date().toLocaleString("id-ID")}`,
          "Monitoring real-time Android",
        ));
      // Sesi aktif bisa dipakai ulang setelah app restart. Lanjutkan nomor
      // frame dari data terakhir agar tidak dianggap duplikat oleh server.
      try {
        engine.current.setNextSeq((await seqTerakhir(sesi.id)) + 1);
      } catch {
        engine.current.setNextSeq(0);
      }
      setSessionId(sesi.id);
      setFase("aktif");
      kirimTerakhir.current = Date.now();
    } catch (e) {
      setError(pesanError(e));
      setFase("berhenti");
    }
  }, []);

  const onFrame = useCallback(
    (input: FrameInput) => {
      if (fase !== "aktif") return;
      const hasil = engine.current.push(input);
      setPerclos(hasil.perclos);
      setClosedMs(hasil.closedMs);
      setLevel(hasil.level);
      if (hasil.level === "ALARM") setAlarmAktif(true);
      antrean.current.push(hasil.frame);

      if (hasil.level !== "NONE" && !eventDiproses.current) {
        eventDiproses.current = true;
        void catatEvent(sessionId as number, hasil.level)
          .then((event) => {
            setEventId(event.id);
            // Pengguna bisa mengakui sebelum request pencatatan selesai.
            if (ackPending.current) {
              ackPending.current = false;
              void akuiEvent(event.id).catch((e) => setError(pesanError(e)));
            }
          })
          .catch((e) => setError(pesanError(e)))
          .finally(() => {
            eventDiproses.current = false;
          });
      }

      if (
        antrean.current.length >= BATCH_SIZE ||
        Date.now() - kirimTerakhir.current >= 3_000
      ) {
        void kirim();
      }
    },
    [fase, sessionId, kirim],
  );

  const akui = useCallback(async () => {
    // Event bisa saja masih dalam perjalanan; tandai ack tertunda dan biarkan
    // alarm dilepaskan setelah server mengonfirmasi (atau saat event dibuat).
    if (eventId === null) {
      ackPending.current = true;
      setAlarmAktif(false);
      setLevel("NONE");
      return;
    }
    try {
      await akuiEvent(eventId);
      setEventId(null);
      ackPending.current = false;
      setAlarmAktif(false);
      setLevel("NONE");
    } catch (e) {
      // Alarm sengaja tetap terkunci agar UI tidak mendahului server.
      setError(pesanError(e));
    }
  }, [eventId]);

  const berhenti = useCallback(async () => {
    await kirim();
    try {
      await hentikanSesi();
      setFase("berhenti");
      setAlarmAktif(false);
      setLevel("NONE");
      ackPending.current = false;
    } catch (e) {
      setError(pesanError(e));
    }
  }, [kirim]);

  return {
    fase,
    sessionId,
    error,
    setError,
    level,
    alarmAktif,
    perclos,
    closedMs,
    totalDikirim,
    antreanTertunda: antrean.current.length,
    eventId,
    mulai,
    onFrame,
    kirim,
    akui,
    berhenti,
  };
}
