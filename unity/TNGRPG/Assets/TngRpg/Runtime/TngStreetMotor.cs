using System.Collections.Generic;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace TngRpg.Preview
{
    // Movement/guard preview with optional streamed-ground CharacterController walking; no combat hit protection.
    [DisallowMultipleComponent]
    [DefaultExecutionOrder(-100)]
    public sealed class TngStreetMotor : MonoBehaviour
    {
        public Transform movementTarget;
        public Animator fighterAnimator;
        public Camera viewCamera;
        public string guardStancePath = "Base Layer.Idle";
        public float moveSpeed = 1.6f;
        public float guardSpeedMultiplier = .4f;
        public float halfWidth = 2f;
        public float halfDepth = 2f;
        public bool showTouchControls = true;
        [Header("Optional grounded street walking")]
        public bool useGroundedWalking = true;
        public CharacterController groundController;
        public LayerMask groundLayers = ~0;
        public bool limitToTrainingArea = true;
        public float gravity = -20f;
        public float spawnProbeHeight = 3f;
        public float spawnProbeDepth = 60f;
        public float supportProbeDepth = 2f;
        [SerializeField] string groundStatus = "Waiting for street collision...";
        public bool IsWaitingForGround { get; private set; }
        public bool IsGuarding { get; private set; }
        readonly RaycastHit[] groundHits = new RaycastHit[64];
        bool groundedSpawnReady;
        float verticalSpeed;
        Vector3 origin, forward, right;
        bool focused = true;
        readonly List<Behaviour> pausedPunchControls = new List<Behaviour>();

        void Start() { ResetMovementArea(); }

        // Call after an additive-scene warp or a deliberate player teleport.
        public void ResetMovementArea()
        {
            SetGuard(false); groundedSpawnReady = false; verticalSpeed = 0;
            IsWaitingForGround = useGroundedWalking;
            if (!movementTarget) movementTarget = transform;
            origin = movementTarget.position;
            if (!viewCamera) viewCamera = Camera.main;
            forward = Vector3.ProjectOnPlane(viewCamera ? viewCamera.transform.forward : movementTarget.forward, Vector3.up);
            if (forward.sqrMagnitude < .001f) forward = Vector3.forward;
            forward.Normalize(); right = Vector3.Cross(Vector3.up, forward).normalized;
        }

        void Update()
        {
            if (!focused || Time.timeScale <= 0 || !movementTarget)
            { SetGuard(false); return; }
            Vector2 input = Vector2.zero;
            bool guard = false;
#if ENABLE_INPUT_SYSTEM
            var k = Keyboard.current;
            if (k != null)
            {
                input.x = (k.rightArrowKey.isPressed ? 1 : 0) - (k.leftArrowKey.isPressed ? 1 : 0);
                input.y = (k.upArrowKey.isPressed ? 1 : 0) - (k.downArrowKey.isPressed ? 1 : 0);
                guard = k.spaceKey.isPressed;
            }
#elif ENABLE_LEGACY_INPUT_MANAGER
            input.x = (Input.GetKey(KeyCode.RightArrow) ? 1 : 0) - (Input.GetKey(KeyCode.LeftArrow) ? 1 : 0);
            input.y = (Input.GetKey(KeyCode.UpArrow) ? 1 : 0) - (Input.GetKey(KeyCode.DownArrow) ? 1 : 0);
            guard = Input.GetKey(KeyCode.Space);
#endif
            if (showTouchControls)
            {
                input.x += (Held(RightRect()) ? 1 : 0) - (Held(LeftRect()) ? 1 : 0);
                input.y += (Held(ForwardRect()) ? 1 : 0) - (Held(BackRect()) ? 1 : 0);
                guard |= Held(GuardRect());
            }
            SetGuard(guard);
            input = Vector2.ClampMagnitude(input, 1);
            float speed = Mathf.Max(0, moveSpeed) * (IsGuarding ? Mathf.Clamp01(guardSpeedMultiplier) : 1);
            Vector3 delta = (right * input.x + forward * input.y) * speed * Mathf.Min(Time.deltaTime, .1f);
            Vector3 desired = movementTarget.position + delta;
            if (limitToTrainingArea)
            {
                Vector3 offset = desired - origin;
                float x = Mathf.Clamp(Vector3.Dot(offset, right), -Mathf.Abs(halfWidth), Mathf.Abs(halfWidth));
                float z = Mathf.Clamp(Vector3.Dot(offset, forward), -Mathf.Abs(halfDepth), Mathf.Abs(halfDepth));
                Vector3 bounded = origin + right * x + forward * z;
                delta = Vector3.ProjectOnPlane(bounded - movementTarget.position, Vector3.up);
            }
            if (useGroundedWalking) MoveOnStreet(delta);
            else
            {
                IsWaitingForGround = false;
                movementTarget.position += delta;
                Vector3 position = movementTarget.position; position.y = origin.y; movementTarget.position = position;
            }
        }

        void MoveOnStreet(Vector3 delta)
        {
            if (!groundController || groundController.transform != movementTarget || !groundController.enabled)
            {
                IsWaitingForGround = true; groundStatus = "Ground setup needs a Character Controller on the movement target."; return;
            }
            if (!groundedSpawnReady)
            {
                if (!Probe(movementTarget.position, Mathf.Max(.5f, spawnProbeHeight), Mathf.Max(1, spawnProbeDepth), out var hit))
                { WaitForStreet("Waiting for street collision to load..."); return; }
                float bottomOffset = groundController.center.y - groundController.height * .5f;
                Vector3 position = movementTarget.position; position.y = hit.point.y - bottomOffset + .02f;
                groundController.enabled = false;
                movementTarget.position = position; Physics.SyncTransforms();
                groundController.enabled = true; groundedSpawnReady = true;
            }
            // Never walk or accelerate gravity into a region whose streamed collider is absent.
            if (!Probe(movementTarget.position, .5f, Mathf.Max(.5f, supportProbeDepth), out _))
            { WaitForStreet("Street collision unavailable — movement paused."); return; }
            if (delta.sqrMagnitude > .000001f && !Probe(movementTarget.position + delta, .5f, Mathf.Max(.5f, supportProbeDepth), out _))
            { WaitForStreet("Waiting for the next street tile..."); return; }
            IsWaitingForGround = false; groundStatus = "Grounded street walking";
            if (groundController.isGrounded && verticalSpeed < 0) verticalSpeed = -2f;
            verticalSpeed = Mathf.Max(-30f, verticalSpeed + Mathf.Min(-1f, gravity) * Mathf.Min(Time.deltaTime, .1f));
            var flags = groundController.Move(delta + Vector3.up * verticalSpeed * Mathf.Min(Time.deltaTime, .1f));
            if ((flags & CollisionFlags.Below) != 0) verticalSpeed = -2f;
        }

        void WaitForStreet(string message)
        { IsWaitingForGround = true; verticalSpeed = 0; groundStatus = message; }

        bool Probe(Vector3 at, float rise, float depth, out RaycastHit best)
        {
            best = default;
            int count = Physics.RaycastNonAlloc(at + Vector3.up * rise, Vector3.down, groundHits, rise + depth, groundLayers, QueryTriggerInteraction.Ignore);
            if (count == groundHits.Length) return false;
            float nearest = float.PositiveInfinity;
            float minimumUp = Mathf.Cos(Mathf.Min(60f, groundController.slopeLimit) * Mathf.Deg2Rad);
            for (int i = 0; i < count; i++)
            {
                var hit = groundHits[i];
                if (!hit.collider || hit.transform == movementTarget || hit.transform.IsChildOf(movementTarget)) continue;
                if (hit.normal.y < minimumUp || hit.distance >= nearest) continue;
                best = hit; nearest = hit.distance;
            }
            return nearest < float.PositiveInfinity;
        }

        void SetGuard(bool held)
        {
            if (held == IsGuarding) return;
            if (held)
            {
                if (!fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.isInitialized || !fighterAnimator.runtimeAnimatorController) return;
                int hash = Animator.StringToHash(guardStancePath ?? "");
                if (!fighterAnimator.HasState(0, hash))
                { Debug.LogWarning("Guard stance state missing: " + guardStancePath, this); return; }
                IsGuarding = true;
                foreach (var component in fighterAnimator.GetComponents<MonoBehaviour>())
                {
                    if (!component || !component.enabled) continue;
                    string name = component.GetType().FullName;
                    if (name != "TngRpg.Preview.TngFighterControls" && name != "TngRpg.Preview.DavidComboControls" && name != "TngRpg.Preview.DavidPunchControlsV2" && name != "TngRpg.Preview.DavidJabControls" && name != "TngRpg.Preview.BoxingClipPreview") continue;
                    pausedPunchControls.Add(component); component.enabled = false;
                }
                fighterAnimator.CrossFadeInFixedTime(hash, .08f, 0, 0f);
            }
            else
            {
                IsGuarding = false;
                foreach (var component in pausedPunchControls) if (component) component.enabled = true;
                pausedPunchControls.Clear();
            }
        }

        void OnDisable() { SetGuard(false); }
        void OnApplicationFocus(bool value) { focused = value; if (!value) SetGuard(false); }
        void OnApplicationPause(bool value) { focused = !value; if (value) SetGuard(false); }

        static bool Held(Rect rect)
        {
#if ENABLE_INPUT_SYSTEM
            var screen = Touchscreen.current;
            if (screen != null)
                foreach (var touch in screen.touches)
                    if (touch.press.isPressed && rect.Contains(ToGui(touch.position.ReadValue()))) return true;
            var mouse = Mouse.current;
            return mouse != null && mouse.leftButton.isPressed && rect.Contains(ToGui(mouse.position.ReadValue()));
#elif ENABLE_LEGACY_INPUT_MANAGER
            for (int i = 0; i < Input.touchCount; i++)
            {
                var touch = Input.GetTouch(i);
                if (touch.phase != TouchPhase.Ended && touch.phase != TouchPhase.Canceled && rect.Contains(ToGui(touch.position))) return true;
            }
            return Input.GetMouseButton(0) && rect.Contains(ToGui(Input.mousePosition));
#else
            return false;
#endif
        }

        static Vector2 ToGui(Vector2 p) { return new Vector2(p.x, Screen.height - p.y); }
        static float Cell { get { return Screen.height < 540 ? 48 : 64; } }
        static Rect PadRect(int column, int row)
        {
            float c = Cell;
            return new Rect(12 + column * (c + 6), Screen.height - 12 - (3 - row) * (c + 6), c, c);
        }
        static Rect ForwardRect() { return PadRect(1, 0); }
        static Rect BackRect() { return PadRect(1, 2); }
        static Rect LeftRect() { return PadRect(0, 1); }
        static Rect RightRect() { return PadRect(2, 1); }
        static Rect GuardRect()
        {
            float width = Mathf.Max(72, Mathf.Min(160, Screen.width - 3 * (Cell + 6) - 36));
            return new Rect(Screen.width - 12 - width, Screen.height - 92, width, 80);
        }
        void OnGUI()
        {
            if (useGroundedWalking && IsWaitingForGround)
                GUI.Box(new Rect(Mathf.Max(12, Screen.width - 320), 12, Mathf.Min(308, Screen.width - 24), 56), groundStatus);
            if (!showTouchControls) return;
            var old = GUI.backgroundColor;
            GUI.backgroundColor = new Color(.7f, .08f, .15f);
            GUI.Box(ForwardRect(), "UP"); GUI.Box(BackRect(), "DOWN");
            GUI.Box(LeftRect(), "LEFT"); GUI.Box(RightRect(), "RIGHT");
            GUI.backgroundColor = IsGuarding ? Color.red : new Color(.7f, .08f, .15f);
            GUI.Box(GuardRect(), IsGuarding ? "GUARD HELD" : "HOLD GUARD\nSPACE");
            GUI.backgroundColor = old;
        }
    }
}
