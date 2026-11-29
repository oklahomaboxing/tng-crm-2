# Movement and guard input milestone

This is a local Unity prototype step on the user's existing David character. It adds no opponent, arena mesh, collision, scoring, damage, networking or new generated assets. Unity Editor is not installed in the cloud, so compilation and gameplay must be checked on the user's Windows Unity 6.3 LTS Editor shown in screenshots.

## Install and configure

1. Stop Play and save your scene.
2. Assets > Import Package > Custom Package > TNG-Movement-And-Guard.unitypackage > Select All > Import.
3. Select fighter 1 in the Hierarchy > Tools > TNG RPG > Set up movement and guard.
4. Save and Play. Focus Game view to use arrow keys and Space. Existing punch keys and combos remain.
5. Verify all acceptance checks below before adding an opponent.

The tool keeps the model, materials, animations, camera and controller. It finds the controller's actual Idle state path, attaches one TngBoxerMovement component and disables Animator root motion. Re-running reuses the component and preserves your tuned speed/bounds. Scene changes are Undo-recorded. Included current combo-fix scripts resolve the earlier mixed-import compile error without changing model assets. No files are uploaded to a live service by this package.

## Controls and behavior

- Arrow keys: camera-relative horizontal movement, without turning the fighter away from the camera. Default speed 1.6 m/s.
- Diagonal movement is normalized. Bounds default to +/-2 m from the initial position in each camera-relative axis; original height is retained.
- Space or held Guard touch area: enter the existing idle stance, cancel any active punch/combination and suppress punches until released. Guard movement is 40% speed.
- Large directional touch areas support holding; input is polled directly from mouse/touches, with no added EventSystem or third-party UI dependency. Portrait controls are 64px, compact landscape controls 48px. Multitouch allows movement plus guard, subject to actual device verification.
- Guard releases on focus loss, pause or component disable; previously enabled known punch-tester components are restored. Components that were already disabled are not enabled by the guard logic.
- The movement component runs before the punch testers, so holding Space takes priority over pressing a punch key in the same frame.
- Show Touch Controls can be disabled in the Inspector for keyboard-only use. The property IsGuarding is available for future hit-resolution integration but currently does not implement incoming damage reduction.

Movement translates the character root while using the existing stance. It will slide until real boxing footwork clips are supplied. Guard also reuses the existing idle stance; it is not a new raised-glove animation and does not prove correct hand coverage. No Rigidbody/CharacterController collision is provided. Bounds are a prototype training area, not physical ring ropes.

## Acceptance checks in Unity

- No compile/Console errors; model materials and existing controller remain assigned.
- Up/down/left/right move in the expected camera-relative directions, retain height/rotation, stop on release, stay within the area and have equal straight/diagonal speed.
- Hold Space: punches do not fire, current animation is canceled to stance, and movement slows. Release: each configured individual punch and combo works again and returns to idle.
- Hold Guard and a directional touch area together; release one finger independently. Mouse hold/release works too.
- Lose focus, minimize, pause or disable/re-enable the component: no stuck movement/guard or unintended queued combo.
- Test portrait/landscape and ensure the movement areas do not obscure current punch buttons at the intended resolution; recommended Game view 1920x1080 at Fit/1x, not magnified 4x.
- Save outside Play mode, stop/restart Play and verify setup is retained. Original controller/model assets must not be modified by the setup.

Cloud validation covers package archive/source readback, stable included-script GUIDs and source review only. Runtime acceptance remains pending. If your scene already has a physics movement controller, do not stack this transform-based prototype on it; integrate those controllers explicitly first.

## First TNGOS integration milestone

After this local test, a first Web build can contain David and the playable training scene. A full fight is not required first. Add the Web build support module matching the **actual installed Editor version** (the screenshot reports Unity 6.3 LTS, not the earlier reported 6.6). Build the saved scene using File > Build Profiles > Web and test its output locally. Complete the existing project's approved graphic/prefab checks before using its source build helpers; they currently assume the earlier 6.6 setup and are not a shortcut around validation.

A deployed Unity build needs the complete Web output, not the FBX alone. To embed the build inside the existing React RPG and use its game-only authentication, also include and test the supplied TNG RPG API/host bridge. A locally generated standalone training scene does not automatically acquire those connections. Use the existing same-origin /rpg-unity/index.html integration and VITE_RPG_UNITY_URL only after verifying the build, assets, performance, loading and session handshake. The current live React RPG is unchanged by downloading this package.
