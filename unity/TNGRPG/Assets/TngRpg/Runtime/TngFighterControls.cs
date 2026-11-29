using System;
using System.Collections.Generic;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace TngRpg.Preview
{
    [Serializable]
    public sealed class TngPunchBinding
    {
        public string label;
        public string statePath;
        public int key; // 1–6 numeric, 8 B, 9 C, 10 Q
        public float clipSeconds;
    }

    // Modular local animation controls. No combat damage or network side effects.
    [DisallowMultipleComponent]
    public sealed class TngFighterControls : MonoBehaviour
    {
        public Animator fighterAnimator;
        public string idlePath = "Base Layer.Idle";
        public List<TngPunchBinding> punches = new List<TngPunchBinding>();
        [SerializeField] string status = "Ready";
        bool busy, entered;
        float started, timeout;
        int requestedHash;

        void OnEnable() { busy = false; entered = false; status = "Ready"; }
        void OnDisable() { busy = false; entered = false; }

        void Update()
        {
            if (busy)
            {
                if (!fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.isInitialized)
                {
                    busy = false; status = "Fighter Animator is not ready.";
                }
                else
                {
                    var state = fighterAnimator.GetCurrentAnimatorStateInfo(0);
                    if (state.fullPathHash == requestedHash) entered = true;
                    if (entered && state.fullPathHash == Animator.StringToHash(idlePath) && !fighterAnimator.IsInTransition(0))
                    { busy = false; status = "Ready"; }
                    else if (Time.time - started > timeout)
                    {
                        busy = false; status = "Animation did not return to idle. Review Animator transitions.";
                        Debug.LogWarning(status, this);
                    }
                }
            }
            if (busy || punches == null) return;
            foreach (var punch in punches)
                if (punch != null && Pressed(punch.key)) { PlayMove(punch.key); break; }
        }

        public void PlayMove(int key)
        {
            if (busy || Time.timeScale <= 0 || punches == null) return;
            var punch = punches.Find(p => p != null && p.key == key);
            if (punch == null) { status = "Move is not configured."; return; }
            if (!fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.runtimeAnimatorController || !fighterAnimator.isInitialized)
            { status = "Fighter Animator is not ready."; return; }
            int hash = Animator.StringToHash(punch.statePath ?? "");
            if (!fighterAnimator.HasState(0, hash))
            {
                status = "Missing animation state: " + punch.statePath;
                Debug.LogWarning(status, this); return;
            }
            busy = true; entered = false; started = Time.time;
            timeout = Mathf.Max(5f, punch.clipSeconds * 2f + 2f); requestedHash = hash;
            status = "Playing: " + punch.label;
            fighterAnimator.CrossFadeInFixedTime(hash, .06f, 0, 0f);
        }

        static bool Pressed(int key)
        {
#if ENABLE_INPUT_SYSTEM
            var k = Keyboard.current;
            if (k == null) return false;
            switch (key)
            {
                case 1: return k.digit1Key.wasPressedThisFrame || k.numpad1Key.wasPressedThisFrame;
                case 2: return k.digit2Key.wasPressedThisFrame || k.numpad2Key.wasPressedThisFrame;
                case 3: return k.digit3Key.wasPressedThisFrame || k.numpad3Key.wasPressedThisFrame;
                case 4: return k.digit4Key.wasPressedThisFrame || k.numpad4Key.wasPressedThisFrame;
                case 5: return k.digit5Key.wasPressedThisFrame || k.numpad5Key.wasPressedThisFrame;
                case 6: return k.digit6Key.wasPressedThisFrame || k.numpad6Key.wasPressedThisFrame;
                case 8: return k.bKey.wasPressedThisFrame;
                case 9: return k.cKey.wasPressedThisFrame;
                case 10: return k.qKey.wasPressedThisFrame;
            }
#elif ENABLE_LEGACY_INPUT_MANAGER
            if (key >= 1 && key <= 6) return Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha0 + key)) || Input.GetKeyDown((KeyCode)((int)KeyCode.Keypad0 + key));
            if (key == 8) return Input.GetKeyDown(KeyCode.B);
            if (key == 9) return Input.GetKeyDown(KeyCode.C);
            if (key == 10) return Input.GetKeyDown(KeyCode.Q);
#endif
            return false;
        }

        void OnGUI()
        {
            if (punches == null) return;
            int columns = Screen.width < 650 ? 2 : 3;
            float width = Mathf.Max(1, Mathf.Min(220, (Screen.width - 12 * (columns + 1)) / (float)columns));
            bool original = GUI.enabled;
            GUI.enabled = original && !busy && Time.timeScale > 0;
            for (int i = 0; i < punches.Count; i++)
            {
                var punch = punches[i];
                if (punch == null) continue;
                var rect = new Rect(12 + (i % columns) * (width + 12), 12 + (i / columns) * 72, width, 60);
                string key = punch.key == 8 ? "B" : punch.key == 9 ? "C" : punch.key == 10 ? "Q" : punch.key.ToString();
                if (GUI.Button(rect, punch.label + " · " + key)) PlayMove(punch.key);
            }
            GUI.enabled = original;
            float y = 12 + ((punches.Count + columns - 1) / columns) * 72;
            GUI.Label(new Rect(12, y, Mathf.Max(1, Screen.width - 24), 52), "TNG modular punch controls — " + status);
        }
    }
}
