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
    public sealed class DavidCrossSetup : EditorWindow
    {
        GameObject fighter;
        Object crossFile;
        AnimationClip idle, head, body;
        [MenuItem("Tools/TNG RPG/Add David cross")]
        static void Open()
        {
            var w = GetWindow<DavidCrossSetup>("David cross setup");
            w.fighter = Selection.activeGameObject; w.ReadExisting();
        }
        void ReadExisting()
        {
            idle = null; head = null; body = null;
            var a = fighter ? fighter.GetComponentInChildren<Animator>() : null;
            var c = a ? a.runtimeAnimatorController as AnimatorController : null;
            if (!c || c.layers.Length == 0) return;
            var machine = c.layers[0].stateMachine;
            if (machine.defaultState) idle = machine.defaultState.motion as AnimationClip;
            foreach (var s in machine.states)
            {
                if (s.state.name == "Head Jab") head = s.state.motion as AnimationClip;
                if (s.state.name == "Body Jab") body = s.state.motion as AnimationClip;
            }
        }
        void OnGUI()
        {
            EditorGUILayout.HelpBox("Adds a cross while keeping the working idle, head jab and body jab clips. Creates a new controller; materials and previous controller assets are preserved. No combat damage is added.", MessageType.Info);
            EditorGUI.BeginChangeCheck();
            fighter = (GameObject)EditorGUILayout.ObjectField("Scene fighter", fighter, typeof(GameObject), true);
            if (EditorGUI.EndChangeCheck()) ReadExisting();
            idle = (AnimationClip)EditorGUILayout.ObjectField("Existing idle", idle, typeof(AnimationClip), false);
            body = (AnimationClip)EditorGUILayout.ObjectField("Working body jab", body, typeof(AnimationClip), false);
            head = (AnimationClip)EditorGUILayout.ObjectField("Working head jab", head, typeof(AnimationClip), false);
            crossFile = EditorGUILayout.ObjectField("Cross FBX", crossFile, typeof(GameObject), false);
            using (new EditorGUI.DisabledScope(EditorApplication.isPlaying || !fighter || !idle || !body || !head || !crossFile))
                if (GUILayout.Button("Connect cross and jabs"))
                    try { Connect(); }
                    catch (Exception e) { Debug.LogException(e); EditorUtility.DisplayDialog("Setup needs review", e.Message, "OK"); }
        }
        void Connect()
        {
            var a = fighter.GetComponentInChildren<Animator>();
            if (!fighter.scene.IsValid() || !a || !a.avatar || !a.avatar.isValid || !a.avatar.isHuman || !idle.humanMotion || !body.humanMotion || !head.humanMotion)
                throw new InvalidOperationException("Choose a scene fighter with a valid Humanoid Avatar and the working idle/head/body clips.");
            var path = AssetDatabase.GetAssetPath(crossFile);
            var importer = AssetImporter.GetAtPath(path) as ModelImporter;
            if (importer == null || !path.StartsWith("Assets/", StringComparison.Ordinal) || !path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Choose the new cross FBX under Assets.");
            if (new[]{ AssetDatabase.GetAssetPath(a.avatar), AssetDatabase.GetAssetPath(idle), AssetDatabase.GetAssetPath(body), AssetDatabase.GetAssetPath(head) }.Contains(path))
                throw new InvalidOperationException("The cross must be a separate FBX from the model, idle and both jabs. Import Boxing (1).fbx without replacing those files.");
            if (!EditorUtility.DisplayDialog("Add the cross?", "This retargets the selected cross FBX and creates a new controller. The previous preview component will be disabled, with its controller asset kept.", "Connect", "Cancel")) return;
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
                throw new InvalidOperationException("Expected one valid Humanoid animation. Check the cross FBX Rig/Animation tabs.");
            var cross = imported[0];
            const string folder = "Assets/TngRpgGenerated";
            if (!AssetDatabase.IsValidFolder(folder)) AssetDatabase.CreateFolder("Assets", "TngRpgGenerated");
            var c = AnimatorController.CreateAnimatorControllerAtPath(AssetDatabase.GenerateUniqueAssetPath(folder + "/DavidJabCrossBody.controller"));
            var m = c.layers[0].stateMachine;
            var rest = m.AddState("Idle"); rest.motion = idle; m.defaultState = rest;
            AddPunch(m, rest, "Head Jab", head); AddPunch(m, rest, "Body Jab", body); AddPunch(m, rest, "Cross", cross);
            // Disable only this setup's earlier preview, never unrelated gameplay scripts.
            var old = a.GetComponent<BoxingClipPreview>();
            if (old) { Undo.RecordObject(old, "Disable single clip preview"); old.enabled = false; EditorUtility.SetDirty(old); PrefabUtility.RecordPrefabInstancePropertyModifications(old); }
            Undo.RecordObject(a, "Connect cross and jabs");
            a.runtimeAnimatorController = c; a.applyRootMotion = false; a.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            var controls = a.GetComponent<DavidJabControls>();
            if (!controls) controls = Undo.AddComponent<DavidJabControls>(a.gameObject);
            Undo.RecordObject(controls, "Configure jab controls");
            controls.fighterAnimator = a; controls.longestClipSeconds = Mathf.Max(head.length, body.length, cross.length); controls.enabled = true;
            EditorUtility.SetDirty(a); EditorUtility.SetDirty(controls);
            PrefabUtility.RecordPrefabInstancePropertyModifications(a); PrefabUtility.RecordPrefabInstancePropertyModifications(controls);
            EditorSceneManager.MarkSceneDirty(fighter.scene); AssetDatabase.SaveAssets();
            EditorUtility.DisplayDialog("Cross and jabs connected", "Save, then Play. Click Game view: 1 = head jab, 2 = cross, B = body jab. Three touch buttons appear at the top. Verify all motions return to idle before proceeding.", "OK");
        }
        static void AddPunch(AnimatorStateMachine machine, AnimatorState idleState, string name, AnimationClip clip)
        {
            var state = machine.AddState(name); state.motion = clip;
            var back = state.AddTransition(idleState);
            back.hasExitTime = true; back.exitTime = 1; back.hasFixedDuration = true; back.duration = .1f;
        }
    }
}
