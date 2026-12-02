# Shared video library on member profiles

The existing approved FighterPortalVideo library was already exposed to linked members. This change makes it easier to find and adds it directly to staff-facing member profiles:

- Member portal: Open Video Library shortcut, search/category filters, click-to-play responsive cards and canonical YouTube links.
- Member Profile: new Video Library tab using staff-authorized `GET /api/member/admin/{member_id}/videos`.
- Both member surfaces read the same approved shared library, in the same configured order. No separate copies or new video tables.
- Admin video-manager copy now explains that approval shares with fighters AND members.
- Unapproved videos, private fighter photos/uploads, private messages and medical material are not included. The new admin endpoint requires active admin/staff access and an existing member. The self-service endpoint still requires a linked member account.
- Preview member tokens are passed to the shared component explicitly, avoiding accidentally using the administrator's browser token.
- Embeds load only after Play; no autoplay. Video IDs must be valid YouTube IDs, external watch/thumbnail/embed URLs are constructed from those IDs and receive no TNGOS tokens. Third-party playback itself depends on YouTube availability, rights and embed permissions.

Backend tests cover approved-only filtering, role/member boundaries, shared data and immediate removal on unapproval. Local browser tests cover library discovery/search/player creation; external YouTube playback is not claimed verified where network policy blocks it.
