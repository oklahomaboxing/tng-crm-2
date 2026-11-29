using System;
using System.Collections.Generic;
using System.Linq;
using TngRpg.Preview;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace TngRpg.Editor
{
    public sealed class TngFighterMoveSetup : EditorWindow
    {
        enum Move { LeadHook3, RearHook4, LeadUppercut5, RearUppercut6, HeadJab1, Cross2, BodyJabB, JabCrossC, JabCrossJabCrossQ }
        static readonly string[] StateNames = { "Lead Hook", "Rear Hook", "Lead Uppercut", "Rear Uppercut", "Head Jab", "Cross", "Body Jab", "Jab Cross", "1-2-1-2" };
        static readonly int[] Keys = { 3, 4, 5, 6, 1, 2, 8, 9, 10 };
        GameObject fighter;
        Object moveFile;
        Move move;
        struct StateRef { public AnimatorState State; public string Path; }

        [MenuItem("Tools/TNG RPG/Add David hook (3)")]
        static void Hook()
        {
            var w = GetWindow<TngFighterMoveSetup>("TNG fighter move");
            w.fighter = Selection.activeGameObject; w.move = Move.LeadHook3;
        }
        [MenuItem("Tools/TNG RPG/Add 1-2-1-2 combo")]
        static void QuadCombo()
        {
            var w = GetWindow<TngFighterMoveSetup>("TNG fighter move");
            w.fighter = Selection.activeGameObject; w.move = Move.JabCrossJabCrossQ;
        }
        [MenuItem("Tools/TNG RPG/Add or update fighter move")]
        static void Open() { Hook(); }

        void OnGUI()
        {
            EditorGUILayout.HelpBox("Adds a move to a copy of your current controller. Existing punches, combos, materials and original controller are kept. Animation preview only; no hit damage.", MessageType.Info);
            fighter = (GameObject)EditorGUILayout.ObjectField("Scene fighter", fighter, typeof(GameObject), true);
            move = (Move)EditorGUILayout.EnumPopup("Move", move);
            moveFile = EditorGUILayout.ObjectField("Animation FBX", moveFile, typeof(GameObject), false);
            using (new EditorGUI.DisabledScope(EditorApplication.isPlaying || !fighter || !moveFile))
                if (GUILayout.Button("Connect move"))
                    try { Connect(); }
                    catch (Exception e) { Debug.LogException(e); EditorUtility.DisplayDialog("Move setup needs review", e.Message, "OK"); }
        }

        static Dictionary<string, StateRef> States(AnimatorController controller)
        {
            var result = new Dictionary<string, StateRef>();
            Read(controller.layers[0].stateMachine, controller.layers[0].name, result);
            return result;
        }
        static void Read(AnimatorStateMachine machine, string prefix, Dictionary<string, StateRef> result)
        {
            foreach (var child in machine.states)
            {
                string name = child.state.name;
                if (name != "Idle" && !StateNames.Contains(name)) continue;
                if (result.ContainsKey(name)) throw new InvalidOperationException("Duplicate state name: " + name);
                result.Add(name, new StateRef { State = child.state, Path = prefix + "." + name });
            }
            foreach (var child in machine.stateMachines) Read(child.stateMachine, prefix + "." + child.stateMachine.name, result);
        }

        void Connect()
        {
            var a = fighter.GetComponentInChildren<Animator>();
            var original = a ? a.runtimeAnimatorController as AnimatorController : null;
            if (!fighter.scene.IsValid() || !a || !a.avatar || !a.avatar.isValid || !a.avatar.isHuman || !original || original.layers.Length == 0)
                throw new InvalidOperationException("Select fighter 1 in the scene with its valid Humanoid Avatar and working Animator controller.");
            var existing = States(original);
            foreach (string required in new[] { "Idle", "Head Jab", "Cross", "Body Jab" })
                if (!existing.ContainsKey(required)) throw new InvalidOperationException("Missing existing state: " + required + ". Keep the working controller assigned.");
            foreach (var entry in existing.Values)
            {
                var clip = entry.State.motion as AnimationClip;
                if (!clip || !clip.humanMotion) throw new InvalidOperationException("Existing moves must be valid Humanoid clips: " + entry.Path);
            }
            string path = AssetDatabase.GetAssetPath(moveFile);
            var importer = AssetImporter.GetAtPath(path) as ModelImporter;
            if (importer == null || !path.StartsWith("Assets/", StringComparison.Ordinal) || !path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Choose the newly imported animation FBX under Assets.");
            if (path == AssetDatabase.GetAssetPath(a.avatar) || existing.Values.Any(e => AssetDatabase.GetAssetPath(e.State.motion) == path))
                throw new InvalidOperationException("Choose a separate animation FBX so the model and working moves are not reimported or changed.");
            string originalPath = AssetDatabase.GetAssetPath(original);
            if (string.IsNullOrEmpty(originalPath) || !originalPath.StartsWith("Assets/", StringComparison.Ordinal))
                throw new InvalidOperationException("The working controller must be saved under Assets.");
            if (!EditorUtility.DisplayDialog("Add " + StateNames[(int)move] + "?", "This retargets the selected new FBX and adds the move to a copy of your controller. Existing controller and materials remain available.", "Connect", "Cancel")) return;
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CopyFromOther; importer.sourceAvatar = a.avatar;
            importer.importAnimation = true; importer.SaveAndReimport();
            var clips = importer.clipAnimations;
            if (clips.Length == 0) clips = importer.defaultClipAnimations;
            foreach (var clip in clips)
            {
                clip.loopTime = false; clip.loopPose = false;
                clip.lockRootRotation = true; clip.lockRootHeightY = true; clip.lockRootPositionXZ = true;
            }
            importer.clipAnimations = clips; importer.SaveAndReimport();
            var imported = AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
            if (imported.Length != 1 || !imported[0].humanMotion || imported[0].length <= 0)
                throw new InvalidOperationException("Expected one valid Humanoid clip. Check the new FBX Rig/Animation tabs.");
            const string folder = "Assets/TngRpgGenerated";
            if (!AssetDatabase.IsValidFolder(folder)) AssetDatabase.CreateFolder("Assets", "TngRpgGenerated");
            string newPath = AssetDatabase.GenerateUniqueAssetPath(folder + "/TngFighterMoves.controller");
            if (!AssetDatabase.CopyAsset(originalPath, newPath)) throw new InvalidOperationException("Could not copy the current controller.");
            var controller = AssetDatabase.LoadAssetAtPath<AnimatorController>(newPath);
            if (!controller) throw new InvalidOperationException("Copied controller could not be loaded.");
            var states = States(controller);
            string name = StateNames[(int)move];
            AnimatorState state;
            if (states.ContainsKey(name)) state = states[name].State;
            else
            {
                state = controller.layers[0].stateMachine.AddState(name);
                var back = state.AddTransition(states["Idle"].State);
                back.hasExitTime = true; back.exitTime = 1; back.hasFixedDuration = true; back.duration = .1f;
            }
            state.motion = imported[0]; EditorUtility.SetDirty(state); EditorUtility.SetDirty(controller);
            states = States(controller);
            Undo.IncrementCurrentGroup(); int group = Undo.GetCurrentGroup(); Undo.SetCurrentGroupName("Connect TNG fighter move");
            foreach (var old in a.GetComponents<MonoBehaviour>())
            {
                if (!old) continue;
                string type = old.GetType().FullName;
                if (type != "TngRpg.Preview.BoxingClipPreview" && type != "TngRpg.Preview.DavidJabControls" && type != "TngRpg.Preview.DavidPunchControlsV2" && type != "TngRpg.Preview.DavidComboControls") continue;
                Undo.RecordObject(old, "Disable older tester"); old.enabled = false;
                EditorUtility.SetDirty(old); PrefabUtility.RecordPrefabInstancePropertyModifications(old);
            }
            var controls = a.GetComponent<TngFighterControls>();
            if (!controls) controls = Undo.AddComponent<TngFighterControls>(a.gameObject);
            Undo.RecordObject(controls, "Configure move bindings");
            controls.fighterAnimator = a; controls.idlePath = states["Idle"].Path;
            controls.punches = new List<TngPunchBinding>();
            for (int i = 0; i < StateNames.Length; i++)
            {
                if (!states.ContainsKey(StateNames[i])) continue;
                var entry = states[StateNames[i]];
                var clip = entry.State.motion as AnimationClip;
                controls.punches.Add(new TngPunchBinding { key = Keys[i], label = StateNames[i], statePath = entry.Path, clipSeconds = clip.length });
            }
            controls.punches.Sort((x, y) => x.key.CompareTo(y.key)); controls.enabled = true;
            Undo.RecordObject(a, "Assign extended controller");
            a.runtimeAnimatorController = controller; a.applyRootMotion = false; a.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            EditorUtility.SetDirty(a); EditorUtility.SetDirty(controls);
            PrefabUtility.RecordPrefabInstancePropertyModifications(a); PrefabUtility.RecordPrefabInstancePropertyModifications(controls);
            AssetDatabase.SaveAssets(); EditorSceneManager.MarkSceneDirty(fighter.scene); Undo.CollapseUndoOperations(group);
            EditorUtility.DisplayDialog("Move connected", "Save, then Play. Q = 1-2-1-2 combo; 1-6, B and C remain where configured. Test the new move button/key and return to idle. Check the actual motion.", "OK");
        }
    }
}
