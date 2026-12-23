import test from "node:test";
import assert from "node:assert/strict";
import { audit, day } from "./audit.mjs";
const members = [1, 2, 3].map((id) => ({
  id,
  first_name: "Alex",
  membership_category: id === 3 ? "contact" : "active",
}));
const paid = {
  member_id: 1,
  sale_type: "membership",
  sale_date: "2026-12-01T06:00:00",
  payment_status: "paid",
  amount: 19.99,
};
const run = (sales) => audit(members, sales, "2026-12");
test("Central calendar boundaries", () => {
  assert.equal(day("2026-12-01T05:59:59"), "2026-11-30");
  assert.equal(day("2026-07-01T05:00:00Z"), "2026-07-01");
});
test("match by ID, omit contacts and unrelated sales", () => {
  const { rows, unmatched } = run([
    paid,
    { ...paid, member_id: 3 },
    { ...paid, sale_type: "registration" },
    { ...paid, sale_date: "2027-02-01" },
  ]);
  assert.deepEqual(
    rows.map((r) => r.cents),
    [1999, 0],
  );
  assert.equal(unmatched, 1);
  assert.throws(() => run([{ ...paid, member_id: null }]));
});
test("flag ambiguous and reversed receipts", () => {
  const item = { ...paid, clover_payment_id: "ABC" };
  const { rows } = run([
    item,
    item,
    { ...paid, refunded: true },
    { ...paid, payment_status: "pending" },
  ]);
  assert.equal(rows[0].cents, 0);
  assert.equal(rows[0].issues.size, 3);
});
