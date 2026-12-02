# Marketing and Growth — development handoff

## Delivered foundation

A development-only, modular `/api/growth` service and `/#/marketing-and-growth` workspace. Reuses TNGOS users, JWT revocation and staff checks; module organizations and memberships provide explicit isolation. The older Marketing Center and its SMS/email sends remain separate and unchanged.

Functional: organizations, initial six TNG brands, brand voice/audience/market/website/color editing, owner-managed staff memberships, public-brief draft generation, versioned library/history, submit/approve/request changes/archive, manual publishing plans, campaign briefs, keyword ideas, actual workflow chart/date filters, assisted/manual modes, emergency-pause configuration, monthly AI attempt limits, audit events and integration capability declarations. Edits reset approval and cancel the prior plan. Stale/concurrent mutations use conditional version updates. Reads/writes always scope IDs by organization; even global admin does not bypass membership.

Draft generation is manual by default. Optional OpenAI calls have 15-second timeout/no retries, a bounded output and a database-reserved monthly attempt quota. Failures return a labeled editable template. AI/template drafts are saved and cannot publish automatically. The model sees only the explicit public brief and brand context; no member, fighter, medical or CRM audience data is loaded. Reviewers/owners approve; editors/owners draft. Owners may approve their own drafts in this foundation. Per-user write limits: 30/minute per module, database-backed. Rate buckets older than one hour are removed on writes.

## Enable locally or in approved staging

- Backend `GROWTH_ENABLED=1` (default off; read at startup and checked on requests).
- Frontend build `VITE_GROWTH_ENABLED=true` (default hidden).
- Existing `DATABASE_URL`, `SECRET_KEY` and TNGOS account authentication required.
- Optional server-only `OPENAI_API_KEY`; `GROWTH_AI_MODEL=gpt-4.1-mini` default.
- Never put an API key in any `VITE_*` variable or browser storage.
- No social OAuth secrets, advertising credentials or billing keys are accepted in Phase 1.

On a fresh local database, existing project initialization creates operational tables. On an existing database, inspect the actual schema and Alembic version before applying any historical migration. New immutable revisions: `f3a910b82c44` (growth), `b8c41d6e092a` (NexGen); growth follows existing `e2f710c921ab`. Do not blindly stamp a production schema or replay old migrations. Take an approved backup and validate the revision chain in staging first. Migrations create only prefixed module tables and are reversible; downgrade intentionally deletes that module's data and must occur with its flag disabled. Existing TNGOS startup uses metadata.create_all; enabled modules follow that convention. Flags off at startup avoid importing/registering feature models/routes by default.

## Database ownership

`growth_organizations`, `growth_memberships`, `growth_brands`, `growth_content`, `growth_content_versions`, `growth_approvals`, `growth_publishing_plans`, `growth_campaigns`, `growth_keywords`, `growth_ai_usage`, `growth_audit_logs`, `growth_request_budgets`. No operational table is renamed or modified. Organization/brand/content composite foreign keys reinforce application checks. Existing global CRM billing and member data are not imported into an organization.

## Truthful status and limits

- All social/search metrics are null, last synchronization is unavailable, and integrations are not implemented. Graphs show only real saved workflow records; local test fixture data is marked DEMO. No fabricated follower, keyword, reach, earning or monetization numbers.
- Keyword ideas are user-entered brainstorming, not a paid provider's data or AI estimates. Volume/difficulty/CPC/ranking remain unavailable.
- Publishing calendar entries are manual plans. There is no external publisher, scheduler worker, OAuth connection, webhook endpoint or token storage. Autonomous mode is rejected by the API. Unpausing stores a future control setting; it cannot turn on an absent publisher.
- Public provider-documentation URLs are pointers only, not evidence that current scopes/rate limits were verified. Those checks are prerequisites for each future adapter.
- No video processing, trend collection, competitor scraping, advertising, monetization-program eligibility, revenue attribution, billing, AI-agent orchestration or active performance feedback loop exists yet. These screens explain later-phase dependencies.
- Data retention currently means auditable archive/history. Automatic deletion, organization export/erasure and retention-policy controls remain future work. Branding currently supports name/voice/audience/market/website/accent; logos, typography and account-level permissions are later work.
- The content/campaign/calendar/keyword endpoints load newest/first 200 records; full pagination, drag/drop, account-specific goals and job retry recovery remain future work. All pending states are explicit.

## Before implementing real adapters

Review official current docs and obtain authorized app/account access. Implement state/PKCE OAuth, authenticated-encryption server token vault/key rotation, least-privilege per-account permissions, signature-verified replay-safe webhooks, provider rate limits, durable outbox/idempotent delivery, retries with uncertain-result recovery, revocation, rights/consent checks and explicit campaign publishing authorization. Never add a mock success connection or use private Messenger scraping. Billing/paid advertising need separate authorization.

## Validation

Run from repository root using the project Python environment:

```
PYTHONPATH=backend:backend/tests CLOVER_PROFILE_SYNC_ENABLED=0 python -B -m unittest test_social_growth test_growth_migration test_nexgen test_member_video_library test_marketing_sms test_stabilization
node --test frontend/tests/*.test.mjs
VITE_GROWTH_ENABLED=true VITE_NEXGEN_SHOPPING_ENABLED=true npm --prefix frontend run build
```

Tests use a temporary SQLite database, never production. Migration tests upgrade/downgrade both module schemas and preserve existing user data. Both SQL upsert dialects are implemented; live PostgreSQL concurrency validation remains a staging dependency unless separately recorded. Headless browser checks cover desktop/mobile content generation/edit/review/planning, member direct official link, automatic list quantities, approval gates and no page errors. No external store is opened in those checks.

No production deployment, social publication, customer billing, external purchase or advertising spend was performed.
