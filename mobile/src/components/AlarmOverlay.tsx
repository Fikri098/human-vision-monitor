import React from "react";
import { Modal, StyleSheet, Text, View } from "react-native";

import { colors, radius, space } from "../theme";
import { PrimaryButton } from "./PrimaryButton";

interface Props {
  visible: boolean;
  onAcknowledge: () => void;
  animation?: "none" | "fade";
}

/** Peringatan keras yang menutup layar sampai pengguna mengakuinya. */
export function AlarmOverlay({ visible, onAcknowledge, animation = "fade" }: Props) {
  return (
    <Modal
      visible={visible}
      transparent
      animationType={animation}
      onRequestClose={onAcknowledge}
    >
      <View style={styles.latar} accessibilityRole="alert">
        <View style={styles.kotak}>
          <Text style={styles.judul}>ALARM KANTUK</Text>
          <Text style={styles.isi}>
            Mata Anda terdeteksi tertutup terlalu lama. Berhenti dan istirahat
            sebelum melanjutkan perjalanan.
          </Text>
          <PrimaryButton
            label="Saya sudah istirahat"
            onPress={onAcknowledge}
            variant="danger"
          />
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  latar: {
    alignItems: "center",
    backgroundColor: "rgba(4, 7, 14, 0.92)",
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
  judul: { color: colors.alarm, fontSize: 26, fontWeight: "800", marginBottom: space.md },
  isi: { color: colors.text, fontSize: 16, lineHeight: 24, marginBottom: space.lg },
});
