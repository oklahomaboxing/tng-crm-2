import React, { useEffect, useRef, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { growthApi } from "./api";
import {
  SECTIONS,
  PLATFORMS,
  allowed,
  dateRange,
  localSchedule,
  keywordIdeas,
  draftPayload,
} from "./growth";
import "./growth.css";
const EMPTY = {
  title: "",
  body: "",
  platform: "instagram",
  audience: "",
  objective: "",
  keyword: "",
  cta: "",
};
const BRAND = {
  name: "",
  voice: "Clear, welcoming and factual",
  audience: "",
  market: "Oklahoma City",
  website: "",
  color: "#ed2546",
};
const AGENTS = [
  "Chief Marketing Officer",
  "SEO",
  "Trend Intelligence",
  "Content Creation",
  "Video Intelligence",
  "Publishing",
  "Audience Growth",
  "Competitor Intelligence",
  "Monetization",
  "Advertising",
  "Brand Compliance",
];
const LATER = {
  "AI Marketing Agents":
    "Agent orchestration requires authorized provider data, a durable task queue and campaign rules. The content draft generator is available in Content Studio; autonomous agents are not running.",
  "Video Studio":
    "Video uploads, rights and minors’ consent, storage, queued transcription and FFmpeg rendering are Phase 4 dependencies.",
  "Trend Radar":
    "Connect an authorized trend source before showing measured trends. No live trend collection is active.",
  "Competitor Intelligence":
    "Requires lawful, authorized sources and provider permissions. No competitor scraping is performed.",
  "Audience Intelligence":
    "Requires synchronized account analytics. No follower profiles or private messages are imported.",
  "Advertising Manager":
    "Ad adapters, approval rules and spending limits are not implemented. No advertising can be purchased here.",
  "Monetization Center":
    "Account-specific eligibility and program requirements require verified current provider information. No earnings or eligibility are assumed.",
  "Website Optimization":
    "Technical crawling, indexing checks and performance measurements are not implemented. Saved keywords are ideas only.",
  "Revenue Analytics":
    "Attribution, verified revenue imports and projections are later phases. CRM customer data is not imported into drafts.",
};
const Field = (props) => <TextField fullWidth size="small" {...props} />;
function Panel({ title, children }) {
  return (
    <Card className="growth-card">
      <CardContent>
        <Typography variant="h6" fontWeight={800} sx={{ mb: 2 }}>
          {title}
        </Typography>
        {children}
      </CardContent>
    </Card>
  );
}
function Blank({ children }) {
  return <Typography className="growth-empty">{children}</Typography>;
}
export default function MarketingGrowth() {
  const [organizations, setOrganizations] = useState([]),
    [org, setOrg] = useState(""),
    [section, setSection] = useState("Command Center");
  const [data, setData] = useState(null),
    [brandId, setBrandId] = useState(""),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [loading, setLoading] = useState(true),
    [busy, setBusy] = useState(false),
    [revision, setRevision] = useState(0);
  const [newOrg, setNewOrg] = useState("TNG Marketing"),
    [seed, setSeed] = useState(true),
    [preset, setPreset] = useState("30"),
    [customStart, setCustomStart] = useState(""),
    [customEnd, setCustomEnd] = useState("");
  const [form, setForm] = useState(EMPTY),
    [editing, setEditing] = useState(null),
    [brief, setBrief] = useState(""),
    [publicFacts, setPublicFacts] = useState(false),
    [useAI, setUseAI] = useState(false),
    [scheduleAt, setScheduleAt] = useState({});
  const [brandDialog, setBrandDialog] = useState(null),
    [keyword, setKeyword] = useState(""),
    [campaign, setCampaign] = useState({ name: "", objective: "" }),
    [member, setMember] = useState({ user_id: "", role: "editor" }),
    [members, setMembers] = useState([]),
    [settings, setSettings] = useState({
      mode: "assisted",
      paused: true,
      ai_limit: 50,
    }),
    [history, setHistory] = useState(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const refresh = () => setRevision((v) => v + 1);
  async function loadOrganizations() {
    const list = await growthApi("/organizations");
    if (mounted.current) {
      setOrganizations(list);
      setOrg((old) =>
        list.some((o) => o.id === old) ? old : list[0]?.id || "",
      );
    }
  }
  useEffect(() => {
    let alive = true;
    growthApi("/organizations")
      .then((list) => {
        if (alive) {
          setOrganizations(list);
          setOrg(list[0]?.id || "");
        }
      })
      .catch((e) => alive && setError(e.message))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, []);
  useEffect(() => {
    setData(null);
    setMembers([]);
    setBrandId("");
    setEditing(null);
    setForm(EMPTY);
    setPublicFacts(false);
    setBrief("");
    setNotice("");
    setHistory(null);
    setBrandDialog(null);
  }, [org]);
  useEffect(() => {
    if (!org) return;
    const controller = new AbortController();
    let alive = true;
    setLoading(true);
    setError("");
    const base = `/organizations/${org}`;
    let range;
    try {
      range = dateRange(preset, customStart, customEnd);
    } catch (e) {
      setError(e.message);
      setLoading(false);
      return () => controller.abort();
    }
    Promise.all(
      [
        "brands",
        "content",
        "calendar",
        "keywords",
        "campaigns",
        "integrations",
        `overview?${new URLSearchParams(range)}`,
      ].map((p) =>
        growthApi(`${base}/${p}`, "GET", undefined, controller.signal),
      ),
    )
      .then(
        ([
          brands,
          content,
          calendar,
          keywords,
          campaigns,
          integrations,
          overview,
        ]) => {
          if (alive) {
            setData({
              brands,
              content,
              calendar,
              keywords,
              campaigns,
              integrations,
              overview,
            });
            setBrandId((old) =>
              brands.some((b) => b.id === old) ? old : brands[0]?.id || "",
            );
            setSettings({
              mode: overview.mode,
              paused: overview.paused,
              ai_limit: overview.ai_attempt_limit,
            });
          }
        },
      )
      .catch((e) => {
        if (alive && e.name !== "AbortError") setError(e.message);
      })
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
      controller.abort();
    };
  }, [org, revision, preset, customStart, customEnd]);
  const role =
    data?.overview.role || organizations.find((o) => o.id === org)?.role;
  const canEdit = allowed(role, "edit"),
    canReview = allowed(role, "review"),
    owner = allowed(role, "settings");
  const brand = data?.brands.find((b) => b.id === brandId);
  const endpoint = (p) => `/organizations/${org}/${p}`;
  async function run(task, success) {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await task();
      if (mounted.current) {
        setNotice(typeof result === "string" ? result : success || "Saved");
        refresh();
      }
    } catch (e) {
      if (mounted.current) setError(e.message);
    } finally {
      if (mounted.current) setBusy(false);
    }
  }
  async function createOrg() {
    await run(async () => {
      const row = await growthApi("/organizations", "POST", {
        name: newOrg,
        seed_tng_brands: seed,
      });
      await loadOrganizations();
      setOrg(row.id);
    }, "Workspace created. Social integrations remain disconnected.");
  }
  function edit(row) {
    setEditing(row);
    setForm({ ...EMPTY, ...row });
    setBrandId(row.brand_id);
    setSection("Content Studio");
  }
  async function saveContent() {
    await run(async () => {
      const payload = draftPayload(form, brandId);
      const row = await growthApi(
        endpoint(`content${editing ? "/" + editing.id : ""}`),
        editing ? "PUT" : "POST",
        editing ? { ...payload, version: editing.version } : payload,
      );
      setEditing(row);
    }, "Draft saved. Changes require a new review.");
  }
  async function transition(row, action, extra = {}) {
    await run(
      () =>
        growthApi(endpoint(`content/${row.id}/${action}`), "POST", {
          version: row.version,
          ...extra,
        }),
      action === "schedule"
        ? "Added to the manual publishing plan. No automatic publishing."
        : "Workflow updated",
    );
  }
  async function generate() {
    await run(async () => {
      const result = await growthApi(endpoint("generate"), "POST", {
        brand_id: brandId,
        platform: form.platform,
        brief,
        public_facts_confirmed: publicFacts,
        use_ai: useAI,
      });
      setForm({ ...EMPTY, ...result.content });
      setEditing(result.content);
      return result.notice;
    }, "Generated draft saved for editing. Check the source label and review all facts.");
  }
  const cards = data?.content.filter((c) => c.brand_id === brandId) || [];
  const color = brand?.color || "#ed2546";
  return (
    <Box className="growth-workspace" style={{ "--growth-accent": color }}>
      <header className="growth-header">
        <div>
          <span className="growth-eyebrow">TNG SOCIAL GROWTH ENGINE</span>
          <h1>Marketing & Growth</h1>
          <p>Build the brand. Measure what matters.</p>
        </div>
        <Chip
          label="Phase 1 · Planning workspace"
          color="info"
          variant="outlined"
        />
      </header>
      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      {notice && (
        <Alert severity="info" sx={{ mb: 2 }} onClose={() => setNotice("")}>
          {notice}
        </Alert>
      )}
      {!organizations.length && !loading ? (
        <Panel title="Create a marketing workspace">
          <Stack spacing={2}>
            <Typography>
              Use existing TNGOS accounts with separate organization membership.
              New workspaces default to Assisted Mode. Social publishing and
              billing are unavailable.
            </Typography>
            <Field
              label="Organization name"
              value={newOrg}
              onChange={(e) => setNewOrg(e.target.value)}
            />
            <FormControlLabel
              control={
                <Checkbox
                  checked={seed}
                  onChange={(e) => setSeed(e.target.checked)}
                />
              }
              label="Create the six initial TNG brands"
            />
            <Button
              variant="contained"
              disabled={busy || !newOrg.trim()}
              onClick={createOrg}
            >
              Create workspace
            </Button>
            <Typography variant="caption">
              An administrator must create the workspace; staff can join through
              an owner.
            </Typography>
          </Stack>
        </Panel>
      ) : null}
      {!!organizations.length && (
        <>
          <div className="growth-selectors">
            <Field
              select
              label="Organization"
              value={org}
              disabled={busy}
              onChange={(e) => setOrg(e.target.value)}
            >
              {organizations.map((o) => (
                <MenuItem key={o.id} value={o.id}>
                  {o.name}
                </MenuItem>
              ))}
            </Field>
            <Field
              select
              label="Active brand"
              value={brandId}
              disabled={busy || !data}
              onChange={(e) => {
                setBrandId(e.target.value);
                setEditing(null);
                setForm(EMPTY);
                setBrief("");
                setPublicFacts(false);
              }}
            >
              {data?.brands.map((b) => (
                <MenuItem key={b.id} value={b.id}>
                  {b.name}
                </MenuItem>
              ))}
            </Field>
            <Chip
              label={`${role || "member"} · ${data?.overview.mode || "assisted"}`}
            />
            {owner && (
              <Button
                color="error"
                variant="outlined"
                disabled={busy}
                onClick={() =>
                  run(
                    () =>
                      growthApi(endpoint("settings"), "PUT", {
                        ...settings,
                        paused: true,
                      }),
                    "Automation pause saved. Planning and editing remain available.",
                  )
                }
              >
                Emergency pause
              </Button>
            )}
          </div>
          <nav className="growth-tabs" aria-label="Marketing modules">
            {SECTIONS.map((name) => (
              <button
                key={name}
                aria-current={section === name ? "page" : undefined}
                onClick={() => setSection(name)}
              >
                {name}
              </button>
            ))}
          </nav>
          {loading && (
            <Box role="status" sx={{ p: 2 }}>
              <CircularProgress size={22} /> Loading workspace…
            </Box>
          )}
          {data && (
            <>
              {section === "Command Center" && (
                <>
                  <div className="growth-section-heading">
                    <h2>Command Center</h2>
                    <div className="growth-range">
                      <Field
                        select
                        label="Date range"
                        value={preset}
                        onChange={(e) => setPreset(e.target.value)}
                      >
                        {[
                          ["today", "Today"],
                          ["7", "7 days"],
                          ["30", "30 days"],
                          ["90", "90 days"],
                          ["year", "This year"],
                          ["custom", "Custom"],
                        ].map(([v, l]) => (
                          <MenuItem key={v} value={v}>
                            {l}
                          </MenuItem>
                        ))}
                      </Field>
                      {preset === "custom" && (
                        <>
                          <Field
                            type="date"
                            label="Start"
                            slotProps={{ inputLabel: { shrink: true } }}
                            value={customStart}
                            onChange={(e) => setCustomStart(e.target.value)}
                          />
                          <Field
                            type="date"
                            label="End"
                            slotProps={{ inputLabel: { shrink: true } }}
                            value={customEnd}
                            onChange={(e) => setCustomEnd(e.target.value)}
                          />
                        </>
                      )}
                    </div>
                  </div>
                  <div className="growth-kpis">
                    {[
                      ["Drafts", "draft"],
                      ["Awaiting review", "in_review"],
                      ["Approved", "approved"],
                      ["Planned", "scheduled"],
                    ].map(([label, key]) => (
                      <div key={key}>
                        <span>{label}</span>
                        <strong>
                          {data.overview.workflow_counts[key] || 0}
                        </strong>
                        <small>
                          Workspace records · selected dates · all brands
                        </small>
                      </div>
                    ))}
                  </div>
                  <div className="growth-grid">
                    <Panel title="Content activity">
                      <Typography variant="body2" sx={{ mb: 2 }}>
                        Saved drafts by creation date, across this organization.
                      </Typography>
                      {data.overview.draft_activity.length ? (
                        <Box sx={{ width: "100%", height: 230 }}>
                          <ResponsiveContainer width="100%" height="100%">
                            <AreaChart data={data.overview.draft_activity}>
                              <CartesianGrid stroke="#263047" />
                              <XAxis dataKey="date" stroke="#a5b0c7" />
                              <YAxis allowDecimals={false} stroke="#a5b0c7" />
                              <Tooltip />
                              <Area
                                type="monotone"
                                dataKey="count"
                                stroke="#5be0c4"
                                fill="#5be0c422"
                              />
                            </AreaChart>
                          </ResponsiveContainer>
                        </Box>
                      ) : (
                        <Blank>No saved content in this date range.</Blank>
                      )}
                    </Panel>
                    <Panel title="Connection health">
                      <Stack spacing={2}>
                        <Chip
                          label="No social/search accounts connected"
                          variant="outlined"
                        />
                        <Typography>
                          Last synchronization: not available
                        </Typography>
                        <Typography>
                          Automation:{" "}
                          {data.overview.paused
                            ? "paused"
                            : "unpaused configuration"}{" "}
                          · no publishing worker is enabled
                        </Typography>
                        <Typography>
                          AI attempts this UTC month:{" "}
                          {data.overview.ai_attempts_used}/
                          {data.overview.ai_attempt_limit}
                        </Typography>
                        <Button
                          onClick={() =>
                            setSection("Settings and Integrations")
                          }
                        >
                          Review integrations
                        </Button>
                      </Stack>
                    </Panel>
                  </div>
                  <Panel title="Audience & revenue">
                    <div className="growth-unavailable">
                      {[
                        "Followers",
                        "Reach",
                        "Video views",
                        "Watch time",
                        "Engagement",
                        "Website traffic",
                        "Keyword rankings",
                        "Conversions",
                        "Actual earnings",
                        "Ad spend",
                        "ROAS",
                      ].map((label) => (
                        <div key={label}>
                          <span>{label}</span>
                          <strong>—</strong>
                          <small>Requires verified integration</small>
                        </div>
                      ))}
                    </div>
                  </Panel>
                </>
              )}
              {section === "Brand Management" && (
                <Panel title="Independent brands">
                  <Button
                    disabled={!owner || busy}
                    onClick={() => setBrandDialog({ ...BRAND })}
                    variant="contained"
                  >
                    Add brand
                  </Button>
                  <div className="growth-grid" style={{ marginTop: 20 }}>
                    {data.brands.map((b) => (
                      <div className="growth-item" key={b.id}>
                        <h3>
                          <span style={{ color: b.color }}>●</span> {b.name}
                        </h3>
                        <p>{b.voice}</p>
                        <p>
                          {b.market || "Market not set"} ·{" "}
                          {b.audience || "Audience not set"}
                        </p>
                        <Button
                          disabled={!owner || busy}
                          onClick={() => setBrandDialog({ ...b })}
                        >
                          Edit brand
                        </Button>
                      </div>
                    ))}
                  </div>
                </Panel>
              )}
              {section === "Content Studio" && (
                <div className="growth-grid">
                  <Panel
                    title={editing ? "Edit content draft" : "Create content"}
                  >
                    <Stack spacing={2}>
                      <Typography>
                        Brand: {brand?.name || "Create a brand first"}
                      </Typography>
                      <Field
                        select
                        label="Target platform"
                        value={form.platform}
                        onChange={(e) =>
                          setForm({ ...form, platform: e.target.value })
                        }
                      >
                        {PLATFORMS.map((p) => (
                          <MenuItem key={p} value={p}>
                            {p}
                          </MenuItem>
                        ))}
                      </Field>
                      <Field
                        label="Public campaign brief"
                        multiline
                        minRows={3}
                        value={brief}
                        onChange={(e) => setBrief(e.target.value)}
                        helperText="Only enter approved public facts. No private fighter, medical, minor or customer details."
                      />
                      <FormControlLabel
                        control={
                          <Checkbox
                            checked={publicFacts}
                            onChange={(e) => setPublicFacts(e.target.checked)}
                          />
                        }
                        label="I confirm this brief contains approved public information"
                      />
                      <FormControlLabel
                        control={
                          <Checkbox
                            checked={useAI}
                            onChange={(e) => setUseAI(e.target.checked)}
                          />
                        }
                        label="Use OpenAI if configured (uses one monthly attempt)"
                      />
                      <Button
                        variant="outlined"
                        disabled={
                          busy ||
                          !canEdit ||
                          !brandId ||
                          !publicFacts ||
                          brief.trim().length < 10
                        }
                        onClick={generate}
                      >
                        Generate and save draft
                      </Button>
                      {editing && (
                        <Chip
                          label={`Source: ${editing.source} · ${editing.status} · v${editing.version}`}
                        />
                      )}
                      {[
                        ["title", "Title"],
                        ["body", "Content"],
                        ["audience", "Target audience"],
                        ["objective", "Campaign objective"],
                        ["keyword", "Primary keyword"],
                        ["cta", "Call to action"],
                      ].map(([key, label]) => (
                        <Field
                          key={key}
                          label={label}
                          value={form[key]}
                          multiline={key === "body"}
                          minRows={key === "body" ? 5 : undefined}
                          onChange={(e) =>
                            setForm({ ...form, [key]: e.target.value })
                          }
                        />
                      ))}
                      <Button
                        variant="contained"
                        disabled={
                          busy ||
                          !canEdit ||
                          !brandId ||
                          !form.title.trim() ||
                          !form.body.trim()
                        }
                        onClick={saveContent}
                      >
                        Save draft
                      </Button>
                      <Button
                        onClick={() => {
                          setForm(EMPTY);
                          setEditing(null);
                        }}
                      >
                        New blank draft
                      </Button>
                      <Typography variant="caption">
                        Saving edits resets review and cancels any existing
                        publishing plan. Automated brand/legal compliance is not
                        implemented.
                      </Typography>
                    </Stack>
                  </Panel>
                  <Panel title="Content library">
                    <Typography variant="body2" sx={{ mb: 2 }}>
                      Active brand · newest 200 organization items loaded.
                      Nothing is sent from this workspace.
                    </Typography>
                    {!cards.length && (
                      <Blank>No content yet. Create a draft to begin.</Blank>
                    )}
                    {cards.map((row) => (
                      <article className="growth-item" key={row.id}>
                        <Stack direction="row" gap={1} flexWrap="wrap">
                          <Chip size="small" label={row.platform} />
                          <Chip size="small" label={row.status} />
                          <Chip
                            size="small"
                            label={`${row.source} · v${row.version}`}
                          />
                        </Stack>
                        <h3>{row.title}</h3>
                        <p className="growth-copy">{row.body}</p>
                        <div className="growth-actions">
                          <Button
                            disabled={!canEdit || busy}
                            onClick={() => edit(row)}
                          >
                            Edit
                          </Button>
                          <Button
                            disabled={busy}
                            onClick={() =>
                              run(
                                async () =>
                                  setHistory(
                                    await growthApi(
                                      endpoint(`content/${row.id}/history`),
                                    ),
                                  ),
                                "History loaded",
                              )
                            }
                          >
                            History
                          </Button>
                          {row.status === "draft" && (
                            <Button
                              disabled={!canEdit || busy}
                              onClick={() => transition(row, "submit")}
                            >
                              Submit for review
                            </Button>
                          )}
                          {row.status === "in_review" && (
                            <>
                              <Button
                                disabled={!canReview || busy}
                                onClick={() =>
                                  transition(row, "review", {
                                    decision: "approve",
                                  })
                                }
                              >
                                Approve
                              </Button>
                              <Button
                                disabled={!canReview || busy}
                                onClick={() =>
                                  transition(row, "review", {
                                    decision: "reject",
                                  })
                                }
                              >
                                Request changes
                              </Button>
                            </>
                          )}
                          {row.status !== "archived" && (
                            <Button
                              disabled={!canEdit || busy}
                              onClick={() => transition(row, "archive")}
                            >
                              Archive
                            </Button>
                          )}
                        </div>
                        {row.status === "approved" && (
                          <Stack gap={1}>
                            <Field
                              type="datetime-local"
                              label="Plan date / your local time"
                              slotProps={{ inputLabel: { shrink: true } }}
                              value={scheduleAt[row.id] || ""}
                              onChange={(e) =>
                                setScheduleAt({
                                  ...scheduleAt,
                                  [row.id]: e.target.value,
                                })
                              }
                            />
                            <Button
                              disabled={
                                !canReview || busy || !scheduleAt[row.id]
                              }
                              onClick={() => {
                                try {
                                  transition(row, "schedule", {
                                    scheduled_at: localSchedule(
                                      scheduleAt[row.id],
                                    ),
                                  });
                                } catch (e) {
                                  setError(e.message);
                                }
                              }}
                            >
                              Add to manual publishing plan
                            </Button>
                          </Stack>
                        )}
                      </article>
                    ))}
                  </Panel>
                </div>
              )}
              {section === "Publishing Calendar" && (
                <Panel title="Publishing calendar">
                  <Alert severity="info" sx={{ mb: 2 }}>
                    Planning only. No scheduled item will be published
                    automatically.
                  </Alert>
                  <div className="growth-calendar">
                    {data.calendar
                      .filter((p) => p.brand_id === brandId)
                      .map((p) => (
                        <article className="growth-item" key={p.id}>
                          <time>
                            {new Date(p.scheduled_at).toLocaleString()}
                          </time>
                          <h3>{p.title}</h3>
                          <p>
                            {p.platform} · {p.status} · approved snapshot v
                            {p.version}
                          </p>
                          <Button
                            onClick={() => {
                              const row = data.content.find(
                                (c) => c.id === p.content_id,
                              );
                              if (row) edit(row);
                              else
                                setError(
                                  "This item is outside the loaded library range.",
                                );
                            }}
                          >
                            Open content
                          </Button>
                        </article>
                      ))}
                  </div>
                  {!data.calendar.some((p) => p.brand_id === brandId) && (
                    <Blank>
                      No plans for this brand. Approve a draft in Content Studio
                      first.
                    </Blank>
                  )}
                </Panel>
              )}
              {["SEO Intelligence", "Keyword Explorer"].includes(section) && (
                <Panel title="Keyword ideas">
                  <Alert severity="info" sx={{ mb: 2 }}>
                    Brainstorming only. Search volume, difficulty, CPC, trends
                    and rankings are unverified and unavailable.
                  </Alert>
                  <Stack gap={2}>
                    <Field
                      label="Topic or keyword"
                      value={keyword}
                      onChange={(e) => setKeyword(e.target.value)}
                    />
                    <div className="growth-actions">
                      {keywordIdeas(keyword, brand?.market).map((phrase) => (
                        <Button
                          key={phrase}
                          disabled={busy || !canEdit || !brandId}
                          onClick={() =>
                            run(
                              () =>
                                growthApi(endpoint("keywords"), "POST", {
                                  brand_id: brandId,
                                  phrase,
                                }),
                              "Keyword idea saved",
                            )
                          }
                        >
                          Save “{phrase}”
                        </Button>
                      ))}
                    </div>
                  </Stack>
                  {data.keywords
                    .filter((k) => k.brand_id === brandId)
                    .map((k) => (
                      <div key={k.id} className="growth-item">
                        <strong>{k.phrase}</strong>
                        <p>
                          User-entered idea · volume — · difficulty — · CPC — ·
                          ranking —
                        </p>
                      </div>
                    ))}
                </Panel>
              )}
              {section === "Growth Campaigns" && (
                <Panel title="Campaign briefs">
                  <Stack gap={2}>
                    <Field
                      label="Campaign name"
                      value={campaign.name}
                      onChange={(e) =>
                        setCampaign({ ...campaign, name: e.target.value })
                      }
                    />
                    <Field
                      label="Measurable objective"
                      multiline
                      minRows={2}
                      value={campaign.objective}
                      onChange={(e) =>
                        setCampaign({ ...campaign, objective: e.target.value })
                      }
                    />
                    <Button
                      variant="contained"
                      disabled={
                        !canEdit ||
                        busy ||
                        !brandId ||
                        campaign.name.trim().length < 2 ||
                        campaign.objective.trim().length < 5
                      }
                      onClick={() =>
                        run(async () => {
                          await growthApi(endpoint("campaigns"), "POST", {
                            ...campaign,
                            brand_id: brandId,
                          });
                          setCampaign({ name: "", objective: "" });
                        }, "Campaign brief saved")
                      }
                    >
                      Save campaign brief
                    </Button>
                  </Stack>
                  {data.campaigns
                    .filter((c) => c.brand_id === brandId)
                    .map((c) => (
                      <div key={c.id} className="growth-item">
                        <h3>{c.name}</h3>
                        <p>{c.objective}</p>
                        <small>
                          Planning brief · no advertising or spending
                        </small>
                      </div>
                    ))}
                </Panel>
              )}
              {["Social Accounts", "Settings and Integrations"].includes(
                section,
              ) && (
                <>
                  <Panel title="Integration readiness">
                    <Alert severity="info" sx={{ mb: 2 }}>
                      Official API adapters are declared but not implemented. No
                      accounts are connected. Documentation links are starting
                      points; current permissions and approval requirements must
                      be verified during each adapter’s implementation.
                    </Alert>
                    <div className="growth-grid">
                      {data.integrations.providers.map((p) => (
                        <div className="growth-item" key={p.id}>
                          <h3>{p.name}</h3>
                          <Chip size="small" label="Not implemented" />
                          <p>{p.notice}</p>
                          {p.docs && (
                            <a href={p.docs} target="_blank" rel="noreferrer">
                              Provider documentation ↗
                            </a>
                          )}
                        </div>
                      ))}
                    </div>
                  </Panel>
                  {section === "Settings and Integrations" && (
                    <>
                      <Panel title="Automation controls">
                        <Stack gap={2}>
                          <Field
                            select
                            label="Operating mode"
                            value={settings.mode}
                            disabled={!owner || busy}
                            onChange={(e) =>
                              setSettings({ ...settings, mode: e.target.value })
                            }
                          >
                            <MenuItem value="manual">Manual</MenuItem>
                            <MenuItem value="assisted">Assisted</MenuItem>
                          </Field>
                          <FormControlLabel
                            control={
                              <Checkbox
                                checked={settings.paused}
                                disabled={!owner || busy}
                                onChange={(e) =>
                                  setSettings({
                                    ...settings,
                                    paused: e.target.checked,
                                  })
                                }
                              />
                            }
                            label="Emergency automation pause"
                          />
                          <Field
                            type="number"
                            label="Monthly AI attempt limit (0–500)"
                            value={settings.ai_limit}
                            disabled={!owner || busy}
                            onChange={(e) =>
                              setSettings({
                                ...settings,
                                ai_limit: Number(e.target.value),
                              })
                            }
                          />
                          <Button
                            disabled={!owner || busy}
                            onClick={() =>
                              run(
                                () =>
                                  growthApi(
                                    endpoint("settings"),
                                    "PUT",
                                    settings,
                                  ),
                                "Workspace settings saved",
                              )
                            }
                          >
                            Save controls
                          </Button>
                          <Typography>
                            Autonomous publishing, advertising, billing and
                            agent workers are unavailable. Quotas count
                            requested AI attempts, including fallback results.
                            OpenAI:{" "}
                            {data.integrations.openai_configured
                              ? "configured"
                              : "not configured"}
                            .
                          </Typography>
                        </Stack>
                      </Panel>
                      <Panel title="Team permissions">
                        <Stack gap={2}>
                          <Typography>
                            Use an existing active TNGOS admin/staff user ID.
                            Owner membership cannot be changed here.
                          </Typography>
                          <Field
                            label="TNGOS user ID"
                            type="number"
                            value={member.user_id}
                            onChange={(e) =>
                              setMember({ ...member, user_id: e.target.value })
                            }
                          />
                          <Field
                            select
                            label="Workspace role"
                            value={member.role}
                            onChange={(e) =>
                              setMember({ ...member, role: e.target.value })
                            }
                          >
                            {["editor", "reviewer", "viewer"].map((r) => (
                              <MenuItem value={r} key={r}>
                                {r}
                              </MenuItem>
                            ))}
                          </Field>
                          <Button
                            disabled={!owner || busy || !Number(member.user_id)}
                            onClick={() =>
                              run(
                                () =>
                                  growthApi(endpoint("members"), "PUT", {
                                    ...member,
                                    user_id: Number(member.user_id),
                                  }),
                                "Membership updated",
                              )
                            }
                          >
                            Save membership
                          </Button>
                          <Button
                            disabled={!owner || busy}
                            onClick={() =>
                              run(
                                async () =>
                                  setMembers(
                                    await growthApi(endpoint("members")),
                                  ),
                                "Members loaded",
                              )
                            }
                          >
                            View members
                          </Button>
                          {members.map((m) => (
                            <div key={m.user_id}>
                              {m.name} · ID {m.user_id} · {m.role}
                              {m.role !== "owner" && (
                                <Button
                                  disabled={busy}
                                  onClick={() =>
                                    run(async () => {
                                      await growthApi(
                                        endpoint(`members/${m.user_id}`),
                                        "DELETE",
                                      );
                                      setMembers(
                                        await growthApi(endpoint("members")),
                                      );
                                    }, "Membership removed")
                                  }
                                >
                                  Remove access
                                </Button>
                              )}
                            </div>
                          ))}
                        </Stack>
                      </Panel>
                      <Panel title="Audit history">
                        <Button
                          disabled={!canReview || busy}
                          onClick={() =>
                            run(
                              async () =>
                                setHistory({
                                  audit: await growthApi(endpoint("audit")),
                                }),
                              "Audit history loaded",
                            )
                          }
                        >
                          Load latest 200 audit events
                        </Button>
                        <Typography sx={{ mt: 2 }}>
                          Audit events are retained. Content archive preserves
                          versions and approvals; automated retention deletion
                          and organization erasure are not implemented.
                        </Typography>
                      </Panel>
                    </>
                  )}
                </>
              )}
              {LATER[section] && (
                <Panel title={section}>
                  <Alert severity="info">{LATER[section]}</Alert>
                  {section === "AI Marketing Agents" && (
                    <div className="growth-grid">
                      {AGENTS.map((a) => (
                        <div className="growth-item" key={a}>
                          <h3>{a}</h3>
                          <Chip
                            label="Not running · later phase"
                            size="small"
                          />
                        </div>
                      ))}
                    </div>
                  )}
                  <Button
                    sx={{ mt: 2 }}
                    onClick={() => setSection("Content Studio")}
                  >
                    Open Content Studio
                  </Button>
                </Panel>
              )}
            </>
          )}
        </>
      )}
      <Dialog
        open={!!brandDialog}
        onClose={() => !busy && setBrandDialog(null)}
        fullWidth
      >
        <DialogTitle>
          {brandDialog?.id ? "Edit brand" : "Add brand"}
        </DialogTitle>
        <DialogContent>
          <Stack gap={2} sx={{ pt: 1 }}>
            {Object.keys(BRAND).map((key) => (
              <Field
                key={key}
                label={key === "color" ? "Accent color (#RRGGBB)" : key}
                value={brandDialog?.[key] || ""}
                multiline={key === "voice"}
                onChange={(e) =>
                  setBrandDialog({ ...brandDialog, [key]: e.target.value })
                }
              />
            ))}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button disabled={busy} onClick={() => setBrandDialog(null)}>
            Cancel
          </Button>
          <Button
            disabled={busy || !brandDialog?.name.trim()}
            onClick={() =>
              run(async () => {
                const payload = Object.fromEntries(
                  Object.keys(BRAND).map((k) => [k, brandDialog[k]]),
                );
                await growthApi(
                  endpoint(
                    `brands${brandDialog.id ? "/" + brandDialog.id : ""}`,
                  ),
                  brandDialog.id ? "PUT" : "POST",
                  payload,
                );
                setBrandDialog(null);
              }, "Brand saved")
            }
          >
            Save brand
          </Button>
        </DialogActions>
      </Dialog>
      <Dialog
        open={!!history}
        onClose={() => setHistory(null)}
        fullWidth
        maxWidth="md"
      >
        <DialogTitle>Workspace history</DialogTitle>
        <DialogContent>
          {history?.audit?.map((a) => (
            <p key={a.id}>
              {new Date(a.created_at).toLocaleString()} · {a.action} · user{" "}
              {a.user_id}
            </p>
          ))}
          {history?.versions?.map((v) => (
            <details key={v.id}>
              <summary>
                Version {v.version} · {new Date(v.created_at).toLocaleString()}
              </summary>
              <pre className="growth-history">
                {JSON.stringify(JSON.parse(v.snapshot), null, 2)}
              </pre>
            </details>
          ))}
          {history?.approvals?.map((a) => (
            <p key={a.id}>
              Version {a.version}: {a.decision} · reviewer {a.reviewer_id}
            </p>
          ))}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setHistory(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
