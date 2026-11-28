/** Token visual untuk UI dark glass. */

export const colors = {
  background: "#070B14",
  surface: "rgba(20, 29, 48, 0.78)",
  surfaceSolid: "#141D30",
  border: "rgba(148, 180, 235, 0.18)",
  text: "#F4F7FF",
  textMuted: "#A8B6D4",
  accent: "#5F8BFF",
  safe: "#3DDC97",
  warn: "#FFC857",
  alarm: "#FF5C7A",
} as const;

export const space = {
  xs: 8,
  sm: 12,
  md: 16,
  lg: 24,
  xl: 32,
} as const;

/** Android Material guidance: target sentuh minimal 48 dp. */
export const MIN_TOUCH = 48;

export const radius = {
  card: 20,
  pill: 999,
} as const;

export const levelColor = (level: string): string => {
  if (level === "ALARM") return colors.alarm;
  if (level === "WARN") return colors.warn;
  return colors.safe;
};
