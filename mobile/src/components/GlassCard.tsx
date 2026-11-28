import React from "react";
import { StyleSheet, View, type ViewProps } from "react-native";

import { colors, radius, space } from "../theme";

/** Kartu dengan kesan kaca tanpa library blur tambahan. */
export function GlassCard({
  children,
  style,
  ...props
}: ViewProps & { children: React.ReactNode }) {
  return (
    <View style={[styles.kartu, style]} {...props}>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  kartu: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderRadius: radius.card,
    borderWidth: 1,
    padding: space.md,
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.24,
    shadowRadius: 16,
    elevation: 8,
  },
});
