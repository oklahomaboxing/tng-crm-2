# TNG character creator — first screen

## Start in Unity

1. Stop Play and open the scene containing your working fighter.
2. Import `TNG-Character-Creator.unitypackage` with Select All and wait for compilation.
3. Select **fighter 1** in the Hierarchy, not an FBX in Assets.
4. Choose **Tools > TNG Character Creator > Create starting screen with selected boxer**.
5. Press Play. Enter a name, change height, rotate the preview, choose stance and starter job, then Save Boxer.

Creates `Assets/TngCharacterCreatorGenerated/CharacterCreation.unity`. The generator copies the selected character, disables legacy scripts and physics on that copy, and creates one preview camera plus a scrollable Unity UI form with an editable name field. It saves and closes the previous scene, leaving its assets intact. It makes character creation the first shared Build Profiles scene while preserving the other build entries. Check any profile-specific scene list separately.

No new exterior blocks, Cesium dependencies, or token changes. Your original scene remains saved. David, textures and animation assets are reused from your project and are not distributed in this package.

## What works

- Name validation: 2–32 trimmed characters, Unicode allowed, control characters/angle brackets rejected.
- Preview rotation, and uniform body height adjustment from 165 to 200 cm.
- Saved orthodox/southpaw preference. This does not retarget animations or configure southpaw combat yet.
- Warehouse, cafe or courier background choice. This screen does not implement the corresponding shifts.
- Save/reload of an offline active fighter profile, and a new-draft action with a fresh identity. Old career data is never deleted. An old profile is no longer the active profile after saving another; a roster selector is future work.
- Desktop and portrait layouts; the form scrolls on smaller screens.

## Appearance limits

The supplied local David model remains the base appearance. Height is the only physical customization in this first version. There are no skin, face, hair or outfit editors yet. David uses shared texture atlases, so tinting the whole material would also tint clothing and skin incorrectly. Proper appearance editing needs modular meshes/material regions, compatible blend shapes or another licensed customizable character system.

## Starting location

All new profiles start at **TNG Boxing**, latitude **35.569092**, longitude **-97.664108**. The constants live in `CareerStartLocation`; saved profiles reference stable ID `tng-boxing`. This records the user's chosen location, not a guessed street height. The generator does not move the Cesium origin or warp the city character. City spawning still requires ground elevation, collision support and a safe arrival anchor at that location.

## Persistence and city integration

`FighterProfileStore` saves validated JSON under `TNG.CharacterCreator.Active.v1` in PlayerPrefs. This is offline browser/device storage, not a TNGOS account or secure server save. Existing career/prototype keys are untouched. CareerSaveKey(profile) supplies separate progression keys for future integration.

`CharacterCreator.careerScene` is intentionally empty. Continue saves nothing automatically and requires the current draft to have been saved. Until a compatible city scene is linked it reports that the profile is ready and remains on the creator screen. It does not load the old generated block neighborhood. A future career entry must read FighterProfileStore.Load(), apply the selected template/height, use the profile-specific career save key, and place the same fighter at the safe TNG Boxing arrival. The existing CareerGame component has not yet been changed to consume these profiles.

## Validation

**Tools > TNG Character Creator > Run profile checks** executes 12 assertions covering validation, Unicode, serialization, per-fighter save keys and the exact starting coordinates. Also callable in Unity batch mode as `-executeMethod BoxingRPG.Career.Editor.FighterProfileChecks.Run`.

Before a Web release, compile in Unity, run the checks, create the screen with David, test edits/rotation/height, save and reload, create a second profile, verify no earlier career deletion, and check portrait scrolling/native text entry on the target devices. Workspace verification covers syntax parsing and package readback; Unity compilation and runtime tests have not run here.
