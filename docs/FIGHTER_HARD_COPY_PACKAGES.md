# Fighter hard-copy packages and central table stock

January 30 pricing verified from the live public event catalog: General Admissions $45, Reserved $65; the old catalog has Table Seat $125 and Table of 6 $1,000. New fighter packages use GA and Reserved only. All table products are excluded from fighter storefronts and commission calculations reject table allocations/sales through fighter sellers.

Rocky's preset is $4,000 net to TNG after fighter commission; Conrad's is $3,000 net. Targets are not debts or automatic charges. The preview uses booked fighter contract terms (or accepted legacy terms/event defaults via the existing commission service), integer-cent arithmetic and a bounded whole-ticket search. It minimizes excess above the net target, then favors roughly three GA per Reserved. At 20% commission, examples are 75 GA + 25 Reserved ($5,000 gross, $1,000 commission, $4,000 net) and 53 GA + 21 Reserved ($3,750 gross, $750 commission, $3,000 net). Actual terms must be reviewed; expenses, processing fees, taxes and unsold stock reduce results. Net after commission is not net profit or verified cash remittance.

## Staff process

Open event → Tickets. At the top, select Rocky or Conrad's preset, verify the fighter seller and target, calculate the package, then review and allocate. If a named fighter is absent, add the correct bout/seller first. No approximate identity is assigned silently. Allocation creates both batches in one transaction and reserves inventory; failure rolls back both. A stable request key and unique event/seller package prevent duplicate allocation. Changed prices/commissions require a new preview. Each package has one complete printable PDF with existing numbered QR tickets and per-ticket prices; reprints preserve codes. Per-type print downloads remain available.

Hand out and track the package; use Manage paper sales & returns to record specific paid ticket numbers, reconcile cash separately and return unsold stock. Printing creates no paid tickets, commission, debt or revenue. Existing optional admin-only offline release remains separate; packages are not automatically released for admission. Actual recorded commissions use existing sale-time rules and can differ from allocation estimates if terms change. Package progress shows recorded sales net and the outstanding target, not cash physically remitted.

## Central tables — individual seats

Tables 1–11 each have eight numbered seats. Each seat is $125 and has its own single-admission QR; eight seats total $1,000 per table, 88 seats total $11,000 gross, zero fighter commission. Guests can arrive separately. Eleven separate ticket types and batches reserve eight seats each for TNG. Staff see each table, individual seat statuses and per-table print actions, plus a combined 88-seat PDF. Both print paths include the table and seat number; sales management, cash-sale QR lookup and door check-in show the same assignment. This is a hard-copy stock workflow, not a new public interactive seat-map checkout.

The setup disables old table products only if they have no paid/live tickets, printed stock or pending/paid checkouts; otherwise it blocks without changing them. Existing whole-table group passes keep their eight-person admission terms. Staff must reconcile sold/distributed group passes or return unused group stock before allocating replacement seats. No old QR is relabeled as one seat. Repeat allocation returns the same eleven tables rather than creating new seats.

The central allocation is unpaid reserved paper stock. Record individual seat sales using existing staff cash-sale recording before admission; do not assume the same held stock is available for online sale. Ticket reports now count individual seat tickets for new stock; older group passes remain group passes. Reprints preserve QR identity and returned seats are excluded from print output.

Deployment installs the functionality. Live allocation requires a signed-in operator to review the preview and confirm Allocate stock; this release does not invent a Conrad identity, alter old sold tables or allocate production stock through an unauthenticated request.

## Schema and validation

New fighter_paper_packages and legacy central_table_stock tables use migration b2d86c345fa7. Individual event_table_stock and table_seat_assignments use c3e97d456ab8, following b2d86c345fa7. Existing unversioned deployments create new tables through the existing application metadata startup; existing table columns are unchanged. Tests cover integer net targets, no false sales, stale-preview rejection, inventory rollback, idempotence/concurrency on PostgreSQL, independent single-seat admission after paid recording and preserved legacy group admission, repeat scans, table exclusion and existing table-stock conflicts. Synthetic browser checks cover both preset allocations, central stock, printable PDFs and mobile layout; no real payments or messages are sent.
