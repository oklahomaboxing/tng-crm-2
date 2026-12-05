# Sponsor/vendor interest page — owner review required

Status: **owner approved publication on December 4, 2026**. The company-wide Facebook link is `/partners`; it accepts inquiries without assigning a fictional event. Event-specific pages retain their separate draft/approval gate. No Facebook post, external outreach or invoice is sent automatically.

A public event-specific page at `/events/{event_id}/partners` offers:

| Package | Price per event | Proposed benefits |
| --- | ---: | --- |
| Bronze | $1,500 per event | Two sponsor seats, sponsor-page logo, thank-you social post and event acknowledgement |
| Silver | $3,000 per event | Four sponsor seats, sponsor-page/shared-signage logo, one dedicated spotlight and event acknowledgement |
| Gold | $5,000 per event | Full table of eight, one corner-post branding placement if available, page/signage logo, two spotlights and featured acknowledgement |
| Platinum | $10,000 annually | Table of eight at each TNG Promotions fight event in the agreed 12-month term, corner-post branding at each covered event subject to agreement/availability, annual-partner recognition and sponsor spotlights |
| Vendor booth | $150 proposed | One event, proposed six-foot table space and up to two vendor staff; venue confirms dimensions, equipment, power, products, setup and availability |

The branding options draw from the existing event revenue inventory (corner posts, ringside placements and ring skirt). These package combinations are proposals for owner approval; they are not assertions about past deliverables. The proposed vendor price is an editable operating choice, not a researched market-rate claim. Availability and terms are confirmed in writing before invoicing. This inquiry form does not take payment, reserve inventory, issue passes or promise reach/sales/exclusivity.

No past sponsor names, logos, testimonials or audience statistics are fabricated. Staff can choose recorded PAID sponsor relationships from past events in the draft editor. Only selected business/event names and dates become public; no contact data, payment amount or internal notes are exposed. A paid record documents a relationship, not proof that specific deliverables were fulfilled. Historical photos/testimonials require separately authorized assets before adding them.

## Approval workflow

In the event ticketing dashboard, open **Sponsor & Vendor Interest Page**, edit the headline/vendor price/terms and select any appropriate previous sponsor relationships. Save, then **Review preview**. The authenticated draft is separate from public access. Only an administrator can approve the exact saved version with the confirmation checkbox and **Approve & Publish**. Copy link/Copy Facebook post remain disabled until approval. Editing a saved campaign immediately unpublishes it and invalidates approval. **Unpublish** closes it without deleting leads. New campaigns start unpublished, including after deployment.

The public GET returns 404 before approval, and the inquiry POST is closed. Inquiries validate email, phone, consent, package/kind and campaign version. Prices come from server configuration, never client input. An idempotency key prevents duplicate submissions from creating repeated leads; changed payloads with the same key are rejected. Rate limiting and a honeypot limit abuse. Public responses reveal no applicant details. Admin/staff can view and mark leads new/contacted/qualified/declined and save private notes. No auto-outreach or invoice is triggered; inquiry values are not counted as revenue.

New isolated tables: `event_partnership_campaigns`, `event_partnership_leads`. Production's existing metadata startup can create them; the explicit Alembic migration is for migration-managed installations. Do not run/stamp the unmanaged production database's historical migration chain.

## Review preview

The disposable local fixture uses only a test database, an event with date/venue **to be confirmed**, no historical sponsor examples, and blank external provider credentials. It injects a fake staff identity for its local draft GET only; this code lives outside the repository/application. The preview clearly labels itself private/unpublished and disables form submission. Production has no such bypass.

## Validation

Six sponsor/vendor backend regressions pass on temporary SQLite and dedicated local PostgreSQL. Media/form/core checks pass (42 tests), ticketing/media/partnership regressions pass (49 tests), and all 134 frontend tests pass. The production frontend build passes. Desktop/mobile browser checks verify pricing, tier selection, no horizontal overflow, private-draft labeling and disabled preview submissions. An intercepted mobile public-form simulation verifies vendor inquiry selection and confirmation without submitting a real inquiry.

## Company-wide publication

The owner approved the reviewed default tiers and $150 booth pricing. `/partners` uses `/api/partnerships/public` and `/api/partnerships/inquire`, with the same reviewed template and server-side validation as event campaigns. Date and venue stay “to be confirmed.” General inquiries are stored separately in `general_partnership_leads` with a nullable event association and appear in the sponsor/vendor panel marked Company-wide. Administrator/staff review endpoints are authenticated. Set `PARTNERSHIP_PUBLIC_ENABLED=0` in backend runtime configuration to close company-wide inquiries without deleting leads. No old sponsor names are added without a selected, approved source.

## Tier revision and illustrations

The owner replaced the initial proposal with Bronze/Silver/Gold/Platinum and delegated the remaining seating/branding choices. Silver includes four seats; corner-post placements belong to Gold and Platinum. Platinum is an annual sponsorship, not a $10,000 per-event or monthly charge, and covers TNG Promotions fight events during an agreed 12-month term. New original inline SVG illustrations show 2/4/8/8 included seats and a branded ring corner. These are benefit diagrams, not a venue seating map or a reserved placement.

Company campaign version is now 2. Prior-version submissions are rejected rather than accepting outdated terms. New package identifiers do not rewrite historical inquiry identifiers or quoted prices. Legacy records remain visible to staff with their original amounts. The updated form sends only the selected package; pricing is still calculated server-side. No sponsor checkout or automatic charge is introduced. Vendor booths remain $150.
