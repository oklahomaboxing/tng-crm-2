# TNG RPG: Earned Not Given — source snapshot

This branch contains the working browser RPG MVP and a Unity 6.6 connection project. It is source code, not a packaged desktop installation or a compiled Unity game. The browser RPG is a deployable single-player release. Production deployment is verified separately; Unity graphics remain gated until actual assets and an Editor build are available.

## Download and open

Use GitHub's Code → Download ZIP for this branch and extract it. For Unity Hub, select the extracted repository's **unity/TNGRPG** folder, which contains Assets, Packages and ProjectSettings. Read `unity/TNGRPG/README.md` and run its optional PowerShell preparation script to select the actual installed Unity 6.6 patch.

Unity Editor and Unity AI were unavailable in the cloud workspace. **No Unity AI graphics or compiled WebGL client are included.** The Unity C# source has not been compiled or tested inside Unity. Graphics generation, humanoid/animation review, Editor compilation and WebGL device testing remain necessary. The Unity view stays disabled until a reviewed same-origin build is hosted and VITE_RPG_UNITY_URL is configured.

## Browser RPG implementation

- Public `/rpg` route with separate pseudonymous RPG registration/login and server-saved progression. Gym membership is not required.
- Character creation, six styles, 22 attributes, eleven interactive/simulated training activities, energy/fatigue/rest and level progression.
- Twelve fictional starter opponents, server-authoritative turn-based amateur/pro combat, rounds, stamina, defense/distance, knockdowns, KO/TKO, judges, persistent records and rewards.
- Missions, fictional credits, inventory/equipment, district map, opt-in game rankings, game-data export/deletion.
- TNGOS admin-only game control center at `#/tng-rpg`: fictional missions/equipment/opponents, training balance, season label, game moderation and activity.
- Optional explicit admin/staff SSO issues an RPG-only token. Game tokens cannot access TNGOS operational APIs. No membership, sale or payment writes occur through game actions.
- Per-career optimistic version checks, per-action idempotency IDs, expiring opaque RPG sessions and game-specific request throttling.
- Multiplayer, business ownership, bracket tournaments, real-world reward imports and free-roaming 3D worlds are future phases, not enabled features.

## Database and operation

All game tables use `rpg_` names. New revision `e2f710c921ab` creates only those isolated tables; the existing application's startup also registers these models for its current create-all bootstrap. Do not run unrelated legacy migrations blindly against a live database. Back up and review migrations before production use. The RPG's existing service authorization policies provide account isolation; PostgreSQL RLS is not claimed.

Use `RPG_ENABLED=0` to disable public game routes and `RPG_REGISTRATION_ENABLED=0` to pause new signups. Keep game accounts fictional. No email recovery is implemented in this MVP. Passwords are scrypt hashed; tokens are persisted only as hashes server-side and use separate browser session storage. Credentials and local databases are not included in the download. The committed frontend `.env.production` contains only the public API URL.

## Validation completed so far

The isolated backend RPG/stabilization suite passed 35 tests, and a live local browser test completed registration → character → training → mission → purchase/equip → reload → full bout → saved result/reload. Desktop and 390px mobile layouts were checked without horizontal document overflow. Existing training/combat graphics in the React client are original 2D SVG/CSS; they are not Unity AI output. The Unity host bridge has automated origin/frame/token-scope tests. See source tests for the current suite; a Unity Editor build and production RPG deployment are not represented as completed.

Local Python tests: `PYTHONPATH=backend:backend/tests backend/venv/bin/python -m unittest test_rpg test_stabilization` (Windows: set PYTHONPATH and use your own virtual environment). Frontend: `node --test frontend/tests/*.test.mjs` and `npm --prefix frontend run build`. Follow the existing repository README for local backend/frontend setup; use a new development database and keep live-provider workers disabled in test environments.

See `docs/rpg/BUILD_AND_OPERATIONS.md` for the API boundaries, flags, migrations, testing and the Unity 6.6 build handoff.
