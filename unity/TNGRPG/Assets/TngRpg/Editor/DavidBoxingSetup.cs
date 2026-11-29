using System;
using System.Linq;
using TngRpg.Preview;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace TngRpg.Editor
{
    public sealed class DavidBoxingSetup : EditorWindow
    {
        GameObject fighter;
        Object boxingFile;
        AnimationClip idleClip;

        [MenuItem("Tools/TNG RPG/Set up David boxing preview")]
        static void Open()
        {
            var window = GetWindow<DavidBoxingSetup>("David boxing preview");
            window.fighter = Selection.activeGameObject;
            window.FindIdle();
        }

        void FindIdle()
        {
            idleClip = null;
            var animator = fighter ? fighter.GetComponentInChildren<Animator>() : null;
            var controller = animator ? animator.runtimeAnimatorController as AnimatorController : null;
            if (controller && controller.layers.Length > 0)
            {
                var state = controller.layers[0].stateMachine.defaultState;
                if (state) idleClip = state.motion as AnimationClip;
            }
        }

        void OnGUI()
        {
            EditorGUILayout.HelpBox("Preview the supplied Boxing clip once, then return to idle. This does not identify the punch, add hit detection or connect live game combat. Your existing controller and materials are preserved.", MessageType.Info);
            EditorGUI.BeginChangeCheck();
            fighter = (GameObject)EditorGUILayout.ObjectField("Scene fighter", fighter, typeof(GameObject), true);
            if (EditorGUI.EndChangeCheck()) FindIdle();
            idleClip = (AnimationClip)EditorGUILayout.ObjectField("Existing idle clip", idleClip, typeof(AnimationClip), false);
            boxingFile = EditorGUILayout.ObjectField("Boxing FBX", boxingFile, typeof(GameObject), false);
            using (new EditorGUI.DisabledScope(EditorApplication.isPlaying || !fighter || !idleClip || !boxingFile))
                if (GUILayout.Button("Connect boxing preview"))
                    try { Connect(); }
                    catch (Exception error) { Debug.LogException(error); EditorUtility.DisplayDialog("Setup needs review", error.Message, "OK"); }
        }

        void Connect()
        {
            var animator = fighter.GetComponentInChildren<Animator>();
            if (!fighter.scene.IsValid() || !animator || !animator.avatar || !animator.avatar.isValid || !animator.avatar.isHuman || !idleClip.humanMotion)
                throw new InvalidOperationException("Select a scene fighter with a valid Humanoid Avatar and a Humanoid idle clip.");
            var path = AssetDatabase.GetAssetPath(boxingFile);
            var importer = AssetImporter.GetAtPath(path) as ModelImporter;
            if (importer == null || !path.StartsWith("Assets/", StringComparison.Ordinal) || !path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Import the Boxing FBX under Assets and assign that file.");
            if (AssetDatabase.GetAssetPath(animator.avatar) == path || AssetDatabase.GetAssetPath(idleClip) == path)
                throw new InvalidOperationException("Choose the separate Boxing animation FBX, not the character or idle FBX.");
            if (!EditorUtility.DisplayDialog("Connect animation preview?", "This changes the supplied animation's import settings and assigns a new controller to the selected scene fighter. Existing controller assets and materials are kept. Test outside the production game first.", "Connect", "Cancel")) return;
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
            importer.sourceAvatar = animator.avatar;
            importer.importAnimation = true;
            importer.SaveAndReimport();
            var clips = importer.clipAnimations;
            if (clips.Length == 0) clips = importer.defaultClipAnimations;
            foreach (var clip in clips)
            {
                clip.loopTime = false;
                clip.loopPose = false;
                clip.lockRootRotation = true;
                clip.lockRootHeightY = true;
                clip.lockRootPositionXZ = true;
            }
            importer.clipAnimations = clips;
            importer.SaveAndReimport();
            var imported = AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
            if (imported.Length != 1 || !imported[0].humanMotion || imported[0].length <= 0)
                throw new InvalidOperationException("Expected exactly one valid Humanoid Boxing clip. Check the FBX Rig and Animation tabs.");
            var boxing = imported[0];
            const string folder = "Assets/TngRpgGenerated";
            if (!AssetDatabase.IsValidFolder(folder)) AssetDatabase.CreateFolder("Assets", "TngRpgGenerated");
            var controller = AnimatorController.CreateAnimatorControllerAtPath(AssetDatabase.GenerateUniqueAssetPath(folder + "/DavidBoxingPreview.controller"));
            controller.AddParameter("PreviewBoxing", AnimatorControllerParameterType.Trigger);
            var machine = controller.layers[0].stateMachine;
            var idle = machine.AddState("Idle"); idle.motion = idleClip; machine.defaultState = idle;
            var punch = machine.AddState("Boxing Preview"); punch.motion = boxing;
            var start = idle.AddTransition(punch);
            start.hasExitTime = false; start.hasFixedDuration = true; start.duration = .08f;
            start.AddCondition(AnimatorConditionMode.If, 0, "PreviewBoxing");
            var finish = punch.AddTransition(idle);
            finish.hasExitTime = true; finish.exitTime = 1f; finish.hasFixedDuration = true; finish.duration = .1f;
            Undo.RecordObject(animator, "Connect boxing preview");
            animator.runtimeAnimatorController = controller;
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            var preview = animator.GetComponent<BoxingClipPreview>();
            if (!preview) preview = Undo.AddComponent<BoxingClipPreview>(animator.gameObject);
            Undo.RecordObject(preview, "Configure boxing preview");
            preview.fighterAnimator = animator; preview.clipSeconds = boxing.length;
            EditorUtility.SetDirty(animator); EditorUtility.SetDirty(preview);
            PrefabUtility.RecordPrefabInstancePropertyModifications(animator);
            PrefabUtility.RecordPrefabInstancePropertyModifications(preview);
            EditorSceneManager.MarkSceneDirty(fighter.scene);
            AssetDatabase.SaveAssets();
            EditorUtility.DisplayDialog("Boxing preview connected", "Save and press Play. Focus the Game view and press 1 or J, or tap TEST BOXING CLIP. Watch the Scene view if your camera does not frame the fighter. Confirm the actual move before assigning a jab control.", "OK");
        }
    }
}
