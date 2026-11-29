using System;
using System.Collections.Generic;
using TngRpg.Preview;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TngRpg.Editor
{
    public static class DavidControlsRepair
    {
        struct StateInfo
        {
            public string Path;
            public AnimationClip Clip;
        }

        [MenuItem("Tools/TNG RPG/Repair fighter punch controls")]
        static void Repair()
        {
            if (EditorApplication.isPlaying)
            {
                EditorUtility.DisplayDialog("Stop Play first", "Stop Play mode, select fighter 1 and run this repair again.", "OK"); return;
            }
            var fighter = Selection.activeGameObject;
            var animator = fighter ? fighter.GetComponentInChildren<Animator>() : null;
            var controller = animator ? animator.runtimeAnimatorController as AnimatorController : null;
            if (!fighter || !fighter.scene.IsValid() || !animator || !controller || controller.layers.Length == 0)
            {
                EditorUtility.DisplayDialog("Select the scene fighter", "Select fighter 1 in the Hierarchy. Its Animator must have the existing jab/cross/body controller assigned.", "OK"); return;
            }
            if (!animator.avatar || !animator.avatar.isValid || !animator.avatar.isHuman)
            {
                EditorUtility.DisplayDialog("Humanoid Avatar required", "The fighter needs its valid Humanoid Avatar. The repair will not change the model import settings.", "OK"); return;
            }
            var states = new Dictionary<string, StateInfo>();
            try { ReadStates(controller.layers[0].stateMachine, controller.layers[0].name, states); }
            catch (Exception e) { EditorUtility.DisplayDialog("Controller needs review", e.Message, "OK"); return; }
            foreach (var name in new[] { "Idle", "Head Jab", "Cross", "Body Jab" })
            {
                if (!states.ContainsKey(name) || !states[name].Clip || !states[name].Clip.humanMotion)
                {
                    EditorUtility.DisplayDialog("Controller needs review", "Missing valid Humanoid clip for state: " + name + ". Keep the DavidJabCrossBody controller assigned. No changes were made.", "OK"); return;
                }
            }
            Undo.IncrementCurrentGroup();
            int group = Undo.GetCurrentGroup();
            Undo.SetCurrentGroupName("Repair fighter punch controls");
            // No dependency on previous script imports: disable only our two known older testers.
            foreach (var behaviour in animator.GetComponents<MonoBehaviour>())
            {
                if (!behaviour) continue;
                var name = behaviour.GetType().FullName;
                if (name == "TngRpg.Preview.DavidJabControls" || name == "TngRpg.Preview.BoxingClipPreview")
                {
                    Undo.RecordObject(behaviour, "Disable older punch tester"); behaviour.enabled = false;
                    EditorUtility.SetDirty(behaviour); PrefabUtility.RecordPrefabInstancePropertyModifications(behaviour);
                }
            }
            var controls = animator.GetComponent<DavidPunchControlsV2>();
            if (!controls) controls = Undo.AddComponent<DavidPunchControlsV2>(animator.gameObject);
            Undo.RecordObject(controls, "Configure repaired punch controls");
            controls.fighterAnimator = animator;
            controls.idlePath = states["Idle"].Path;
            controls.headPath = states["Head Jab"].Path;
            controls.crossPath = states["Cross"].Path;
            controls.bodyPath = states["Body Jab"].Path;
            controls.longestClipSeconds = Mathf.Max(states["Head Jab"].Clip.length, states["Cross"].Clip.length, states["Body Jab"].Clip.length);
            controls.enabled = true;
            Undo.RecordObject(animator, "Configure animation playback");
            animator.applyRootMotion = false; animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            EditorUtility.SetDirty(animator); EditorUtility.SetDirty(controls);
            PrefabUtility.RecordPrefabInstancePropertyModifications(animator);
            PrefabUtility.RecordPrefabInstancePropertyModifications(controls);
            EditorSceneManager.MarkSceneDirty(fighter.scene);
            Undo.CollapseUndoOperations(group);
            EditorUtility.DisplayDialog("Punch controls repaired", "The existing controller, clips and materials were kept. Save, then Play. You should see HEAD JAB, CROSS and BODY JAB plus the v2 status line. Try the Cross button or 2 (top row or keypad).", "OK");
        }

        static void ReadStates(AnimatorStateMachine machine, string prefix, Dictionary<string, StateInfo> result)
        {
            foreach (var child in machine.states)
            {
                string name = child.state.name;
                if (name != "Idle" && name != "Head Jab" && name != "Cross" && name != "Body Jab") continue;
                if (result.ContainsKey(name)) throw new InvalidOperationException("Duplicate state name: " + name + ". Resolve ambiguity before repair.");
                result.Add(name, new StateInfo { Path = prefix + "." + name, Clip = child.state.motion as AnimationClip });
            }
            foreach (var child in machine.stateMachines) ReadStates(child.stateMachine, prefix + "." + child.stateMachine.name, result);
        }
    }
}
