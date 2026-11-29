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
