# Original TNG venue artwork

The starter venue is authored here with Blender 4.3.2 and original deterministic surface textures. It is a fictional TNG-themed interior, not a reconstruction of the real gym. The existing user-supplied TNG logo is reused for printed wall/canvas signage. No third-party gym/ring pack was copied. There is no claim of AAA or photorealistic game fidelity, a verified match to the blocked YouTube reference, or Unity AI generation.

- `generate_venue_textures.py`: NumPy/Pillow texture authoring; pass --output and --logo.
- `build_tng_venue.py`: Blender geometry/material/export/preview authoring; pass --output and --preview.
- Export: Assets/TngRpg/Venue/TNGBoxingVenue.fbx, 16 merged material groups and 22,308 authored vertices; ropes, corner pads, canvas, steps, training mats, bags, benches, signage and overhead details. Meters, with named gym/ring spawn empties.
- Preview rendered in Blender Cycles. Unity material, lighting, scene/camera and performance checks remain local.

To reproduce from the repository root:

```bash
python unity/TNGRPG/ArtSource/generate_venue_textures.py --output unity/TNGRPG/Assets/TngRpg/Venue/Textures --logo frontend/public/tng-ticket-logo.jpg
blender -b --python unity/TNGRPG/ArtSource/build_tng_venue.py -- --output unity/TNGRPG/Assets/TngRpg/Venue --preview /tmp/tng-venue-preview.png
```

Unity: import the complete Venue folder and TngVenueAssetSetup.cs under an Editor folder. Select the scene fighter, then Tools > TNG RPG > Place authored TNG gym and ring. The helper generates URP Lit (Standard fallback) materials, preserves existing generated material edits, remaps mesh slots and positions the selected fighter at GymSpawn. It does not add lights or new gameplay. Use your scene's directional/ambient lighting and the closer-camera package, then review foot placement, units, normal maps, collider needs and Web performance. The ring's TNG_RingSpawn is on its elevated canvas; do not use floor Y for arena entry.

Use BoxingRPG.World for additive scene doors and station events. Loading a clinic/store/arena does not create those scene contents or implement shops/training/fights. Save your authored scenes and enable them in Build Profiles. A new tested Web build is required before this geometry appears on TNGOS.
