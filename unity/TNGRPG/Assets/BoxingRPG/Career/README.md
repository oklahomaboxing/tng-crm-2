# TNG RPG career reboot — first playable prototype

This replaces the old scene as the local Unity build entry when generated. It does not publish a website. It is an offline prototype, not a completed commercial career game.

## Install and start

1. Stop Play. Back up your Unity project and save the current scene.
2. Import TNG-Career-Reboot.unitypackage with Select All. Wait for Unity to finish compiling.
3. Select your working David/fighter root in the Hierarchy (not an FBX in Assets).
4. Choose **Tools > TNG RPG Career > Create new career scene**.
5. Press Play. The generated scene is `Assets/TngCareerGenerated/TngCareer.unity`.

The generator copies the fighter, keeps his Animator/material assets, and disables all old MonoBehaviour controls on that copy. It creates one new movement/input owner and one camera. Your original fighter/scene remain saved. The shared Build Profiles list now enables only the new career scene; profile-specific overrides must be checked manually. The previous shared scene list is saved once in PreviousBuildScenes.json inside the generated folder. Re-enable the old scene in Build Profiles to roll back.

No Cesium, tokens, third-party environment assets or extra package registry required. Requires Unity 6, Physics, and at least one supported input backend (Input System or legacy input). Works with URP Lit or Standard materials. Does not include David or Mixamo animations; it reuses your local assets.

## Play chapter one

- WASD/arrows or on-screen directional controls move. Shift/Run runs. Camera follows from behind and above.
- Approach a labeled entrance; press E or tap Enter.
- Warehouse: start shift, sort five parcels using E/task button. Each task has a short cooldown. Earn $35 fictional game money and 20 fatigue.
- Gym: start a bag drill, perform six punches using 1/2 or Jab/Cross buttons. Each completed drill gives five skill and 15 fatigue. Complete two drills.
- Home: rest to advance a day and clear fatigue. Fatigue above 75 blocks exertion.
- Arena: work and two drills unlock a 60-second exhibition. Footwork, range, jab/cross, guard and stamina affect the result. The capsule rival approaches and attacks periodically. Avoid attacks or guard; win by exhausting the rival or retaining more health at time. A tie counts as a loss in this prototype.
- Return to street restores your entry pose. Cancelled tasks give no partial reward. Reopening starts outside safely and does not resume/reward unfinished activities.

The exhibition is a simplified, unsanctioned prototype encounter. It does not implement USA Boxing scoring, actual glove hitboxes, sanctioned rankings, professional eligibility or medical effects.

## Persistence and authority

CareerProgress holds an offline save in PlayerPrefs under `TNG.CareerReboot.Offline.v1`. Existing web/Unity practice saves are untouched. It validates the save version and basic ranges before loading. Local saves can be edited by players and are NOT secure/server-authoritative. Do not connect these balance/result fields directly to TNGOS rewards. No CRM, payments, messaging or production API calls occur in this package.

Current steps cover the starter loop only. No job schedule, rent simulation, full city, street encounters, press conferences, dialogue, multiple bouts, career migration or multiplayer exists yet. Geometry is graybox scenery. Walking uses the existing visual pose; locomotion blending and complete defensive animations are future work. Punch animation playback uses Base Layer.Head Jab, Base Layer.Cross and Base Layer.Idle if present; simulation still works if those states are unavailable. Other configured combo clips remain in the copied controller but are not bound to this new prototype yet.

## Architecture and next integration

- CareerProgress: serializable progression and eligibility rules; no scene dependencies.
- CareerLocation: authored doorway metadata and arrival anchors.
- CareerGame: prototype activity coordinator, character/camera input, offline save and temporary HUD.
- CareerPrototypeBuilder: deterministic starting geometry and model-copy setup; independent of old movement-script schema.

Interiors are physically separated test rooms in ONE scene for the first chapter. This package does not yet use additive streaming/fade; integrate the existing BoxingRPG.World module after the loop is stable. Production work should split the coordinator into dedicated input, activity, combat, UI and persistence services, and route results through the existing authenticated RPG server commands. The full rebuild brief is docs/rpg/CAREER_REBOOT.md in the repository.

## Validation

**Tools > TNG RPG Career > Run progression checks** runs assertions for prerequisites, fixed payouts, fatigue restrictions, rest, save round trips, invalid saves and duplicate exhibition outcomes. Unity batch mode can invoke `-executeMethod BoxingRPG.Career.Editor.CareerProgressChecks.Run` and fail on an assertion exception.

Before publishing:

1. Compile and run checks in Unity; no red Console errors.
2. Generate with David and verify only the new player/camera control the scene.
3. Complete work → two drills → rest → exhibition using keyboard, then touch.
4. Confirm boundary/wall collision and restored exterior entry pose.
5. Cancel activities, reload mid-activity, and verify no free rewards.
6. Reload after outcomes; confirm retained cash, skills and single exhibition result.
7. Switch away mid-exhibition; its timers should pause while unfocused.
8. Build Web, test actual mobile/browser controls and loading, then replace the hosted build.

Delivery checks in this workspace cover C# parsing and package contents. Unity Editor compilation, scene generation, rendering and physics need verification in your local Editor. The current live website has not been replaced by this source package.
