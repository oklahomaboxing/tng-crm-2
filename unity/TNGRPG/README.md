# TNG RPG — Unity 6.6 client source

This is a real Unity project structure (`Assets`, `Packages`, `ProjectSettings`) and an RPG-only backend connector. It targets the user's reported **Unity 6.6** Editor. The baseline `6000.6.0f1` is updated to the actual installed patch by `Prepare-UnityProject.ps1`.

**Status:** C# client/host-bridge source is prepared. Unity Editor and Unity AI are not available in the cloud workspace, so these scripts have not been compiled in Unity, no Unity AI graphics have been generated, and there is no compiled WebGL build in this source snapshot. The independently playable React/2D RPG remains the tested client. Do not describe this package as a completed AAA graphics build.

## Open the project on Windows

1. Extract the TNGOS ZIP to a normal folder. Do not open the ZIP itself in Unity Hub.
2. Find `tngos/unity/TNGRPG` — this is the project folder with `Assets`, `Packages`, and `ProjectSettings` inside it.
3. Optional PowerShell: `cd C:\path\to\tngos\unity\TNGRPG`, then `powershell -ExecutionPolicy Bypass -File .\Prepare-UnityProject.ps1`. This writes only this project's Editor version file. An unusual installation path can be supplied with `-UnityEditorPath`.
4. Unity Hub → Projects → Add project from disk → select that exact `TNGRPG` folder → open using your installed Unity 6.6 Editor.
5. Let Package Manager resolve the declared Unity UI/Newtonsoft packages. No Unity AI API keys or login credentials belong in this repository.
6. Editor → **Tools → TNG RPG → 1. Create connected game scene**.
7. Use the signed-in Editor's supported Unity AI tools to create/import the graphics described in `Documentation/UNITY_AI_ASSET_PLAN.md`. AI package availability, supported generators and usage depend on the Unity account and Editor; no unverified AI package/API version is hardcoded here.
8. **Tools → TNG RPG → 2. Validate approved graphics** checks required prefab locations and Humanoid Animator presence. It does not certify asset ownership, realism or animation quality.
9. Press Play to test the connection HUD using an RPG game handle/password. Create the separate game account and fighter in `/rpg` first. This client never accepts a TNGOS admin token as a game token.
10. After graphics/animations are imported and tested, use **Tools → TNG RPG → 3. Build Web client**. The build is intentionally blocked when required assets are missing; no cubes, capsules or substitute fighters are generated.

## Backend connection

Default API is the existing backend `/api/rpg` namespace. For development select `RpgApiClient` on `TngRpgBridge` and set a reviewed local `http://127.0.0.1:PORT/api/rpg` URL. For hosting use HTTPS. The authoritative server owns attributes, energy, XP, inventory, credits, combat randomness and results. The Unity client submits only action, choice, current career version and an idempotency UUID. It never uploads damage or reward values.

Native Editor login uses the game account's handle/password. WebGL embedded under the TNGOS origin receives only its RPG-scoped opaque session from the exact parent frame after a same-origin handshake. No tokens are placed in URLs, PlayerPrefs, project assets or logs. The host and plugin reject foreign origins, unrelated frames and CRM tokens. A failed command must be retried with the same pending request or reconciled by Refresh.

## Embedding the built client

Host the **entire** `Builds/WebGL` output under the frontend's `/rpg-unity/` path, with `index.html` at `/rpg-unity/index.html`. Set `VITE_RPG_UNITY_URL=/rpg-unity/index.html` when building the React frontend. The game then adds a Unity graphics view. Until a reviewed build exists this flag stays unset, and the playable web client is unaffected.

Do not route Unity builds through user-upload directories or external iframe hosts. Configure correct WASM MIME types and asset delivery. Initial build settings disable compression to avoid incorrect Content-Encoding; production compression, caching, mobile memory budgets and quality levels need verification in the actual deployed Unity build. Real mobile Unity/WebGL support is not established by testing the separate React mobile UI.

## Asset contract

- `Resources/TngRpg/Fighters/PlayerFighter.prefab`
- `Resources/TngRpg/Fighters/OpponentFighter.prefab`
- `Resources/TngRpg/Environments/BoxingArena.prefab`
- `Resources/TngRpg/Environments/TrainingGym.prefab`
- Future views: `Environments/District.prefab`, `Environments/LockerRoom.prefab`

Fighters need a valid Humanoid Avatar and Animator Controller with integer `ActionId` and trigger `Perform`. Action IDs, in order: jab, cross, lead hook, rear hook, uppercut, body, block, slip, counter, forward, backward, circle. Use actual reviewed boxing clips; an uppercut must follow an upward bent-arm arc, not a reskinned straight punch. Root motion is disabled because the server's distance state controls positioning. Prefabs should face local +Z with feet at Y=0, using meters. The sample rendering adapter handles the arena; replacing every web scene and adding full Unity character customization are follow-up rendering work.

The project is render-pipeline neutral. Use the render pipeline/AI package versions supported by the actual Unity 6.6 installation, and author materials accordingly. The bundled packages deliberately do not guess URP or Unity AI versions. A fresh URP template may import `Assets/TngRpg` if you prefer that starting point.

## Build on your Desktop after importing graphics

Close this project in the Editor, then run in PowerShell from this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\Build-WebGL.ps1
```

The script locates Unity 6.6, matches the installed patch, runs the batch WebGL build with graphics validation, and creates a timestamped ZIP on your Desktop only after a successful build. Read `Builds/unity-webgl-build.log` if it fails. It cannot supply missing Unity AI assets, install a license, or resolve arbitrary Editor errors automatically.

For local frontend integration, add `-CopyToFrontend`; this copies the successful WebGL output to the extracted repository's `frontend/public/rpg-unity` folder. Set `VITE_RPG_UNITY_URL=/rpg-unity/index.html` in the frontend build environment. Copying files is not a production deployment. Unity Editor compilation and this PowerShell command require verification on the user's Windows installation; they were not executed in the cloud workspace.
