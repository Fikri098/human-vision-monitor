import React, { useEffect, useRef } from "react";
import { Animated, StyleSheet, Text } from "react-native";
import Ionicons from "@expo/vector-icons/Ionicons";

import { useReducedMotion } from "../hooks/useReducedMotion";
import { colors, motion, radius, space, statusStyle } from "../theme";

type IkonStatus = "checkmark-circle" | "warning" | "alert-circle";

const IKON: Record<string, IkonStatus> = {
  NONE: "checkmark-circle",
  WARN: "warning",
  ALARM: "alert-circle",
};

interface Props {
  level: string;
  label: string;
  /** Denyut hanya untuk ALARM yang belum diakui. */
  berdenyut?: boolean;
}

/** Status memakai ikon + teks + warna, bukan warna saja. */
export function StatusPill({ level, label, berdenyut = false }: Props) {
  const { warna, latar } = statusStyle(level);
  const ikon = IKON[level] ?? "checkmark-circle";
  const reducedMotion = useReducedMotion();
  const skala = useRef(new Animated.Value(1)).current;

  useEffect(() => {
    if (!berdenyut || level !== "ALARM" || reducedMotion) {
      skala.setValue(1);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(skala, {
          toValue: 1.05,
          duration: motion.status / 2,
          useNativeDriver: true,
        }),
        Animated.timing(skala, {
          toValue: 1,
          duration: motion.status / 2,
          useNativeDriver: true,
        }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [berdenyut, level, reducedMotion, skala]);

  return (
    <Animated.View
      style={[
        styles.pill,
        { backgroundColor: latar, borderColor: warna, transform: [{ scale: skala }] },
      ]}
      accessibilityLabel={`Status ${label}`}
      accessibilityRole="text"
    >
      <Ionicons name={ikon} size={15} color={warna} style={styles.ikon} />
      <Text style={styles.teks}>{label}</Text>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  pill: {
    alignItems: "center",
    alignSelf: "flex-start",
    borderWidth: 1,
    borderRadius: radius.pill,
    flexDirection: "row",
    minHeight: 36,
    paddingHorizontal: space.sm,
    paddingVertical: 6,
  },
  ikon: { marginRight: space.xs },
  teks: {
    color: colors.text,
    fontSize: 13,
    fontWeight: "700",
    letterSpacing: 0.4,
  },
});
