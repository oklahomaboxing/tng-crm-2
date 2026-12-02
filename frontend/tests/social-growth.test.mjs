import test from "node:test";
import assert from "node:assert/strict";
import {
  allowed,
  dateRange,
  localSchedule,
  keywordIdeas,
  draftPayload,
  SECTIONS,
} from "../src/pages/growth/growth.js";
test("workspace roles cannot approve or edit outside their responsibilities", () => {
  assert.equal(allowed("viewer", "edit"), false);
  assert.equal(allowed("editor", "review"), false);
  assert.equal(allowed("reviewer", "edit"), false);
  assert.equal(allowed("owner", "settings"), true);
  assert.equal(allowed("admin", "settings"), false);
});
test("date ranges are bounded and explicit UTC instants", () => {
  const r = dateRange("7", "", "", new Date("2026-12-02T12:00:00Z"));
  assert.equal(new Date(r.end) - new Date(r.start), 7 * 86400000);
  assert.throws(() => dateRange("custom", "bad", "bad"));
  assert.throws(() => dateRange("custom", "2026-12-03", "2026-12-01"));
  assert.equal(
    dateRange("30", "", "", new Date("2026-12-02T12:00:00Z")).end,
    "2026-12-02T12:00:00.000Z",
  );
});
test("scheduling requires a valid future time with ISO timezone output", () => {
  assert.throws(() => localSchedule(""));
  assert.throws(() => localSchedule("2020-01-01T10:00"));
  assert.match(localSchedule("2030-01-01T10:00"), /Z$/);
});
test("keyword ideas are plain brainstorms and never manufactured search metrics", () => {
  assert.deepEqual(keywordIdeas("a"), []);
  const ideas = keywordIdeas(" boxing ", "Oklahoma City");
  assert.ok(ideas.includes("boxing Oklahoma City"));
  assert.equal(new Set(ideas).size, ideas.length);
  assert.ok(ideas.every((v) => typeof v === "string"));
});
test("draft requests cannot forward organization, approval or version fields from editor state", () => {
  const payload = draftPayload(
    {
      title: " Draft ",
      body: " Content ",
      platform: "youtube",
      org_id: "other",
      status: "approved",
      version: 99,
    },
    "selected",
  );
  assert.equal(payload.brand_id, "selected");
  assert.equal(payload.title, "Draft");
  assert.equal(payload.status, undefined);
  assert.equal(payload.org_id, undefined);
  assert.equal(payload.version, undefined);
});
test("all eighteen requested modules have unique navigation entries", () => {
  assert.equal(SECTIONS.length, 18);
  assert.equal(new Set(SECTIONS).size, 18);
  assert.ok(SECTIONS.includes("Publishing Calendar"));
});
