/** Token visual "Dark Signal" — selaras dengan token CSS pada web. */

export const colors = {
  background: "#070B14",
  surface: "rgba(20, 29, 48, 0.78)",
  surfaceSolid: "#141D30",
  surfaceRaised: "rgba(20, 29, 48, 0.92)",
  surfaceInset: "rgba(7, 11, 20, 0.72)",
  border: "rgba(148, 180, 235, 0.18)",
  text: "#F4F7FF",
  textMuted: "#A8B6D4",
  textSubtle: "#73839F",
  accent: "#5F8BFF",
  accentSoft: "rgba(95, 139, 255, 0.16)",
  safe: "#3DDC97",
  safeSoft: "rgba(61, 220, 151, 0.16)",
  warn: "#FFC857",
  warnSoft: "rgba(255, 200, 87, 0.16)",
  alarm: "#FF5C7A",
  alarmSoft: "rgba(255, 92, 122, 0.18)",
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
  sm: 8,
  chip: 12,
  card: 20,
  pill: 999,
} as const;

/** Elevasi bertingkat: tidak semua kartu memakai bayangan berat. */
export const elevation = {
  0: { shadowOpacity: 0, elevation: 0 },
  1: { shadowOpacity: 0.18, elevation: 4 },
  2: { shadowOpacity: 0.28, elevation: 10 },
} as const;

/** Durasi animasi; status lebih lambat supaya perubahan terasa bermakna. */
export const motion = {
  fast: 180,
  normal: 260,
  status: 600,
} as const;

/** Status selalu punya pasangan warna + teks; warna tidak berdiri sendiri. */
export const statusStyle = (level: string): { warna: string; latar: string; label: string } => {
  if (level === "ALARM") {
    return { warna: colors.alarm, latar: colors.alarmSoft, label: "Alarm" };
  }
  if (level === "WARN") {
    return { warna: colors.warn, latar: colors.warnSoft, label: "Waspada" };
  }
  return { warna: colors.safe, latar: colors.safeSoft, label: "Normal" };
};

export const levelColor = (level: string): string => statusStyle(level).warna;
