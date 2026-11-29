using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace TngRpg.Preview
{
    // Local animation review only. No API calls, combat damage or rewards.
    [DisallowMultipleComponent]
    public sealed class BoxingClipPreview : MonoBehaviour
    {
        public Animator fighterAnimator;
        public float clipSeconds = 2f;
        bool busy;
        bool enteredClip;
        float requestedAt;
        static readonly int PreviewTrigger = Animator.StringToHash("PreviewBoxing");

        void Update()
        {
            if (!fighterAnimator || !fighterAnimator.runtimeAnimatorController) return;
            if (busy)
            {
                var state = fighterAnimator.GetCurrentAnimatorStateInfo(0);
                if (state.IsName("Boxing Preview")) enteredClip = true;
                if ((enteredClip && state.IsName("Idle") && !fighterAnimator.IsInTransition(0)) ||
                    Time.time - requestedAt > Mathf.Max(clipSeconds * 2f + 2f, 5f))
                    busy = false;
            }
            bool pressed = false;
#if ENABLE_INPUT_SYSTEM
            var keyboard = Keyboard.current;
            pressed = keyboard != null && (keyboard.digit1Key.wasPressedThisFrame || keyboard.jKey.wasPressedThisFrame);
#elif ENABLE_LEGACY_INPUT_MANAGER
            pressed = Input.GetKeyDown(KeyCode.Alpha1) || Input.GetKeyDown(KeyCode.J);
#endif
            if (pressed) PlayClip();
        }

        public void PlayClip()
        {
            if (busy || Time.timeScale <= 0 || !fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.runtimeAnimatorController) return;
            busy = true;
            enteredClip = false;
            requestedAt = Time.time;
            fighterAnimator.ResetTrigger(PreviewTrigger);
            fighterAnimator.SetTrigger(PreviewTrigger);
        }

        void OnDisable()
        {
            busy = false;
            if (fighterAnimator && fighterAnimator.runtimeAnimatorController) fighterAnimator.ResetTrigger(PreviewTrigger);
        }

        void OnGUI()
        {
            float width = Mathf.Min(340f, Screen.width - 24f);
            var oldEnabled = GUI.enabled;
            GUI.enabled = oldEnabled && !busy && Time.timeScale > 0 && fighterAnimator && fighterAnimator.runtimeAnimatorController;
            if (GUI.Button(new Rect(12, Screen.height - 78, width, 62), busy ? "PLAYING BOXING CLIP" : "TEST BOXING CLIP · 1 / J")) PlayClip();
            GUI.enabled = oldEnabled;
        }
    }
}
