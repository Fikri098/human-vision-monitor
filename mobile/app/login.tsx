import React, { useState } from "react";
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import Ionicons from "@expo/vector-icons/Ionicons";
import { useRouter } from "expo-router";

import { ApiError } from "../src/api/http";
import { useAuth } from "../src/auth/AuthContext";
import { ErrorBanner } from "../src/components/ErrorBanner";
import { GlassCard } from "../src/components/GlassCard";
import { PrimaryButton } from "../src/components/PrimaryButton";
import { APP_VERSION } from "../src/config";
import { colors, radius, space } from "../src/theme";

export default function LoginScreen() {
  const { signIn } = useAuth();
  const router = useRouter();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [terlihat, setTerlihat] = useState(false);
  const [memuat, setMuat] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const masuk = async () => {
    setError(null);
    if (!identifier.trim() || !password) {
      setError("Isi username/email dan kata sandi.");
      return;
    }
    setMuat(true);
    try {
      await signIn(identifier, password);
      router.replace("/(tabs)/monitor");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Gagal masuk. Periksa koneksi Anda.");
    } finally {
      setMuat(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.latar}
      behavior={Platform.OS === "ios" ? "padding" : "height"}
    >
      <View style={styles.konten}>
        <View style={styles.brand}>
          <View style={styles.brandMark}>
            <Ionicons name="eye-outline" size={24} color={colors.text} />
          </View>
          <Text style={styles.judul}>HumanVisionMonitor</Text>
        </View>
        <Text style={styles.subjudul}>
          Pemantauan kantuk real-time di perangkat Android Anda.
        </Text>

        <GlassCard>
          <ErrorBanner pesan={error} />
          <Text style={styles.label}>Username atau email</Text>
          <TextInput
            style={styles.input}
            value={identifier}
            onChangeText={setIdentifier}
            autoCapitalize="none"
            autoCorrect={false}
            autoComplete="username"
            placeholder="nama pengguna"
            placeholderTextColor={colors.textMuted}
            accessibilityLabel="Username atau email"
            returnKeyType="next"
          />

          <Text style={[styles.label, { marginTop: space.md }]}>Kata sandi</Text>
          <TextInput
            style={styles.input}
            value={password}
            onChangeText={setPassword}
            secureTextEntry={!terlihat}
            autoComplete="current-password"
            placeholder="kata sandi"
            placeholderTextColor={colors.textMuted}
            accessibilityLabel="Kata sandi"
            returnKeyType="done"
            onSubmitEditing={masuk}
          />
          <Pressable
            onPress={() => setTerlihat((v) => !v)}
            accessibilityRole="button"
            accessibilityLabel={
              terlihat ? "Sembunyikan kata sandi" : "Tampilkan kata sandi"
            }
            style={({ pressed }) => [styles.tautan, pressed && styles.tautanDitekan]}
          >
            <Text style={styles.teksTautan}>
              {terlihat ? "Sembunyikan kata sandi" : "Tampilkan kata sandi"}
            </Text>
          </Pressable>
          <PrimaryButton
            label="Masuk"
            onPress={masuk}
            loading={memuat}
            style={styles.tombolUtama}
          />
        </GlassCard>

        <Text style={styles.catatan}>
          Kredensial disimpan aman di perangkat. Tidak ada gambar atau video yang
          diunggah. v{APP_VERSION}
        </Text>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  latar: { backgroundColor: colors.background, flex: 1 },
  konten: { flexGrow: 1, justifyContent: "center", padding: space.lg },
  brand: { alignItems: "center", flexDirection: "row", gap: space.sm, marginBottom: space.sm },
  brandMark: {
    alignItems: "center",
    backgroundColor: colors.accentSoft,
    borderRadius: 14,
    height: 44,
    justifyContent: "center",
    width: 44,
  },
  judul: { color: colors.text, fontSize: 28, fontWeight: "800", marginBottom: space.xs },
  subjudul: { color: colors.textMuted, fontSize: 15, lineHeight: 22, marginBottom: space.lg },
  label: { color: colors.textMuted, fontSize: 13, marginBottom: space.xs },
  input: {
    backgroundColor: colors.surfaceSolid,
    borderColor: colors.border,
    borderRadius: radius.card,
    borderWidth: 1,
    color: colors.text,
    fontSize: 16,
    minHeight: 48,
    paddingHorizontal: space.md,
  },
  tautan: {
    alignSelf: "flex-start",
    justifyContent: "center",
    minHeight: 48,
    marginTop: space.sm,
    paddingHorizontal: 4,
  },
  tautanDitekan: { opacity: 0.7 },
  teksTautan: { color: colors.accent, fontSize: 14, fontWeight: "600" },
  tombolUtama: { marginTop: space.md },
  catatan: { color: colors.textMuted, fontSize: 12, lineHeight: 18, marginTop: space.lg },
});
