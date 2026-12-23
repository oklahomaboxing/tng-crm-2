import { memberDate, membershipCategory } from "./membershipStatus.js";
import { simpleMemberNumber } from "./memberNumber.js";

const calendar = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "America/Chicago",
});
export function day(value) {
  const date = memberDate(value);
  return date ? calendar.format(date) : "";
}

// Only count receipts attributable to one member. Flag ambiguous Clover references.
export function audit(members, sales, month) {
  const accounts = new Map();
  for (const m of members) {
    const status = membershipCategory(m);
    if (status === "contact") continue;
    accounts.set(m.id, {
      member: m,
      name: [m.first_name, m.last_name].filter(Boolean).join(" "),
      number: simpleMemberNumber(m.member_number),
      status,
      due: day(m.membership_end),
      cents: 0,
      refs: new Set(),
      issues: new Set(),
      payments: 0,
    });
  }
  const receipts = sales.filter(
    (s) => s.sale_type === "membership" && s.category !== "merchandise",
  );
  const counts = new Map();
  for (const s of receipts) {
    if (!s.member_id)
      throw Error("Sales need member IDs. Check the backend version.");
    const ref = s.clover_payment_id?.trim();
    if (ref) counts.set(ref, (counts.get(ref) || 0) + 1);
  }
  let unmatched = 0;
  for (const s of receipts) {
    if (day(s.sale_date).slice(0, 7) !== month) continue;
    const row = accounts.get(s.member_id);
    if (!row) {
      unmatched++;
      continue;
    }
    const ref = s.clover_payment_id?.trim();
    if (ref) row.refs.add(ref);
    if (
      s.refunded ||
      s.refund_amount ||
      /refund|void|cancel|fail/i.test(s.transaction_status)
    ) {
      row.issues.add("Refund or reversal");
    } else if (s.payment_status !== "paid") {
      row.issues.add(s.payment_status || "Check payment");
    } else if (ref && counts.get(ref) > 1) {
      row.issues.add("Duplicate Clover ID");
    } else if (!Number.isFinite(s.amount) || s.amount < 0) {
      row.issues.add("Check amount");
    } else {
      row.payments++;
      row.cents += Math.round(s.amount * 100);
      if (!ref && /clover/i.test(s.payment_method))
        row.issues.add("Missing Clover ID");
    }
  }
  const rows = [...accounts.values()].sort((a, b) =>
    (a.due || "z").localeCompare(b.due || "z"),
  );
  return { rows, unmatched };
}
