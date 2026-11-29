using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace TngRpg.Preview
{
    // Self-contained local animation tester. No combat damage or network calls.
    [DisallowMultipleComponent]
    public sealed class DavidPunchControlsV2 : MonoBehaviour
    {
        public Animator fighterAnimator;
        public string idlePath = "Base Layer.Idle";
        public string headPath = "Base Layer.Head Jab";
        public string crossPath = "Base Layer.Cross";
        public string bodyPath = "Base Layer.Body Jab";
        public float longestClipSeconds = 3f;
        [SerializeField] string controlsVersion = "TNG punch controls v2";
        [SerializeField] string status = "Ready: 1 head jab, 2 cross, B body jab";
        bool busy, entered;
        float started;
        int requestedHash;

        void Update()
        {
            if (busy && fighterAnimator && fighterAnimator.isInitialized)
            {
                var state = fighterAnimator.GetCurrentAnimatorStateInfo(0);
                if (state.fullPathHash == requestedHash) entered = true;
                if (entered && state.fullPathHash == Animator.StringToHash(idlePath) && !fighterAnimator.IsInTransition(0))
                {
                    busy = false; status = "Ready: 1 head jab, 2 cross, B body jab";
                }
                else if (Time.time - started > Mathf.Max(5f, longestClipSeconds * 2 + 2))
                {
                    busy = false; status = "Animation did not return to idle. Check Animator transitions.";
                    Debug.LogWarning(status, this);
                }
            }
#if ENABLE_INPUT_SYSTEM
            var k = Keyboard.current;
            if (k == null) return;
            if (k.digit1Key.wasPressedThisFrame || k.numpad1Key.wasPressedThisFrame) PlayHeadJab();
            else if (k.digit2Key.wasPressedThisFrame || k.numpad2Key.wasPressedThisFrame) PlayCross();
            else if (k.bKey.wasPressedThisFrame) PlayBodyJab();
#elif ENABLE_LEGACY_INPUT_MANAGER
            if (Input.GetKeyDown(KeyCode.Alpha1) || Input.GetKeyDown(KeyCode.Keypad1)) PlayHeadJab();
            else if (Input.GetKeyDown(KeyCode.Alpha2) || Input.GetKeyDown(KeyCode.Keypad2)) PlayCross();
            else if (Input.GetKeyDown(KeyCode.B)) PlayBodyJab();
#endif
        }

        public void PlayHeadJab() { Play(headPath, "Head jab"); }
        public void PlayCross() { Play(crossPath, "Cross"); }
        public void PlayBodyJab() { Play(bodyPath, "Body jab"); }

        void Play(string path, string label)
        {
            if (busy || Time.timeScale <= 0) return;
            if (!fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.runtimeAnimatorController || !fighterAnimator.isInitialized)
            {
                status = "Animator is not ready. Check fighter and controller.";
                return;
            }
            int hash = Animator.StringToHash(path);
            if (!fighterAnimator.HasState(0, hash))
            {
                status = "Missing animation state: " + path;
                Debug.LogWarning(status, this);
                return;
            }
            busy = true; entered = false; started = Time.time; requestedHash = hash;
            status = "Playing: " + label;
            fighterAnimator.CrossFadeInFixedTime(hash, .06f, 0, 0f);
        }

        void OnDisable() { busy = false; }

        void OnGUI()
        {
            // Keep all actions visible; a missing state must report a fault, not hide Cross.
            int columns = Screen.width < 600 ? 2 : 3;
            float width = Mathf.Max(1, Mathf.Min(230, (Screen.width - 12 * (columns + 1)) / (float)columns));
            bool original = GUI.enabled;
            GUI.enabled = original && !busy && Time.timeScale > 0;
            if (GUI.Button(ButtonRect(0, columns, width), "HEAD JAB · 1")) PlayHeadJab();
            if (GUI.Button(ButtonRect(1, columns, width), "CROSS · 2")) PlayCross();
            if (GUI.Button(ButtonRect(2, columns, width), "BODY JAB · B")) PlayBodyJab();
            GUI.enabled = original;
            float y = columns == 2 ? 156 : 84;
            GUI.Label(new Rect(12, y, Mathf.Max(1, Screen.width - 24), 52), controlsVersion + " — " + status);
        }

        static Rect ButtonRect(int index, int columns, float width)
        {
            return new Rect(12 + (index % columns) * (width + 12), 12 + (index / columns) * 72, width, 60);
        }
    }
}
