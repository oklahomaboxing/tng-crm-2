# TNG RPG: Earned Not Given — career reboot

Status: implementation brief; not a completed or deployed game. Keep the existing live RPG intact while building a separate Unity career scene set.

## Player experience

Start outside TNG Boxing in a fictionalized Oklahoma City neighborhood. The player controls the same boxer on foot, discovers gyms and opportunities, works paid shifts, buys necessities and gear, trains, rests, and earns a first sanctioned amateur bout. Progress should show improvements in living conditions, equipment, relationships, and access to opportunities as well as boxing rank.

The game combines direct character control with RPG decisions. Entering a building changes the available activities and presentation without replacing the career or creating another fighter. A press conference is a playable activity with movement and dialogue, not simply a static menu. Boxing uses direct movement, guard and punches with stamina, hit detection and opponent behavior. Career choices and skill development support that action.

## First playable chapter

1. Spawn outside TNG Boxing; tutorial covers walk, run, camera, interaction and map.
2. Meet the coach; receive a training goal and discover a nearby starter job.
3. Complete a short playable shift; receive fictional game money and advance game time.
4. Return to the gym, complete a bag drill and sparring introduction, then rest.
5. Qualify for a first amateur match through training and coach approval.
6. Enter the ring, complete the bout, save the outcome and return to the neighborhood.
7. Present the next goal and a tangible improvement to the fighter's circumstances.

Optional street encounters are distinct from sanctioned bouts. They never count as sanctioned wins or ranking progress. Provide a walk-away choice and consequences for injury, missed work or reputation; avoid making street fights the optimal advancement strategy.

## Context and controls

| Context | Player actions | Camera and interface |
| --- | --- | --- |
| Neighborhood | Walk/run, discover locations, talk, enter doors | Third-person follow/orbit; minimap and objective |
| Gym | Move between stations, talk to coach, start drills | Follow camera; nearby interaction prompts |
| Training | Direct drill controls with scoring | Station-specific framing and drill HUD |
| Fight | Footwork, punches, guard, defense | Ring camera; round, stamina and health HUD |
| Job | Move and complete shift tasks | Task camera/HUD; time and objectives |
| Press conference | Walk to assigned position, interact, choose responses | Follow camera plus dialogue framing |
| Shop/home | Browse gear, manage expenses, rest | Contextual panels; suppress gameplay input while open |

Use keyboard/mouse and touch controls. Exactly one active gameplay input context and camera owner at a time. Clear held input on transition, focus loss, pause and panel close. Lock interactions while scenes load.

## Modular implementation

- Persistent player rig: David model, Animator, one movement owner, camera rig and input router. Preserve working animation assets; do not stack legacy movement components.
- Career state: versioned fighter identity, skills, cash, game clock, fatigue, employment, living situation, relationships, objectives and separate sanctioned/unsanctioned encounter histories.
- Activity coordinator: explicit explore, dialogue, work, train, fight, conference and transition states; reject invalid concurrent activities.
- Location definitions: stable IDs, exterior entrances, interior scene, arrival anchors, map markers and allowed activities. Reuse BoxingRPG.World additive transitions after integration testing.
- Activity definitions: data-driven prerequisites, duration, costs, outcomes and repeat limits. Runtime components emit intents; they do not directly grant currency or rank.
- Career service: owns validation and atomic rewards. For TNGOS hosting, reuse RPG-only authentication and server commands; never trust a browser-supplied reward, wallet balance or fight result.
- Persistence: save successful activity outcomes and checkpoint location, not only transient transforms. Resume into a safe supported spawn. Version save data and test migrations.
- Progression: amateur eligibility and competition rules remain separate from professional progression. Official records require the appropriate bout type; employment and dialogue cannot directly grant official wins.

## World and presentation

Build a small authored walkable district with reliable ground, sidewalks and collision first. Cesium/Google tiles may provide an optional background, but core gameplay must not depend on streaming photogrammetry for every doorstep or floor. Maintain required provider attribution when those assets are used. Do not claim an exact match to the reference video until it can be inspected.

Reuse David and existing punch animations as assets. Build new bootstrap, neighborhood, gym, job and bout scenes alongside the existing scene. Existing uploaded Web build remains a separate practice demo until a new build is compiled and tested.

## Acceptance gate for the first chapter

- A fresh career can complete the seven-step loop with keyboard and touch.
- One fighter retains inventory, cash, fatigue and goals across all scene transitions.
- Doors return to the correct exterior position without automatic re-entry loops.
- Movement cannot pass through authored walls or fall through unloaded terrain.
- Cameras and HUDs switch correctly; dialogue and loading cannot also trigger punches.
- Work/training/bout results are awarded once; reload and repeated requests cannot duplicate rewards.
- Walking away from a street encounter remains viable; it cannot alter sanctioned records.
- Saves resume correctly after quitting inside a building or after a completed activity.
- Unity compiles without errors, the chapter runs locally, and the Web build passes browser and mobile checks before deployment.

## Later chapters

Additional jobs and housing, multiple gyms and coaches, rivalries, promoters, press conferences, regional amateur competition, eventual professional progression, sponsorship and larger venues. Expand only after the first chapter works end to end.

## Character creation milestone and confirmed start

User confirmed the start at **TNG Boxing, latitude 35.569092, longitude -97.664108**. Character creation is now the first source milestone: `Assets/BoxingRPG/Career/CHARACTER_CREATION.md` covers setup. The dedicated package uses the locally selected model for preview, supports name/height/stance/job profile choices and offline save, and makes its scene the shared build entry. Full face/hair/skin customization requires suitable assets; it is not implemented. City travel remains unlinked until a safe grounded arrival is implemented. No claim of deployment, Unity runtime validation or migration of existing web careers is made.
