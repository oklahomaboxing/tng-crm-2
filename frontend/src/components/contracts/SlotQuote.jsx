import React, { useState } from "react";
import { Alert, Box, Button, Checkbox, FormControlLabel, Stack, TextField, Typography } from "@mui/material";
import { API, authHeaders } from "../../services/api";

const fields = { purse: "Purse", hotel: "Hotel", travel: "Travel", per_diem: "Per diem", medicals: "Medicals", other: "Other" };
const corners = ["red", "blue"];
const usd = cents => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
const cents = value => /^\d{1,7}([.]\d{1,2})?$/.test(value) ? Math.round(Number(value) * 100) : NaN;

function initial(bout) {
  const quote = bout.slot_quote;
  const form = { manager: quote?.manager || "", enabled: quote?.enabled || false };
  for (const c of corners) {
    const contract = bout[c + "_contract"];
    const defaults = {
      purse: contract?.gross_purse ?? bout[c + "_purse"],
      travel: contract?.travel_expense,
      per_diem: (contract?.per_diem_daily || 0) * (contract?.per_diem_days || 0)
    };
    form[c] = {};
    for (const k of Object.keys(fields)) {
      form[c][k] = (quote?.[c] ? quote[c][k] / 100 : Number(defaults[k] || 0)).toFixed(2);
    }
  }
  return form;
}

export default function SlotQuote({ bout, setData }) {
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const [expanded, setExpanded] = useState(false);
  const form = draft || initial(bout);
  const version = bout.slot_quote?.version || 0;
  const totals = {};
  const payload = { manager: form.manager, enabled: form.enabled, version: draft?.version ?? version };
  for (const c of corners) {
    payload[c] = { fighter_id: bout[c + "_fighter_id"] };
    totals[c] = 0;
    for (const k of Object.keys(fields)) {
      payload[c][k] = cents(form[c][k]);
      totals[c] += payload[c][k];
    }
  }
  const total = totals.red + totals.blue + 30000;
  const valid = Number.isFinite(total);
  function edit(change) {
    setDraft({ version, ...form, ...change });
    setMessage(null);
  }
  async function save(download) {
    setBusy(true);
    setMessage(null);
    const path = API + "/api/boxing/bouts/" + bout.id + "/slot-quote";
    try {
      let saved = bout.slot_quote;
      if (draft || !version) {
        const result = await fetch(path, {
          method: "PUT", headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify(payload)
        });
        saved = await result.json();
        if (!result.ok) throw new Error(typeof saved.detail === "string" ? saved.detail : "Could not save. Check the amounts and refresh TNGOS.");
        setData(old => ({ ...old, bouts: old.bouts.map(row => row.id === bout.id ? { ...row, slot_quote: saved } : row) }));
        setDraft(null);
      }
      if (download) {
        const pdf = await fetch(path + ".pdf?version=" + saved.version, { headers: authHeaders(), cache: "no-store" });
        if (!pdf.ok || !pdf.headers.get("content-type")?.includes("application/pdf")) throw new Error("Refresh the event and retry the PDF download.");
        const link = document.createElement("a");
        link.href = URL.createObjectURL(await pdf.blob());
        link.download = "TNG-Slot-Bout-" + bout.id + "-v" + saved.version + ".pdf";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 60000);
      }
      setMessage({ severity: "success", text: saved.enabled ? "Slot quote saved." : "Slot removed. Costs retained for reuse." });
    } catch (error) {
      setMessage({ severity: "error", text: error.message });
    } finally { setBusy(false); }
  }
  return (
    <Box sx={{ my: 2, border: 1, borderColor: "divider", borderRadius: 2, p: 1.5 }}>
      <Stack direction="row" alignItems="center" flexWrap="wrap" gap={1}>
        <FormControlLabel label="Slot bout" control={<Checkbox disabled={busy} checked={form.enabled}
          onChange={e => {
            if (!e.target.checked && bout.slot_quote?.enabled) {
              setDraft({ ...initial(bout), version, enabled: false });
            } else edit({ enabled: e.target.checked });
            setExpanded(e.target.checked);
          }} />} />
        {form.enabled && <>
          <Typography fontWeight={800}>{valid ? usd(total) : "Check costs"} {draft ? " · Unsaved" : ""}</Typography>
          <Button onClick={() => setExpanded(!expanded)}>{expanded ? "Hide quote" : "Edit quote"}</Button>
        </>}
        {!form.enabled && bout.slot_quote?.enabled && <>
          <Button disabled={busy} onClick={() => save(false)}>Save removal</Button>
          <Button disabled={busy} onClick={() => setDraft(null)}>Cancel</Button>
        </>}
        {!form.enabled && !draft && <Typography variant="body2">Manager estimate · $300 promoter fee per bout</Typography>}
      </Stack>
      {bout.slot_quote?.changed && <Alert severity="warning">New matchup. Review both corners and save a fresh quote.</Alert>}
      {form.enabled && expanded && <Stack spacing={1.5}>
        <Typography variant="body2">Enter totals in USD for each corner. Review all amounts, including zeros. This estimate is saved separately from contracts and payouts.</Typography>
        <TextField disabled={busy} label="Prepared for (manager)" size="small" value={form.manager} slotProps={{ htmlInput: { maxLength: 70 } }}
          onChange={e => edit({ manager: e.target.value })} />
        <Box sx={{ display: "grid", gridTemplateColumns: "minmax(62px,0.75fr) repeat(2,minmax(0,1fr))", gap: 1, alignItems: "center" }}>
          <Typography fontWeight={700}>USD</Typography>
          {corners.map(c => <Box key={c} sx={{ overflowWrap: "anywhere" }}>
            <Typography fontWeight={800} color={c === "red" ? "error.main" : "info.main"}>{c === "red" ? "Red" : "Blue"} corner</Typography>
            {bout[c]?.legal_name}
          </Box>)}
          {Object.entries(fields).map(([k, label]) => <React.Fragment key={k}>
            <Typography variant="body2">{label}</Typography>
            {corners.map(c => <TextField key={c} size="small" disabled={busy} value={form[c][k]}
              error={!Number.isFinite(payload[c][k])}
              slotProps={{ htmlInput: { inputMode: "decimal", "aria-label": c + " " + label } }}
              onFocus={e => e.target.select()}
              onChange={e => edit({ [c]: { ...form[c], [k]: e.target.value } })} />)}
          </React.Fragment>)}
          <strong>Subtotal</strong>
          {corners.map(c => <Box key={c} sx={{ fontWeight: 800, overflowWrap: "anywhere" }}>{Number.isFinite(totals[c]) ? usd(totals[c]) : "—"}</Box>)}
        </Box>
        {valid ? <Typography fontWeight={800}>Promoter fee $300.00 · Total slot cost {usd(total)}</Typography>
          : <Alert severity="warning">Enter amounts from 0 to 9999999.99 with up to two decimals. Use 0 for no cost.</Alert>}
        <Stack direction="row" flexWrap="wrap" gap={1}>
          <Button disabled={!draft || busy || !valid} onClick={() => save(false)}>Save slot</Button>
          <Button variant="contained" disabled={busy || !valid} onClick={() => save(true)}>{draft ? "Save & download manager PDF" : "Download manager PDF"}</Button>
        </Stack>
      </Stack>}
      {message && <Alert severity={message.severity}>{message.text}</Alert>}
    </Box>
  );
}
