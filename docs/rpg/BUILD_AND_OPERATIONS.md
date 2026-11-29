# TNG RPG build and operations

## Scope of the finished browser MVP

`/rpg` is a separate public, single-player boxing career. TNGOS admins manage its fictional content at `#/tng-rpg`. The game has separate pseudonymous accounts, privacy-by-default rankings and virtual-only credits. No membership purchase is required, and there are no real-money purchases, cash value or wagers.

The tested loop is create fighter → complete training → improve attributes → claim missions → buy/equip virtual gear → fight a style-driven NPC → earn server-calculated XP/credits → continue the saved career. Current visuals are original 2D SVG/CSS. This release does **not** claim Unity AI graphics, a compiled Unity client, multiplayer, full 3D roaming, bracket tournaments, gym ownership or verified real-world rewards.

## Routes and access policies

- `/api/rpg/catalog`, `/api/rpg/rankings`: public, fictional content and explicitly opted-in game standings.
- `/api/rpg/auth/register`, `/auth/login`: separate handle/password; scrypt hashes, opaque 256-bit RPG sessions, seven-day expiry. Browser stores its session separately from CRM tokens.
- `/api/rpg/auth/tngos`: explicit consent + valid existing admin/staff login; creates or uses a separate game identity. No member profile is imported.
- `/api/rpg/me`, `/character`, `/commands/{kind}`, `/export`, `/account`: authenticated RPG identity; no player-controlled owner IDs. Action body accepts only version, idempotency UUID, known choice and game rules mode.
- `/api/rpg-admin/*`: existing active TNGOS admin authentication only. RPG sessions cannot access it or operational TNGOS APIs.

Public character names should be fictional. Rankings disclose only opted-in game name, style, level, XP and virtual record. No direct player messaging or member/youth details are included. Account deletion removes only the player's RPG career, bouts, actions and RPG sessions; minimal game audit metadata remains. Account recovery/email verification is not implemented; keep game credentials or use the explicit admin/staff SSO path.

## Persistence, migrations and isolation

Only the eight `rpg_` tables are added. The new additive Alembic revision is `e2f710c921ab`, after `d5c9a7b1e204`; it is idempotent for RPG tables and touches no operational tables. The existing application's startup registers the RPG models for its established `Base.metadata.create_all` bootstrap. Review the actual existing Alembic state before running unrelated legacy migrations against production. Never run test fixtures or migration downgrades against production data.

Commands atomically increment the player's career version only when the submitted version matches. Duplicate request IDs are fingerprinted and replay prior results without a second reward. PostgreSQL/SQLite tests cover simultaneous duplicate commands. Fight RNG seeds are stored server-side and stripped from player responses. Snapshot attributes/rules isolate active fights from content edits. Training, equipment pricing, mission rewards, fatigue, records and fight settlement are computed by the server.

This is single-player authority, not a completed competitive anti-cheat system. Distributed matchmaking, real-time input validation, bot/farming protection, abuse reporting, scalable acquisition/session services and a multiplayer protocol remain future work. All financial-looking values in the RPG are fictional integers with no connection to Clover, ticketing or fighter purse records.

## Feature flags and hosting

- `RPG_ENABLED=0`: disables public game routes while preserving stored game data.
- `RPG_REGISTRATION_ENABLED=0`: pauses new game accounts; existing accounts can continue.
- `VITE_RPG_UNITY_URL`: leave unset until the reviewed same-origin WebGL client exists under `/rpg-unity/`.

The frontend build writes `dist/rpg/index.html`, with game-specific title/description and the shared application bundle. Both `/rpg` and `/rpg/index.html` are handled by the public entry. Authenticated operational navigation remains separate. The backend uses the existing deployment/database and adds no new paid AI or payment services. Registration/login/command quotas are database-backed; configure trusted client-IP forwarding and edge protection appropriately before scaling public traffic. No large-load or independent penetration testing is claimed.

Keep backups, plan account/expired-session/audit retention, and review schema changes before commercial scale. Current game audit history is not tamper-proof against a database administrator. Disabled game routes also pause export/deletion until maintenance completes; operators should provide a support route for data requests.

## Validation for this release

- 35 SQLite RPG + operational stabilization tests passed.
- 15 RPG tests passed against a dedicated local PostgreSQL 17 database.
- 124 frontend tests passed, including admin navigation and Unity frame/origin/token-scope boundaries.
- Production frontend build passed and emitted a dedicated `/rpg` entry.
- Real local browser flow completed account registration, character creation, interactive training, mission claim, purchase/equip, refresh persistence, a full bout, saved rewards, record and scorecards, with no JavaScript exceptions.
- 1512px desktop and 390px mobile combat layouts were inspected without horizontal document overflow.
- Admin browser flow created validated fictional content, suspended a game account and displayed the corresponding game audit events.
- Backend checks cover privacy-by-default rankings, RPG/CRM token separation, staff/admin boundaries, game-only export/deletion, idempotency, stale versions, concurrent commands, KO/TKO, professional rounds and all career level boundaries.

Browser tests use only disposable local game accounts and databases. The public deployment checks should use read-only probes or a uniquely named fictional test account that is deleted afterward. Never test with a customer's membership/payment data.

## Unity 6.6 boundary

The source in `unity/TNGRPG` provides the backend client, same-origin WebGL handshake, asset renderer contract, Editor scene tools, graphics checks and a Windows build-to-Desktop script. Unity Editor and signed-in Unity AI are unavailable in the cloud environment. No Unity AI assets were generated, no Unity C# Editor compilation was run, and no WebGL/Windows binary is supplied as a completed build. The source includes an asset plan, and intentionally refuses to substitute primitive fighters or environment meshes for missing approved graphics.

Use `unity/TNGRPG/README.md` to open the actual project folder in Unity Hub, import/review graphics and animations, then build locally. Before enabling a hosted Unity view, validate real mobile/device behavior, loading/memory budgets, action animations and asset rights in Unity. Public game data remains authoritative on the RPG backend regardless of which graphics client is used.

A final browser session-switch test held back one account's profile response across logout and a second account's login. The older response was ignored and only the current account's career rendered. The frontend invalidates pending career loads on account change or unmount to avoid stale profile display.
