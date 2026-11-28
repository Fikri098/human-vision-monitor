import React from "react";
import { StyleSheet, Text } from "react-native";

import { colors, space } from "../theme";
import { GlassCard } from "./GlassCard";

interface Props {
  label: string;
  value: string;
  warna?: string;
}

export function MetricCard({ label, value, warna = colors.text }: Props) {
  return (
    <GlassCard style={styles.kartu}>
      <Text style={styles.label}>{label}</Text>
      <Text style={[styles.nilai, { color: warna }]}>{value}</Text>
    </GlassCard>
  );
}

const styles = StyleSheet.create({
  kartu: { flexGrow: 1, flexBasis: 140, margin: 4, minHeight: 88 },
  label: { color: colors.textMuted, fontSize: 12, letterSpacing: 0.6 },
  nilai: { fontSize: 26, fontWeight: "700", marginTop: space.xs },
});
