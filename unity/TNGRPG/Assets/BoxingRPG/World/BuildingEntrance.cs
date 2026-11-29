using System.Collections.Generic;
using UnityEngine;

namespace BoxingRPG.World
{
    public enum BuildingType { BoxingGym, GearStore, Arena, Clinic }
    public enum DoorDirection { EnterInterior, ExitToOverworld }
    public enum DoorActivation { PressToEnter, AutomaticWalkIn }

    /// <summary>A door's trigger and prompt. Loading and return poses belong to the manager.</summary>
    [DisallowMultipleComponent]
    [RequireComponent(typeof(BoxCollider))]
    public sealed class BuildingEntrance : MonoBehaviour
    {
        [Header("Door identity")]
        [SerializeField] string entranceId = "gym-front";
        [SerializeField] BuildingType buildingType = BuildingType.BoxingGym;
        [SerializeField] DoorDirection direction = DoorDirection.EnterInterior;
        [SerializeField] DoorActivation activation = DoorActivation.PressToEnter;
        [SerializeField] string displayName = "Boxing Gym";

        [Header("Exterior door destination")]
        [Tooltip("Scene name or full Assets/...unity path enabled in Build Profiles.")]
        [SerializeField] string interiorScene = "BoxingGymInterior";
        [Tooltip("Entrance ID on the interior EXIT door where the player should arrive.")]
        [SerializeField] string interiorEntranceId = "gym-inside";

        [Header("Arrival / integration")]
        [Tooltip("Foot-level player-root pose. Prefer a point just beyond the trigger.")]
        [SerializeField] Transform arrivalPoint;
        [SerializeField] WorldLocationManager managerOverride;
        [SerializeField] bool drawDefaultPrompt = true;

        readonly HashSet<Collider> occupants = new HashSet<Collider>();
        BoxCollider trigger;
        bool suppressedUntilExit;
        bool automaticAttempted;

        public string EntranceId => (entranceId ?? string.Empty).Trim();
        public BuildingType Type => buildingType;
        public DoorDirection Direction => direction;
        public string InteriorScene => (interiorScene ?? string.Empty).Trim();
        public string InteriorEntranceId => (interiorEntranceId ?? string.Empty).Trim();
        public Transform ArrivalPoint => arrivalPoint ? arrivalPoint : transform;
        public WorldLocationManager Manager => managerOverride ? managerOverride : WorldLocationManager.Instance;
        public string Prompt => direction == DoorDirection.ExitToOverworld
            ? "Press E to Exit" : "Press E to Enter " + displayName;

        void Reset() { GetComponent<BoxCollider>().isTrigger = true; }
        void Awake() { trigger = GetComponent<BoxCollider>(); trigger.isTrigger = true; }
        void OnValidate()
        {
            var box = GetComponent<BoxCollider>();
            if (box) box.isTrigger = true;
        }

        void OnTriggerEnter(Collider other) { Track(other); }
        void OnTriggerStay(Collider other) { Track(other); }
        void Track(Collider other)
        {
            var manager = Manager;
            if (!manager || !manager.IsPlayerCollider(other)) return;
            occupants.Add(other);
            manager.RegisterDoorCandidate(this);
            if (activation != DoorActivation.AutomaticWalkIn || automaticAttempted || suppressedUntilExit || manager.IsTransitioning) return;
            automaticAttempted = true; // A failed auto-load must not retry every physics frame.
            RequestTransition();
        }
        void OnTriggerExit(Collider other)
        {
            occupants.Remove(other);
            if (occupants.Count != 0) return;
            automaticAttempted = false;
            if (Manager) Manager.UnregisterDoorCandidate(this);
        }
        void FixedUpdate()
        {
            occupants.RemoveWhere(c => !c || !c.enabled || !c.gameObject.activeInHierarchy);
            // A conservative bounds test covers multiple body colliders and teleports.
            // A returned player may be INSIDE the exterior trigger: do not auto-enter again.
            if (suppressedUntilExit && Manager && !Manager.PlayerOverlapsBounds(trigger.bounds))
            {
                suppressedUntilExit = false; automaticAttempted = false;
            }
            if (occupants.Count == 0 && Manager) Manager.UnregisterDoorCandidate(this);
        }
        void Update()
        {
            var manager = Manager;
            if (!manager || manager.IsTransitioning || manager.FocusedDoor != this) return;
            if (WorldLocationManager.InteractPressed()) RequestTransition();
        }
        public bool CanOfferInteraction(WorldLocationManager manager)
        {
            return isActiveAndEnabled && trigger && trigger.enabled && manager && !manager.IsTransitioning
                && manager.isActiveAndEnabled && !suppressedUntilExit && occupants.Count > 0;
        }
        public void Interact() { RequestTransition(); } // UI/touch Button entry point.
        public bool RequestTransition()
        {
            var manager = Manager;
            if (!manager || !CanOfferInteraction(manager)) return false;
            return direction == DoorDirection.EnterInterior
                ? manager.TryEnterBuilding(this) : manager.TryExitBuilding(this);
        }
        public void SuppressUntilPlayerLeaves()
        {
            suppressedUntilExit = true; automaticAttempted = true;
        }
        void OnDisable()
        {
            if (Manager) Manager.UnregisterDoorCandidate(this);
            occupants.Clear(); automaticAttempted = false;
        }
        void OnGUI()
        {
            var manager = Manager;
            if (!drawDefaultPrompt || !manager || manager.IsTransitioning || manager.FocusedDoor != this) return;
            GUI.Box(new Rect(Screen.width * .5f - 170, Screen.height - 90, 340, 48), Prompt);
        }
    }
}
