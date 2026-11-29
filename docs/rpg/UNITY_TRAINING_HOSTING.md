# First hosted David Unity build

The user supplied TNG-Web-Build.zip (21,258,026 bytes) after testing their Unity 6.3 LTS browser build. It contains compiled game assets, not editable models/source. The upload was treated as data: ZIP entries were checked for traversal and symlinks, and the standard Unity index/loader/framework were reviewed. Original FBX/model downloads are not republished. The compiled data includes the user's fighter, modular punch controls and movement/guard scripts.

## Delivery and isolation

- Immutable build ID `c7c6990335e0`; original ZIP SHA and per-file digests are recorded in backend/app/rpg/unity_training_build/manifest.json.
- 17 reviewed assets, about 21.5 MB compressed. Keep the .data.br, .framework.js.br and .wasm.br compressed in the repository.
- `/rpg-training/{build_id}/{asset_path}` exposes only exact allowlisted manifest entries. Unknown builds, unknown files and traversal paths return 404. No upload/file-write endpoint is added.
- The origin sends Content-Encoding: br and the matching MIME types (particularly application/wasm) for these stored Brotli assets. Intermediaries may transcode to another negotiated encoding; the decoded browser payload must still be correct. Versioned assets use long immutable cache headers/ETags; index.html is no-store. Do not serve these .br files through a generic SPA fallback or without encoding headers.
- Assets and player HTML are hosted on the backend/API origin. The TNGOS frontend embeds the player cross-origin with a restricted iframe sandbox. Browser same-origin policy blocks access to TNGOS localStorage and DOM. No CRM or RPG token, password or profile is sent to this practice player.
- CSP restricts resource/connect origins to this player origin, with explicit trusted parent origins; camera, microphone, geolocation and payment permissions are disabled. Runtime messages only report progress, ready or error; the parent checks exact frame identity, origin and channel. These messages never mutate game progression.
- A separate `RPG_UNITY_TRAINING_ENABLED=0` kill switch hides the catalog entry and blocks player assets. `RPG_ENABLED=0` also disables it.

The reviewed index was branded for TNG Boxing, made responsive, given loading/error notifications and a bounded device pixel ratio. Runtime game files were not changed. The compiled Unity splash, camera, animations and scene remain those provided by the user.

## Player flow and current boundary

Open /rpg, sign into/create a game account (or use the existing admin/staff continuation), then choose **3D boxing gym**. Training gym also has **Enter 3D gym**. Loading progress, reload on error/slow connection and fullscreen controls are present. Leaving the view unloads the iframe/player.

This is clearly labeled standalone practice. Career XP, opponent damage, fight records and TNGOS member data are not connected to this uploaded build. Story-map run XP and the existing React career drills remain server-saved separately. A completed 3D gym, city exterior, multiplayer or photorealistic graphics upgrade is not claimed. The current camera shows David at the distance chosen in the uploaded scene; camera/HUD and mobile play ergonomics remain future Unity scene work. Physical mobile performance has not been verified.

The existing /rpg-unity/ authenticated host bridge stays separate and disabled unless its existing reviewed build configuration is explicitly enabled. Do not redirect CRM/RPG tokens into this standalone build as a shortcut to integration.

## Validation

- 46 RPG/travel/asset/stabilization backend tests passed. Tests cover original asset hashes, manifest mode, Brotli/WASM headers, HEAD response lengths, conditional ETags, route isolation, branding/CSP and kill switches.
- 128 frontend tests passed, including strict URL/message validation; production frontend build passed.
- The actual uploaded compiled WASM ran in headless Chrome in the cross-origin iframe with the intended headers and CSP. The Unity ready handshake arrived, then the real David scene rendered after the Unity splash.
- Screenshots confirmed Head Jab playback after a held keyboard input and the GUARD HELD state after Space. The practice frame could not read parent localStorage, no Authorization header was sent with player asset requests, and there were no JavaScript/console errors.
- Desktop and 390px browser layouts rendered without document overflow. This does not prove physical phone/tablet performance or complete fight behavior.

For a replacement build, generate a new immutable ID/manifest and verify the complete player before deploying. Do not mutate cached assets under an existing build ID.

## Production verification

Frontend and backend deployment c67e616 both became ACTIVE. The live catalog advertises standalone practice with career_sync=false. The actual player loaded from the production API origin inside the live TNGOS RPG; the ready handshake, rendered scene, keyboard jab and held guard were exercised. The browser reported no script/console errors, the frame could not access parent storage and no Authorization header was sent to build assets. A 390px browser layout rendered without document overflow. The external proxy returned a negotiated gzip encoding for a Python HEAD probe, while the actual browser successfully loaded the compressed assets; do not infer failure from requiring br on every intermediary response.

The closer-camera source package is a later local Editor change, not part of this compiled live build. Its effect requires the user to test, rebuild Web and supply a replacement build.
