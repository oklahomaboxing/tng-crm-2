# David boxing animation preview

Import `TNG-David-Boxing-Preview.unitypackage` into the project where David and his working idle controller already exist. It installs two scripts only, with no model, textures, animations, network access or payment features. This targets the Unity 6.3 LTS version visible in the user's screenshot as well as the existing Unity 6 client source; the Editor is unavailable here, so local compilation and animation playback are not yet verified.

1. Stop Play mode and save your scene.
2. Assets > Import Package > Custom Package; choose the downloaded package and import both scripts.
3. Import your `Ch28_nonPBR@Boxing.fbx` under Assets. Use your own licensed download; do not publish the third-party FBX in the source repository.
4. Select `fighter 1` in the Hierarchy. Tools > TNG RPG > Set up David boxing preview.
5. The existing default idle clip is read from David's current controller. Assign the Boxing FBX and click Connect boxing preview. The tool creates a new controller; old controller assets/materials are preserved.
6. Save, then Play. Focus Game view and press 1 or J, or tap the preview button. If the camera misses David, keep Play running and watch him in Scene view.
7. Confirm one full clip plays, returns to idle, repeated taps do not queue extra punches, and the fighter does not drift. Test both keyboard and touch button. Check Console for errors. No hit detection, damage, online rewards or production combat integration is claimed.

The uploaded binary FBX was inspected using its node structure: FBX 7700, 402,560 bytes, one animation stack, 315 animation curves, a LocalStop duration of about 1.733 seconds. Those facts do not identify whether the motion is a jab or combination. Preview the actual motion before mapping it to a boxing move. To revert the scene change, restore the previous Animator controller and remove BoxingClipPreview. To undo animation import changes, restore the FBX's `.meta` from a backup/version control.

Validation performed in the cloud: package read-back, two source files preserved byte-for-byte, path/GUID/meta structure. Unity Editor compile, Humanoid retargeting quality, punch identity and playback still require local verification. This package is separate from the deployed React RPG; importing it does not update the live game.

## Separate head and body jabs

`TNG-David-Head-And-Body-Jabs.unitypackage` installs DavidJabSetup and DavidJabControls, plus the existing BoxingClipPreview dependency with its original stable package GUID. It includes no third-party character/animation assets. Import it via Assets > Import Package > Custom Package. Import the new `Boxing.fbx` without overwriting the original body-jab FBX. Select the scene fighter and use Tools > TNG RPG > Add David head jab. The previous idle/body clips are detected from the existing preview controller; assign the new head-jab FBX and connect. A new controller is created and the old single-preview component is disabled to prevent conflicting key/button handlers. Existing controller assets, body-jab clip, materials and scene rotation are preserved. Re-running creates a new controller and reuses the controls component.

Test locally: save outside Play mode, then Play; focus Game view and press 1 for head jab, B for body jab or tap the two top buttons. Confirm each animation plays fully once, returns to idle and cannot interrupt/queue another punch; no position drift; disabled/paused fighter does not accept commands. Check both motion identities, camera framing and Console. Keyboard support has separate branches for the Input System and legacy input. No body-punch mirroring, damage, hit detection or game-server updates are implemented by this animation test.

The uploaded `Boxing.fbx` exceeded the 32 MiB workspace transfer limit, so the head-jab file could not be inspected here. Head-jab identification comes from the user and must be verified visually in Unity. Package archive/source read-back checks pass; Unity Editor compilation and actual playback remain unverified until run locally. To roll back, restore the previous Animator controller, disable/remove DavidJabControls, and re-enable BoxingClipPreview.

## Cross on 2, with both jabs retained

Import `TNG-David-Cross-Setup.unitypackage` after the user-verified head/body setup. This updates DavidJabControls in place using its original GUID, includes BoxingClipPreview as an existing dependency and adds DavidCrossSetup. Import the user's `Boxing (1).fbx` as a separate asset without overwriting either jab animation. Select the fighter, then Tools > TNG RPG > Add David cross. Working idle, head and body clips should be populated automatically. Assign the new Cross FBX, connect, save outside Play mode and test. A new controller keeps Head Jab, Body Jab and Cross as distinct states, each returning to Idle. Existing model textures and scene transform are not changed.

Controls: 1 head jab, 2 cross, B body jab, with separate touch buttons. The Cross button appears only if the assigned controller actually contains the Cross state, preserving two-jab compatibility. At small Game view widths controls wrap to two columns. The older single-clip preview remains disabled. There is no animation queue or punch interruption; test each full motion, repeat inputs, both input backends as applicable, tap buttons, idle return, root drift and Console errors. Validate that the new motion is the intended right-hand cross. These are animation preview controls, not combat hit detection or production damage.

The cross FBX also exceeded the workspace's 32 MiB transfer limit, so it was not inspected or included in the package or repository. Local import and visual validation are required. Cloud checks verified package content against source and stable upgrade GUIDs. Unity Editor compilation and actual playback of this update have not been run here. To roll back, restore the prior controller; the updated controls still support the two-jab controller and hide Cross automatically.

## Controls-only repair v2

A user screenshot showed `DavidJabCrossBody 6` assigned with four animation clips and the older DavidJabControls component present, but no Cross button at runtime. The screenshot establishes the correct controller family is assigned, not whether the local script was updated or which runtime state lookup failed. The previous implementation silently hid Cross when HasState returned false; that made an installation or state lookup problem hard to distinguish.

`TNG-Punch-Controls-Repair-v2.unitypackage` uses two new, independently named scripts so an older DavidJabControls import cannot mask the repair. Stop Play, import both scripts, select fighter 1, then Tools > TNG RPG > Repair fighter punch controls. The tool inspects the existing controller's actual layer/state paths, validates all four Humanoid clips, disables only our two older tester components and attaches DavidPunchControlsV2. It does not rebuild or replace the controller, reimport FBXs, modify materials, or rotate/reposition the fighter. Missing or ambiguous states produce a dialog without scene changes. Repair can be repeated without duplicating the component and is Undo-recorded. Save after repair.

Play and confirm the `TNG punch controls v2` status line and all three buttons. Cross remains visible even if an animation lookup fails, and an error is displayed rather than silently skipping. Top-row and numeric-keypad 1/2 are supported alongside B; touch buttons use the same animation path. Test jab/cross/body individually, idle return, button and keyboard operation, rapid inputs, pause and Console. If the status reports a missing animation state, share that exact status. Runtime animation behavior and compilation require Unity Editor validation; only package read-back and source review were performed in the cloud.

Rollback: stop Play, Undo the repair (or disable/remove DavidPunchControlsV2 and re-enable the former DavidJabControls). Existing animation/controller assets are unchanged.

## Jab–Cross combination button

The user identified `Boxing (2).fbx` as a jab-cross combination. It exceeds the 32 MiB transfer limit and was not inspected in the cloud. `TNG-David-Jab-Cross-Button.unitypackage` contains updated DavidPunchControlsV2 with the original GUID and a new DavidComboSetup Editor window. It includes no uploaded third-party assets.

Stop Play, import both scripts (including the updated runtime), then import the combination FBX as a separate asset. Select fighter 1 > Tools > TNG RPG > Add David jab-cross combo. The existing idle/head/cross/body clips are detected from the currently assigned controller. Assign Boxing (2).fbx, connect, save and Play. The tool creates a distinct Jab Cross animation state using the complete combination clip and keeps the three individual punch states. It preserves previous controller assets/materials/scene transforms and disables only our old preview testers.

Press C or tap JAB–CROSS to play the full combination and return to idle. The existing keys 1/2/B and touch buttons remain. Inputs are locked during playback. At narrower widths the four buttons use a 2x2 layout. The runtime version is a constant so older serialized version text cannot mask the update. The same component also supports projects without a dedicated combination state: in that case it sequences the existing head jab and cross, validates both states before starting, and clears the pending cross on disable/timeout. Once this setup is connected it preferentially uses the supplied complete clip, rather than that fallback.

Local validation required: compile without errors; confirm the v3 combo status label and four buttons; C and touch each play exactly one jab-cross and return to idle; spammed presses do not queue repeats; 1/2/B still work independently; pause freezes playback; disable cancels a pending fallback cross; no root drift or Console errors. Cloud checks cover package source readback and matching upgrade GUID. Actual Unity compilation, retargeting and animation timing have not been run here. This remains a local animation prototype, with no hit damage/rewards or live web-game deployment implied.

To roll back the scene, reassign the prior controller (the updated component remains compatible). To remove the UI update too, reimport the prior repair package. Keep all original FBX downloads and controller assets.

## Missing comboPath compilation repair

The user's Console screenshot confirms CS1061 in DavidComboSetup when setting comboPath on an older local DavidPunchControlsV2. Reimport guidance did not resolve that mixed-script installation. `TNG-Jab-Cross-Compile-Fix.unitypackage` replaces the setup at its existing path/GUID and supplies a new independent runtime class, DavidComboControls. The setup now depends on that new class instead of an in-place update of DavidPunchControlsV2. It disables the old v2/jab/preview components when connecting, preserving their assets for rollback. Both scripts must be imported (Select All). It is safe to leave the older runtime scripts installed.

Stop Play > Assets > Import Package > Custom Package > import the compile-fix package with Select All. Wait for compilation. If the exact old CS1061 remains, inspect Assets/TngRpg/Editor/DavidComboSetup.cs: the component type must now read DavidComboControls. Run the existing Tools > TNG RPG > Add David jab-cross combo menu, assign the user-provided Boxing (2).fbx and connect. Save, Play and test C/touch plus 1/2/B and return to idle. The runtime status identifies TNG dedicated combo controls.

Source/package read-back and the replacement Editor GUID were checked. This repairs the observed source dependency mismatch; actual Unity compilation and local animation playback still require verification on the user's Windows Editor. No model, animation, material, or controller asset is deleted by importing this package.

## Hook 3 and reusable move setup

`TNG-Hook-3-Modular-Controls.unitypackage` provides TngFighterControls (serialized move bindings), TngFighterMoveSetup and the two current combo-fix scripts. Including the latter pair addresses a partially imported earlier combo package; no source FBX is included. The uploaded Punching.fbx exceeds the transfer limit and could not be inspected here. Hook identification is user-provided and needs a visual check in the local Editor.

Stop Play > import the package with Select All > import Punching.fbx separately under Assets. Select fighter 1 > Tools > TNG RPG > Add David hook (3). Leave Move as LeadHook3, assign Punching to Animation FBX, and Connect move. Save, Play and use 3 (top row/keypad) or the Lead Hook touch button. Existing head jab (1), cross (2), body jab (B) and Jab Cross combo (C, if configured in the controller) remain. This does not claim the earlier combo compile/playback issue was already locally verified.

The tool copies the currently assigned saved controller rather than rebuilding just a fixed subset. It retains existing states/transitions, adds the hook with a return-to-idle transition and generates bindings from the copied controller's actual state paths. Only our known older tester components are disabled. Materials, fighter pose/scene transform and source controller are preserved. A failed clip import does not replace the assigned controller. Repeating setup reuses the runtime component and makes a fresh controller copy. State names must be unique in layer 0, and recognized moves must use valid Humanoid clips. To add another move later use Tools > TNG RPG > Add or update fighter move and choose its slot. The runtime uses serialized bindings rather than a new public field for each move, avoiding the earlier per-field version mismatch.

Local checks required: Unity compilation; press/tap 3 and verify a single lead hook, correct handedness/arc, return to idle and no root drift. Test 1/2/B/C again and quick repeated inputs. Buttons remain visible and missing-state problems produce status/Console messages. Confirm mobile-width layout and pause behavior. Generated controller/fighter changes are Undo-recorded. To revert, reassign the previous controller, disable TngFighterControls and re-enable the former tester component. No hit detection, combat damage, live RPG integration or production deployment is part of this local animation extension.

Cloud verification: source/package byte read-back, stable GUIDs for included combo-fix scripts, whitespace checks. Unity Editor is unavailable, so actual compilation/retargeting/playback remain unverified. To reduce the user's observed preview pixelation set the Game view to a useful resolution (e.g. 1920x1080) and reduce 4x zoom to 1x or Fit. This does not upgrade model/texture fidelity.

## Full 1–2–1–2 combo on Q

The user identified Quad Punch.fbx as a 1,2,1,2 animation. It exceeds the transfer limit and was not inspected or included in the public repository. `TNG-1212-Combo-Setup.unitypackage` updates the modular setup/runtime at their existing paths/GUIDs. Import with Select All outside Play mode, then import Quad Punch.fbx as its own asset. Select fighter 1 > Tools > TNG RPG > Add 1-2-1-2 combo (or select JabCrossJabCrossQ in the generic move window). Assign Quad Punch to Animation FBX, Connect move, save, Play. Q or the 1-2-1-2 touch button plays the complete imported clip; do not map it to individual key 1 or key 2.

The new enum value and key 10 are appended, preserving prior move slots. Both input backends and the touch label map key 10 to Q. The setup copies the current controller and preserves existing states; 1/2/3/4/5/6/B/C remain where already configured. It does not imply the previous hook 4 setup was completed. The same playback lock and return-to-idle transition apply to the new clip. Package/source readback and unchanged component GUIDs were checked in the cloud; Unity compilation and animation playback remain unverified until run on the user's machine.

Local acceptance: Q and the new button each play exactly one complete jab-cross-jab-cross; all existing controls remain; rapid presses do not queue repeated combos; returns to idle without root drift; no Console errors. Check the actual animation identity. Restore the prior controller to revert the scene extension; no original model/material/controller is deleted.

## Movement and guard prototype

`TNG-Movement-And-Guard.unitypackage` adds camera-relative arrows, bounded movement, hold-Space guard input and held touchscreen directional/guard areas. It includes the current independent combo-fix scripts, with their existing GUIDs. Select All on import outside Play mode, select fighter 1, then Tools > TNG RPG > Set up movement and guard. Save and Play. The original Animator controller, model, materials, clips and camera are kept. Guard temporarily suspends the known active punch testers and returns the fighter to the existing idle stance; release restores those controls. Guard reuses idle and does not yet resolve incoming hit damage. Movement uses root translation without footwork clips or collision. Details, limitations, rollback/testing and the first Web/TNGOS integration milestone are in Documentation/MOVEMENT_AND_GUARD.md.

Archive/source readback was checked in the cloud. Actual Unity 6.3 LTS compilation and input/playback remain to be tested in the user's Editor. The package is a local prototype; the live TNGOS RPG has not gained a Unity character by this download alone.

## Closer boxing camera

The uploaded compiled browser build rendered David at the starter camera distance. `TNG-Closer-Boxing-Camera.unitypackage` provides two new independent scripts. Import with Select All outside Play mode, select fighter 1 > Tools > TNG RPG > Frame David camera. Keep the actual Main Camera selected in Game camera and click Frame boxer and enable follow. Save, Play and verify; then rebuild Web and upload the entire new build to change the hosted view. The old compiled build cannot acquire this C# camera change just by changing the web wrapper.

The setup measures the actual visible mesh bounds, sets a 50-degree perspective lens, targets roughly 62% frame-height occupancy and offsets the composition toward the right to leave room for the current desktop HUD. A smooth root-follow component maintains the framing during movement without tracking animated hands/hips. It preserves the model, materials, animation controller and existing audio listeners. Existing camera/follow changes are Undo-recorded; review any other camera-control scripts first to avoid conflicting rigs. The offset/fill can be tuned in the Inspector; the native HUD still needs later mobile layout polish.

Local validation pending: compile, front view, full-body framing, all moves without clipping, movement/follow/bounds, guard, portrait/landscape and Web build. Cloud checks verified package/source readback only. No Unity Editor execution or new compiled Web build was produced here. Revert the scene via Undo, or disable/remove TngBoxerCamera and restore the previous camera transform/lens from your saved scene.

## BoxingRPG.World enterable buildings

`BoxingRPG-World-System.unitypackage` contains the three requested independent runtime classes in BoxingRPG.World plus their Inspector guide. It supports prompt/automatic doors for gym/store/arena/clinic, async additive scenes, fades, exact exterior return pose, low-memory scene unloading and C# station events. Standard 3D Physics/uGUI are required, with either optional input backend or custom/UI interaction calls. It contains no building models or TNGOS authentication logic. See Documentation/OVERWORLD_BUILDINGS.md for the complete setup and acceptance checks.

All three C# files passed tree-sitter C# syntax checks, have no UnityEditor dependency, and were read back byte-for-byte from the distributed package. Unity Editor semantic compilation and playmode tests were not available in the cloud, so run the included checklist in Unity 6.3 LTS before building/deploying. The current hosted Unity player is unchanged until a new local Web build is supplied.

## Grounded street walking

`TNG-Grounded-Street-Walking.unitypackage` updates the original movement script in place and adds a setup tool. The user's screenshots showed no player collision component and the existing fixed-height movement. Stop Play, import both scripts with Select All, select fighter 1, Tools > TNG RPG > Set up grounded street walking, save and Play. Wait for streamed collision before moving. See Documentation/GROUNDED_STREET_WALKING.md for physics prerequisites, 20 m test bounds and limitations.

The helper adds one CharacterController, enables the optional grounded mode and sets active Cesium tilesets' verified createPhysicsMeshes property. It never reads/changes tokens. Grounded mode uses gravity and CharacterController.Move, with support probes that pause movement if a current/upcoming tile collider is missing. Default non-grounded scenes preserve the old training behavior. Editor setup rejects conflicting Rigidbody/solid-body configurations rather than stacking physics drivers. Existing punches/guard stay on the same movement rig.

C# syntax parsing, package/source readback and stable movement GUID checks passed. Unity Editor compilation/physics and actual streamed street tests remain local. No new Web build or live TNGOS graphics change is claimed. YouTube reference playback remains blocked by the managed proxy, so a camera/environment match to that video has not been verified.

## Independent street-motor repair

`TNG-Street-Motor-Repair.unitypackage` installs newly named TngStreetMotor and TngStreetMotorSetup, avoiding the old movement-script update problem reported by the user. Import both, select fighter 1, use Tools > TNG RPG > Install street motor (repair), save and Play. The installer disables the old movement component, retains the punches/animation controller and adds/reuses the grounded player capsule. It never touches tokens. All physics limitations and local acceptance checks in Documentation/GROUNDED_STREET_WALKING.md still apply. C# syntax and package/source integrity passed; local Unity compilation/playback are pending.

## New career reboot prototype

`TNG-Career-Reboot.unitypackage` creates a separate starter neighborhood with David copied from your selected scene fighter. Work a shift, complete two drills, rest and enter a simplified exhibition. The generated career becomes the shared Unity build entry; original scenes stay saved. Offline PlayerPrefs progression only, placeholder scenery/opponent, no live TNGOS replacement until a new Web build is compiled, tested and hosted. Import all files and choose **Tools > TNG RPG Career > Create new career scene** with David selected. See `Assets/BoxingRPG/Career/README.md` in the package for controls, progression checks and limitations.

## Character creation starting screen

`TNG-Character-Creator.unitypackage`: import all, select your scene fighter, choose **Tools > TNG Character Creator > Create starting screen with selected boxer**. Saves name, height, stance and job choices with TNG Boxing start (35.569092, -97.664108). Uses David's existing appearance; no face/hair/skin editor yet. No city streaming or old block scene loaded. The generated screen becomes the first shared build scene; local compilation/testing and city integration remain required. Full instructions: `Assets/BoxingRPG/Career/CHARACTER_CREATION.md`.
