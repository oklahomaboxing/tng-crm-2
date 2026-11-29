using System;
using System.Collections.Generic;
using UnityEngine;

namespace BoxingRPG.World
{
    public enum StationType { HeavyBag, SparringRing, GearShopCounter, CoachNpc, Custom }
    public enum StationAction { Automatic, TrainingDrill, OpenShop, ScheduleFight, Custom }

    /// <summary>Proximity interaction base; your training/shop/scheduling systems subscribe to events.</summary>
    [DisallowMultipleComponent]
    public class InteractableStation : MonoBehaviour
    {
        [Header("Station")]
        [SerializeField] string stationId = "heavy_bag";
        [SerializeField] StationType stationType = StationType.HeavyBag;
        [SerializeField] StationAction action = StationAction.Automatic;
        [SerializeField] string interactionLabel = "Train";
        [Header("Interaction")]
        [Min(.1f)] [SerializeField] float interactionDistance = 2f;
        [Min(0)] [SerializeField] float cooldownSeconds = .35f;
        [SerializeField] Transform interactionPoint;
        [Tooltip("Optional if WorldLocationManager already owns the player.")]
        [SerializeField] Transform playerOverride;
        [SerializeField] WorldLocationManager managerOverride;
        [SerializeField] bool drawDefaultPrompt = true;
        [Header("Optional wall/occlusion check")]
        [SerializeField] bool requireLineOfSight;
        [SerializeField] LayerMask obstacleLayers = ~0;
        [Min(0)] [SerializeField] float playerEyeHeight = 1.5f;

        public string StationId => stationId;
        public StationType Type => stationType;
        public string Prompt => "Press E to " + interactionLabel;
        public event Action<InteractableStation, Transform> InteractionRequested;
        public event Action<InteractableStation, Transform> TrainingDrillRequested;
        public event Action<InteractableStation, Transform> ShopRequested;
        public event Action<InteractableStation, Transform> FightSchedulingRequested;

        static readonly HashSet<InteractableStation> ActiveStations = new HashSet<InteractableStation>();
        static int focusFrame = -1;
        static Transform focusPlayer;
        static InteractableStation focusStation;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetFocus()
        { ActiveStations.Clear(); focusFrame = -1; focusPlayer = null; focusStation = null; }
        readonly RaycastHit[] hits = new RaycastHit[32];
        float nextUseTime;
        protected WorldLocationManager Manager => managerOverride ? managerOverride : WorldLocationManager.Instance;
        protected Transform Player => playerOverride ? playerOverride : Manager ? Manager.PlayerRoot : null;
        protected Vector3 InteractionPosition => interactionPoint ? interactionPoint.position : transform.position;

        protected virtual void OnEnable() { ActiveStations.Add(this); focusFrame = -1; }
        protected virtual void OnDisable() { ActiveStations.Remove(this); focusFrame = -1; }
        protected virtual void Update()
        {
            var player = Player;
            if (!player || (Manager && (Manager.IsTransitioning || Manager.FocusedDoor))) return;
            if (FindFocusedStation(player) == this && WorldLocationManager.InteractPressed()) TryInteract();
        }
        protected virtual bool CanInteract(Transform player)
        {
            if (!isActiveAndEnabled || !player || Time.unscaledTime < nextUseTime || (Manager && (!Manager.isActiveAndEnabled || Manager.IsTransitioning))) return false;
            if ((InteractionPosition - player.position).sqrMagnitude > interactionDistance * interactionDistance) return false;
            if (!requireLineOfSight) return true;
            Vector3 from = player.position + Vector3.up * playerEyeHeight;
            Vector3 delta = InteractionPosition - from;
            if (delta.sqrMagnitude < .001f) return true;
            int count = Physics.RaycastNonAlloc(from, delta.normalized, hits, delta.magnitude, obstacleLayers, QueryTriggerInteraction.Ignore);
            // Overflow is conservatively blocked rather than interacting through an unseen wall.
            if (count == hits.Length) return false;
            for (int i = 0; i < count; i++)
            {
                var hit = hits[i].transform;
                if (!hit || hit == player || hit.IsChildOf(player) || hit == transform || hit.IsChildOf(transform)) continue;
                return false;
            }
            return true;
        }
        public void Interact() { TryInteract(); } // Bindable to a touch/UI Button.
        public bool TryInteract()
        {
            var player = Player;
            if (!CanInteract(player) || (Manager && Manager.FocusedDoor)) return false;
            nextUseTime = Time.unscaledTime + Mathf.Max(0, cooldownSeconds);
            HandleInteraction(player);
            return true;
        }
        protected virtual void HandleInteraction(Transform player)
        {
            Dispatch(InteractionRequested, player);
            switch (ResolvedAction())
            {
                case StationAction.TrainingDrill: Dispatch(TrainingDrillRequested, player); break;
                case StationAction.OpenShop: Dispatch(ShopRequested, player); break;
                case StationAction.ScheduleFight: Dispatch(FightSchedulingRequested, player); break;
            }
        }
        StationAction ResolvedAction()
        {
            if (action != StationAction.Automatic) return action;
            switch (stationType)
            {
                case StationType.HeavyBag: return StationAction.TrainingDrill;
                case StationType.GearShopCounter: return StationAction.OpenShop;
                case StationType.SparringRing:
                case StationType.CoachNpc: return StationAction.ScheduleFight;
                default: return StationAction.Custom;
            }
        }
        void Dispatch(Action<InteractableStation, Transform> handlers, Transform player)
        {
            if (handlers == null) return;
            foreach (Action<InteractableStation, Transform> handler in handlers.GetInvocationList())
                try { handler(this, player); } catch (Exception e) { Debug.LogException(e, this); }
        }
        static InteractableStation FindFocusedStation(Transform player)
        {
            if (focusFrame == Time.frameCount && focusPlayer == player) return focusStation;
            InteractableStation best = null; float distance = float.PositiveInfinity;
            foreach (var station in ActiveStations)
            {
                if (!station || station.Player != player || !station.CanInteract(player)) continue;
                float candidate = (station.InteractionPosition - player.position).sqrMagnitude;
                if (candidate < distance) { distance = candidate; best = station; }
            }
            focusFrame = Time.frameCount; focusPlayer = player; focusStation = best;
            return best;
        }
        protected virtual void OnGUI()
        {
            var player = Player;
            if (!drawDefaultPrompt || !player || (Manager && (Manager.IsTransitioning || Manager.FocusedDoor))) return;
            if (FindFocusedStation(player) != this) return;
            GUI.Box(new Rect(Screen.width * .5f - 170, Screen.height - 90, 340, 48), Prompt);
        }
    }
}
