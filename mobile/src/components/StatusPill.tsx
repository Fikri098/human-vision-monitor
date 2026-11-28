import React from "react";
import { StyleSheet, Text, View } from "react-native";

import { colors, levelColor, radius, space } from "../theme";

export function StatusPill({ level, label }: { level: string; label: string }) {
  const warna = levelColor(level);
  return (
    <View style={[styles.pill, { borderColor: warna }]} accessibilityLabel={`Status ${label}`}>
      <View style={[styles.titik, { backgroundColor: warna }]} />
      <Text style={styles.teks}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  pill: {
    alignItems: "center",
    borderWidth: 1,
    borderRadius: radius.pill,
    flexDirection: "row",
    paddingHorizontal: space.sm,
    paddingVertical: 6,
  },
  titik: {
    borderRadius: 4,
    height: 8,
    marginRight: 8,
    width: 8,
  },
  teks: {
    color: colors.text,
    fontSize: 13,
    fontWeight: "700",
    letterSpacing: 0.4,
  },
});
