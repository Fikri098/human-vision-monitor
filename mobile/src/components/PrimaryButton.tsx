import React from "react";
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  type StyleProp,
  type ViewStyle,
} from "react-native";

import { colors, MIN_TOUCH, radius, space } from "../theme";

interface Props {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  loading?: boolean;
  variant?: "primary" | "ghost" | "danger";
  style?: StyleProp<ViewStyle>;
}

export function PrimaryButton({
  label,
  onPress,
  disabled = false,
  loading = false,
  variant = "primary",
  style,
}: Props) {
  const latar =
    variant === "danger" ? colors.alarm : variant === "ghost" ? "transparent" : colors.accent;
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: disabled || loading }}
      style={({ pressed }) => [
        styles.tombol,
        { backgroundColor: latar, opacity: disabled ? 0.45 : pressed ? 0.82 : 1 },
        variant === "ghost" && styles.ghost,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={colors.text} />
      ) : (
        <Text style={[styles.teks, variant === "ghost" && styles.teksGhost]}>{label}</Text>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tombol: {
    alignItems: "center",
    borderRadius: radius.card,
    justifyContent: "center",
    minHeight: MIN_TOUCH,
    paddingHorizontal: space.lg,
  },
  ghost: {
    borderColor: colors.border,
    borderWidth: 1,
  },
  teks: {
    color: colors.text,
    fontSize: 16,
    fontWeight: "700",
  },
  teksGhost: {
    color: colors.textMuted,
  },
});
