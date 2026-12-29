import type { DrowsinessSummary } from "./types";

export function parseServerDate(value: string): Date {
  const trimmed = value.trim();
  const normalized = /^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(trimmed)
    ? `${trimmed.replace(" ", "T")}Z`
    : trimmed;
  return new Date(normalized);
}

export function totalLevelEvents(
  summaries: readonly (DrowsinessSummary | null)[],
  level: "WARN" | "ALARM",
): number | null {
  const available = summaries.filter(
    (summary): summary is DrowsinessSummary => summary !== null,
  );
  if (available.length === 0) return null;
  return available.reduce(
    (total, summary) => total + (summary.level_counts[level] ?? 0),
    0,
  );
}
