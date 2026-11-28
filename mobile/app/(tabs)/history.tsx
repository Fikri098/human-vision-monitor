import React, { useCallback, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";

import { ringkasanSesi } from "../../src/api/drowsiness";
import { daftarSesi } from "../../src/api/sessions";
import { ApiError } from "../../src/api/http";
import { ErrorBanner } from "../../src/components/ErrorBanner";
import { GlassCard } from "../../src/components/GlassCard";
import { PrimaryButton } from "../../src/components/PrimaryButton";
import { colors, space } from "../../src/theme";
import type { DrowsinessSummary, Session } from "../../src/types";

type Periode = "7" | "30" | "all";

const formatWaktu = (nilai: string): string => {
  const tanggal = new Date(nilai);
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
            return [s.id, await ringkasanSesi(s.id)] as const;
          } catch {
            return null;
          }
        }),
      );
      setRingkasan(
        pasangan.reduce<Record<number, DrowsinessSummary>>((akumulasi, item) => {
          if (item) akumulasi[item[0]] = item[1];
          return akumulasi;
        }, {}),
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
    const waktu = new Date(s.start_time).getTime();
    return Number.isNaN(waktu) || waktu >= batas;
  });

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

      <View style={styles.filter}>
        {(["7", "30", "all"] as Periode[]).map((p) => (
          <PrimaryButton
            key={p}
            label={p === "all" ? "Semua" : `${p} hari`}
            onPress={() => setPeriode(p)}
            variant={periode === p ? "primary" : "ghost"}
            style={styles.tombolFilter}
          />
        ))}
      </View>

      {tampil.length === 0 && !muat && (
        <GlassCard>
          <Text style={styles.teks}>Belum ada sesi pada periode ini.</Text>
        </GlassCard>
      )}

      {tampil.map((s) => {
        const r = ringkasan[s.id];
        return (
          <GlassCard key={s.id} style={styles.kartuSesi}>
            <Text style={styles.judulSesi}>{s.title}</Text>
            <Text style={styles.teksKecil}>Mulai: {formatWaktu(s.start_time)}</Text>
            <Text style={styles.teksKecil}>
              Status: {s.end_time ? "Selesai" : "Berjalan"} · Event WARN:{" "}
              {r?.level_counts?.WARN ?? 0} · ALARM: {r?.level_counts?.ALARM ?? 0}
            </Text>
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
  filter: { flexDirection: "row", flexWrap: "wrap", marginBottom: space.md },
  tombolFilter: { flexGrow: 1, marginHorizontal: 4, minWidth: 100 },
  kartuSesi: { marginBottom: space.sm },
  judulSesi: { color: colors.text, fontSize: 16, fontWeight: "700", marginBottom: 4 },
  teks: { color: colors.text, fontSize: 14 },
  teksKecil: { color: colors.textMuted, fontSize: 12, lineHeight: 18, marginTop: 2 },
});
