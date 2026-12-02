import React, { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const money = (value) =>
  value === null || value === undefined
    ? "Unavailable"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
      }).format(value / 100);
const split = (value) =>
  value
    .split(",")
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean);
const BLANK = {
  sku: "",
  name: "",
  flavor: "",
  family: "",
  ingredients: "",
  allergens: "",
  programs: "balanced_meals",
  dietary_tags: "",
  servings_per_container: "",
  max_daily_servings: "",
  plan_daily_servings: "",
  price: "",
  source_url: "",
  product_url: "",
  professional_review_evidence: "",
  label_and_price_verified: false,
  active: true,
};
const Field = (props) => <TextField fullWidth size="small" {...props} />;
export default function NexGenShopping({ admin = false, token = null }) {
  const [step, setStep] = useState(1),
    [pendingReorder, setPendingReorder] = useState(null),
    [catalog, setCatalog] = useState(null),
    [lists, setLists] = useState([]),
    [overview, setOverview] = useState(null),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false);
  const [days, setDays] = useState(30),
    [program, setProgram] = useState("balanced_meals"),
    [budget, setBudget] = useState(""),
    [selected, setSelected] = useState({}),
    [allergens, setAllergens] = useState(""),
    [flavors, setFlavors] = useState(""),
    [diet, setDiet] = useState(""),
    [avoid, setAvoid] = useState(""),
    [screened, setScreened] = useState(false),
    [risk, setRisk] = useState(false),
    [free, setFree] = useState(false),
    [subs, setSubs] = useState(false),
    [reminder, setReminder] = useState(false),
    [ai, setAI] = useState(false),
    [approvals, setApprovals] = useState({}),
    [product, setProduct] = useState(null),
    [revision, setRevision] = useState(0);
  async function api(path, method = "GET", body) {
    const r = await fetch(API + "/api/nexgen" + path, {
      method,
      headers: {
        Authorization: `Bearer ${token || localStorage.getItem("token")}`,
        "Content-Type": "application/json",
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    let d;
    try {
      d = await r.json();
    } catch {
      throw Error("Unexpected response. Refresh before retrying.");
    }
    if (!r.ok)
      throw Error(
        typeof d.detail === "string"
          ? d.detail
          : "Check the required fields, official URLs and verified serving amounts.",
      );
    return d;
  }
  useEffect(() => {
    let alive = true;
    setError("");
    Promise.all(
      admin
        ? [api("/admin/catalog"), api("/admin/overview")]
        : [api("/catalog"), api("/lists")],
    )
      .then(([a, b]) => {
        if (alive) {
          setCatalog(admin ? { products: a } : a);
          if (admin) setOverview(b);
          else setLists(b);
        }
      })
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [admin, token, revision]);
  async function run(task, message) {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await task();
      setNotice(message || "Saved");
      setRevision((v) => v + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  function request() {
    return {
      supply_days: days,
      program,
      budget_cents: budget === "" ? null : Math.round(Number(budget) * 100),
      selections: Object.entries(selected)
        .filter(([, v]) => v.enabled)
        .map(([product_id, v]) => ({
          product_id,
          daily_servings: String(v.daily),
        })),
      preferred_flavors: split(flavors),
      auto_recommend: true,
      allergens: split(allergens),
      dietary_requirements: split(diet),
      avoid_ingredients: split(avoid),
      allow_substitutions: subs,
      supplement_free: free,
      screening_completed: screened,
      professional_review_required: risk,
      reminder_opt_in: reminder,
      use_ai: ai,
    };
  }
  function listGenerate(previous) {
    run(async () => {
      await api(
        previous ? `/lists/${previous}/reorder` : "/lists",
        "POST",
        request(),
      );
      setScreened(false);
      setPendingReorder(null);
      setStep(3);
    }, "Internal shopping list generated. Review excluded items, quantities and disclosure. Nothing was transferred or purchased.");
  }
  return (
    <Box sx={{ maxWidth: 1100, mx: "auto" }}>
      <Stack gap={2}>
        <Box>
          <Typography variant="overline">
            NEXGEN NUTRITION & WELLNESS
          </Typography>
          <Typography variant="h4" fontWeight={900}>
            {admin
              ? "Nutrition administration"
              : "Your nutrition shopping list"}
          </Typography>
          <Typography color="text.secondary">
            Optional products. Verified quantities. Your approval.
          </Typography>
        </Box>
        <Alert severity="info">
          This is an internal shopping list, not a synchronized Herbalife cart.
          All purchases are completed manually on the official NexGen
          storefront. We never collect Herbalife passwords or payment details.
        </Alert>
        {error && (
          <Alert severity="error" onClose={() => setError("")}>
            {error}
          </Alert>
        )}
        {notice && (
          <Alert severity="success" onClose={() => setNotice("")}>
            {notice}
          </Alert>
        )}
        {!catalog && <Typography role="status">Loading NexGen…</Typography>}
        {admin && catalog && (
          <>
            <Card variant="outlined">
              <CardContent>
                <Typography variant="h6">Verified catalog</Typography>
                <Typography sx={{ my: 2 }}>
                  Enter facts from the official label and authorized price
                  source. Document a qualified professional’s review. No product
                  prices, serving counts or medical benefits are prefilled.
                </Typography>
                <Button
                  variant="contained"
                  disabled={busy}
                  onClick={() => setProduct({ ...BLANK })}
                >
                  Add verified product variant
                </Button>
                {catalog.products.map((p) => (
                  <Box
                    key={p.id}
                    sx={{
                      borderBottom: "1px solid",
                      borderColor: "divider",
                      py: 2,
                    }}
                  >
                    <Typography fontWeight={800}>
                      {p.name} · {p.flavor}
                    </Typography>
                    <Typography>
                      SKU {p.sku} · {p.servings_per_container}{" "}
                      servings/container · {money(p.price_cents)} ·{" "}
                      {p.active ? "active" : "inactive"}
                    </Typography>
                    <Typography variant="caption">
                      Verified {new Date(p.verified_at).toLocaleString()}
                    </Typography>
                    <Button
                      disabled={busy}
                      onClick={() =>
                        setProduct({
                          ...BLANK,
                          ...p,
                          programs: p.programs.join(", "),
                          allergens: p.allergens.join(", "),
                          dietary_tags: p.dietary_tags.join(", "),
                          price:
                            p.price_cents === null
                              ? ""
                              : String(p.price_cents / 100),
                          professional_review_evidence: "",
                          label_and_price_verified: false,
                        })
                      }
                    >
                      Edit and reverify
                    </Button>
                  </Box>
                ))}
                {!catalog.products.length && (
                  <Typography sx={{ mt: 2 }}>
                    No verified products yet. Members can still choose
                    supplement-free guidance.
                  </Typography>
                )}
              </CardContent>
            </Card>
            {overview && (
              <Card variant="outlined">
                <CardContent>
                  <Typography variant="h6">Shopping activity</Typography>
                  <Box
                    sx={{
                      display: "grid",
                      gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))",
                      gap: 2,
                      my: 2,
                    }}
                  >
                    {[
                      ["Generated lists", overview.generated_program_lists],
                      ["Store referral clicks", overview.referral_clicks],
                      [
                        "Member-reported purchases",
                        overview.member_reported_purchases,
                      ],
                      ["In-app replenishment due", overview.replenishment_due],
                      ["Verified purchases", "Unavailable"],
                      ["Verified retail revenue", "Unavailable"],
                    ].map(([label, value]) => (
                      <Box key={label}>
                        <Typography color="text.secondary">{label}</Typography>
                        <Typography variant="h5">{value}</Typography>
                      </Box>
                    ))}
                  </Box>
                  <Alert severity="info">{overview.notice}</Alert>
                  <Typography variant="h6" sx={{ mt: 2 }}>
                    Product popularity · recent 200 lists
                  </Typography>
                  {Object.entries(
                    overview.product_popularity_recent_200_lists,
                  ).map(([sku, count]) => (
                    <Typography key={sku}>
                      {sku}: recommended in {count} list entries
                    </Typography>
                  ))}
                  <Typography variant="h6" sx={{ mt: 2 }}>
                    Recent program lists
                  </Typography>
                  {overview.recent_lists.map((l) => (
                    <Typography key={l.id}>
                      Member {l.member_id} · {l.program} · {l.days} days ·{" "}
                      {l.status}
                    </Typography>
                  ))}
                </CardContent>
              </Card>
            )}
          </>
        )}
        {!admin && catalog && (
          <>
            <Alert severity="warning">{catalog.disclosure}</Alert>
            {!catalog.adult_eligible && (
              <Alert severity="info">
                Adult eligibility is not verified on your member profile.
                Automated product recommendations are disabled. Supplement-free
                guidance remains available.
              </Alert>
            )}
            <Stack direction="row" gap={1} flexWrap="wrap">
              {[
                [1, "1. Goals"],
                [2, "2. Preferences"],
                [3, "3. Review & saved lists"],
              ].map(([value, label]) => (
                <Button
                  key={value}
                  variant={step === value ? "contained" : "outlined"}
                  disabled={busy || (value === 2 && !screened)}
                  onClick={() => setStep(value)}
                >
                  {label}
                </Button>
              ))}
            </Stack>
            {step === 1 && (
              <Card variant="outlined">
                <CardContent>
                  <Typography variant="h6" sx={{ mb: 2 }}>
                    1. Your goals & safety screening
                  </Typography>
                  <Stack gap={2}>
                    <Field
                      select
                      label="General program"
                      value={program}
                      onChange={(e) => setProgram(e.target.value)}
                    >
                      {[
                        ["balanced_meals", "Balanced meals"],
                        ["training_support", "Training support"],
                        ["general_wellness", "General wellness"],
                      ].map(([v, l]) => (
                        <MenuItem key={v} value={v}>
                          {l}
                        </MenuItem>
                      ))}
                    </Field>
                    <Field
                      select
                      label="Supply duration"
                      value={days}
                      onChange={(e) => setDays(Number(e.target.value))}
                    >
                      {[7, 30, 60, 90].map((v) => (
                        <MenuItem key={v} value={v}>
                          {v} days
                        </MenuItem>
                      ))}
                    </Field>
                    <Field
                      type="number"
                      label="Product budget (USD, before tax/shipping), optional"
                      value={budget}
                      onChange={(e) => setBudget(e.target.value)}
                    />
                    <Field
                      label="Allergens, comma-separated"
                      value={allergens}
                      onChange={(e) => setAllergens(e.target.value)}
                      helperText="For example: milk, soy, peanut. Keyword screening cannot certify allergy safety; verify the full label."
                    />
                    <Field
                      label="Dietary requirements, comma-separated"
                      value={diet}
                      onChange={(e) => setDiet(e.target.value)}
                      helperText="Only variants with administrator-verified matching tags can be included."
                    />
                    <Field
                      label="Ingredients to avoid, comma-separated"
                      value={avoid}
                      onChange={(e) => setAvoid(e.target.value)}
                    />
                    <FormControlLabel
                      control={
                        <Checkbox
                          checked={risk}
                          onChange={(e) => setRisk(e.target.checked)}
                        />
                      }
                      label="I need professional review (pregnancy/nursing, medication, a health condition, or uncertainty). No details required."
                    />
                    <FormControlLabel
                      control={
                        <Checkbox
                          checked={free}
                          onChange={(e) => setFree(e.target.checked)}
                        />
                      }
                      label="Use supplement-free alternatives only"
                    />
                    <FormControlLabel
                      control={
                        <Checkbox
                          checked={screened}
                          onChange={(e) => setScreened(e.target.checked)}
                        />
                      }
                      label="I completed this screening accurately and understand that this is not a medical nutrition prescription"
                    />
                  </Stack>
                  <Button
                    fullWidth
                    sx={{ mt: 2 }}
                    variant="contained"
                    disabled={busy || !screened}
                    onClick={() => setStep(2)}
                  >
                    Next: product preferences
                  </Button>
                </CardContent>
              </Card>
            )}
            {step === 2 && (
              <Card variant="outlined">
                <CardContent>
                  <Typography variant="h6">
                    2. Product preferences (optional)
                  </Typography>
                  <Typography sx={{ my: 2 }}>
                    Leave products unselected to generate up to three optional
                    recommendations from the verified catalog. We match your
                    program and preferences, then calculate whole containers. Or
                    choose specific variants below.
                  </Typography>
                  <Field
                    select
                    label="Preferred flavor"
                    value={flavors}
                    onChange={(e) => setFlavors(e.target.value)}
                    helperText="Choose a verified flavor, or let us select an available option."
                  >
                    <MenuItem value="">Any verified flavor</MenuItem>
                    {[...new Set(catalog.products.map((p) => p.flavor))].map(
                      (flavor) => (
                        <MenuItem key={flavor} value={flavor.toLowerCase()}>
                          {flavor}
                        </MenuItem>
                      ),
                    )}
                  </Field>
                  <Box component="details" sx={{ my: 2 }}>
                    <Box
                      component="summary"
                      sx={{ cursor: "pointer", fontWeight: 800 }}
                    >
                      Browse products and choose exact flavors
                    </Box>
                    {catalog.products.map((p) => (
                      <Box
                        key={p.id}
                        sx={{
                          border: "1px solid",
                          borderColor: "divider",
                          p: 2,
                          my: 2,
                          borderRadius: 2,
                        }}
                      >
                        <FormControlLabel
                          control={
                            <Checkbox
                              checked={!!selected[p.id]?.enabled}
                              disabled={free || risk || !catalog.adult_eligible}
                              onChange={(e) =>
                                setSelected({
                                  ...selected,
                                  [p.id]: {
                                    enabled: e.target.checked,
                                    daily:
                                      selected[p.id]?.daily ||
                                      p.plan_daily_servings,
                                  },
                                })
                              }
                            />
                          }
                          label={`${p.name} · ${p.flavor} · ${money(p.price_cents)}`}
                        />
                        <Typography variant="body2">
                          {p.servings_per_container} verified servings/container
                          · label limit {p.max_daily_servings}/day
                        </Typography>
                        <Typography variant="body2">
                          Allergens:{" "}
                          {p.allergens.join(", ") ||
                            "None declared in verified record; still check label"}
                        </Typography>
                        <Typography variant="caption">
                          Verified{" "}
                          {new Date(p.verified_at).toLocaleDateString()}
                        </Typography>
                        {selected[p.id]?.enabled && (
                          <Field
                            sx={{ mt: 1 }}
                            type="number"
                            label="Plan servings per day"
                            value={selected[p.id].daily}
                            onChange={(e) =>
                              setSelected({
                                ...selected,
                                [p.id]: {
                                  ...selected[p.id],
                                  daily: e.target.value,
                                },
                              })
                            }
                          />
                        )}
                      </Box>
                    ))}
                    {!catalog.products.length && (
                      <Typography>
                        No verified product variants are currently available for
                        this account.
                      </Typography>
                    )}
                  </Box>
                  <FormControlLabel
                    control={
                      <Checkbox
                        checked={subs}
                        onChange={(e) => setSubs(e.target.checked)}
                      />
                    }
                    label="Allow lower-cost, screened flavor substitutions within the same product family"
                  />
                  {catalog.ai_configured && (
                    <FormControlLabel
                      control={
                        <Checkbox
                          checked={ai}
                          disabled={
                            !catalog.ai_configured ||
                            free ||
                            risk ||
                            !catalog.adult_eligible
                          }
                          onChange={(e) => setAI(e.target.checked)}
                        />
                      }
                      label="Use AI to suggest optional pre-screened catalog items if none are selected (maximum 10 attempts/month)"
                    />
                  )}
                  <FormControlLabel
                    control={
                      <Checkbox
                        checked={reminder}
                        onChange={(e) => setReminder(e.target.checked)}
                      />
                    }
                    label="Opt in to an in-app replenishment reminder after approval"
                  />
                  <Button
                    fullWidth
                    variant="contained"
                    disabled={busy || !screened}
                    onClick={() => listGenerate(pendingReorder)}
                  >
                    {pendingReorder
                      ? "Regenerate my shopping list"
                      : "Generate internal shopping list"}
                  </Button>
                  <Button sx={{ mt: 1 }} onClick={() => setStep(1)}>
                    Back to goals
                  </Button>
                </CardContent>
              </Card>
            )}
            {step === 3 && (
              <>
                <Typography variant="h5" fontWeight={800}>
                  3. Review your lists & reorder
                </Typography>
                {!lists.length && (
                  <Typography>No saved shopping lists yet.</Typography>
                )}
                {lists.map((l) => (
                  <Card key={l.id} variant="outlined">
                    <CardContent>
                      <Stack gap={2}>
                        <Stack direction="row" gap={1} flexWrap="wrap">
                          <Chip label={`${l.supply_days}-day supply`} />
                          <Chip label={l.status} />
                          <Chip
                            sx={{
                              maxWidth: "100%",
                              height: "auto",
                              py: 0.5,
                              "& .MuiChip-label": { whiteSpace: "normal" },
                            }}
                            label={
                              l.snapshot.generation_source ===
                              "ai_catalog_selection"
                                ? "AI-assisted catalog selection"
                                : l.snapshot.generation_source.startsWith(
                                      "verified_catalog",
                                    )
                                  ? "Verified catalog recommendations"
                                  : "Catalog rules · AI unavailable"
                            }
                          />
                        </Stack>
                        <Typography>
                          {new Date(l.created_at).toLocaleString()} ·{" "}
                          {l.program}
                        </Typography>
                        <Alert severity="info">{l.snapshot.notice}</Alert>
                        {l.snapshot.items.map((i) => (
                          <Box key={i.product_id}>
                            <Typography fontWeight={800}>
                              {i.name} · {i.flavor}
                              {i.substituted ? " · substituted" : ""}
                            </Typography>
                            <Typography>
                              {i.quantity} containers ×{" "}
                              {money(i.unit_price_cents)} ={" "}
                              {money(i.line_total_cents)}
                            </Typography>
                            <Typography variant="body2">
                              Ingredients: {i.ingredients} · Allergens:{" "}
                              {i.allergens?.join(", ") ||
                                "None declared; check label"}
                            </Typography>
                            <Typography variant="caption">
                              Verified{" "}
                              {new Date(i.verified_at).toLocaleDateString()} ·{" "}
                              {i.daily_servings} servings/day × {l.supply_days}{" "}
                              days ÷ {i.servings_per_container}{" "}
                              servings/container, rounded up
                            </Typography>
                            {i.product_url && l.approved_at && (
                              <Button
                                component="a"
                                href={i.product_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                size="small"
                                onClick={() =>
                                  api("/storefront-click", "POST").catch(
                                    () => {},
                                  )
                                }
                              >
                                View product at official store
                              </Button>
                            )}
                          </Box>
                        ))}
                        {l.snapshot.excluded.map((i, index) => (
                          <Typography key={index} color="warning.main">
                            Excluded: {i.reason}
                          </Typography>
                        ))}
                        <Typography fontWeight={800}>
                          {l.snapshot.all_prices_verified
                            ? "Verified product subtotal"
                            : "Known-price product subtotal"}
                          : {money(l.snapshot.verified_product_subtotal_cents)}.
                          Tax, shipping and checkout changes excluded.
                        </Typography>
                        <Typography variant="body2">
                          {l.snapshot.disclosure}
                        </Typography>
                        <Box>
                          <Typography fontWeight={800}>
                            Supplement-free alternatives
                          </Typography>
                          {l.snapshot.alternatives.map((a) => (
                            <Typography key={a} variant="body2">
                              • {a}
                            </Typography>
                          ))}
                        </Box>
                        {!l.approved_at && (
                          <>
                            <FormControlLabel
                              control={
                                <Checkbox
                                  checked={!!approvals[l.id]}
                                  onChange={(e) =>
                                    setApprovals({
                                      ...approvals,
                                      [l.id]: e.target.checked,
                                    })
                                  }
                                />
                              }
                              label="I reviewed ingredients, quantities, current safety screening and the distributor disclosure. I will verify labels and prices before buying."
                            />
                            <Button
                              disabled={busy || !approvals[l.id]}
                              variant="contained"
                              onClick={() =>
                                run(
                                  () =>
                                    api(`/lists/${l.id}/approve`, "POST", {
                                      reviewed: true,
                                      disclosure_acknowledged: true,
                                      screening_still_current: true,
                                    }),
                                  "List approved for your manual review on the official storefront",
                                )
                              }
                            >
                              Approve shopping list
                            </Button>
                          </>
                        )}
                        {l.approved_at && (
                          <>
                            <Button
                              variant="outlined"
                              disabled={busy}
                              onClick={() =>
                                run(async () => {
                                  const result = await api(
                                    `/lists/${l.id}/storefront`,
                                    "POST",
                                  );
                                  window.location.assign(result.url);
                                }, "Opening official storefront; no cart is transferred")
                              }
                            >
                              Open official storefront · select items manually
                            </Button>
                            <Button
                              disabled={
                                busy || l.status === "member_reported_purchase"
                              }
                              onClick={() =>
                                run(
                                  () =>
                                    api(
                                      `/lists/${l.id}/member-reported-purchase`,
                                      "POST",
                                    ),
                                  "Purchase recorded as member-reported, not verified",
                                )
                              }
                            >
                              I purchased manually (unverified report)
                            </Button>
                          </>
                        )}
                        <Button
                          disabled={busy}
                          onClick={() => {
                            setPendingReorder(l.id);
                            setScreened(false);
                            setStep(1);
                          }}
                        >
                          Reorder: update my safety screening
                        </Button>
                        <Typography variant="caption">
                          Complete the screening above again before reordering.
                          A new list needs a new approval.
                        </Typography>
                        <FormControlLabel
                          control={
                            <Checkbox
                              checked={l.reminder_opt_in}
                              disabled={busy}
                              onChange={(e) =>
                                run(
                                  () =>
                                    api(`/lists/${l.id}/reminder`, "PUT", {
                                      opt_in: e.target.checked,
                                    }),
                                  "In-app reminder preference saved",
                                )
                              }
                            />
                          }
                          label={`In-app reminder${l.reminder_at ? " · " + new Date(l.reminder_at).toLocaleDateString() : ""}`}
                        />
                      </Stack>
                    </CardContent>
                  </Card>
                ))}
              </>
            )}
          </>
        )}
      </Stack>
      <Dialog
        open={!!product}
        onClose={() => !busy && setProduct(null)}
        fullWidth
      >
        <DialogTitle>
          {product?.id
            ? "Reverify product variant"
            : "Verified product variant"}
        </DialogTitle>
        <DialogContent>
          <Stack gap={2} sx={{ pt: 1 }}>
            {Object.keys(BLANK)
              .filter(
                (k) => !["label_and_price_verified", "active"].includes(k),
              )
              .map((key) => (
                <Field
                  key={key}
                  label={
                    key === "price"
                      ? "Verified price (USD), blank if unavailable"
                      : key.replaceAll("_", " ")
                  }
                  multiline={[
                    "ingredients",
                    "professional_review_evidence",
                  ].includes(key)}
                  value={product?.[key] || ""}
                  onChange={(e) =>
                    setProduct({ ...product, [key]: e.target.value })
                  }
                />
              ))}
            <FormControlLabel
              control={
                <Checkbox
                  checked={!!product?.active}
                  onChange={(e) =>
                    setProduct({ ...product, active: e.target.checked })
                  }
                />
              }
              label="Product active"
            />
            <FormControlLabel
              control={
                <Checkbox
                  checked={!!product?.label_and_price_verified}
                  onChange={(e) =>
                    setProduct({
                      ...product,
                      label_and_price_verified: e.target.checked,
                    })
                  }
                />
              }
              label="I verified the official label, price if supplied, and qualified professional review evidence"
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button disabled={busy} onClick={() => setProduct(null)}>
            Cancel
          </Button>
          <Button
            disabled={busy || !product?.label_and_price_verified}
            onClick={() =>
              run(async () => {
                const payload = Object.fromEntries(
                  Object.keys(BLANK)
                    .filter((k) => k !== "price")
                    .map((k) => [k, product[k]]),
                );
                payload.programs = split(product.programs);
                payload.allergens = split(product.allergens);
                payload.dietary_tags = split(product.dietary_tags);
                payload.price_cents =
                  product.price === ""
                    ? null
                    : Math.round(Number(product.price) * 100);
                await api(
                  "/admin/catalog" + (product.id ? "/" + product.id : ""),
                  product.id ? "PUT" : "POST",
                  payload,
                );
                setProduct(null);
              }, "Catalog variant verified; earlier lists may need regeneration")
            }
          >
            Save verified record
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
