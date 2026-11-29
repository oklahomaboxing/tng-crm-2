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
