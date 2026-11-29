using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.EventSystems;
using UnityEngine.UI;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace BoxingRPG.World
{
    /// <summary>Single-player, one-building-deep additive travel with exact exterior returns.</summary>
    [DefaultExecutionOrder(-500)]
    [DisallowMultipleComponent]
    public sealed class WorldLocationManager : MonoBehaviour
    {
        public static WorldLocationManager Instance { get; private set; }
        [Header("Persistent player rig")]
        [SerializeField] Transform playerRoot;
        [Tooltip("Separate root objects such as a camera rig. Do not put environment roots here.")]
        [SerializeField] GameObject[] persistentCompanions = Array.Empty<GameObject>();
        [Header("Transitions")]
        [Min(0)] [SerializeField] float fadeSeconds = .22f;
        [SerializeField] bool pauseGameDuringTransition = true;
        [SerializeField] bool unloadExteriorWhileInside = true;
        [SerializeField] bool releaseUnusedAssets = true;

        public Transform PlayerRoot => playerRoot;
        public bool IsTransitioning => context != null;
        public bool IsInsideBuilding => exteriorReturn != null;
        public event Action<bool> TransitionStateChanged;
        public event Action<float> LoadProgressChanged;
        public event Action<string> LocationChanged;
        public event Action<string> TransitionFailed;

        sealed class RootState { public GameObject Root; public bool Active; }
        sealed class ReturnPose
        {
            public string SceneKey;
            public string DoorId;
            public Vector3 Position;
            public Quaternion Rotation;
            public List<RootState> KeptRoots;
        }
        sealed class Transition
        {
            public Scene Source;
            public Scene Target;
            public string TargetKey;
            public Vector3 OriginalPosition;
            public Quaternion OriginalRotation;
            public float PreviousTimeScale;
            public bool Paused, Committed, RolledBack, Ended, Cancelled, TargetWasLoaded;
            public AsyncOperation PendingLoad;
            public List<RootState> RestoredExteriorRoots;
        }
        readonly List<Collider> boundsColliders = new List<Collider>();
        readonly HashSet<BuildingEntrance> doorCandidates = new HashSet<BuildingEntrance>();
        ReturnPose exteriorReturn;
        Scene interiorScene;
        Transition context;
        Coroutine running;
        CanvasGroup fade;

        void Awake()
        {
            if (Instance && Instance != this) { Destroy(gameObject); return; }
            if (transform.parent)
            { Debug.LogError("WorldLocationManager must be on a root GameObject.", this); enabled = false; return; }
            Instance = this;
            DontDestroyOnLoad(gameObject);
            if (playerRoot && !PersistRoot(playerRoot.gameObject)) return;
            foreach (var companion in persistentCompanions)
                if (companion && !PersistRoot(companion)) return;
            CreateFade();
        }
        bool PersistRoot(GameObject root)
        {
            if (root.transform.parent)
            {
                Debug.LogError("Assign persistent ROOT objects only; never persist an entire environment accidentally: " + root.name, this);
                enabled = false; return false;
            }
            DontDestroyOnLoad(root); return true;
        }
        public bool BindPlayer(Transform root)
        {
            if (IsTransitioning || !root || root.parent) return false;
            playerRoot = root; boundsColliders.Clear(); return PersistRoot(root.gameObject);
        }
        void CreateFade()
        {
            var root = new GameObject("World transition fade", typeof(RectTransform), typeof(Canvas), typeof(CanvasGroup), typeof(GraphicRaycaster));
            root.transform.SetParent(transform, false);
            var canvas = root.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay; canvas.sortingOrder = 32767;
            fade = root.GetComponent<CanvasGroup>(); fade.alpha = 0; fade.blocksRaycasts = false;
            var panel = new GameObject("Black", typeof(RectTransform), typeof(Image));
            panel.transform.SetParent(root.transform, false);
            var rect = panel.GetComponent<RectTransform>(); rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one;
            rect.offsetMin = Vector2.zero; rect.offsetMax = Vector2.zero;
            panel.GetComponent<Image>().color = Color.black;
            root.SetActive(false);
        }
        public bool IsPlayerCollider(Collider other)
        { return playerRoot && other && (other.transform == playerRoot || other.transform.IsChildOf(playerRoot)); }
        public bool PlayerOverlapsBounds(Bounds bounds)
        {
            if (!playerRoot) return false;
            boundsColliders.Clear();
            playerRoot.GetComponentsInChildren(false, boundsColliders);
            foreach (var collider in boundsColliders)
                if (collider.enabled && collider.gameObject.activeInHierarchy && bounds.Intersects(collider.bounds)) return true;
            return false;
        }
        internal void RegisterDoorCandidate(BuildingEntrance door) { if (door) doorCandidates.Add(door); }
        internal void UnregisterDoorCandidate(BuildingEntrance door) { doorCandidates.Remove(door); }
        public BuildingEntrance FocusedDoor
        {
            get
            {
                if (!isActiveAndEnabled || !playerRoot || IsTransitioning) return null;
                BuildingEntrance nearest = null; float best = float.PositiveInfinity;
                foreach (var door in doorCandidates)
                {
                    if (!door || !door.CanOfferInteraction(this)) continue;
                    float distance = (door.transform.position - playerRoot.position).sqrMagnitude;
                    if (distance < best) { best = distance; nearest = door; }
                }
                return nearest;
            }
        }
        public static bool InteractPressed()
        {
            bool pressed;
#if ENABLE_INPUT_SYSTEM
            pressed = Keyboard.current != null && Keyboard.current.eKey.wasPressedThisFrame;
#elif ENABLE_LEGACY_INPUT_MANAGER
            pressed = Input.GetKeyDown(KeyCode.E);
#else
            pressed = false;
#endif
            if (!pressed) return false;
            var events = EventSystem.current;
            var selected = events ? events.currentSelectedGameObject : null;
            // Do not enter doors or start drills while E is typed into a UI text field.
            return !selected || (!selected.GetComponent<InputField>() && !selected.GetComponent("TMP_InputField"));
        }
        public bool TryGetExteriorReturnPose(out Vector3 position, out Quaternion rotation)
        {
            position = exteriorReturn != null ? exteriorReturn.Position : default;
            rotation = exteriorReturn != null ? exteriorReturn.Rotation : Quaternion.identity;
            return exteriorReturn != null;
        }
        public bool TryEnterBuilding(BuildingEntrance door)
        {
            if (!Ready() || !door || door.Direction != DoorDirection.EnterInterior) return false;
            if (exteriorReturn != null) return Reject("Exit the current building before entering another.");
            var source = door.gameObject.scene;
            if (!source.IsValid() || !source.isLoaded) return Reject("The exterior door must belong to a loaded world scene.");
            if (string.IsNullOrWhiteSpace(door.EntranceId) || string.IsNullOrWhiteSpace(door.InteriorEntranceId)) return Reject("Set both door IDs in the Inspector.");
            string interiorKey = NormalizeKey(door.InteriorScene);
            if (!Application.CanStreamedLevelBeLoaded(interiorKey)) return Reject("Interior scene is not enabled in Build Profiles: " + door.InteriorScene);
            if (!Application.CanStreamedLevelBeLoaded(SceneKey(source))) return Reject("Save and enable the exterior scene in Build Profiles before entering a building.");
            if (Matches(source, interiorKey)) return Reject("Interior and exterior must be different scenes.");
            var saved = new ReturnPose { SceneKey = SceneKey(source), DoorId = door.EntranceId, Position = playerRoot.position, Rotation = playerRoot.rotation };
            var transition = Begin(source, interiorKey);
            if (context != transition || !isActiveAndEnabled) return false;
            running = StartCoroutine(EnterRoutine(transition, saved, door.InteriorEntranceId));
            return true;
        }
        public bool TryExitBuilding(BuildingEntrance door)
        {
            if (!Ready() || !door || door.Direction != DoorDirection.ExitToOverworld) return false;
            if (exteriorReturn == null || !interiorScene.IsValid() || door.gameObject.scene != interiorScene) return Reject("This is not an exit from the current interior.");
            if (!Application.CanStreamedLevelBeLoaded(exteriorReturn.SceneKey)) return Reject("Exterior scene is missing from Build Profiles: " + exteriorReturn.SceneKey);
            var transition = Begin(interiorScene, exteriorReturn.SceneKey);
            if (context != transition || !isActiveAndEnabled) return false;
            running = StartCoroutine(ExitRoutine(transition, exteriorReturn));
            return true;
        }
        bool Ready()
        {
            if (!isActiveAndEnabled || IsTransitioning) return false;
            if (!playerRoot || !fade) return Reject("Assign the persistent player root and enable the world manager first.");
            return true;
        }
        Transition Begin(Scene source, string targetKey)
        {
            var t = new Transition { Source = source, TargetKey = targetKey, OriginalPosition = playerRoot.position,
                OriginalRotation = playerRoot.rotation, PreviousTimeScale = Time.timeScale, Paused = pauseGameDuringTransition };
            context = t;
            if (t.Paused) Time.timeScale = 0;
            fade.gameObject.SetActive(true); fade.blocksRaycasts = true;
            Notify(TransitionStateChanged, true);
            return t;
        }
        IEnumerator EnterRoutine(Transition t, ReturnPose saved, string destinationId)
        {
            try
            {
                yield return FadeTo(1);
                if (!BeginLoad(t)) { yield return Abort(t, "Could not start loading " + t.TargetKey); yield break; }
                yield return WaitForLoad(t);
                if (t.Cancelled) yield break;
                t.Target = FindScene(t.TargetKey);
                var destination = FindDoor(t.Target, destinationId, DoorDirection.ExitToOverworld);
                if (!destination) { yield return Abort(t, "Interior needs exactly one enabled EXIT door with Entrance ID: " + destinationId); yield break; }
                if (!SetActive(t.Target) || !Teleport(destination.ArrivalPoint.position, destination.ArrivalPoint.rotation))
                { yield return Abort(t, "Could not place the player in the interior."); yield break; }
                SuppressDoors(t.Target);
                exteriorReturn = saved; interiorScene = t.Target; t.Committed = true;
                if (unloadExteriorWhileInside)
                {
                    var unload = Unload(t.Source);
                    if (unload != null) yield return unload;
                    if (t.Source.IsValid() && t.Source.isLoaded) saved.KeptRoots = HideRoots(t.Source);
                }
                else saved.KeptRoots = HideRoots(t.Source);
                if (releaseUnusedAssets) yield return Resources.UnloadUnusedAssets();
                Notify(LocationChanged, t.Target.name);
                yield return FadeTo(0);
            }
            finally { End(t); }
        }
        IEnumerator ExitRoutine(Transition t, ReturnPose saved)
        {
            try
            {
                yield return FadeTo(1);
                if (!BeginLoad(t)) { yield return Abort(t, "Could not reload the exterior."); yield break; }
                yield return WaitForLoad(t);
                if (t.Cancelled) yield break;
                t.Target = FindScene(t.TargetKey);
                t.RestoredExteriorRoots = saved.KeptRoots;
                RestoreRoots(saved.KeptRoots);
                if (!SetActive(t.Target) || !Teleport(saved.Position, saved.Rotation))
                { yield return Abort(t, "Could not restore the exact exterior pose."); yield break; }
                SuppressDoors(t.Target);
                if (!FindDoor(t.Target, saved.DoorId, DoorDirection.EnterInterior))
                    Debug.LogWarning("Returned to the exact exterior pose, but the saved exterior door ID is missing or duplicated: " + saved.DoorId, this);
                exteriorReturn = null; interiorScene = default; t.Committed = true;
                var unload = Unload(t.Source);
                if (unload != null) yield return unload;
                if (t.Source.IsValid() && t.Source.isLoaded) HideRoots(t.Source);
                if (releaseUnusedAssets) yield return Resources.UnloadUnusedAssets();
                Notify(LocationChanged, t.Target.name);
                yield return FadeTo(0);
            }
            finally { End(t); }
        }
        bool BeginLoad(Transition t)
        {
            t.Target = FindScene(t.TargetKey); t.TargetWasLoaded = t.Target.IsValid() && t.Target.isLoaded;
            if (t.TargetWasLoaded) return true;
            try { t.PendingLoad = SceneManager.LoadSceneAsync(t.TargetKey, LoadSceneMode.Additive); }
            catch (Exception e) { Debug.LogException(e, this); return false; }
            if (t.PendingLoad == null) return false;
            t.PendingLoad.completed += _ =>
            {
                // Unity cannot cancel a native scene load. Clean it up if the manager was disabled mid-load.
                if (t.Cancelled && !t.Committed && !t.TargetWasLoaded)
                {
                    var abandoned = FindScene(t.TargetKey);
                    if (abandoned.IsValid() && abandoned.isLoaded) { HideRoots(abandoned); Unload(abandoned); }
                }
            };
            return true;
        }
        IEnumerator WaitForLoad(Transition t)
        {
            while (t.PendingLoad != null && !t.PendingLoad.isDone)
            { Notify(LoadProgressChanged, Mathf.Clamp01(t.PendingLoad.progress / .9f)); yield return null; }
            Notify(LoadProgressChanged, 1f);
        }
        IEnumerator FadeTo(float target)
        {
            if (!fade) yield break;
            float from = fade.alpha, elapsed = 0, duration = Mathf.Max(0, fadeSeconds);
            while (elapsed < duration && fade)
            {
                elapsed += Time.unscaledDeltaTime;
                fade.alpha = Mathf.Lerp(from, target, Mathf.SmoothStep(0, 1, Mathf.Clamp01(elapsed / duration)));
                yield return null;
            }
            if (fade) fade.alpha = target;
        }
        IEnumerator Abort(Transition t, string reason)
        {
            Reject(reason); Rollback(t); yield return FadeTo(0);
        }
        void Rollback(Transition t)
        {
            if (t.Committed || t.RolledBack) return;
            t.RolledBack = true;
            if (t.RestoredExteriorRoots != null) foreach (var state in t.RestoredExteriorRoots) if (state.Root) state.Root.SetActive(false);
            SetActive(t.Source); Teleport(t.OriginalPosition, t.OriginalRotation); SuppressDoors(t.Source);
            if (!t.TargetWasLoaded && t.Target.IsValid() && t.Target.isLoaded) { HideRoots(t.Target); Unload(t.Target); }
        }
        void End(Transition t)
        {
            if (t.Ended) return;
            t.Ended = true;
            if (!t.Committed) Rollback(t);
            if (t.Paused) Time.timeScale = t.PreviousTimeScale;
            if (fade) { fade.alpha = 0; fade.blocksRaycasts = false; fade.gameObject.SetActive(false); }
            if (context == t) { context = null; running = null; Notify(TransitionStateChanged, false); }
        }
        void OnDisable()
        {
            var t = context;
            if (t == null) return;
            t.Cancelled = true;
            if (running != null) StopCoroutine(running);
            End(t);
        }
        void OnDestroy() { if (Instance == this) Instance = null; }
        bool Teleport(Vector3 position, Quaternion rotation)
        {
            if (!playerRoot) return false;
            var controllers = playerRoot.GetComponentsInChildren<CharacterController>(true);
            var enabledStates = new bool[controllers.Length];
            for (int i = 0; i < controllers.Length; i++) if (controllers[i]) enabledStates[i] = controllers[i].enabled;
            try
            {
                for (int i = 0; i < controllers.Length; i++) if (controllers[i]) controllers[i].enabled = false;
                playerRoot.SetPositionAndRotation(position, rotation);
                foreach (var body in playerRoot.GetComponentsInChildren<Rigidbody>(true))
                {
                    if (body.isKinematic) continue;
#if UNITY_6000_0_OR_NEWER
                    body.linearVelocity = Vector3.zero;
#else
                    body.velocity = Vector3.zero;
#endif
                    body.angularVelocity = Vector3.zero;
                }
                Physics.SyncTransforms(); return true;
            }
            catch (Exception e) { Debug.LogException(e, this); return false; }
            finally
            {
                for (int i = 0; i < controllers.Length; i++) if (controllers[i]) controllers[i].enabled = enabledStates[i];
            }
        }
        static BuildingEntrance FindDoor(Scene scene, string id, DoorDirection direction)
        {
            if (!scene.IsValid() || !scene.isLoaded) return null;
            BuildingEntrance found = null;
            foreach (var root in scene.GetRootGameObjects())
                foreach (var door in root.GetComponentsInChildren<BuildingEntrance>(true))
                {
                    if (!door.isActiveAndEnabled || door.EntranceId != id || door.Direction != direction) continue;
                    if (found) return null;
                    found = door;
                }
            return found;
        }
        static void SuppressDoors(Scene scene)
        {
            if (!scene.IsValid() || !scene.isLoaded) return;
            foreach (var root in scene.GetRootGameObjects())
                foreach (var door in root.GetComponentsInChildren<BuildingEntrance>(true)) door.SuppressUntilPlayerLeaves();
        }
        static List<RootState> HideRoots(Scene scene)
        {
            var saved = new List<RootState>();
            foreach (var root in scene.GetRootGameObjects()) { saved.Add(new RootState { Root = root, Active = root.activeSelf }); root.SetActive(false); }
            return saved;
        }
        static void RestoreRoots(List<RootState> states)
        { if (states != null) foreach (var state in states) if (state.Root) state.Root.SetActive(state.Active); }
        static string NormalizeKey(string key)
        {
            key = (key ?? string.Empty).Trim().Replace('\\', '/');
            return key.EndsWith(".unity", StringComparison.OrdinalIgnoreCase) ? key.Substring(0, key.Length - 6) : key;
        }
        static bool Matches(Scene scene, string key)
        {
            key = NormalizeKey(key);
            return string.Equals(NormalizeKey(scene.name), key, StringComparison.OrdinalIgnoreCase)
                || string.Equals(NormalizeKey(scene.path), key, StringComparison.OrdinalIgnoreCase);
        }
        static string SceneKey(Scene scene) => NormalizeKey(string.IsNullOrEmpty(scene.path) ? scene.name : scene.path);
        static Scene FindScene(string key)
        {
            for (int i = 0; i < SceneManager.sceneCount; i++) { var scene = SceneManager.GetSceneAt(i); if (Matches(scene, key)) return scene; }
            return default;
        }
        static bool SetActive(Scene scene)
        {
            if (!scene.IsValid() || !scene.isLoaded) return false;
            try { return SceneManager.SetActiveScene(scene); } catch (Exception e) { Debug.LogException(e); return false; }
        }
        static AsyncOperation Unload(Scene scene)
        {
            if (!scene.IsValid() || !scene.isLoaded) return null;
            try { return SceneManager.UnloadSceneAsync(scene); } catch (Exception e) { Debug.LogException(e); return null; }
        }
        bool Reject(string reason)
        { Debug.LogWarning(reason, this); Notify(TransitionFailed, reason); return false; }
        void Notify<T>(Action<T> handlers, T value)
        {
            if (handlers == null) return;
            foreach (Action<T> handler in handlers.GetInvocationList())
                try { handler(value); } catch (Exception e) { Debug.LogException(e, this); }
        }
    }
}
