# Story start: outside TNG Boxing

The React RPG begins a newly created career on its story map outside TNG Boxing, in a clearly labeled fictionalized Oklahoma City district. This is not a real road/navigation map or a completed 3D Unity streetscape. The user's David/Unity scene still requires its own local Web build and integration.

Choose TNG Boxing HQ, Eastline Boxing Lab or Redbrick Fight Club. Run to gym starts a persisted server route. Hold R, Up Arrow or the touch Run button to move the map marker along its highlighted street route. Release, blur or backgrounding pauses on-screen movement; frame deltas are bounded to prevent a background timestamp jump. Completion automatically submits the arrival and opens the destination training view. Skip to gym saves the destination and enters immediately with zero XP. Direct Training gym navigation is also a zero-XP skip when outside or mid-run.

## Rules and persistence

- Successful eligible arrivals give 8 RPG XP, never money, credits or real exercise/health claims.
- At most one reward per destination per Oklahoma City calendar day; UTC midnight and virtual rest days do not reset it. Repeat travel is allowed without reward. Current maximum is 24 travel XP per calendar day over three gyms.
- The server chooses route duration from the known map points, requires elapsed time and an active matching route, and expires trips after 30 minutes. The client submits neither XP nor coordinates/duration. This is a virtual game with a time gate, not attestation of actual physical movement.
- Existing command authorization, version checks, idempotency UUID, rate limit, ownership and transaction locking apply. Concurrent/duplicate arrivals cannot double-grant XP; active bouts block travel changes.
- Story state lives in the existing fighter JSON. No CRM/member/payment tables or new SQL schema are involved. Old careers receive an outside-TNG default snapshot without changing their XP/records.
- Active routes and destinations persist. Reopening an active route restarts its local held-run progress, avoiding offline automatic progress; it does not duplicate XP. An expired route can be restarted or skipped. Arrival errors show the parent API error and an explicit retry control.

API additions: `/api/rpg/catalog` includes `story` map configuration; `/api/rpg/me` includes `fighter.story`; `/api/rpg/commands/travel_start`, `travel_arrive`, and `travel_skip` use the same Command schema with a known gym ID in choice. For a Unity client, use the existing RPG-only command/auth contract; do not send a CRM token or a client-proposed XP amount.

## Verification

- SQLite: 42 RPG/story/stabilization tests passed.
- Dedicated local PostgreSQL: seven travel tests passed, including concurrent arrivals, real elapsed time, Central date boundary, zero-XP skip, invalid payloads and idempotency.
- Frontend: 126 tests passed; production build passed.
- Real browser: new account and character spawn outside TNG; desktop/mobile layouts without overflow; keyboard and held-pointer route movement; release/blur pause; automatic arrival with 8 saved XP; skip with no XP; destination gym identity; reload persistence; no JavaScript exceptions.

No claim of Unity compilation, rendering of David on the live map, a modeled Oklahoma City exterior or real-world exercise verification is made by this milestone.
