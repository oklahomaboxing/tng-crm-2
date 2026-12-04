import React, { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  FormControlLabel,
  Checkbox,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
const API = (
  import.meta.env.VITE_API_URL ||
  "https://sea-lion-app-2-gxyfr.ondigitalocean.app"
).replace(/\/$/, "");
const headers = () => ({
  Authorization: `Bearer ${localStorage.getItem("token")}`,
  "Content-Type": "application/json",
});
async function request(path, method = "GET", body) {
  const r = await fetch(API + path, {
    method,
    headers: headers(),
    cache: "no-store",
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  const d = await r.json();
  if (!r.ok)
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : "Could not update media requests.",
    );
  return d;
}
function Applicant({ row, onSave, busy }) {
  const [status, setStatus] = useState(row.status),
    [notes, setNotes] = useState(row.staff_notes || "");
  return (
    <Box
      sx={{
        border: "1px solid",
        borderColor: "divider",
        p: 2,
        borderRadius: 2,
        overflowWrap: "anywhere",
      }}
    >
      <Stack spacing={1}>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
          <Typography fontWeight={850}>{row.name}</Typography>
          <Chip
            size="small"
            color={
              row.status === "approved"
                ? "success"
                : row.status === "pending"
                  ? "warning"
                  : "default"
            }
            label={row.status}
          />
        </Stack>
        <Typography>
          Payment: {row.payment?.status || "Legacy / no payment"}
          {row.payment
            ? ` · $${(row.payment.total_cents / 100).toFixed(2)}`
            : ""}
        </Typography>
        <Typography>
          {row.outlet} · {row.role.replace(/_/g, " ")} · {row.team_size}{" "}
          person(s)
        </Typography>
        <Typography>
          <a href={`mailto:${row.email}`}>{row.email}</a>
          {row.phone ? " · " + row.phone : ""}
        </Typography>
        {row.website && (
          <Typography>
            <a href={row.website} target="_blank" rel="noopener noreferrer">
              {row.website}
            </a>
          </Typography>
        )}
        {row.referred_by && (
          <Typography>Referred by: {row.referred_by}</Typography>
        )}
        {row.coverage && (
          <Typography sx={{ whiteSpace: "pre-wrap" }}>
            {row.coverage}
          </Typography>
        )}
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
          <TextField
            select
            label="Review status"
            size="small"
            value={status}
            disabled={busy}
            onChange={(e) => setStatus(e.target.value)}
            sx={{ minWidth: 160 }}
          >
            {["pending", "approved", "declined"].map((s) => (
              <MenuItem key={s} value={s}>
                {s}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            label="Private staff notes"
            size="small"
            fullWidth
            multiline
            value={notes}
            disabled={busy}
            onChange={(e) => setNotes(e.target.value.slice(0, 2000))}
          />
          <Button
            variant="outlined"
            disabled={busy}
            onClick={() => onSave(row.id, status, notes)}
          >
            Save review
          </Button>
        </Stack>
      </Stack>
    </Box>
  );
}
export default function MediaPassPanel({ eventId }) {
  const allowed = ["admin", "staff"].includes(localStorage.getItem("role")),
    [data, setData] = useState(null),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [filter, setFilter] = useState("pending"),
    [busy, setBusy] = useState(false);
  async function load() {
    try {
      setData(await request(`/api/events/${eventId}/media/requests`));
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    if (allowed && eventId) load();
  }, [eventId, allowed]);
  async function settings(enabled) {
    setBusy(true);
    try {
      await request(`/api/events/${eventId}/media/settings`, "PUT", {
        enabled,
      });
      await load();
      setMessage(
        enabled
          ? "Media request link opened."
          : "Media applications closed. Existing requests are retained.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function save(id, status, notes) {
    setBusy(true);
    try {
      await request(`/api/events/${eventId}/media/requests/${id}`, "PUT", {
        status,
        staff_notes: notes,
      });
      await load();
      setMessage(
        "Review saved. Notify the applicant separately; no ticket or message was issued.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function copy(messageText = false) {
    try {
      const text = messageText
        ? `Media interested in covering our event? Request a media pass here: ${data.public_url} — Complete the form, then pay $60 per person. Your media pass is approved and a QR pass emailed after verified payment. Please forward this link to photographers, videographers and media outlets.`
        : data.public_url;
      await navigator.clipboard.writeText(text);
      setMessage(
        messageText ? "Share message copied." : "Media request link copied.",
      );
    } catch {
      setError("Select and copy the link from the field below.");
    }
  }
  async function csv() {
    try {
      const r = await fetch(`${API}/api/events/${eventId}/media/requests.csv`, {
        headers: headers(),
        cache: "no-store",
      });
      if (!r.ok) throw Error("Could not download media list.");
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = `tng_event_${eventId}_media_requests.csv`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e.message);
    }
  }
  if (!allowed) return null;
  const rows = (data?.requests || []).filter(
    (r) => filter === "all" || r.status === filter,
  );
  return (
    <Card component="section" aria-label="Media pass requests" sx={{ my: 3 }}>
      <CardContent>
        <Stack spacing={2}>
          <Typography variant="h5">Media Pass Requests</Typography>
          <Typography color="text.secondary">
            Give fighters this public link to forward to their media contacts.
            Applicants do not need a TNGOS account.
          </Typography>
          {error && <Alert severity="error">{error}</Alert>}
          {message && <Alert severity="info">{message}</Alert>}
          {data ? (
            <>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={data.enabled}
                    disabled={busy}
                    onChange={(e) => settings(e.target.checked)}
                  />
                }
                label="Accept media applications"
              />
              <TextField
                fullWidth
                label="Public media request link"
                value={data.public_url}
                slotProps={{ input: { readOnly: true } }}
              />
              <Stack direction="row" gap={1} flexWrap="wrap">
                <Button
                  variant="contained"
                  onClick={() => copy()}
                  disabled={!data.enabled}
                >
                  Copy link
                </Button>
                <Button
                  variant="outlined"
                  onClick={() => copy(true)}
                  disabled={!data.enabled}
                >
                  Copy message for fighters
                </Button>
                <Button
                  component="a"
                  href={data.public_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Preview form
                </Button>
                <Button onClick={csv}>Download media list CSV</Button>
                <Button onClick={load}>Refresh requests</Button>
              </Stack>
              <Typography>
                {data.requests.filter((r) => r.status === "pending").length}{" "}
                pending ·{" "}
                {data.requests.filter((r) => r.status === "approved").length}{" "}
                approved ·{" "}
                {data.requests.filter((r) => r.status === "declined").length}{" "}
                declined
              </Typography>
              <Alert severity="info">
                Media passes cost $60 per person. Coordinate any required venue
                or commission credentials. Paid applications automatically
                approve and issue QR Media Passes for event check-in.
              </Alert>
              <TextField
                select
                label="Show applications"
                size="small"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              >
                {["pending", "approved", "declined", "all"].map((s) => (
                  <MenuItem key={s} value={s}>
                    {s}
                  </MenuItem>
                ))}
              </TextField>
              {rows.map((row) => (
                <Applicant
                  key={`${row.id}-${row.status}-${row.staff_notes}`}
                  row={row}
                  busy={busy}
                  onSave={save}
                />
              ))}
              {!rows.length && (
                <Typography color="text.secondary">
                  No {filter === "all" ? "" : filter + " "}media requests yet.
                </Typography>
              )}
            </>
          ) : (
            <Typography>Loading media requests…</Typography>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
