export const SECTIONS = [
  "Command Center",
  "Social Accounts",
  "AI Marketing Agents",
  "Content Studio",
  "Video Studio",
  "SEO Intelligence",
  "Keyword Explorer",
  "Trend Radar",
  "Competitor Intelligence",
  "Publishing Calendar",
  "Audience Intelligence",
  "Growth Campaigns",
  "Advertising Manager",
  "Monetization Center",
  "Website Optimization",
  "Revenue Analytics",
  "Brand Management",
  "Settings and Integrations",
];
export const PLATFORMS = [
  "facebook",
  "instagram",
  "tiktok",
  "youtube",
  "threads",
  "linkedin",
  "x",
  "pinterest",
  "website",
  "email",
];
export function allowed(role, action) {
  return (
    {
      edit: ["owner", "editor"],
      review: ["owner", "reviewer"],
      settings: ["owner"],
    }[action]?.includes(role) || false
  );
}
export function dateRange(
  preset,
  customStart = "",
  customEnd = "",
  now = new Date(),
) {
  if (preset === "custom") {
    const start = new Date(`${customStart}T00:00:00`),
      end = new Date(`${customEnd}T00:00:00`);
    end.setDate(end.getDate() + 1);
    if (!Number.isFinite(+start) || !Number.isFinite(+end) || start >= end)
      throw Error("Choose a valid start and end date");
    return { start: start.toISOString(), end: end.toISOString() };
  }
  const end = new Date(now),
    start = new Date(now);
  if (preset === "today") start.setHours(0, 0, 0, 0);
  else if (preset === "year")
    (start.setMonth(0, 1), start.setHours(0, 0, 0, 0));
  else start.setDate(start.getDate() - Number(preset));
  return { start: start.toISOString(), end: end.toISOString() };
}
export function localSchedule(value) {
  const date = new Date(value);
  if (!value || !Number.isFinite(+date) || date <= new Date())
    throw Error("Choose a future local date and time");
  return date.toISOString();
}
export function keywordIdeas(seed, market = "") {
  const clean = seed.trim();
  if (clean.length < 2) return [];
  return [
    ...new Set([
      clean,
      `${clean} for beginners`,
      `${clean} near me`,
      market.trim() ? `${clean} ${market.trim()}` : `how to start ${clean}`,
    ]),
  ];
}
export function draftPayload(form, brandId) {
  return {
    brand_id: brandId,
    title: form.title.trim(),
    body: form.body.trim(),
    platform: form.platform,
    audience: form.audience || "",
    objective: form.objective || "",
    keyword: form.keyword || "",
    cta: form.cta || "",
  };
}
