# TNG Social Growth Engine — implementation plan

Development branch: feature/tng-social-growth-engine, based on production c67e616. No production deployment, publishing, subscriptions, advertising or customer billing is authorized by this request.

## Architecture inspection

TNGOS uses React/Vite/MUI, FastAPI, SQLAlchemy, JWT sessions and SQLite/PostgreSQL. Existing User, current_user/staff_user, account revocation, navigation, Alembic and OpenAI SDK are reusable. Existing Marketing Center owns SMS/email campaigns and marketing_campaigns; it remains unchanged. No general organization/tenant model exists. Introduce module-scoped organizations/memberships referring to existing users; global admin does not bypass membership. All brand/content queries must be scoped by organization. Use growth_* tables to avoid collisions with existing marketing tables.

## Phase 1 delivery

- Dedicated /#/marketing-and-growth workspace and /api/growth namespace, modular package; no CRM audience imports or private profile context.
- Explicit organization creation, initial brand setup, membership roles (owner/editor/reviewer/viewer), brand voice/audience/market/website.
- Honest command center: local workflow counts; unavailable provider metrics are null and never fabricated.
- Content studio with an editable template fallback or opt-in, bounded OpenAI generation; source labeling; no automated provider calls on page load.
- Versioned content, approval records tied to version, stale edit protection, resubmission after edits, and manual publishing plans tied to approved content. Calendar entries are NOT external publish jobs.
- Campaign briefs, keyword idea library with no invented volumes/ranks, audit log, emergency pause and assisted default.
- Integration catalog/adapters declaring all capabilities unavailable until implemented, authorized and verified. No fake Connect flow.
- Tests for permissions, cross-tenant access, approvals, scheduling, provider failures, usage limits and migration reversibility. Local browser verification plus production frontend build.

## Invariants

Unauthenticated users cannot enter; staff require organization membership; no arbitrary organization headers grant access. Owner controls members/settings. Editors draft; owners/reviewers approve. Content edits reset approval and cancel planned entries. Scheduled content cannot be sent in Phase 1. Time inputs require explicit offsets and are stored in UTC. Audit logs exclude tokens/credentials and private generated bodies. AI quotas are reserved atomically before provider calls; no unlimited retries. Provider output remains untrusted text. Future OAuth credentials require authenticated encryption in a server-only vault, state/PKCE, disconnection, rate-limit handling and signed webhooks before release. Not part of a placeholder connection implementation.

## Later phases

2: verified Meta/YouTube/TikTok OAuth, analytics and authorized publishing. 3: GSC/GA4/authorized keyword data, rank tracking and technical audits. 4: upload rights/consent, storage, transcription and queued FFmpeg processing. 5: approved multi-agent task queue, measured feedback and reporting. 6: verified monetization, attribution, configurable entitlements and billing only after authorization. Every unavailable module must display its dependencies rather than demo success metrics.
