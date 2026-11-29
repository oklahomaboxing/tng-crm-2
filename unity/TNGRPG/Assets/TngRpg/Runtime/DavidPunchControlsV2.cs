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
        public string comboPath = "Base Layer.Jab Cross";
        public float longestClipSeconds = 3f;
        const string ControlsVersion = "TNG punch controls v3 · combo";
        const string ReadyStatus = "Ready: 1 jab, 2 cross, B body, C jab–cross";
        [SerializeField] string status = ReadyStatus;
        bool busy, entered, crossQueued;
        float started;
        int requestedHash;

        void Update()
        {
            if (busy && fighterAnimator && fighterAnimator.isInitialized)
            {
                var state = fighterAnimator.GetCurrentAnimatorStateInfo(0);
                if (state.fullPathHash == requestedHash) entered = true;
                bool atIdle = entered && state.fullPathHash == Animator.StringToHash(idlePath) && !fighterAnimator.IsInTransition(0);
                bool jabFinished = entered && state.fullPathHash == requestedHash && state.normalizedTime >= 1f;
                if (crossQueued && (jabFinished || atIdle))
                {
                    crossQueued = false;
                    if (ValidateState(crossPath)) BeginPunch(crossPath, "Jab–cross: cross");
                    else { busy = false; entered = false; }
                }
                else if (atIdle)
                {
                    busy = false; status = ReadyStatus;
                }
                else if (Time.time - started > Mathf.Max(5f, longestClipSeconds * 2 + 2))
                {
                    busy = false; crossQueued = false; status = "Animation did not return to idle. Check Animator transitions.";
                    Debug.LogWarning(status, this);
                }
            }
#if ENABLE_INPUT_SYSTEM
            var k = Keyboard.current;
            if (k == null) return;
            if (k.digit1Key.wasPressedThisFrame || k.numpad1Key.wasPressedThisFrame) PlayHeadJab();
            else if (k.digit2Key.wasPressedThisFrame || k.numpad2Key.wasPressedThisFrame) PlayCross();
            else if (k.bKey.wasPressedThisFrame) PlayBodyJab();
            else if (k.cKey.wasPressedThisFrame) PlayJabCross();
#elif ENABLE_LEGACY_INPUT_MANAGER
            if (Input.GetKeyDown(KeyCode.Alpha1) || Input.GetKeyDown(KeyCode.Keypad1)) PlayHeadJab();
            else if (Input.GetKeyDown(KeyCode.Alpha2) || Input.GetKeyDown(KeyCode.Keypad2)) PlayCross();
            else if (Input.GetKeyDown(KeyCode.B)) PlayBodyJab();
            else if (Input.GetKeyDown(KeyCode.C)) PlayJabCross();
#endif
        }

        public void PlayHeadJab() { Play(headPath, "Head jab"); }
        public void PlayCross() { Play(crossPath, "Cross"); }
        public void PlayBodyJab() { Play(bodyPath, "Body jab"); }

        public void PlayJabCross()
        {
            if (!CanAcceptInput()) return;
            if (!string.IsNullOrEmpty(comboPath) && fighterAnimator.HasState(0, Animator.StringToHash(comboPath)))
            {
                crossQueued = false;
                BeginPunch(comboPath, "Jab–cross combination");
                return;
            }
            if (!ValidateState(headPath) || !ValidateState(crossPath)) return;
            crossQueued = true;
            BeginPunch(headPath, "Jab–cross: jab");
        }

        bool CanAcceptInput()
        {
            if (busy || Time.timeScale <= 0) return false;
            if (!fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.runtimeAnimatorController || !fighterAnimator.isInitialized)
            {
                status = "Animator is not ready. Check fighter and controller.";
                return false;
            }
            return true;
        }

        bool ValidateState(string path)
        {
            if (!fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.runtimeAnimatorController || !fighterAnimator.isInitialized)
            {
                status = "Animator is not ready. Check fighter and controller.";
                return false;
            }
            if (!fighterAnimator.HasState(0, Animator.StringToHash(path)))
            {
                status = "Missing animation state: " + path;
                Debug.LogWarning(status, this);
                return false;
            }
            return true;
        }

        void Play(string path, string label)
        {
            if (!CanAcceptInput() || !ValidateState(path)) return;
            crossQueued = false;
            BeginPunch(path, label);
        }

        void BeginPunch(string path, string label)
        {
            busy = true; entered = false; started = Time.time; requestedHash = Animator.StringToHash(path);
            status = "Playing: " + label;
            fighterAnimator.CrossFadeInFixedTime(requestedHash, .06f, 0, 0f);
        }

        void OnEnable() { busy = false; entered = false; crossQueued = false; status = ReadyStatus; }
        void OnDisable() { busy = false; entered = false; crossQueued = false; }

        void OnGUI()
        {
            // Keep all actions visible; a missing state must report a fault, not hide Cross.
            int columns = Screen.width < 800 ? 2 : 4;
            float width = Mathf.Max(1, Mathf.Min(230, (Screen.width - 12 * (columns + 1)) / (float)columns));
            bool original = GUI.enabled;
            GUI.enabled = original && !busy && Time.timeScale > 0;
            if (GUI.Button(ButtonRect(0, columns, width), "HEAD JAB · 1")) PlayHeadJab();
            if (GUI.Button(ButtonRect(1, columns, width), "CROSS · 2")) PlayCross();
            if (GUI.Button(ButtonRect(2, columns, width), "BODY JAB · B")) PlayBodyJab();
            if (GUI.Button(ButtonRect(3, columns, width), "JAB–CROSS · C")) PlayJabCross();
            GUI.enabled = original;
            float y = columns == 2 ? 156 : 84;
            GUI.Label(new Rect(12, y, Mathf.Max(1, Screen.width - 24), 52), ControlsVersion + " — " + status);
        }

        static Rect ButtonRect(int index, int columns, float width)
        {
            return new Rect(12 + (index % columns) * (width + 12), 12 + (index / columns) * 72, width, 60);
        }
    }
}
