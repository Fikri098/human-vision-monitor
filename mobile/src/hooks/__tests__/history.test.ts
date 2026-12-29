import assert from "node:assert/strict";
import test from "node:test";

import { parseServerDate, totalLevelEvents } from "../../history.js";
import type { DrowsinessSummary } from "../../types.js";

const summary = (warn: number, alarm: number): DrowsinessSummary => ({
  level_counts: { WARN: warn, ALARM: alarm },
  total_events: warn + alarm,
  type_counts: {},
  acknowledged_count: 0,
  sessions_covered: 1,
});

test("keeps unavailable event totals distinct from zero", () => {
  assert.equal(totalLevelEvents([null, null], "WARN"), null);
  assert.equal(totalLevelEvents([summary(0, 0)], "WARN"), 0);
});

test("totals events from summaries that loaded successfully", () => {
  assert.equal(totalLevelEvents([summary(2, 1), null, summary(3, 0)], "WARN"), 5);
  assert.equal(totalLevelEvents([summary(2, 1), null, summary(3, 0)], "ALARM"), 1);
});

test("treats naive server ISO timestamps as UTC", () => {
  assert.equal(
    parseServerDate("2026-12-07T05:43:18").toISOString(),
    "2026-12-07T05:43:18.000Z",
  );
  assert.equal(
    parseServerDate("2026-12-07 05:43:18.123").toISOString(),
    "2026-12-07T05:43:18.123Z",
  );
  assert.equal(
    parseServerDate("2026-12-07T05:43:18+07:00").toISOString(),
    "2026-12-06T22:43:18.000Z",
  );
});
