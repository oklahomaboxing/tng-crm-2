import React, { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
const API = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const empty = {
  member_id: "",
  first_name: "",
  last_name: "",
  dob: "",
  sex: "MALE",
  declared_weight: "",
  bouts: "0",
  wins: "",
  city: "",
  state: "",
  lbc: "",
  masters_class: "",
};
const labels = {
  member_id: "USA Boxing member ID",
  first_name: "Boxer first name",
  last_name: "Boxer last name",
  dob: "Date of birth",
  declared_weight: "Declared weight (lb or kg)",
  bouts: "Reported total bouts",
  wins: "Reported wins (optional)",
  city: "City (optional)",
  state: "State (optional)",
  lbc: "LBC (optional)",
};
const makeKey = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (x) =>
    x.toString(16).padStart(2, "0"),
  ).join("");
function Offer({ offer, send, busy }) {
  const [checked, setChecked] = useState(false),
    [note, setNote] = useState("");
  return (
    <Card variant="outlined">
      <CardContent>
        <Stack spacing={1}>
          <Chip
            label={offer.status.replaceAll("_", " ")}
            sx={{ alignSelf: "flex-start" }}
          />
          <Typography variant="h6">
            {offer.own_boxer.name} vs {offer.opponent.name}
          </Typography>
          <Typography variant="body2">
            Your boxer: {offer.own_boxer.club} · {offer.own_boxer.sex} · age{" "}
            {offer.own_boxer.age} · {offer.own_boxer.weight_lb} lb ·{" "}
            {offer.own_boxer.bouts} bouts /{" "}
            {offer.own_boxer.wins ?? "unreported"} wins
          </Typography>
          <Typography variant="body2">
            Opponent: {offer.opponent.club} · {offer.opponent.sex} · age{" "}
            {offer.opponent.age} · {offer.opponent.weight_lb} lb ·{" "}
            {offer.opponent.bouts} bouts / {offer.opponent.wins ?? "unreported"}{" "}
            wins
          </Typography>
          <Typography variant="body2">
            {offer.proposal.division} · {offer.proposal.rounds} ×{" "}
            {offer.proposal.max_round_minutes} minutes
          </Typography>
          {offer.proposal.coed && (
            <Alert severity="warning">
              Mixed-sex Pee Wee proposal: confirm the permitted local-bout
              conditions with the OIC.
            </Alert>
          )}
          {offer.proposal.winning_percentages_missing && (
            <Alert severity="info">
              Reported wins are incomplete. Review actual experience and winning
              percentages with the other coach and OIC.
            </Alert>
          )}
          {offer.proposal.novice_open_review_required && (
            <Alert severity="warning">
              Novice/Open consideration requires your explicit review.
            </Alert>
          )}
          {offer.your_reply && (
            <Alert severity="info">
              Your last decision: {offer.your_reply.decision}
            </Alert>
          )}
          {!["stale", "withdrawn", "declined"].includes(offer.status) && (
            <>
              <TextField
                label="Coach response note (optional)"
                multiline
                value={note}
                onChange={(e) => setNote(e.target.value)}
                inputProps={{ maxLength: 1000 }}
              />
              <FormControlLabel
                control={
                  <Checkbox
                    checked={checked}
                    onChange={(e) => setChecked(e.target.checked)}
                  />
                }
                label="I reviewed the boxer, opponent and preliminary matchup. I understand final eligibility and OIC approval are still required."
              />
              <Stack direction="row" gap={1}>
                <Button
                  variant="contained"
                  disabled={busy || !checked}
                  onClick={() => send(offer, "accepted", note)}
                >
                  Accept proposed matchup
                </Button>
                <Button
                  variant="outlined"
                  color="warning"
                  disabled={busy || !checked}
                  onClick={() => send(offer, "declined", note)}
                >
                  Decline
                </Button>
              </Stack>
            </>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
export default function AmateurClubPortal() {
  const [token] = useState(
    () => new URLSearchParams(window.location.hash.slice(1)).get("token") || "",
  );
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false),
    [athlete, setAthlete] = useState({ ...empty }),
    [authorized, setAuthorized] = useState(false),
    [key, setKey] = useState(makeKey);
  async function call(path, body) {
    const r = await fetch(API + "/api/amateurs/desk/club" + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token, ...body }),
      cache: "no-store",
      referrerPolicy: "no-referrer",
    });
    const d = await r.json();
    if (!r.ok)
      throw Error(
        typeof d.detail === "string"
          ? d.detail
          : "Please check the fields and retry.",
      );
    return d;
  }
  async function load() {
    try {
      setData(await call("/portal", {}));
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    history.replaceState(
      null,
      "",
      window.location.pathname + window.location.search,
    );
    if (token) load();
    else
      setError(
        "Open the private link supplied by TNG for your club. No TNGOS login is required.",
      );
  }, [token]);
  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await call("/register", {
        athlete,
        authorized_to_submit: authorized,
        request_key: key,
      });
      setNotice(
        "Registration received for staff review. It does not confirm a bout or verify eligibility.",
      );
      setAthlete({ ...empty });
      setAuthorized(false);
      setKey(makeKey());
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function reply(offer, decision, note) {
    setBusy(true);
    setError("");
    try {
      await call(`/offers/${offer.id}/reply`, {
        version: offer.version,
        decision,
        note,
        reviewed_matchup: true,
      });
      setNotice(
        "Your response was recorded. Final review remains with event staff and the Official in Charge.",
      );
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Box
      sx={{
        minHeight: "100vh",
        bgcolor: "#edf1f4",
        py: { xs: 2, md: 5 },
        px: 2,
      }}
    >
      <Stack spacing={3} sx={{ maxWidth: 900, mx: "auto" }}>
        <Box sx={{ bgcolor: "#142a35", color: "#fff", p: 3, borderRadius: 3 }}>
          <Typography variant="overline" sx={{ color: "#e5c483" }}>
            TNG · PRIVATE CLUB PORTAL
          </Typography>
          <Typography variant="h4">
            {data?.club || "Club registration & coach review"}
          </Typography>
          {data && (
            <Typography sx={{ mt: 1 }}>
              {data.event.name} · {data.event.date} · {data.event.venue}
              <br />
              Coach: {data.coach}
            </Typography>
          )}
        </Box>
        {error && <Alert severity="error">{error}</Alert>}
        {notice && <Alert severity="success">{notice}</Alert>}
        {data && (
          <>
            <Alert severity="info">
              Keep this link private. Submit only boxers you are authorized to
              represent. Declared records and weights require verification;
              coach acceptance is not final eligibility clearance.
            </Alert>
            <Button onClick={load} disabled={busy}>
              Refresh event & offers
            </Button>
            <Typography variant="h5">
              Bout offers ({data.offers.length})
            </Typography>
            {data.offers.map((o) => (
              <Offer
                key={`${o.id}-${o.version}`}
                offer={o}
                send={reply}
                busy={busy}
              />
            ))}
            {!data.offers.length && (
              <Typography>
                No bout offers are currently assigned to your club.
              </Typography>
            )}
            <Card>
              <CardContent>
                <Typography variant="h5">Register a boxer</Typography>
                <Typography color="text.secondary" sx={{ mb: 2 }}>
                  Submitted: {data.registration_count}. Staff reviews each
                  registration before adding it to the matching roster.
                </Typography>
                <Stack direction="row" gap={1} flexWrap="wrap" sx={{ mb: 2 }}>
                  {data.registrations?.map((r, index) => (
                    <Chip
                      key={index}
                      size="small"
                      label={`${r.name} · ${r.status}${r.needs_correction ? " · correction needed" : ""}`}
                    />
                  ))}
                </Stack>
                <form onSubmit={submit}>
                  <fieldset
                    disabled={busy}
                    style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}
                  >
                    <Box
                      sx={{
                        display: "grid",
                        gridTemplateColumns: {
                          xs: "1fr",
                          sm: "repeat(2,minmax(0,1fr))",
                        },
                        gap: 2,
                      }}
                    >
                      {Object.entries(labels).map(([name, label]) => (
                        <TextField
                          key={name}
                          required={[
                            "member_id",
                            "first_name",
                            "last_name",
                            "dob",
                            "declared_weight",
                            "bouts",
                          ].includes(name)}
                          label={label}
                          type={name === "dob" ? "date" : "text"}
                          slotProps={
                            name === "dob"
                              ? { inputLabel: { shrink: true } }
                              : undefined
                          }
                          value={athlete[name]}
                          inputProps={{ maxLength: 160 }}
                          onChange={(e) =>
                            setAthlete((a) => ({
                              ...a,
                              [name]: e.target.value,
                            }))
                          }
                        />
                      ))}
                      <TextField
                        select
                        label="Sex category"
                        value={athlete.sex}
                        onChange={(e) =>
                          setAthlete((a) => ({ ...a, sex: e.target.value }))
                        }
                      >
                        {["MALE", "FEMALE"].map((v) => (
                          <MenuItem key={v} value={v}>
                            {v}
                          </MenuItem>
                        ))}
                      </TextField>
                      <TextField
                        select
                        label="Registered class (required at ages 35–40)"
                        value={athlete.masters_class}
                        onChange={(e) =>
                          setAthlete((a) => ({
                            ...a,
                            masters_class: e.target.value,
                          }))
                        }
                      >
                        {[
                          ["", "Not applicable / needs review"],
                          ["elite", "Elite"],
                          ["masters", "Masters"],
                          ["both", "Both"],
                        ].map(([value, label]) => (
                          <MenuItem key={value} value={value}>
                            {label}
                          </MenuItem>
                        ))}
                      </TextField>
                    </Box>
                    <FormControlLabel
                      sx={{ my: 2 }}
                      control={
                        <Checkbox
                          checked={authorized}
                          onChange={(e) => setAuthorized(e.target.checked)}
                        />
                      }
                      label="I am authorized to submit this boxer’s details and have the appropriate athlete/parent or guardian permission."
                    />
                    <Button
                      fullWidth
                      variant="contained"
                      type="submit"
                      disabled={busy || !authorized}
                    >
                      Submit for roster review
                    </Button>
                  </fieldset>
                </form>
              </CardContent>
            </Card>
          </>
        )}
      </Stack>
    </Box>
  );
}
