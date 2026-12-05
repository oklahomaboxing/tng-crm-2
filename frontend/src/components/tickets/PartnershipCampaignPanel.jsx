import React, { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
const API = (
  import.meta.env.VITE_API_URL ||
  "https://sea-lion-app-2-gxyfr.ondigitalocean.app"
).replace(/\/$/, "");
async function call(path, method = "GET", body) {
  const response = await fetch(API + path, {
    method,
    cache: "no-store",
    headers: {
      Authorization: `Bearer ${localStorage.getItem("token")}`,
      "Content-Type": "application/json",
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  const data = await response.json();
  if (!response.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Could not update campaign.",
    );
  return data;
}
function Lead({ lead, save }) {
  const [status, setStatus] = useState(lead.status),
    [notes, setNotes] = useState(lead.notes);
  return (
    <Box
      sx={{
        border: "1px solid",
        borderColor: "divider",
        borderRadius: 2,
        p: 2,
      }}
    >
      <Stack spacing={1}>
        <Typography fontWeight={800}>
          {lead.general ? "Company-wide · " : ""}
          {lead.business_name} · {lead.kind}
        </Typography>
        <Typography>
          {lead.name} · <a href={`mailto:${lead.email}`}>{lead.email}</a>
          {lead.phone ? ` · ${lead.phone}` : ""}
        </Typography>
        <Typography>
          {lead.package_id} · ${(lead.price_cents / 100).toFixed(2)}
          {lead.package_id === "platinum" ? " annually" : " per event"}{" "}
          requested — not a confirmed sale
        </Typography>
        <Typography sx={{ whiteSpace: "pre-wrap" }}>{lead.details}</Typography>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
          <TextField
            select
            size="small"
            label="Inquiry status"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            {["new", "contacted", "qualified", "declined"].map((value) => (
              <MenuItem key={value} value={value}>
                {value}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            size="small"
            fullWidth
            label="Private staff notes"
            value={notes}
            onChange={(e) => setNotes(e.target.value.slice(0, 2000))}
          />
          <Button onClick={() => save(lead.id, status, notes, lead.general)}>
            Save
          </Button>
        </Stack>
      </Stack>
    </Box>
  );
}
export default function PartnershipCampaignPanel({ eventId }) {
  const [data, setData] = useState(null),
    [leads, setLeads] = useState([]),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    [dirty, setDirty] = useState(false),
    [confirm, setConfirm] = useState(false);
  const base = `/api/events/${eventId}/partners`;
  async function load() {
    try {
      const [campaign, inquiries, general] = await Promise.all([
        call(base + "/draft"),
        call(base + "/leads"),
        call("/api/partnerships/leads"),
      ]);
      setData(campaign);
      setLeads([
        ...inquiries,
        ...general.map((lead) => ({ ...lead, general: true })),
      ]);
      setDirty(false);
      setConfirm(false);
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    load();
  }, [eventId]);
  const change = (key, value) => {
    setData((d) => ({ ...d, [key]: value }));
    setDirty(true);
    setConfirm(false);
  };
  async function save() {
    setBusy(true);
    setError("");
    try {
      await call(base + "/draft", "PUT", {
        version: data.version,
        title: data.title,
        intro: data.intro,
        vendor_price_cents: Number(data.vendor_price_cents),
        vendor_details: data.vendor_details,
        previous_partner_ids: data.previous_partners.map((p) => p.prospect_id),
      });
      await load();
      setMessage(
        "Draft saved. Public access is off until an administrator approves this version.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function publish(approved) {
    setBusy(true);
    setError("");
    try {
      await call(base + "/publication", "POST", {
        version: data.version,
        approved,
      });
      await load();
      setMessage(
        approved
          ? "Approved version published. You can now share the link on Facebook."
          : "Public access turned off. Existing inquiries are retained.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function review(id, status, notes, general) {
    try {
      await call(
        (general ? "/api/partnerships" : base) + `/leads/${id}`,
        "PUT",
        { status, notes },
      );
      await load();
      setMessage("Inquiry updated. No invoice or outreach was sent.");
    } catch (e) {
      setError(e.message);
    }
  }
  async function copy(messageText) {
    try {
      await navigator.clipboard.writeText(
        messageText
          ? `Put your business ringside with TNG Promotions! Sponsorships: Bronze $1,500 (2 seats), Silver $3,000 (4 seats), Gold $5,000 (table of 8), or Platinum $10,000 annually (a table of 8 at each covered event). Vendor booths: $${data.vendor_price_cents / 100}. Explore packages and tell us you're interested: ${data.public_url} Placement subject to availability and approval.`
          : data.public_url,
      );
      setMessage("Copied. Ready to paste into your Facebook post.");
    } catch {
      setError("Select and copy the public URL below.");
    }
  }
  return (
    <Card sx={{ my: 3 }}>
      <CardContent>
        <Stack spacing={2}>
          <Typography variant="h5">
            Event-specific Sponsor & Vendor Page
          </Typography>
          <Button
            component="a"
            href="/partners"
            target="_blank"
            rel="noopener noreferrer"
          >
            Open company-wide Facebook page
          </Button>
          <Alert severity={data?.published ? "success" : "warning"}>
            {data?.published
              ? "Approved and published"
              : "This event page is still a draft. The company-wide Facebook page is separate."}
          </Alert>
          {error && <Alert severity="error">{error}</Alert>}
          {message && <Alert severity="info">{message}</Alert>}
          {data ? (
            <>
              <TextField
                label="Headline"
                value={data.title}
                onChange={(e) => change("title", e.target.value)}
                inputProps={{ maxLength: 180 }}
              />
              <TextField
                label="Introduction"
                multiline
                value={data.intro}
                onChange={(e) => change("intro", e.target.value)}
                inputProps={{ maxLength: 2000 }}
              />
              <Typography>
                Sponsorship tiers: Bronze $1,500 · Silver $3,000 · Gold $5,000
                per event · Platinum $10,000 annually
              </Typography>
              <TextField
                label="Vendor booth price (USD)"
                type="number"
                value={data.vendor_price_cents / 100}
                inputProps={{ min: 50, max: 1000, step: 1 }}
                onChange={(e) =>
                  change(
                    "vendor_price_cents",
                    Math.round(Number(e.target.value) * 100),
                  )
                }
              />
              <TextField
                label="Vendor booth terms"
                multiline
                value={data.vendor_details}
                onChange={(e) => change("vendor_details", e.target.value)}
                inputProps={{ maxLength: 2000 }}
              />
              <Typography fontWeight={800}>
                Previous event sponsors to show publicly
              </Typography>
              <Typography variant="body2">
                Select only relationships you approve for public display.
                Candidates come from paid sponsor records on past events; no
                private contact details or payment amounts appear on the public
                page.
              </Typography>
              {!data.previous_partner_candidates?.length && (
                <Typography color="text.secondary">
                  No eligible previous sponsor records found. No sponsor names
                  or endorsements will be invented.
                </Typography>
              )}
              {data.previous_partner_candidates?.map((partner) => (
                <FormControlLabel
                  key={partner.prospect_id}
                  label={`${partner.business_name} · ${partner.event_name} · ${partner.event_date}`}
                  control={
                    <Checkbox
                      checked={data.previous_partners.some(
                        (p) => p.prospect_id === partner.prospect_id,
                      )}
                      onChange={(e) =>
                        change(
                          "previous_partners",
                          e.target.checked
                            ? [...data.previous_partners, partner]
                            : data.previous_partners.filter(
                                (p) => p.prospect_id !== partner.prospect_id,
                              ),
                        )
                      }
                    />
                  }
                />
              ))}
              <Stack direction="row" flexWrap="wrap" gap={1}>
                <Button
                  variant="contained"
                  disabled={busy || (!dirty && data.saved)}
                  onClick={save}
                >
                  Save draft
                </Button>
                <Button
                  variant="outlined"
                  component="a"
                  href={`/events/${eventId}/partners?preview=1`}
                  target="_blank"
                  rel="noopener noreferrer"
                  disabled={dirty}
                >
                  Review preview
                </Button>
                <Button onClick={load} disabled={busy}>
                  Refresh
                </Button>
              </Stack>
              {dirty && (
                <Alert severity="info">
                  Save your edits before previewing. Saving changes turns public
                  access off and requires a new approval.
                </Alert>
              )}
              {localStorage.getItem("role") === "admin" && (
                <>
                  <FormControlLabel
                    label="I reviewed this saved version, prices, benefits and selected sponsor names and approve publication."
                    control={
                      <Checkbox
                        checked={confirm}
                        disabled={dirty || busy}
                        onChange={(e) => setConfirm(e.target.checked)}
                      />
                    }
                  />
                  <Stack direction="row" gap={1}>
                    <Button
                      color="success"
                      variant="contained"
                      disabled={
                        !confirm ||
                        dirty ||
                        busy ||
                        data.published ||
                        !data.saved
                      }
                      onClick={() => publish(true)}
                    >
                      Approve & Publish
                    </Button>
                    {data.published && (
                      <Button
                        color="warning"
                        onClick={() => publish(false)}
                        disabled={busy}
                      >
                        Unpublish
                      </Button>
                    )}
                  </Stack>
                </>
              )}
              <TextField
                label="Facebook share link — works only after approval"
                value={data.public_url}
                slotProps={{ input: { readOnly: true } }}
              />
              <Stack direction="row" gap={1}>
                <Button
                  disabled={!data.published || dirty}
                  onClick={() => copy(false)}
                >
                  Copy public link
                </Button>
                <Button
                  disabled={!data.published || dirty}
                  onClick={() => copy(true)}
                >
                  Copy Facebook post
                </Button>
              </Stack>
              <Typography variant="h6">
                Interested sponsors & vendors ({leads.length})
              </Typography>
              <Typography variant="body2">
                Inquiries are not sales or reservations. Contact prospects and
                confirm terms before invoicing.
              </Typography>
              {leads.map((lead) => (
                <Lead
                  key={`${lead.general ? "general" : "event"}-${lead.id}-${lead.status}-${lead.notes}`}
                  lead={lead}
                  save={review}
                />
              ))}
              {!leads.length && (
                <Typography color="text.secondary">
                  New inquiries will appear here after the page is published.
                </Typography>
              )}
            </>
          ) : (
            <Typography>Loading draft…</Typography>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
