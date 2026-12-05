import React, { useState } from "react";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
const API = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const makeKey = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (x) =>
    x.toString(16).padStart(2, "0"),
  ).join("");
export default function NewAmateurWorkspace({ onCreated }) {
  const [open, setOpen] = useState(false),
    [name, setName] = useState(""),
    [day, setDay] = useState(""),
    [key, setKey] = useState(makeKey),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function create(e) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const r = await fetch(API + "/api/amateurs/desk/rosters", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + localStorage.getItem("token"),
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ name, competition_date: day, request_key: key }),
      });
      const d = await r.json();
      if (!r.ok)
        throw Error(
          typeof d.detail === "string"
            ? d.detail
            : "Check the workspace details and try again.",
        );
      await onCreated(d.roster_id);
      setOpen(false);
      setName("");
      setDay("");
      setKey(makeKey());
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Button variant="contained" onClick={() => setOpen(true)}>
        New event workspace
      </Button>
      <Dialog
        open={open}
        onClose={() => !busy && setOpen(false)}
        fullWidth
        maxWidth="sm"
      >
        <form onSubmit={create}>
          <DialogTitle>Start an amateur event dashboard</DialogTitle>
          <DialogContent>
            <Stack spacing={2} sx={{ pt: 1 }}>
              <Typography>
                Create an empty amateur roster for club registrations. Link it
                to a TNG event later in Event setup.
              </Typography>
              {error && <Alert severity="error">{error}</Alert>}
              <TextField
                required
                label="Workspace name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                inputProps={{ minLength: 2, maxLength: 160 }}
              />
              <TextField
                required
                label="Competition date"
                type="date"
                slotProps={{ inputLabel: { shrink: true } }}
                value={day}
                onChange={(e) => setDay(e.target.value)}
              />
            </Stack>
          </DialogContent>
          <DialogActions>
            <Button disabled={busy} onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="contained" disabled={busy}>
              {busy ? "Creating…" : "Create dashboard"}
            </Button>
          </DialogActions>
        </form>
      </Dialog>
    </>
  );
}
