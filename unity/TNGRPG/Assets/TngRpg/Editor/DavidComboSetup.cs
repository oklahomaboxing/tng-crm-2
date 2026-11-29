using System;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using TngRpg.Preview;
using Object = UnityEngine.Object;
namespace TngRpg.Editor
{
    public sealed class DavidComboSetup : EditorWindow
    {
        GameObject fighter;
        Object comboFile;
        AnimationClip idle, head, body, cross;
        [MenuItem("Tools/TNG RPG/Add David jab-cross combo")]
        static void Open()
        {
            var w = GetWindow<DavidComboSetup>("David combo setup");
            w.fighter = Selection.activeGameObject; w.ReadExisting();
        }
        void ReadExisting()
        {
            idle = null; head = null; body = null; cross = null;
            var a = fighter ? fighter.GetComponentInChildren<Animator>() : null;
            var c = a ? a.runtimeAnimatorController as AnimatorController : null;
            if (!c || c.layers.Length == 0) return;
            var machine = c.layers[0].stateMachine;
            if (machine.defaultState) idle = machine.defaultState.motion as AnimationClip;
            foreach (var s in machine.states)
            {
                if (s.state.name == "Head Jab") head = s.state.motion as AnimationClip;
                if (s.state.name == "Body Jab") body = s.state.motion as AnimationClip;
                if (s.state.name == "Cross") cross = s.state.motion as AnimationClip;
            }
        }
        void OnGUI()
        {
            EditorGUILayout.HelpBox("Adds the complete jab-cross clip while keeping idle and all three individual punches. Creates a new controller; materials and previous controller assets are preserved. No combat damage is added.", MessageType.Info);
            EditorGUI.BeginChangeCheck();
            fighter = (GameObject)EditorGUILayout.ObjectField("Scene fighter", fighter, typeof(GameObject), true);
            if (EditorGUI.EndChangeCheck()) ReadExisting();
            idle = (AnimationClip)EditorGUILayout.ObjectField("Existing idle", idle, typeof(AnimationClip), false);
            body = (AnimationClip)EditorGUILayout.ObjectField("Working body jab", body, typeof(AnimationClip), false);
            head = (AnimationClip)EditorGUILayout.ObjectField("Working head jab", head, typeof(AnimationClip), false);
            cross = (AnimationClip)EditorGUILayout.ObjectField("Working cross", cross, typeof(AnimationClip), false);
            comboFile = EditorGUILayout.ObjectField("Jab-cross FBX", comboFile, typeof(GameObject), false);
            using (new EditorGUI.DisabledScope(EditorApplication.isPlaying || !fighter || !idle || !body || !head || !cross || !comboFile))
                if (GUILayout.Button("Connect jab-cross button"))
                    try { Connect(); }
                    catch (Exception e) { Debug.LogException(e); EditorUtility.DisplayDialog("Setup needs review", e.Message, "OK"); }
        }
        void Connect()
        {
            var a = fighter.GetComponentInChildren<Animator>();
            if (!fighter.scene.IsValid() || !a || !a.avatar || !a.avatar.isValid || !a.avatar.isHuman || !idle.humanMotion || !body.humanMotion || !head.humanMotion || !cross.humanMotion)
                throw new InvalidOperationException("Choose a scene fighter with a valid Humanoid Avatar and the working idle/head/cross/body clips.");
            var path = AssetDatabase.GetAssetPath(comboFile);
            var importer = AssetImporter.GetAtPath(path) as ModelImporter;
            if (importer == null || !path.StartsWith("Assets/", StringComparison.Ordinal) || !path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Choose the new combination FBX under Assets.");
            if (new[]{ AssetDatabase.GetAssetPath(a.avatar), AssetDatabase.GetAssetPath(idle), AssetDatabase.GetAssetPath(body), AssetDatabase.GetAssetPath(head), AssetDatabase.GetAssetPath(cross) }.Contains(path))
                throw new InvalidOperationException("The combo must be a separate FBX from the model, idle and all punches. Import Boxing (2).fbx without replacing those files.");
            if (!EditorUtility.DisplayDialog("Add the jab-cross button?", "This retargets the selected combination FBX and creates a new controller. The previous preview component will be disabled, with its controller asset kept.", "Connect", "Cancel")) return;
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
            importer.sourceAvatar = a.avatar;
            importer.importAnimation = true;
            importer.SaveAndReimport();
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
                throw new InvalidOperationException("Expected one valid Humanoid animation. Check the combination FBX Rig/Animation tabs.");
            var combo = imported[0];
            const string folder = "Assets/TngRpgGenerated";
            if (!AssetDatabase.IsValidFolder(folder)) AssetDatabase.CreateFolder("Assets", "TngRpgGenerated");
            var c = AnimatorController.CreateAnimatorControllerAtPath(AssetDatabase.GenerateUniqueAssetPath(folder + "/DavidJabCrossCombo.controller"));
            var m = c.layers[0].stateMachine;
            var rest = m.AddState("Idle"); rest.motion = idle; m.defaultState = rest;
            AddPunch(m, rest, "Head Jab", head); AddPunch(m, rest, "Body Jab", body); AddPunch(m, rest, "Cross", cross); AddPunch(m, rest, "Jab Cross", combo);
            // Disable only this setup's earlier preview, never unrelated gameplay scripts.
            foreach (var old in a.GetComponents<MonoBehaviour>())
            {
                if (!old) continue;
                string type = old.GetType().FullName;
                if (type != "TngRpg.Preview.BoxingClipPreview" && type != "TngRpg.Preview.DavidJabControls" && type != "TngRpg.Preview.DavidPunchControlsV2") continue;
                Undo.RecordObject(old, "Disable older punch tester"); old.enabled = false;
                EditorUtility.SetDirty(old); PrefabUtility.RecordPrefabInstancePropertyModifications(old);
            }
            Undo.RecordObject(a, "Connect jab-cross button");
            a.runtimeAnimatorController = c; a.applyRootMotion = false; a.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            var controls = a.GetComponent<DavidComboControls>();
            if (!controls) controls = Undo.AddComponent<DavidComboControls>(a.gameObject);
            Undo.RecordObject(controls, "Configure jab controls");
            controls.fighterAnimator = a;
            string layer = c.layers[0].name + ".";
            controls.idlePath = layer + "Idle"; controls.headPath = layer + "Head Jab";
            controls.crossPath = layer + "Cross"; controls.bodyPath = layer + "Body Jab"; controls.comboPath = layer + "Jab Cross";
            controls.longestClipSeconds = Mathf.Max(head.length, body.length, cross.length, combo.length); controls.enabled = true;
            EditorUtility.SetDirty(a); EditorUtility.SetDirty(controls);
            PrefabUtility.RecordPrefabInstancePropertyModifications(a); PrefabUtility.RecordPrefabInstancePropertyModifications(controls);
            EditorSceneManager.MarkSceneDirty(fighter.scene); AssetDatabase.SaveAssets();
            EditorUtility.DisplayDialog("Jab-cross button connected", "Save, then Play. Click Game view: 1 = head jab, 2 = cross, B = body jab, C = jab-cross combo. Four touch buttons appear at the top. Verify all motions return to idle before proceeding.", "OK");
        }
        static void AddPunch(AnimatorStateMachine machine, AnimatorState idleState, string name, AnimationClip clip)
        {
            var state = machine.AddState(name); state.motion = clip;
            var back = state.AddTransition(idleState);
            back.hasExitTime = true; back.exitTime = 1; back.hasFixedDuration = true; back.duration = .1f;
        }
    }
}
