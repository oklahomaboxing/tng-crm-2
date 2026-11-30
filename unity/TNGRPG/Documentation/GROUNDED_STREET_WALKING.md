# Grounded street walking repair

The user's Inspector confirms that the actor only had animation controls and the original TngBoxerMovement. There was no CharacterController/Rigidbody/solid player collider. The original movement intentionally fixed Y to its starting height, so adding a city mesh alone could not ground the boxer or block walls.

## Install

1. Stop Play, save the scene and import TNG-Grounded-Street-Walking.unitypackage with Select All (both runtime and Editor scripts).
2. Select fighter 1 in the Hierarchy.
3. Tools > TNG RPG > Set up grounded street walking.
4. Save, Play and wait for streamed street collision to load. Then test arrows and guard.

The setup measures the visible meter-scale boxer, adds/reuses one CharacterController and enables the existing movement script's optional grounded mode. It checks for an existing Rigidbody/solid collider and asks for review instead of stacking conflicting drivers. It preserves the animation controller, punches, materials and Cesium token. Camera remains your existing camera/follow rig. Setup expands the previous 2 m limits to a 20 m test area per axis; disable Limit To Training Area explicitly for later free roaming.

The Editor helper uses the verified Cesium 1.26.1 `createPhysicsMeshes` API via reflection, without a compile-time Cesium dependency. Only that boolean on active tilesets is touched; token fields are never read/logged/changed. If the property cannot be configured automatically, enable Create Physics Meshes on the active Google/Cesium 3D Tileset manually. Check Physics layer interactions if colliders are still ignored.

## Runtime behavior

- Grounded mode defaults OFF for backward compatibility. Existing gym/prototype scenes keep their fixed-height behavior unless you run setup or enable the option.
- Grounded mode uses CharacterController.Move, gravity, slope/step limits and self-filtered nonallocating downward ground probes. No second movement driver is created.
- At initial load, the actor waits for a walkable collider, then snaps its capsule bottom near that surface. It never assumes a fixed global street height or changes CesiumGeoreference altitude to make the actor fit.
- If current or upcoming street support is unavailable, movement/gravity pause rather than falling into an unloaded tile. Dense ray-query overflow is conservatively treated as unavailable support.
- Gravity follows steps and downward slopes within the configured support range. Jumps, large cliff drops, climb/swim behavior, NavMesh navigation and running animation clips are not implemented.
- Existing camera-relative arrows, touch holds, punches and guard remain. Root is not rotated away from the existing front camera. World up is Unity Y in the current local tangent frame; this is not a long-distance curved-Earth navigation motor.
- `ResetMovementArea()` re-centers movement bounds and re-checks ground. Call it from WorldLocationManager.LocationChanged (and re-snap the follow camera) after an additive scene teleport. Otherwise an old bounded origin can clamp the actor back to the previous area.

## Verification boundary

Cloud source checks use a C# syntax parser and package/source read-back. Unity Editor physics and live Cesium collision are not available here and must be tested locally. Cesium's official v1.26.1 Source/Runtime/Cesium3DTileset.cs was consulted to verify the property name and that setting it recreates the tileset.

Local checks: no compile errors; one CharacterController and one movement driver; feet settle to street without scaling the character; arrows/guard and all punches still work; walls/steps/slopes collide as expected; pause/focus loss work; collision load waits recover when tiles arrive; marker/bounds reset correctly after teleport; no falls through missing colliders. Do not treat streamed photogrammetry as guaranteed watertight game collision. Authored walkable/doorway collision proxies may still be needed for reliable streets and enterable buildings. The existing large-triangle warning comes from streamed geometry and is not solved by adding a player capsule.

This source repair does not update the already-hosted Web build. After local tests, rebuild Web and supply the new complete output. Keep Cesium/Google attribution and credentials correctly configured; do not upload tokens to chat.

## Independent repair when the original script did not update

The user received the installer dialog about missing updated Runtime/TngBoxerMovement.cs. `TNG-Street-Motor-Repair.unitypackage` avoids that in-place update dependency: import both new scripts with Select All, select fighter 1 and use the NEW **Tools > TNG RPG > Install street motor (repair)** menu. The older Set up grounded street walking menu remains separate and is not needed for this repair.

The installer adds/reuses TngStreetMotor, copies only known animator/camera/guard/speed/touch settings, disables TngBoxerMovement and configures one CharacterController plus the same ground-wait logic. It does not delete the old component, replace the animation controller, touch credentials or add a Rigidbody. Only one of the old movement and new street motor should be enabled. This new setup has no compile-time dependency on TngBoxerMovement's newer fields. A repeated repair reuses the same motor/controller.

C# syntax, absence of the stale direct component dependency and package source readback were checked. Unity Editor semantic compilation and runtime collision still require local testing. Undo can restore the scene setup; do not simply enable both movement drivers at once. Any new street/camera/map change requires a fresh tested Web build before publishing.
