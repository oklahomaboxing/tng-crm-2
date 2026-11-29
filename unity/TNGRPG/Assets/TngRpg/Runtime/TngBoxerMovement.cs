using System.Collections.Generic;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace TngRpg.Preview
{
    // Bounded movement/guard input prototype, not collision or combat hit protection.
    [DisallowMultipleComponent]
    [DefaultExecutionOrder(-100)]
    public sealed class TngBoxerMovement : MonoBehaviour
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
        public bool IsGuarding { get; private set; }
        Vector3 origin, forward, right;
        bool focused = true;
        readonly List<Behaviour> pausedPunchControls = new List<Behaviour>();

        void Start()
        {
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
            Vector3 desired = movementTarget.position + (right * input.x + forward * input.y) * speed * Time.deltaTime;
            Vector3 offset = desired - origin;
            // Bounds use the camera-relative axes and preserve the fighter's original height/heading.
            float x = Mathf.Clamp(Vector3.Dot(offset, right), -Mathf.Abs(halfWidth), Mathf.Abs(halfWidth));
            float z = Mathf.Clamp(Vector3.Dot(offset, forward), -Mathf.Abs(halfDepth), Mathf.Abs(halfDepth));
            movementTarget.position = origin + right * x + forward * z;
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
