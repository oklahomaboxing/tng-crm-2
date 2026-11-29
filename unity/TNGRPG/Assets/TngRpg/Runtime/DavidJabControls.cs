using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif
namespace TngRpg.Preview
{
    // Animation review only. Punches have no damage or network side effects.
    [DisallowMultipleComponent]
    public sealed class DavidJabControls : MonoBehaviour
    {
        public Animator fighterAnimator;
        public float longestClipSeconds = 3f;
        bool busy, entered;
        float started;
        string currentState;
        void Update()
        {
            if (!fighterAnimator || !fighterAnimator.runtimeAnimatorController) return;
            if (busy)
            {
                var state = fighterAnimator.GetCurrentAnimatorStateInfo(0);
                if (state.IsName(currentState)) entered = true;
                if ((entered && state.IsName("Idle") && !fighterAnimator.IsInTransition(0)) || Time.time - started > Mathf.Max(5, longestClipSeconds * 2 + 2)) busy = false;
            }
#if ENABLE_INPUT_SYSTEM
            var k = Keyboard.current;
            if (k != null && k.digit1Key.wasPressedThisFrame) PlayHeadJab();
            else if (k != null && k.digit2Key.wasPressedThisFrame) PlayCross();
            else if (k != null && k.bKey.wasPressedThisFrame) PlayBodyJab();
#elif ENABLE_LEGACY_INPUT_MANAGER
            if (Input.GetKeyDown(KeyCode.Alpha1)) PlayHeadJab();
            else if (Input.GetKeyDown(KeyCode.Alpha2)) PlayCross();
            else if (Input.GetKeyDown(KeyCode.B)) PlayBodyJab();
#endif
        }
        public void PlayHeadJab() { Play("Head Jab"); }
        public void PlayCross() { Play("Cross"); }
        public void PlayBodyJab() { Play("Body Jab"); }
        void Play(string state)
        {
            if (busy || Time.timeScale <= 0 || !fighterAnimator || !fighterAnimator.isActiveAndEnabled || !fighterAnimator.runtimeAnimatorController) return;
            int hash = Animator.StringToHash("Base Layer." + state);
            if (!fighterAnimator.HasState(0, hash)) return;
            busy = true; entered = false; started = Time.time; currentState = state;
            fighterAnimator.CrossFadeInFixedTime(hash, .06f, 0, 0f);
        }
        static Rect ButtonRect(int index, int columns, float width)
        {
            return new Rect(12 + (index % columns) * (width + 12), 12 + (index / columns) * 72, width, 60);
        }
        void OnDisable() { busy = false; }
        void OnGUI()
        {
            var original = GUI.enabled;
            GUI.enabled = original && !busy && Time.timeScale > 0 && fighterAnimator && fighterAnimator.runtimeAnimatorController;
            bool hasCross = fighterAnimator && fighterAnimator.runtimeAnimatorController && fighterAnimator.HasState(0, Animator.StringToHash("Base Layer.Cross"));
            int count = hasCross ? 3 : 2;
            int columns = Screen.width < 600 ? 2 : count;
            float width = Mathf.Max(1, Mathf.Min(230, (Screen.width - 12 * (columns + 1)) / (float)columns));
            if (GUI.Button(ButtonRect(0, columns, width), "HEAD JAB · 1")) PlayHeadJab();
            if (hasCross)
            {
                if (GUI.Button(ButtonRect(1, columns, width), "CROSS · 2")) PlayCross();
                if (GUI.Button(ButtonRect(2, columns, width), "BODY JAB · B")) PlayBodyJab();
            }
            else if (GUI.Button(ButtonRect(1, columns, width), "BODY JAB · B")) PlayBodyJab();
            GUI.enabled = original;
        }
    }
}
