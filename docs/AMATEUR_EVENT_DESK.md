# Amateur event dashboard and private club portals

TNG Promotions → Amateur Matchmaker → **Event dashboard** adds club intake, boxer profiles, current matchmaking proposals, coach offers, responses and a final proposal-review queue. It builds on the installed amateur system; Konquer.club could not be inspected because the execution environment blocks its domain. This is an original workflow addition, not an integration or a claim to duplicate that product.

## Staff workflow

1. Choose an existing amateur roster, upload one, or use **New event workspace** to create an empty named/date-specific roster. Workspace creation is idempotent. It does not create a professional BoxingEvent; link a TNG event in Event setup if needed.
2. Confirm the coach contact, enter the exact roster club name and issue a private club link. Copy and share it with that coach. Creation sends no email/SMS. Existing staff communication tools remain separate.
3. Coaches submit one boxer at a time, acknowledging authorization/athlete or guardian permission. Submissions preserve leading-zero USA Boxing IDs and declared information. Staff reviews pending submissions. Invalid data requires a corrected submission; duplicate roster IDs and more than 1,000 entries are blocked. Acceptance adds a roster profile and invalidates old match runs.
4. Generate proposals with the existing matching view. The dashboard shows full private profiles and reported records, using the current saved run. Select each corner's verified club invitation and create an offer. Both clubs receive access in their private portals; no message is sent. Active offers cannot double-book a boxer. Same-invitation double-corner approvals are blocked.
5. Each coach explicitly reviews/accepts or declines the proposed matchup. Opponent views show the pair's names, clubs, event age, sex category, declared weight and reported bouts/wins, with relevant preliminary-rule warnings. They do not show exact DOB, member IDs, contact references or unrelated roster data.
6. Both acceptances on a current offer open final review. Staff records the Official in Charge's name and eligibility-review attestation, including actual weights, membership, medical restrictions and experience. **Staff-approved proposal** remains separate from the actual sanctioned fight card; no professional bout, contract, ticket, payment, membership or login is created by this workflow.

## Access and invalidation

Staff endpoints use existing admin/staff/matchmaker access. Club links are 256-bit random bearer tokens in URL fragments, hashed and encrypted at rest. The portal removes the fragment from browser history after loading, submits tokens in POST bodies, and sends no referrer on API requests. It requires no TNGOS account and has no external tracking/media.

Links expire after 30 days. Event date/name/venue changes invalidate links; staff must reissue them. Reissue/revoke serializes on the roster, rotates the token and withdraws affected offers, clearing coach approvals. Old links cannot be reused after rotation. Roster/rule/preference changes make offers stale; coaches and staff cannot approve stale offers. A coach changing their decision clears prior final approval. Final approvals require fresh acceptance by both corners and cannot silently override a decline. These actions and staff reviews are audited.

Public submissions are rate-limited. Registration retries are idempotent and do not reveal existing private records. Club identity is assigned from the staff-issued invitation, never from a submitted club name. Coach identity/contact verification is a staff attestation, not automatic verification by USA Boxing. No passbook/medical clearance or independent record verification is inferred.

## Data and deployment

New isolated tables: amateur_desk_club_invites, amateur_desk_registrations and amateur_desk_bout_offers. An immutable Alembic migration is provided for managed schemas. Production's existing metadata.create_all startup creates these tables; do not run/stamp the historical Alembic chain on the unmanaged production database. No existing data migration or regeneration is required.

Private APIs use no-store responses. Keep private club URLs out of public Facebook posts. Existing rulebook/source gates, Appendix F pairing rules, Masters checks, TNG preferences, tournament tools, club directories and official-availability tools remain in place.

## Validation

Nine new desk regressions plus seven existing roster regressions pass on temporary SQLite and dedicated local PostgreSQL. The expanded core/desk suite passes (35 tests). All 134 frontend tests and the production build pass. A browser test covers staff dashboard/profile access, two separate coach acceptances, OIC review, creating an empty workspace, URL-fragment removal and desktop/mobile layouts. Fixtures use fake athletes/coaches, no live records and no messaging providers.

Declines are terminal: staff creates a new offer for reconsideration. Link reissue/revocation withdraws every affected offer, so old offers cannot reactivate after replacement. Coach acceptance and staff approval also reject any competing active offer for either boxer.
