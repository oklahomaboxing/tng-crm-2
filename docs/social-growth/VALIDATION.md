# Development validation

Branch: `feature/tng-social-growth-engine`, based on production `c67e616`.

- 68 backend tests passed: new organization/role isolation, draft/approval/planning rules, request/AI limits, reversible growth/NexGen migrations, nutrition safety/quantities/budgets/reorders, approved member library, and existing marketing SMS/membership stabilization regressions.
- After the final empty-catalog explanation and credential-bearing-link validation changes, all 16 NexGen tests passed again.
- 134 frontend Node tests passed, including six new marketing helper/navigation invariants.
- Production frontend build passed with both development feature flags enabled. Existing large-chunk build advisories remain.
- Headless Chromium passed the saved-draft → edit → review → approve → manual calendar flow; truthful integration states; member store-link target and security attributes; automatic catalog list quantities; member approval; shared video discovery/search on both member portal and staff member profile; click-to-play iframe construction; desktop and 390px mobile layouts; no application page errors.
- Browser fixture data is local and explicitly labeled DEMO, including invented test products/prices which are NOT real Herbalife records. No fixture catalog is seeded by migrations or production startup.
- No external store was opened or purchase made. External YouTube playback and Herbalife API/cart support are not verified. No social publishing, paid advertising, customer billing or production deployment occurred.
- Initial tests used isolated temporary SQLite databases. Release preflight also passed all 68 backend tests on the dedicated local PostgreSQL database, including concurrency and permission checks. External-provider integration validation remains a dependency for those future adapters.

Documentation: OPERATIONS.md, MEMBER_VIDEO_LIBRARY.md, ../nexgen/SHOPPING_ENGINE.md and ../nexgen/HERBALIFE_INTEGRATION.md. The locally running development fixture and screenshots are kept outside the repository; no authentication fixtures or tokens are committed.
