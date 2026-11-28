import React from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";

import { useAuth } from "../../src/auth/AuthContext";
import { GlassCard } from "../../src/components/GlassCard";
import { PrimaryButton } from "../../src/components/PrimaryButton";
import { API_URL, APP_VERSION } from "../../src/config";
import { colors, space } from "../../src/theme";

export default function ProfileScreen() {
  const { user, signOut } = useAuth();
  const router = useRouter();

  const keluar = async () => {
    await signOut();
    router.replace("/login");
  };

  return (
    <ScrollView style={styles.latar} contentContainerStyle={styles.konten}>
      <Text style={styles.judul}>Profil</Text>
      <GlassCard>
        <Text style={styles.label}>Akun</Text>
        <Text style={styles.nilai}>{user?.username ?? "-"}</Text>
        <Text style={styles.label}>Peran</Text>
        <Text style={styles.nilai}>{user?.is_admin ? "Admin" : "Pengguna"}</Text>
      </GlassCard>

      <GlassCard>
        <Text style={styles.judulCard}>Tentang aplikasi</Text>
        <Text style={styles.teks}>Versi {APP_VERSION} · Android</Text>
        <Text style={styles.teks}>API: {API_URL}</Text>
        <Text style={styles.teksKecil}>
          Data yang dikirim hanya metrik turunan. Tidak ada rekaman kamera yang
          disimpan di perangkat maupun server.
        </Text>
      </GlassCard>

      <PrimaryButton label="Keluar" onPress={() => void keluar()} variant="danger" />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  latar: { backgroundColor: colors.background },
  konten: { padding: space.md },
  judul: { color: colors.text, fontSize: 26, fontWeight: "800", marginBottom: space.md },
  judulCard: { color: colors.text, fontSize: 16, fontWeight: "700", marginBottom: space.xs },
  label: { color: colors.textMuted, fontSize: 12, marginTop: space.sm },
  nilai: { color: colors.text, fontSize: 17, fontWeight: "600" },
  teks: { color: colors.text, fontSize: 14, lineHeight: 21 },
  teksKecil: { color: colors.textMuted, fontSize: 12, lineHeight: 18, marginTop: space.sm },
});
