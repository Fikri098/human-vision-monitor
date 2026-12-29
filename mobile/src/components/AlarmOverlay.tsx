import React from "react";
import { Modal, StyleSheet, Text, View } from "react-native";
import Ionicons from "@expo/vector-icons/Ionicons";

import { colors, radius, space, statusStyle } from "../theme";
import { PrimaryButton } from "./PrimaryButton";

interface Props {
  visible: boolean;
  onAcknowledge: () => void;
  animation?: "none" | "fade";
}

const LANGKAH = [
  "Berhenti di tempat yang aman.",
  "Istirahat minimal 5 menit.",
  "Lanjutkan hanya bila sudah merasa segar.",
];

/** Peringatan keras yang menutup layar sampai pengguna mengakuinya. */
export function AlarmOverlay({ visible, onAcknowledge, animation = "fade" }: Props) {
  const status = statusStyle("ALARM");
  return (
    <Modal
      visible={visible}
      transparent
      animationType={animation}
      onRequestClose={onAcknowledge}
    >
      <View style={styles.latar} accessibilityRole="alert">
        <View style={[styles.kotak, { borderColor: status.warna }]}>
          <View style={[styles.ikonWadah, { backgroundColor: status.latar }]}>
            <Ionicons name="alert-circle" size={38} color={status.warna} />
          </View>
          <Text style={[styles.judul, { color: status.warna }]}>ALARM KANTUK</Text>
          <Text style={styles.isi}>
            Mata Anda terdeteksi tertutup terlalu lama. Ikuti langkah berikut
            sebelum melanjutkan perjalanan.
          </Text>
          <Text style={styles.catatan}>
            Mengakui peringatan tidak mengonfirmasi bahwa Anda sudah beristirahat.
          </Text>
          <View style={styles.langkah}>
            {LANGKAH.map((teks, indeks) => (
              <View key={teks} style={styles.barisLangkah}>
                <View style={[styles.nomor, { backgroundColor: status.latar }]}>
                  <Text style={[styles.teksNomor, { color: status.warna }]}>{indeks + 1}</Text>
                </View>
                <Text style={styles.teksLangkah}>{teks}</Text>
              </View>
            ))}
          </View>
          <PrimaryButton
            label="Saya memahami peringatan"
            onPress={onAcknowledge}
            variant="danger"
            style={styles.tombol}
          />
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  latar: {
    alignItems: "center",
    backgroundColor: "rgba(4, 7, 14, 0.94)",
    flex: 1,
    justifyContent: "center",
    padding: space.lg,
  },
  kotak: {
    backgroundColor: colors.surfaceSolid,
    borderColor: colors.alarm,
    borderRadius: radius.card,
    borderWidth: 2,
    padding: space.lg,
    width: "100%",
  },
  ikonWadah: {
    alignItems: "center",
    alignSelf: "center",
    borderRadius: radius.pill,
    height: 72,
    justifyContent: "center",
    marginBottom: space.md,
    width: 72,
  },
  judul: {
    fontSize: 24,
    fontWeight: "800",
    marginBottom: space.sm,
    textAlign: "center",
  },
  isi: {
    color: colors.text,
    fontSize: 15,
    lineHeight: 22,
    marginBottom: space.md,
  },
  catatan: {
    color: colors.textMuted,
    fontSize: 12,
    lineHeight: 18,
    marginBottom: space.md,
  },
  langkah: { marginBottom: space.lg },
  barisLangkah: {
    alignItems: "center",
    flexDirection: "row",
    marginBottom: space.xs,
  },
  nomor: {
    alignItems: "center",
    borderRadius: radius.pill,
    height: 26,
    justifyContent: "center",
    marginRight: space.sm,
    width: 26,
  },
  teksNomor: { fontSize: 12, fontWeight: "800" },
  teksLangkah: { color: colors.textMuted, flex: 1, fontSize: 14, lineHeight: 20 },
  tombol: { marginTop: space.sm },
});
