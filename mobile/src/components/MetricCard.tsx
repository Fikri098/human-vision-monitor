import React from "react";
import { StyleSheet, Text, View } from "react-native";
import Ionicons from "@expo/vector-icons/Ionicons";

import { colors, radius, space } from "../theme";
import { GlassCard } from "./GlassCard";

type Ikon = React.ComponentProps<typeof Ionicons>["name"];

interface Props {
  label: string;
  value: string;
  warna?: string;
  latar?: string;
  icon?: Ikon;
  variant?: "hero" | "default" | "compact";
}

/** Kartu metrik dengan hierarki: hero menonjol, compact hanya ringkasan. */
export function MetricCard({
  label,
  value,
  warna = colors.text,
  latar,
  icon,
  variant = "default",
}: Props) {
  const hero = variant === "hero";
  const compact = variant === "compact";
  return (
    <GlassCard
      style={[
        styles.kartu,
        hero && styles.hero,
        compact && styles.compact,
        latar ? { backgroundColor: latar } : null,
      ]}
      accessibilityLabel={`${label}: ${value}`}
    >
      <View style={styles.header}>
        {icon ? (
          <Ionicons name={icon} size={hero ? 18 : 15} color={warna} style={styles.ikon} />
        ) : null}
        <Text style={[styles.label, hero && styles.labelHero]}>{label}</Text>
      </View>
      <Text
        style={[
          styles.nilai,
          hero && styles.nilaiHero,
          compact && styles.nilaiCompact,
          { color: warna },
        ]}
      >
        {value}
      </Text>
    </GlassCard>
  );
}

const styles = StyleSheet.create({
  kartu: {
    flexGrow: 1,
    flexBasis: 140,
    margin: 4,
    minHeight: 88,
  },
  hero: {
    flexBasis: "100%",
    minHeight: 112,
    borderRadius: radius.card,
  },
  compact: {
    flexBasis: 120,
    minHeight: 76,
  },
  header: {
    alignItems: "center",
    flexDirection: "row",
  },
  ikon: { marginRight: space.xs },
  label: {
    color: colors.textMuted,
    fontSize: 12,
    letterSpacing: 0.6,
  },
  labelHero: {
    color: colors.text,
    fontSize: 13,
    fontWeight: "600",
  },
  nilai: {
    fontSize: 26,
    fontWeight: "700",
    marginTop: space.xs,
  },
  nilaiHero: {
    fontSize: 38,
    fontWeight: "800",
    letterSpacing: -1,
  },
  nilaiCompact: {
    fontSize: 20,
    marginTop: 4,
  },
});
