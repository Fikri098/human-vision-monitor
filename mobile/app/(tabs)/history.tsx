import React, { useCallback, useState } from "react";
import {
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import Ionicons from "@expo/vector-icons/Ionicons";
import { useFocusEffect } from "expo-router";

import { ringkasanSesi } from "../../src/api/drowsiness";
import { daftarSesi } from "../../src/api/sessions";
import { ApiError } from "../../src/api/http";
import { ErrorBanner } from "../../src/components/ErrorBanner";
import { GlassCard } from "../../src/components/GlassCard";
import { parseServerDate, totalLevelEvents } from "../../src/history";
import { MIN_TOUCH, colors, radius, space } from "../../src/theme";
import type { DrowsinessSummary, Session } from "../../src/types";

type Periode = "7" | "30" | "all";

const PERIODE: Array<{ nilai: Periode; label: string }> = [
  { nilai: "7", label: "7 hari" },
  { nilai: "30", label: "30 hari" },
  { nilai: "all", label: "Semua" },
];

const formatWaktu = (nilai: string): string => {
  const tanggal = parseServerDate(nilai);
  return Number.isNaN(tanggal.getTime())
    ? nilai
    : tanggal.toLocaleString("id-ID", {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      });
};

export default function HistoryScreen() {
  const [daftar, setDaftar] = useState<Session[]>([]);
  const [ringkasan, setRingkasan] = useState<Record<number, DrowsinessSummary>>({});
  const [ringkasanError, setRingkasanError] = useState<string | null>(null);
  const [periode, setPeriode] = useState<Periode>("7");
  const [muat, setMuat] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const muatUlang = useCallback(async () => {
    setMuat(true);
    setError(null);
    try {
      const hasil = await daftarSesi();
      const sesi = hasil.sessions.slice(0, 20);
      setDaftar(sesi);
      const pasangan = await Promise.all(
        sesi.map(async (s) => {
          try {
            return { id: s.id, data: await ringkasanSesi(s.id), error: null };
          } catch (e) {
            return {
              id: s.id,
              data: null,
              error: e instanceof ApiError ? e.message : "Gagal memuat ringkasan",
            };
          }
        }),
      );
      setRingkasan(
        pasangan.reduce<Record<number, DrowsinessSummary>>((akumulasi, item) => {
          if (item.data) akumulasi[item.id] = item.data;
          return akumulasi;
        }, {}),
      );
      const gagal = pasangan.filter((item) => item.error !== null);
      setRingkasanError(
        gagal.length > 0
          ? `${gagal.length} ringkasan sesi tidak dapat dimuat: ${gagal[0].error}. Tarik layar untuk mencoba lagi.`
          : null,
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Gagal memuat riwayat");
    } finally {
      setMuat(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      void muatUlang();
    }, [muatUlang]),
  );

  const batas =
    periode === "all" ? 0 : Date.now() - Number(periode) * 24 * 60 * 60 * 1000;
  const tampil = daftar.filter((s) => {
    if (!batas) return true;
    const waktu = parseServerDate(s.start_time).getTime();
    // Tampilkan sesi yang dimulai dalam rentang N hari terakhir (>= batas).
    return Number.isNaN(waktu) || waktu >= batas;
  });

  const ringkasanTersedia = tampil.filter((s) => ringkasan[s.id]).length;
  const daftarRingkasan = tampil.map((s) => ringkasan[s.id] ?? null);
  const totalWarn = totalLevelEvents(daftarRingkasan, "WARN");
  const totalAlarm = totalLevelEvents(daftarRingkasan, "ALARM");

  return (
    <ScrollView
      style={styles.latar}
      contentContainerStyle={styles.konten}
      refreshControl={<RefreshControl refreshing={muat} onRefresh={muatUlang} />}
    >
      <Text style={styles.judul}>Riwayat Sesi</Text>
      <Text style={styles.subjudul}>
        Ringkasan 20 sesi terakhir. Filter periode hanya mengubah tampilan.
      </Text>
      <ErrorBanner pesan={error} />
      <ErrorBanner pesan={ringkasanError} />

      <View style={styles.filter} accessibilityRole="tablist">
        {PERIODE.map(({ nilai, label }) => {
          const aktif = periode === nilai;
          return (
            <Pressable
              key={nilai}
              onPress={() => setPeriode(nilai)}
              accessibilityRole="tab"
              accessibilityState={{ selected: aktif }}
              style={({ pressed }) => [
                styles.chip,
                aktif && styles.chipAktif,
                pressed && styles.chipDitekan,
              ]}
            >
              <Text style={[styles.teksChip, aktif && styles.teksChipAktif]}>{label}</Text>
            </Pressable>
          );
        })}
      </View>

      <View style={styles.ringkasan}>
        <View style={[styles.ringkasanItem, { backgroundColor: colors.warnSoft }]}>
          <Ionicons name="warning-outline" size={16} color={colors.warn} />
          <Text style={[styles.teksRingkasan, { color: colors.warn }]}>
            Waspada · {totalWarn ?? "—"}
          </Text>
        </View>
        <View style={[styles.ringkasanItem, { backgroundColor: colors.alarmSoft }]}>
          <Ionicons name="alert-circle-outline" size={16} color={colors.alarm} />
          <Text style={[styles.teksRingkasan, { color: colors.alarm }]}>
            Alarm · {totalAlarm ?? "—"}
          </Text>
        </View>
      </View>
      {tampil.length > 0 && (
        <Text style={styles.teksKecil}>
          Ringkasan tersedia untuk {ringkasanTersedia} dari {tampil.length} sesi.
        </Text>
      )}

      {tampil.length === 0 && !muat && (
        <GlassCard style={styles.kosong}>
          <Ionicons name="time-outline" size={36} color={colors.textSubtle} />
          <Text style={styles.judulKosong}>
            {daftar.length > 0 ? "Tidak ada sesi pada periode ini" : "Belum ada sesi"}
          </Text>
          <Text style={styles.teksKosong}>
            {daftar.length > 0
              ? "Pilih rentang waktu lain untuk melihat sesi sebelumnya."
              : "Sesi yang sudah Anda jalankan akan muncul di sini."}
          </Text>
        </GlassCard>
      )}

      {tampil.map((s) => {
        const r = ringkasan[s.id];
        const selesai = Boolean(s.end_time);
        return (
          <GlassCard key={s.id} style={styles.kartuSesi}>
            <View style={styles.barisSesi}>
              <Text style={styles.judulSesi}>{s.title}</Text>
              <View
                style={[
                  styles.pillStatus,
                  { backgroundColor: selesai ? colors.safeSoft : colors.accentSoft },
                ]}
              >
                <Text
                  style={{
                    color: selesai ? colors.safe : colors.accent,
                    fontSize: 11,
                    fontWeight: "700",
                  }}
                >
                  {selesai ? "Selesai" : "Berjalan"}
                </Text>
              </View>
            </View>
            <Text style={styles.teksKecil}>Mulai: {formatWaktu(s.start_time)}</Text>
            <View style={styles.barisEvent}>
              <Ionicons name="warning-outline" size={14} color={colors.warn} />
              <Text style={[styles.teksEvent, { color: colors.warn }]}>
                WARN {r ? r.level_counts?.WARN ?? 0 : "—"}
              </Text>
              <Ionicons name="alert-circle-outline" size={14} color={colors.alarm} />
              <Text style={[styles.teksEvent, { color: colors.alarm }]}>
                ALARM {r ? r.level_counts?.ALARM ?? 0 : "—"}
              </Text>
            </View>
          </GlassCard>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  latar: { backgroundColor: colors.background },
  konten: { padding: space.md },
  judul: { color: colors.text, fontSize: 26, fontWeight: "800" },
  subjudul: { color: colors.textMuted, fontSize: 14, lineHeight: 20, marginBottom: space.md },
  filter: { flexDirection: "row", gap: space.sm, marginBottom: space.md },
  chip: {
    alignItems: "center",
    backgroundColor: colors.surfaceSolid,
    borderColor: colors.border,
    borderRadius: radius.pill,
    borderWidth: 1,
    justifyContent: "center",
    minHeight: MIN_TOUCH,
    paddingHorizontal: space.md,
  },
  chipAktif: { backgroundColor: colors.accentSoft, borderColor: colors.accent },
  chipDitekan: { opacity: 0.75 },
  teksChip: { color: colors.textMuted, fontSize: 13, fontWeight: "600" },
  teksChipAktif: { color: colors.text },
  ringkasan: { flexDirection: "row", gap: space.sm, marginBottom: space.md },
  ringkasanItem: {
    alignItems: "center",
    borderRadius: radius.chip,
    flex: 1,
    flexDirection: "row",
    gap: space.xs,
    padding: space.sm,
  },
  teksRingkasan: { fontSize: 12, fontWeight: "700" },
  kartuSesi: { marginBottom: space.sm },
  barisSesi: { alignItems: "center", flexDirection: "row", gap: space.sm, marginBottom: 4 },
  judulSesi: { color: colors.text, flex: 1, fontSize: 16, fontWeight: "700" },
  pillStatus: { borderRadius: radius.pill, paddingHorizontal: space.sm, paddingVertical: 4 },
  teksKecil: { color: colors.textMuted, fontSize: 12, lineHeight: 18, marginTop: 2 },
  barisEvent: { alignItems: "center", flexDirection: "row", gap: 6, marginTop: space.sm },
  teksEvent: { fontSize: 12, fontWeight: "700", marginRight: space.sm },
  kosong: { alignItems: "center", paddingVertical: space.xl },
  judulKosong: { color: colors.text, fontSize: 16, fontWeight: "700", marginTop: space.sm },
  teksKosong: {
    color: colors.textMuted,
    fontSize: 13,
    marginTop: space.xs,
    textAlign: "center",
  },
});
