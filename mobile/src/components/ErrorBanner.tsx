import React from "react";
import { StyleSheet, Text, View } from "react-native";

import { colors, radius, space } from "../theme";

export function ErrorBanner({ pesan }: { pesan: string | null }) {
  if (!pesan) return null;
  return (
    <View style={styles.banner} accessibilityRole="alert">
      <Text style={styles.teks}>{pesan}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    backgroundColor: "rgba(255, 92, 122, 0.14)",
    borderColor: colors.alarm,
    borderRadius: radius.card,
    borderWidth: 1,
    marginBottom: space.md,
    padding: space.sm,
  },
  teks: {
    color: colors.text,
    fontSize: 14,
    lineHeight: 20,
  },
});
