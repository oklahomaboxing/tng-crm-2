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
  DialogContent,
  DialogTitle,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { AmateurBoxerDetails } from "../components/AmateurProposalCard";
const API = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
async function request(path, method = "GET", body) {
  const r = await fetch(API + path, {
    method,
    headers: {
      Authorization: `Bearer ${localStorage.getItem("token")}`,
      "Content-Type": "application/json",
    },
    cache: "no-store",
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  const d = await r.json();
  if (!r.ok)
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : "Check the requested fields and try again.",
    );
  return d;
}
const labels = {
  clubs: "Club links",
  pending_registrations: "Registrations to review",
  awaiting_coaches: "Awaiting coaches",
  ready_for_review: "Ready for final review",
  approved_proposals: "Approved proposals",
};
function Proposal({ proposal, clubs, byId, runId, create, busy }) {
  const [red, setRed] = useState(""),
    [blue, setBlue] = useState("");
  const entry = (id) => byId.get(id);
  const name = (id) => {
    const d = entry(id)?.data || {};
    return `${d.first_name || ""} ${d.last_name || ""}`;
  };
  const choices = (id) =>
    clubs.filter(
      (c) =>
        c.valid &&
        c.club.trim().toLowerCase() ===
          (entry(id)?.data.club || "").trim().toLowerCase(),
    );
  return (
    <Card variant="outlined">
      <CardContent>
        <Stack spacing={1}>
          <Typography fontWeight={800}>
            {name(proposal.red_entry_id)} vs {name(proposal.blue_entry_id)}
          </Typography>
          <Typography variant="body2">
            {proposal.division} · {proposal.rounds} rounds ·{" "}
            {proposal.max_round_minutes} minutes · declared weight gap{" "}
            {proposal.weight_gap_lb} lb · reported bout gap {proposal.bout_gap}
          </Typography>
          {proposal.novice_open_review_required && (
            <Alert severity="warning">
              Novice/Open consideration requires explicit coach and official
              review.
            </Alert>
          )}
          <Stack direction={{ xs: "column", md: "row" }} spacing={1}>
            {[
              ["red", red, setRed, proposal.red_entry_id],
              ["blue", blue, setBlue, proposal.blue_entry_id],
            ].map(([side, value, set, id]) => (
              <TextField
                key={side}
                select
                fullWidth
                label={`${side === "red" ? "Red" : "Blue"} club coach`}
                value={value}
                onChange={(e) => set(e.target.value)}
              >
                <MenuItem value="">Choose verified club contact</MenuItem>
                {choices(id).map((c) => (
                  <MenuItem key={c.id} value={c.id}>
                    {c.club} · {c.coach}
                  </MenuItem>
                ))}
              </TextField>
            ))}
          </Stack>
          <Button
            variant="outlined"
            disabled={busy || !red || !blue}
            onClick={() =>
              create({
                run_id: runId,
                red_entry_id: proposal.red_entry_id,
                blue_entry_id: proposal.blue_entry_id,
                red_invite_id: Number(red),
                blue_invite_id: Number(blue),
              })
            }
          >
            Create coach offer
          </Button>
        </Stack>
      </CardContent>
    </Card>
  );
}
function Offer({ offer, byId, review, busy }) {
  const [official, setOfficial] = useState(""),
    [checked, setChecked] = useState(false);
  const name = (id) => {
    const d = byId.get(id)?.data || {};
    return `${d.first_name || ""} ${d.last_name || ""}`;
  };
  return (
    <Card variant="outlined">
      <CardContent>
        <Stack spacing={1}>
          <Stack direction="row" gap={1} flexWrap="wrap">
            <Typography fontWeight={800}>
              {name(offer.red_entry_id)} vs {name(offer.blue_entry_id)}
            </Typography>
            <Chip
              size="small"
              label={offer.status.replaceAll("_", " ")}
              color={
                offer.status === "staff_approved"
                  ? "success"
                  : offer.status === "stale"
                    ? "warning"
                    : "default"
              }
            />
          </Stack>
          {["red", "blue"].map((c) => (
            <Typography key={c} variant="body2">
              {c === "red" ? "Red" : "Blue"} coach:{" "}
              {offer.replies?.[c]?.decision || "No response"}
              {offer.replies?.[c]?.note ? ` — ${offer.replies[c].note}` : ""}
            </Typography>
          ))}
          {offer.status === "coach_accepted" && (
            <>
              <TextField
                label="Official in Charge who reviewed this bout"
                value={official}
                onChange={(e) => setOfficial(e.target.value)}
                inputProps={{ maxLength: 160 }}
              />
              <FormControlLabel
                control={
                  <Checkbox
                    checked={checked}
                    onChange={(e) => setChecked(e.target.checked)}
                  />
                }
                label="I recorded both coach approvals and the OIC's eligibility review, including actual weights, membership, medical restrictions and experience."
              />
              <Button
                variant="contained"
                disabled={busy || !checked || official.trim().length < 2}
                onClick={() => review(offer, "approve", official, checked)}
              >
                Record final proposal approval
              </Button>
            </>
          )}
          {!["withdrawn", "declined"].includes(offer.status) && (
            <Button
              size="small"
              color="warning"
              disabled={busy}
              onClick={() => review(offer, "withdraw", "", false)}
            >
              Withdraw offer
            </Button>
          )}
          {offer.status === "staff_approved" && (
            <Typography variant="caption">
              OIC review recorded: {offer.official_name}. This remains separate
              from the actual sanctioned fight card.
            </Typography>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
export default function AmateurEventDesk({ roster, onNavigate, onChange }) {
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false),
    [profile, setProfile] = useState(null),
    [search, setSearch] = useState("");
  const [club, setClub] = useState(""),
    [coach, setCoach] = useState(""),
    [contact, setContact] = useState(""),
    [verified, setVerified] = useState(false);
  const base = `/api/amateurs/desk/rosters/${roster.id}`;
  async function load() {
    try {
      setData(await request(base));
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    setData(null);
    load();
  }, [roster.id, roster.version]);
  async function act(path, method, body, message) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await request(path, method, body);
      await load();
      onChange(message);
      setNotice(message);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const byId = new Map(roster.entries.map((e) => [e.id, e]));
  const run = roster.last_match;
  const validRun = run && !run.stale;
  const entries = roster.entries.filter((e) =>
    `${e.data.first_name} ${e.data.last_name} ${e.data.club} ${e.data.member_id}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  return (
    <Stack spacing={3}>
      <Box
        sx={{
          p: { xs: 2, md: 3 },
          borderRadius: 3,
          background: "linear-gradient(120deg,#142a35,#1e4044)",
          color: "#fff",
        }}
      >
        <Typography variant="overline" sx={{ color: "#e5c483" }}>
          TNG AMATEUR EVENT DESK
        </Typography>
        <Typography variant="h4">
          From club registration to coach approval.
        </Typography>
        <Typography sx={{ mt: 1, opacity: 0.8 }}>
          {roster.name} ·{" "}
          {roster.competition_date ||
            "Set an event date to open club registration"}
        </Typography>
        <Stack direction="row" gap={1} flexWrap="wrap" sx={{ mt: 2 }}>
          <Button variant="contained" onClick={() => onNavigate("setup")}>
            Event setup
          </Button>
          <Button
            variant="outlined"
            sx={{ color: "#fff", borderColor: "#789" }}
            onClick={() => onNavigate("matches")}
          >
            Generate / review matches
          </Button>
          <Button sx={{ color: "#fff" }} onClick={load}>
            Refresh desk
          </Button>
        </Stack>
      </Box>
      {error && <Alert severity="error">{error}</Alert>}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          {notice}
        </Alert>
      )}
      <Alert severity="info">
        Private club links are issued by staff to a confirmed coach contact.
        Coach responses are attestations; membership, medical eligibility and
        final OIC approval still require review. No messages or actual
        fight-card changes occur automatically.
      </Alert>
      {data && (
        <>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "repeat(2,1fr)", md: "repeat(5,1fr)" },
              gap: 1.5,
            }}
          >
            {Object.entries(labels).map(([key, label]) => (
              <Card key={key} variant="outlined">
                <CardContent>
                  <Typography variant="h4">{data.summary[key]}</Typography>
                  <Typography variant="body2">{label}</Typography>
                </CardContent>
              </Card>
            ))}
          </Box>
          <Card>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">
                  Club registrations & coach access
                </Typography>
                <Stack direction={{ xs: "column", md: "row" }} spacing={1}>
                  <TextField
                    label="Club (exact roster club name)"
                    value={club}
                    onChange={(e) => setClub(e.target.value)}
                    inputProps={{
                      maxLength: 160,
                      list: "amateur-desk-club-options",
                    }}
                  />
                  <datalist id="amateur-desk-club-options">
                    {[...new Set(roster.entries.map((e) => e.data.club))].map(
                      (name) => (
                        <option key={name} value={name} />
                      ),
                    )}
                  </datalist>
                  <TextField
                    label="Coach name"
                    value={coach}
                    onChange={(e) => setCoach(e.target.value)}
                    inputProps={{ maxLength: 160 }}
                  />
                  <TextField
                    label="Verified contact reference"
                    value={contact}
                    onChange={(e) => setContact(e.target.value)}
                    inputProps={{ maxLength: 254 }}
                  />
                </Stack>
                <FormControlLabel
                  control={
                    <Checkbox
                      checked={verified}
                      onChange={(e) => setVerified(e.target.checked)}
                    />
                  }
                  label="I confirmed this coach contact and will share the link only with the authorized club coach."
                />
                <Button
                  variant="outlined"
                  disabled={
                    busy ||
                    !roster.competition_date ||
                    !verified ||
                    club.trim().length < 2 ||
                    coach.trim().length < 2
                  }
                  onClick={() =>
                    act(
                      base + "/clubs",
                      "POST",
                      {
                        club,
                        coach,
                        contact,
                        verified_coach_contact: verified,
                      },
                      "Private club link created. Copy it below; no message was sent.",
                    )
                  }
                >
                  Create private registration & coach link
                </Button>
                {data.clubs.map((c) => (
                  <Box
                    key={c.id}
                    sx={{
                      border: "1px solid",
                      borderColor: "divider",
                      p: 2,
                      borderRadius: 2,
                      overflowWrap: "anywhere",
                    }}
                  >
                    <Typography fontWeight={800}>
                      {c.club} · {c.coach}
                    </Typography>
                    <Typography variant="body2">
                      {c.contact} ·{" "}
                      {c.valid
                        ? "Current link"
                        : c.active
                          ? "Expired or event details changed"
                          : "Revoked"}
                    </Typography>
                    <Stack direction="row" gap={1} flexWrap="wrap">
                      {c.valid && (
                        <Button
                          onClick={async () => {
                            try {
                              await navigator.clipboard.writeText(c.url);
                              setNotice(
                                "Private coach link copied. Share only with this club’s authorized coach.",
                              );
                            } catch {
                              setError(
                                "Clipboard unavailable. Reissue the link in a browser with clipboard access.",
                              );
                            }
                          }}
                        >
                          Copy private link
                        </Button>
                      )}
                      <Button
                        disabled={busy}
                        onClick={() =>
                          act(
                            `/api/amateurs/desk/clubs/${c.id}/link`,
                            "PUT",
                            { active: true },
                            "Link reissued. Prior links were revoked and this club’s existing offers withdrawn. Create fresh coach offers.",
                          )
                        }
                      >
                        Reissue
                      </Button>
                      {c.active && (
                        <Button
                          color="warning"
                          disabled={busy}
                          onClick={() =>
                            act(
                              `/api/amateurs/desk/clubs/${c.id}/link`,
                              "PUT",
                              { active: false },
                              "Club link revoked and affected offers withdrawn.",
                            )
                          }
                        >
                          Revoke
                        </Button>
                      )}
                    </Stack>
                  </Box>
                ))}
              </Stack>
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">Registration review</Typography>
                {!data.registrations.length && (
                  <Typography color="text.secondary">
                    Coach submissions appear here. Accepted profiles enter this
                    roster for matching.
                  </Typography>
                )}
                {data.registrations.map((r) => (
                  <Box
                    key={r.id}
                    sx={{
                      p: 2,
                      border: "1px solid",
                      borderColor: "divider",
                      borderRadius: 2,
                    }}
                  >
                    <Typography fontWeight={800}>
                      {r.data.first_name} {r.data.last_name} · {r.data.club}
                    </Typography>
                    <Typography variant="body2">
                      {r.data.member_id} · DOB {r.data.dob} ·{" "}
                      {r.data.declared_weight} · {r.data.bouts} bouts ·{" "}
                      {r.status}
                    </Typography>
                    {r.issues.length > 0 && (
                      <Alert severity="warning">{r.issues.join("; ")}</Alert>
                    )}
                    {r.status === "pending" && (
                      <Stack direction="row">
                        <Button
                          disabled={busy || r.issues.length > 0}
                          onClick={() =>
                            act(
                              `/api/amateurs/desk/registrations/${r.id}`,
                              "PUT",
                              { version: r.version, decision: "accept" },
                              "Registration accepted into the roster. Regenerate matching proposals before creating offers.",
                            )
                          }
                        >
                          Accept into roster
                        </Button>
                        <Button
                          color="warning"
                          disabled={busy}
                          onClick={() =>
                            act(
                              `/api/amateurs/desk/registrations/${r.id}`,
                              "PUT",
                              { version: r.version, decision: "decline" },
                              "Registration declined.",
                            )
                          }
                        >
                          Decline
                        </Button>
                      </Stack>
                    )}
                  </Box>
                ))}
              </Stack>
            </CardContent>
          </Card>
          <Box>
            <Typography variant="h6">
              Boxer profiles & reported records
            </Typography>
            <TextField
              size="small"
              label="Find boxer, club or USA Boxing ID"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              sx={{ my: 2, width: "100%" }}
            />
            <Box
              sx={{
                display: "grid",
                gridTemplateColumns: { xs: "1fr", md: "repeat(3,1fr)" },
                gap: 1,
              }}
            >
              {entries.slice(0, 24).map((e) => (
                <Card key={e.id} variant="outlined">
                  <CardContent>
                    <Typography fontWeight={800}>
                      {e.data.first_name} {e.data.last_name}
                    </Typography>
                    <Typography variant="body2">
                      {e.data.club} · {e.data.weight_lb ?? "—"} lb ·{" "}
                      {e.data.bouts ?? "—"} bouts ·{" "}
                      {e.data.wins ?? "unreported"} wins
                    </Typography>
                    <Button onClick={() => setProfile(e)}>View profile</Button>
                  </CardContent>
                </Card>
              ))}
            </Box>
            {entries.length > 24 && (
              <Typography variant="caption">
                Showing the first 24 matches. Narrow the search or open Boxer
                roster for the complete list.
              </Typography>
            )}
          </Box>
          <Box>
            <Typography variant="h6">
              Create bout offers from current matching proposals
            </Typography>
            {!validRun ? (
              <Alert severity="warning">
                Generate fresh match proposals first.{" "}
                <Button onClick={() => onNavigate("matches")}>
                  Open matching
                </Button>
              </Alert>
            ) : (
              <Stack spacing={1} sx={{ mt: 1 }}>
                {run.proposals.map((p) => (
                  <Proposal
                    key={`${run.run_id}-${p.red_entry_id}-${p.blue_entry_id}`}
                    proposal={p}
                    clubs={data.clubs}
                    byId={byId}
                    runId={run.run_id}
                    busy={busy}
                    create={(body) =>
                      act(
                        base + "/offers",
                        "POST",
                        body,
                        "Offer added to the two private coach portals. No message was sent.",
                      )
                    }
                  />
                ))}
              </Stack>
            )}
          </Box>
          <Box>
            <Typography variant="h6">
              Coach responses & final review queue
            </Typography>
            <Stack spacing={1} sx={{ mt: 1 }}>
              {data.offers.map((o) => (
                <Offer
                  key={`${o.id}-${o.version}`}
                  offer={o}
                  byId={byId}
                  busy={busy}
                  review={(
                    offer,
                    decision,
                    official_name,
                    eligibility_reviewed,
                  ) =>
                    act(
                      `/api/amateurs/desk/offers/${offer.id}/review`,
                      "PUT",
                      {
                        version: offer.version,
                        decision,
                        official_name,
                        eligibility_reviewed,
                      },
                      decision === "approve"
                        ? "Final proposal review recorded. No actual fight-card entry was created."
                        : "Offer withdrawn.",
                    )
                  }
                />
              ))}
              {!data.offers.length && (
                <Typography color="text.secondary">
                  Create an offer from a current proposal to begin coach review.
                </Typography>
              )}
            </Stack>
          </Box>
        </>
      )}
      {!data && !error && <Typography>Loading event desk…</Typography>}
      <Dialog
        open={!!profile}
        onClose={() => setProfile(null)}
        fullWidth
        maxWidth="sm"
      >
        <DialogTitle>Private boxer profile</DialogTitle>
        <DialogContent>
          {profile && <AmateurBoxerDetails entry={profile} corner="Roster" />}
          <Button onClick={() => setProfile(null)}>Close</Button>
        </DialogContent>
      </Dialog>
    </Stack>
  );
}
