import React, { useState, useEffect, useMemo } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogTitle,
  DialogContent,
  Stack,
  TextField,
  MenuItem,
  Table,
  TableRow,
  TableCell,
  TableHead,
  TableBody,
  TableContainer,
  Typography,
  LinearProgress,
} from "@mui/material";
import { API, authHeaders } from "../services/api";
import { audit, day } from "../utils/audit.mjs";

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});
const columns = [
  "Member",
  "Number",
  "Renewal due",
  "Current status",
  "Payment in month",
  "Receipts",
  "Review",
  "Phone",
  "Email",
  "Plan",
  "Last payment",
  "Recorded Clover IDs",
];
function values(r) {
  return [
    r.name,
    r.number,
    r.due,
    r.status,
    r.payments ? "Paid" : "None counted",
    r.cents / 100,
    [...r.issues].join(", "),
    r.member.phone,
    r.member.email,
    r.member.membership_type,
    day(r.member.last_payment_date),
    [...r.refs].join(", "),
  ];
}
export default function MembershipAudit({ members, disabled, onOpen }) {
  const [open, setOpen] = useState(false);
  const [month, setMonth] = useState(() => day(new Date()).slice(0, 7));
  const [view, setView] = useState("Due this month");
  const [query, setQuery] = useState("");
  const [sales, setSales] = useState(null);
  const [error, setError] = useState("");
  const [exportError, setExportError] = useState(false);
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    async function load() {
      try {
        const res = await fetch(API + "/api/sales", {
          headers: authHeaders(),
          signal: controller.signal,
        });
        if (!res.ok) throw Error();
        const data = await res.json();
        if (!Array.isArray(data)) throw Error();
        if (!controller.signal.aborted) setSales(data);
      } catch {
        if (!controller.signal.aborted)
          setError("Could not load receipts. Close and reopen to retry.");
      }
    }
    load();
    return () => controller.abort();
  }, [open]);
  const report = useMemo(() => {
    try {
      return audit(members, sales || [], month);
    } catch {
      return {
        rows: [],
        error:
          "Cannot match receipts. Verify the backend version and sales data.",
      };
    }
  }, [members, sales, month]);
  const filters = {
    "Due this month": (r) => r.due.slice(0, 7) === month,
    "Overdue renewals": (r) => r.status === "expired",
    "Paid this month": (r) => r.payments > 0,
    "Payment review": (r) => r.issues.size > 0,
    "All members": () => true,
  };
  const visible = report.rows
    .filter(filters[view])
    .filter((r) =>
      values(r).join(" ").toLowerCase().includes(query.trim().toLowerCase()),
    );
  async function download() {
    setExportError(false);
    try {
      const { default: write } = await import("write-excel-file");
      await write(
        [
          columns.map((value) => ({
            value,
            fontWeight: "bold",
            backgroundColor: "#123046",
            color: "#FFFFFF",
          })),
          ...visible.map((r) =>
            values(r).map((v) =>
              typeof v === "number"
                ? { value: v, type: Number, format: '"$"#,##0.00' }
                : { value: String(v ?? ""), type: String },
            ),
          ),
        ],
        {
          fileName: "Membership-audit-" + month + ".xlsx",
          stickyRowsCount: 1,
          columns: columns.map((_, i) => ({
            width: [35, 14, 18, 19, 24, 16, 32, 21, 40, 28, 18, 42][i],
          })),
        },
      );
    } catch {
      setExportError(true);
    }
  }
  return (
    <>
      <Button
        variant="outlined"
        disabled={disabled}
        onClick={() => {
          setSales(null);
          setError("");
          setExportError(false);
          setOpen(true);
        }}
      >
        Monthly audit
      </Button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        fullWidth
        maxWidth="xl"
        aria-labelledby="audit-title"
      >
        <DialogTitle
          id="audit-title"
          sx={{ display: "flex", justifyContent: "space-between" }}
        >
          Membership audit<Button onClick={() => setOpen(false)}>Close</Button>
        </DialogTitle>
        <DialogContent>
          <Stack direction="row" flexWrap="wrap" gap={2} my={2}>
            <TextField
              label="Audit month"
              type="month"
              value={month}
              onChange={(e) => {
                if (e.target.value) setMonth(e.target.value);
              }}
            />
            <TextField
              select
              label="Show"
              value={view}
              onChange={(e) => setView(e.target.value)}
              sx={{ minWidth: 220 }}
            >
              {Object.keys(filters).map((k) => (
                <MenuItem key={k} value={k}>
                  {k}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              label="Search accounts"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <Button href="#/renewal-reminders" onClick={() => setOpen(false)}>
              Renewal reminders
            </Button>
            <Button
              variant="contained"
              disabled={!sales || !visible.length}
              onClick={download}
            >
              Export Excel ({visible.length})
            </Button>
          </Stack>
          {exportError && (
            <Alert severity="error">Excel export failed. Please retry.</Alert>
          )}
          {error || report.error ? (
            <Alert severity="error">{error || report.error}</Alert>
          ) : !sales ? (
            <LinearProgress />
          ) : (
            <>
              <Stack direction="row" gap={2} flexWrap="wrap" mb={2}>
                {[
                  [
                    "Monthly receipts",
                    money.format(
                      report.rows.reduce((sum, r) => sum + r.cents, 0) / 100,
                    ),
                  ],
                  ...Object.entries(filters)
                    .slice(0, 4)
                    .map(([key, test]) => [
                      key,
                      report.rows.filter(test).length,
                    ]),
                ].map(([label, value]) => (
                  <Box
                    key={label}
                    sx={{
                      flex: "1 1 145px",
                      border: 1,
                      borderColor: "divider",
                      p: 2,
                      borderRadius: 2,
                    }}
                  >
                    <Typography variant="body2" color="text.secondary">
                      {label}
                    </Typography>
                    <Typography variant="h5" fontWeight={800}>
                      {value}
                    </Typography>
                  </Box>
                ))}
              </Stack>
              <Typography variant="body2" mb={2}>
                Totals cover all members. The month uses Central time and
                applies to recorded payments and current expiration dates.
                Overdue shows all currently expired memberships. A missing
                payment does not establish a balance. Receipts exclude refunds,
                reversals and duplicate Clover IDs. Check recorded IDs against
                Clover before following up.
              </Typography>
              {!!report.unmatched && (
                <Alert severity="warning">
                  {report.unmatched} sales outside the member roster excluded.
                </Alert>
              )}
              <TableContainer sx={{ maxHeight: "48vh" }}>
                <Table stickyHeader size="small">
                  <TableHead>
                    <TableRow>
                      {columns.map((c) => (
                        <TableCell key={c} sx={{ whiteSpace: "nowrap" }}>
                          {c}
                        </TableCell>
                      ))}
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {visible.map((r) => (
                      <TableRow hover key={r.member.id}>
                        {values(r).map((v, i) => (
                          <TableCell
                            key={columns[i]}
                            sx={{ whiteSpace: "nowrap" }}
                          >
                            {i === 0 ? (
                              <Button
                                onClick={() => {
                                  setOpen(false);
                                  onOpen(r.member);
                                }}
                              >
                                {v || "Profile"}
                              </Button>
                            ) : i === 3 ? (
                              <Chip
                                size="small"
                                label={v}
                                color={
                                  v === "expired"
                                    ? "error"
                                    : v === "active"
                                      ? "success"
                                      : "default"
                                }
                              />
                            ) : i === 5 ? (
                              money.format(v)
                            ) : (
                              v || "—"
                            )}
                          </TableCell>
                        ))}
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
              {!visible.length && (
                <Typography sx={{ p: 3 }}>
                  No accounts match this view.
                </Typography>
              )}
            </>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
