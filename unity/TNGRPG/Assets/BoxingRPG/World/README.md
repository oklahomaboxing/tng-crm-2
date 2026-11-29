# BoxingRPG.World — overworld and enterable buildings

Three independent runtime scripts for Unity 6 / 6.3 LTS:

- `BuildingEntrance.cs`: exterior/interior BoxCollider trigger, prompt or automatic activation, stable door IDs and an arrival marker.
- `WorldLocationManager.cs`: persistent player rig, additive async scene transitions, unscaled fades, exact exterior position/rotation restoration, optional exterior unloading and unused-asset release.
- `InteractableStation.cs`: extensible proximity interaction base, nearest-station focus, optional wall/line-of-sight checks, cooldown and C# events for training, shopping and scheduling.

The module is source, not a compiled game. C# syntax parsing and source/package checks were run in the cloud. Unity Editor compilation and scene/playmode behavior still require the local acceptance checks below. These components do not grant XP, collect payment, implement a shop/drill/fight or change the deployed TNGOS player by themselves.

## Dependencies and installation

1. Stop Play. Import **BoxingRPG-World-System.unitypackage**, selecting all three scripts and its README.
2. The scripts use standard Unity **3D Physics** and **Unity UI (uGUI)**. URP projects normally already have both. The repository's Unity project manifest includes `com.unity.modules.physics` and `com.unity.ugui`; importing this source package does not replace your project's manifest.
3. Either the Input System (`ENABLE_INPUT_SYSTEM`) or legacy input (`ENABLE_LEGACY_INPUT_MANAGER`) supports E. With neither backend enabled, call a door/station's public `Interact()` from your own input/UI. The code does not force installation of the Input System.
4. Do not put the runtime files under an Editor folder. There are no TNG-specific movement, camera, Newtonsoft, AI, networking or paid-asset dependencies.

## Persistent rig

In your initial overworld scene create a **root** GameObject named `WorldSystems`; add `WorldLocationManager`.

- **Player Root**: assign the root of the complete player rig, including the controller, model and any child camera. Do not assign an environment root or just a model nested under a world hierarchy.
- **Persistent Companions**: add separate root objects that must survive, such as an independent camera rig or UI. Leave child objects out; their parent already persists them.
- Manager, player root and listed companions are moved to DontDestroyOnLoad. Interiors must NOT contain replacement players, managers, cameras or Audio Listeners.
- **Fade Seconds**: 0.22 by default. A full-screen black overlay is created automatically; no manual Canvas or EventSystem setup is needed for the fade.
- **Pause Game During Transition**: on by default. Unscaled fade/load logic keeps working while the game is paused. Original timeScale is restored, including if it was already zero.
- **Unload Exterior While Inside**: on by default for memory. On exit the exterior reloads and the exact saved player root position AND rotation are restored. If off, its environment roots are disabled while inside and restored on return.
- **Release Unused Assets**: releases assets after the old scene unloads. No forced synchronous GC is used.

The actor needs a supported trigger/collision setup: a CharacterController or a player Collider with an appropriate Rigidbody setup. For a transform-moved prototype, use a non-trigger CapsuleCollider plus a kinematic Rigidbody with gravity off; a production movement controller should handle physical collision correctly. Ensure the player/door layers interact in the Physics collision matrix.

## Scene list

Save and enable these example scenes under **File > Build Profiles > Scene List**:

- `Assets/Scenes/OklahomaCity.unity`
- `Assets/Scenes/BoxingGymInterior.unity`
- `Assets/Scenes/GearStoreInterior.unity`
- `Assets/Scenes/ArenaInterior.unity`
- `Assets/Scenes/ClinicInterior.unity`

Use full paths when names could be ambiguous. Paths are normalized with or without the .unity suffix and with either path separator; surrounding whitespace is trimmed. The exterior must also be saved and enabled so it can be reloaded safely. The door's scene string must match an enabled scene. Use additive scenes with normal shared 3D physics; this manager does not create isolated PhysicsScenes or use Addressables.

## Link an exterior gym door to its interior

### Exterior: OklahomaCity

Create `GymExteriorDoor` at the actual doorway; add `BuildingEntrance`. It requires/adds a BoxCollider and makes it a trigger. Size the trigger so the player can clearly enter and leave it.

| Inspector field | Example |
| --- | --- |
| Entrance Id | `okc-gym-front` |
| Building Type | BoxingGym |
| Direction | EnterInterior |
| Activation | PressToEnter (or AutomaticWalkIn) |
| Display Name | Boxing Gym |
| Interior Scene | `Assets/Scenes/BoxingGymInterior.unity` |
| Interior Entrance Id | `gym-inside` |
| Manager Override | Leave empty to use the persistent singleton |

The exterior arrival marker is not used to return the player. The manager captures the player's ACTUAL position/rotation immediately before entry, rather than substituting the door transform.

### Interior: BoxingGymInterior

Create `GymInteriorExit` beside the exit door, with `BuildingEntrance`. Create an empty `GymArrival` at the correct PLAYER-ROOT/feet height just beyond the trigger, facing into the room. Assign it as Arrival Point.

| Inspector field | Value |
| --- | --- |
| Entrance Id | `gym-inside` — matches the exterior's Interior Entrance Id |
| Building Type | BoxingGym |
| Direction | ExitToOverworld |
| Activation | PressToEnter or AutomaticWalkIn |
| Arrival Point | GymArrival |
| Interior Scene / Interior Entrance Id | Ignored on an exit; do not link the exit back manually |

IDs must be unique among matching enabled doors in a scene. Duplicate/missing interior exit IDs abort safely and return to the original exterior pose. Every arrival/return suppresses door interaction until the player has left any overlapping trigger bounds, preventing instant auto-enter/exit loops. Multiple player colliders are tracked independently.

Repeat the same pattern for other buildings:

| Building | Exterior ID | Interior scene | Interior exit ID |
| --- | --- | --- | --- |
| Gym | `okc-gym-front` | BoxingGymInterior | `gym-inside` |
| Gear store | `okc-store-front` | GearStoreInterior | `store-inside` |
| Arena | `okc-arena-front` | ArenaInterior | `arena-inside` |
| Clinic | `okc-clinic-front` | ClinicInterior | `clinic-inside` |

Start Play with the overworld (and optional bootstrap scene) open. The manager owns registered building scenes while visiting and unloads them on exit; do not use a building scene as your persistent systems scene. Unloaded scene objects (for example NPC positions or quest props) reset unless your game saves their state separately. Keep inventory/quest data in your persistent game state or server; this module does not implement that save system. One building visit is supported at a time. Exit before entering another building.

## Stations and events

Add `InteractableStation` to a bag, ring entrance, shop counter or coach. Set Station Id, Type, label and distance. An optional Interaction Point should be at a sensible visible spot (bag front, NPC chest or counter). A station does not need its own trigger collider.

| Type with Automatic action | Event |
| --- | --- |
| HeavyBag | TrainingDrillRequested |
| GearShopCounter | ShopRequested |
| SparringRing | FightSchedulingRequested |
| CoachNpc | FightSchedulingRequested |
| Custom | InteractionRequested only |

Action can override that mapping. Every successful interaction also raises `InteractionRequested`. These are C# events, so subscribe from your gameplay controller; they are intentionally not hardwired to menus or XP. Only the nearest available station reacts to E, and a focused door takes priority. E is ignored while typing in a selected uGUI/TMP input field. Derived station classes should call base.OnEnable/base.OnDisable when overriding lifecycle methods; call base.HandleInteraction if the base events should still fire. `Interact()` can be linked to a touch/UI Button; `TryInteract()` returns success for code callers.

Example event bridge (save as `GymEventBridge.cs` if you use it):

```csharp
using BoxingRPG.World;
using UnityEngine;

public sealed class GymEventBridge : MonoBehaviour
{
    [SerializeField] InteractableStation heavyBag;
    [SerializeField] InteractableStation shopCounter;
    [SerializeField] GameObject shopPanel;

    void OnEnable()
    {
        if (heavyBag) heavyBag.TrainingDrillRequested += BeginDrill;
        if (shopCounter) shopCounter.ShopRequested += OpenShop;
    }
    void OnDisable()
    {
        if (heavyBag) heavyBag.TrainingDrillRequested -= BeginDrill;
        if (shopCounter) shopCounter.ShopRequested -= OpenShop;
    }
    void BeginDrill(InteractableStation station, Transform player)
    {
        // Call your existing training controller here; never award client-proposed XP.
        Debug.Log("Training requested: " + station.StationId, player);
    }
    void OpenShop(InteractableStation station, Transform player)
    {
        if (shopPanel) shopPanel.SetActive(true);
    }
}
```

Use `FightSchedulingRequested` to open your actual matchmaking/scheduling UI or invoke your fight flow. The base station does not pretend to start a completed fight. Unsubscribe in OnDisable to avoid retaining unloaded interior objects.

## Custom movement / camera integration

Manager events: `TransitionStateChanged(bool)`, `LoadProgressChanged(float)`, `LocationChanged(string)` and `TransitionFailed(string)`. `TryGetExteriorReturnPose` exposes the saved pose to a later save-game adapter without persisting it automatically.

Normal delta-time-based movement stops during the default transition pause. If your custom controller uses unscaled input/UI, gate it on `IsTransitioning` or subscribe to TransitionStateChanged. For the earlier TNG bounded movement prototype, its local bounds origin must be reset after a teleport; otherwise it can clamp the fighter back to the old location. A proper overworld motor also needs wider/free movement bounds. The generic module cannot assume how a project's custom movement origin works. Re-snap any follow camera after LocationChanged. Keep separate persistent camera rigs assigned under Persistent Companions.

The exact return pose is runtime state for the current session, not a disk save, server position or real-world location. This module adds no outside streets, building models or medical functionality. Clinic is a location type only.

## Required local acceptance checks

C# syntax checks passed in the cloud; actual Unity compilation and playmode checks are pending because Unity Editor is unavailable here.

1. Import all three scripts. Resolve any missing standard Physics/UI package before Play.
2. Prompt door: E loads the correct interior additively with a smooth fade; manager/player/camera survive; only one player/audio listener remains.
3. Exit: exterior reloads, restores the exact original position AND rotation, then unloads the interior. Repeat from different positions/angles.
4. Automatic doors: walk in/out; no bouncing between scenes while standing inside the returned trigger. Test multiple colliders on the actor.
5. Missing scene, missing/duplicate destination ID and rapid repeated E: report a failure, preserve player pose and restore input, timeScale and fade; no softlock.
6. Disable/destroy the manager mid-load: a pending native load cannot be cancelled, so it is cleaned up when complete. Original scene/pose remain usable if not committed.
7. Retained-exterior option: roots stay disabled inside and regain their prior active flags on exit. Check that movement and follow-camera adapters re-center after warps.
8. Stations: nearest one fires once per press, cooldown works, door focus takes priority, UI callbacks are unsubscribed on unload, and optional wall checks block through-wall interaction.
9. Make a new Web build after the Editor tests; importing source alone does not update the live TNGOS player.
