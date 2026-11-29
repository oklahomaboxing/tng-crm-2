using System;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using TngRpg.Preview;

namespace TngRpg.Editor
{
    public static class TngMovementSetup
    {
        [MenuItem("Tools/TNG RPG/Set up movement and guard")]
        static void Setup()
        {
            if (EditorApplication.isPlaying)
            { EditorUtility.DisplayDialog("Stop Play first", "Stop Play, then select fighter 1 in the Hierarchy.", "OK"); return; }
            var fighter = Selection.activeGameObject;
            var animator = fighter ? fighter.GetComponentInChildren<Animator>() : null;
            var controller = animator ? animator.runtimeAnimatorController as AnimatorController : null;
            if (!fighter || !fighter.scene.IsValid() || !animator || !animator.avatar || !animator.avatar.isHuman || !controller || controller.layers.Length == 0)
            { EditorUtility.DisplayDialog("Select the fighter", "Select fighter 1 with its working Humanoid Avatar and Animator controller.", "OK"); return; }
            string idle;
            try
            {
                idle = FindStance(controller.layers[0].stateMachine, controller.layers[0].name);
                if (string.IsNullOrEmpty(idle)) throw new InvalidOperationException("No Idle stance state was found. Keep the working boxing controller assigned.");
            }
            catch (Exception e) { EditorUtility.DisplayDialog("Controller needs review", e.Message, "OK"); return; }
            Undo.IncrementCurrentGroup(); int group = Undo.GetCurrentGroup(); Undo.SetCurrentGroupName("Set up boxer movement and guard");
            var movement = fighter.GetComponent<TngBoxerMovement>();
            bool newComponent = !movement;
            if (newComponent) movement = Undo.AddComponent<TngBoxerMovement>(fighter);
            Undo.RecordObject(movement, "Configure boxer movement");
            movement.movementTarget = fighter.transform; movement.fighterAnimator = animator;
            movement.guardStancePath = idle; movement.viewCamera = Camera.main; movement.enabled = true;
            if (newComponent)
            {
                movement.moveSpeed = 1.6f; movement.guardSpeedMultiplier = .4f;
                movement.halfWidth = 2f; movement.halfDepth = 2f; movement.showTouchControls = true;
            }
            Undo.RecordObject(animator, "Use in-place movement"); animator.applyRootMotion = false;
            EditorUtility.SetDirty(movement); EditorUtility.SetDirty(animator);
            PrefabUtility.RecordPrefabInstancePropertyModifications(movement);
            PrefabUtility.RecordPrefabInstancePropertyModifications(animator);
            EditorSceneManager.MarkSceneDirty(fighter.scene); Undo.CollapseUndoOperations(group);
            Selection.activeGameObject = fighter;
            EditorUtility.DisplayDialog("Movement and guard ready", "Save, then Play. Arrow keys move; hold Space or the Guard touch area to hold the existing stance and stop punches. Release to punch again. This is a movement/input preview: footwork clips, opponents, collision and damage-blocking come later.", "OK");
        }

        static string FindStance(AnimatorStateMachine machine, string prefix)
        {
            string found = null;
            foreach (var child in machine.states)
            {
                if (child.state.name != "Idle") continue;
                if (found != null) throw new InvalidOperationException("Duplicate Idle states need review.");
                if (!(child.state.motion is AnimationClip)) throw new InvalidOperationException("Idle must reference the existing animation clip.");
                found = prefix + ".Idle";
            }
            foreach (var child in machine.stateMachines)
            {
                string nested = FindStance(child.stateMachine, prefix + "." + child.stateMachine.name);
                if (nested == null) continue;
                if (found != null) throw new InvalidOperationException("Duplicate Idle states need review.");
                found = nested;
            }
            return found;
        }
    }
}
