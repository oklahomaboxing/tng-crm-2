# Fighter hard-copy packages and central table stock

January 30 pricing verified from the live public event catalog: General Admissions $45, Reserved $65; the old catalog has Table Seat $125 and Table of 6 $1,000. New fighter packages use GA and Reserved only. All table products are excluded from fighter storefronts and commission calculations reject table allocations/sales through fighter sellers.

Rocky's preset is $4,000 net to TNG after fighter commission; Conrad's is $3,000 net. Targets are not debts or automatic charges. The preview uses booked fighter contract terms (or accepted legacy terms/event defaults via the existing commission service), integer-cent arithmetic and a bounded whole-ticket search. It minimizes excess above the net target, then favors roughly three GA per Reserved. At 20% commission, examples are 75 GA + 25 Reserved ($5,000 gross, $1,000 commission, $4,000 net) and 53 GA + 21 Reserved ($3,750 gross, $750 commission, $3,000 net). Actual terms must be reviewed; expenses, processing fees, taxes and unsold stock reduce results. Net after commission is not net profit or verified cash remittance.

## Staff process

Open event → Tickets. At the top, select Rocky or Conrad's preset, verify the fighter seller and target, calculate the package, then review and allocate. If a named fighter is absent, add the correct bout/seller first. No approximate identity is assigned silently. Allocation creates both batches in one transaction and reserves inventory; failure rolls back both. A stable request key and unique event/seller package prevent duplicate allocation. Changed prices/commissions require a new preview. Each package has one complete printable PDF with existing numbered QR tickets and per-ticket prices; reprints preserve codes. Per-type print downloads remain available.

Hand out and track the package; use Manage paper sales & returns to record specific paid ticket numbers, reconcile cash separately and return unsold stock. Printing creates no paid tickets, commission, debt or revenue. Existing optional admin-only offline release remains separate; packages are not automatically released for admission. Actual recorded commissions use existing sale-time rules and can differ from allocation estimates if terms change. Package progress shows recorded sales net and the outstanding target, not cash physically remitted.

## Central tables

Set up 11 tables of 8 at $1,000 each: 88 seats and $11,000 gross face value, zero fighter commission. The central allocation is 11 whole-table group QR passes, NOT 88 independently scannable seat tickets. Each table's eight guests must arrive together; one scan consumes that table pass, and repeat scans reject admission. The door scanner displays an admission count of 8. This does not implement split group arrival or per-seat check-in. Existing report ticket counts count passes, not individual guests.

The setup disables old table products only if they have no paid/live tickets, printed stock or pending/paid checkouts; otherwise it blocks with a review message without altering them. No old six-seat ticket is relabeled after sale. All 11 new passes are held by the TNG central seller, so this stock is sold manually by TNG using existing cash-sale recording; do not assume the same held stock is also available for online checkout. Returning stock follows existing inventory rules. Table price/capacity changes and signed/paid history are not silently overwritten.

Deployment installs the functionality. Live allocation requires a signed-in operator to review the preview and confirm Allocate stock; this release does not invent a Conrad identity, alter old sold tables or allocate production stock through an unauthenticated request.

## Schema and validation

New fighter_paper_packages and central_table_stock tables; migration b2d86c345fa7 follows a1c75b234e96. Existing unversioned deployments create new tables through the existing application metadata startup; existing table columns are unchanged. Tests cover integer net targets, no false sales, stale-preview rejection, inventory rollback, idempotence/concurrency on PostgreSQL, all-eight group admission after paid recording, repeat scans, table exclusion and existing table-stock conflicts. Synthetic browser checks cover both preset allocations, central stock, printable PDFs and mobile layout; no real payments or messages are sent.
