import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  Vibration,
  View,
} from "react-native";
import {
  Camera,
  useCameraPermission,
  useFrameOutput,
} from "react-native-vision-camera";
import { useFaceDetector } from "react-native-vision-camera-face-detector";
import { scheduleOnRN } from "react-native-worklets";

import { AlarmOverlay } from "../../src/components/AlarmOverlay";
import { ErrorBanner } from "../../src/components/ErrorBanner";
import { GlassCard } from "../../src/components/GlassCard";
import { MetricCard } from "../../src/components/MetricCard";
import { PrimaryButton } from "../../src/components/PrimaryButton";
import { StatusPill } from "../../src/components/StatusPill";
import { TARGET_SAMPLE_MS } from "../../src/config";
import { useMonitoringSession } from "../../src/hooks/useMonitoringSession";
import { useReducedMotion } from "../../src/hooks/useReducedMotion";
import { colors, levelColor, space, statusStyle } from "../../src/theme";
import type { AlertLevel } from "../../src/types";
import type { FrameInput } from "../../src/vision/engine";

interface SampelKamera {
  left?: number;
  right?: number;
  faceDetected?: boolean;
  yaw?: number;
  pitch?: number;
  roll?: number;
  smilingProbability?: number;
}

interface WajahMLKit {
  leftEyeOpenProbability?: number;
  rightEyeOpenProbability?: number;
  smilingProbability?: number;
  yawAngle: number;
  pitchAngle: number;
  rollAngle: number;
}

const LABEL_LEVEL: Record<AlertLevel, string> = {
  NONE: "NORMAL",
  WARN: "WASPADA",
  ALARM: "ALARM",
};

export default function MonitorScreen() {
  const { hasPermission, canRequestPermission, requestPermission } =
    useCameraPermission();
  const sesi = useMonitoringSession();
  const reducedMotion = useReducedMotion();
  const { width } = useWindowDimensions();
  const duaKolom = width >= 600;
  // Status ALARM dipertahankan sampai diakui, walau detector sudah turun.
  const statusTampil: AlertLevel = sesi.alarmAktif ? "ALARM" : sesi.level;
  const sampelTerakhir = useRef(0);
  const [wajahTerdeteksi, setWajahTerdeteksi] = useState(false);

  const statusSensor = !hasPermission
    ? "Izin kamera diperlukan"
    : sesi.fase === "menyiapkan"
      ? "Menyiapkan sesi..."
      : sesi.fase !== "aktif"
        ? "Siap memulai monitoring"
        : wajahTerdeteksi
          ? "Monitoring berjalan"
          : "Wajah tidak terdeteksi";

  const detektor = useFaceDetector({
    performanceMode: "fast",
    runClassifications: true,
    runLandmarks: false,
    runContours: false,
    trackingEnabled: false,
  });

  const terimaSampel = useCallback(
    (sampel: SampelKamera) => {
      const sekarang = Date.now();
      if (sekarang - sampelTerakhir.current < TARGET_SAMPLE_MS) return;
      sampelTerakhir.current = sekarang;
      setWajahTerdeteksi(Boolean(sampel.faceDetected));
      const input: FrameInput = {
        ...sampel,
        t: sekarang,
        capturedAt: new Date(sekarang).toISOString(),
      };
      sesi.onFrame(input);
    },
    [sesi.onFrame],
  );

  useEffect(() => {
    if (sesi.fase !== "aktif") setWajahTerdeteksi(false);
  }, [sesi.fase]);

  const frameOutput = useFrameOutput({
    // ML Kit hanya menerima JPEG/YUV_420_888. Format `native` pada emulator
    // dapat berupa private/RAW sehingga detectFaces melempar IllegalArgumentException.
    pixelFormat: "yuv",
    onFrame(frame) {
      "worklet";
      try {
        const hasil = detektor.detectFaces(frame) as unknown;
        const daftar = Array.isArray(hasil)
          ? hasil
          : ((hasil as { faces?: unknown[] } | null)?.faces ?? []);
        const wajah = daftar[0] as WajahMLKit | undefined;
        if (wajah) {
          scheduleOnRN(terimaSampel, {
            left: wajah.leftEyeOpenProbability ?? -1,
            right: wajah.rightEyeOpenProbability ?? -1,
            yaw: wajah.yawAngle,
            pitch: wajah.pitchAngle,
            roll: wajah.rollAngle,
            smilingProbability: wajah.smilingProbability ?? -1,
            faceDetected: true,
          });
        } else {
          scheduleOnRN(terimaSampel, { faceDetected: false });
        }
      } finally {
        frame.dispose();
      }
    },
  });

  useEffect(() => {
    if (!sesi.alarmAktif) return;
    Vibration.vibrate([0, 600, 300, 600], true);
    return () => Vibration.cancel();
  }, [sesi.alarmAktif]);

  useEffect(() => {
    if (hasPermission) return;
    if (canRequestPermission) void requestPermission();
  }, [hasPermission, canRequestPermission, requestPermission]);

  return (
    <View style={styles.latar}>
      <View style={styles.kamera}>
        {hasPermission && (
          <Camera
            device="front"
            isActive={sesi.fase === "aktif"}
            outputs={[frameOutput]}
            style={StyleSheet.absoluteFill}
          />
        )}
        <View style={styles.overlayAtas}>
          <View style={styles.barisStatus}>
            <Text style={styles.keteranganStatus}>Status kantuk</Text>
            {(sesi.fase === "aktif" && wajahTerdeteksi) || sesi.alarmAktif ? (
              <StatusPill
                level={statusTampil}
                label={LABEL_LEVEL[statusTampil]}
                berdenyut={sesi.alarmAktif}
              />
            ) : null}
          </View>
          <Text style={styles.statusSensor} accessibilityLiveRegion="polite">
            {statusSensor}
          </Text>
        </View>
      </View>

      <ScrollView contentContainerStyle={styles.konten}>
        <ErrorBanner pesan={sesi.error} />

        {!hasPermission && (
          <GlassCard>
            <Text style={styles.teks}>
              {canRequestPermission
                ? "Izin kamera diperlukan untuk mendeteksi kantuk."
                : "Izin kamera ditolak. Aktifkan melalui Pengaturan Android."}
            </Text>
            {canRequestPermission && (
              <PrimaryButton
                label="Izinkan kamera"
                onPress={() => void requestPermission()}
                style={styles.tombol}
              />
            )}
          </GlassCard>
        )}

        <View style={styles.barisTombol}>
          {sesi.fase === "aktif" ? (
            <PrimaryButton
              label="Hentikan sesi"
              onPress={() => void sesi.berhenti()}
              variant="ghost"
              style={styles.tombol}
            />
          ) : (
            <PrimaryButton
              label="Mulai monitoring"
              onPress={() => void sesi.mulai()}
              disabled={!hasPermission || sesi.fase === "menyiapkan"}
              loading={sesi.fase === "menyiapkan"}
              style={styles.tombol}
            />
          )}
        </View>

        <View style={[styles.grid, duaKolom && styles.gridDua]}>
          <MetricCard
            label="PERCLOS · jendela 30 dtk"
            value={`${Math.round(sesi.perclos * 100)}%`}
            warna={levelColor(statusTampil)}
            latar={statusStyle(statusTampil).latar}
            icon="speedometer-outline"
            variant="hero"
          />
          <MetricCard
            label="Mata tertutup"
            value={`${(sesi.closedMs / 1000).toFixed(1)} dtk`}
            icon="eye-off-outline"
          />
          <MetricCard
            label="Frame terkirim"
            value={String(sesi.totalDikirim)}
            icon="send-outline"
            variant="compact"
          />
          <MetricCard
            label="Menunggu kirim"
            value={String(sesi.antreanTertunda)}
            icon="time-outline"
            variant="compact"
          />
        </View>

        <GlassCard>
          <Text style={styles.judulCard}>Privasi by design</Text>
          <Text style={styles.teks}>
            Hanya metrik turunan (status mata, sudut kepala, waktu) yang dikirim
            ke server. Kamera tidak merekam atau menyimpan gambar/video.
          </Text>
          <Text style={styles.teksKecil}>
            Sesi: {sesi.sessionId ?? "-"} · Sampling: {TARGET_SAMPLE_MS} ms
          </Text>
        </GlassCard>
      </ScrollView>

      <AlarmOverlay
        visible={sesi.alarmAktif}
        onAcknowledge={() => void sesi.akui()}
        animation={reducedMotion ? "none" : "fade"}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  latar: { backgroundColor: colors.background, flex: 1 },
  kamera: { backgroundColor: "#0B1020", height: 260, justifyContent: "flex-start" },
  overlayAtas: { padding: space.md },
  barisStatus: {
    alignItems: "center",
    flexDirection: "row",
    justifyContent: "space-between",
  },
  keteranganStatus: {
    color: colors.textMuted,
    fontSize: 11,
    fontWeight: "600",
    letterSpacing: 0.8,
    marginBottom: space.xs,
    textTransform: "uppercase",
  },
  statusSensor: { color: colors.text, fontSize: 14, fontWeight: "600", marginTop: 2 },
  konten: { padding: space.md },
  barisTombol: { flexDirection: "row", marginBottom: space.md },
  tombol: { flexGrow: 1 },
  grid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -4 },
  gridDua: { justifyContent: "space-between" },
  judulCard: { color: colors.text, fontSize: 16, fontWeight: "700", marginBottom: space.xs },
  teks: { color: colors.text, fontSize: 14, lineHeight: 21 },
  teksKecil: { color: colors.textMuted, fontSize: 12, marginTop: space.sm },
});
