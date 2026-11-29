using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace TngRpg.Editor
{
    // Operates only on the explicitly selected scene fighter and supplied animation.
    public sealed class DavidIdleSetup : EditorWindow
    {
        GameObject fighter;
        Object animationFile;

        [MenuItem("Tools/TNG RPG/Set up David idle")]
        static void Open()
        {
            var window = GetWindow<DavidIdleSetup>("David idle");
            window.fighter = Selection.activeGameObject;
        }

        void OnGUI()
        {
            EditorGUILayout.HelpBox("Select your scene fighter and the downloaded Idle FBX. Creates a new controller; does not overwrite existing controllers or materials.", MessageType.Info);
            fighter = (GameObject)EditorGUILayout.ObjectField("Scene fighter", fighter, typeof(GameObject), true);
            animationFile = EditorGUILayout.ObjectField("Idle FBX", animationFile, typeof(GameObject), false);
            using (new EditorGUI.DisabledScope(EditorApplication.isPlaying || !fighter || !animationFile))
                if (GUILayout.Button("Connect idle animation")) Connect();
        }

        void Connect()
        {
            var animator = fighter.GetComponentInChildren<Animator>();
            if (!fighter.scene.IsValid() || !animator || !animator.avatar || !animator.avatar.isValid || !animator.avatar.isHuman)
            {
                EditorUtility.DisplayDialog("Fighter needs a Humanoid rig", "Select the fighter in the scene. Its Animator must have a valid Humanoid Avatar.", "OK");
                return;
            }
            var path = AssetDatabase.GetAssetPath(animationFile);
            var importer = AssetImporter.GetAtPath(path) as ModelImporter;
            if (importer == null || !path.StartsWith("Assets/") || !path.ToLowerInvariant().EndsWith(".fbx"))
            {
                EditorUtility.DisplayDialog("Choose the animation FBX", "Import the Idle FBX under Assets and assign it here.", "OK");
                return;
            }
            if (PrefabUtility.GetCorrespondingObjectFromSource(animator.avatar) == animationFile || AssetDatabase.GetAssetPath(animator.avatar) == path)
            {
                EditorUtility.DisplayDialog("Choose a separate animation", "Use the downloaded Idle animation FBX, not the fighter model.", "OK");
                return;
            }
            if (animator.runtimeAnimatorController && !EditorUtility.DisplayDialog("Replace fighter controller?", "The existing controller asset will be preserved. Assign a new idle-only controller to this scene fighter?", "Assign idle", "Cancel")) return;
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
            importer.sourceAvatar = animator.avatar;
            importer.importAnimation = true;
            importer.SaveAndReimport();
            var clips = importer.clipAnimations;
            if (clips.Length == 0) clips = importer.defaultClipAnimations;
            foreach (var clip in clips) { clip.loopTime = true; clip.loopPose = true; }
            importer.clipAnimations = clips;
            importer.SaveAndReimport();
            var idle = AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview__"));
            if (!idle || !idle.humanMotion)
            {
                EditorUtility.DisplayDialog("Animation import needs review", "No valid Humanoid clip was found. Check the Idle FBX Rig tab and Console.", "OK");
                return;
            }
            const string folder = "Assets/TngRpgGenerated";
            if (!AssetDatabase.IsValidFolder(folder)) AssetDatabase.CreateFolder("Assets", "TngRpgGenerated");
            var controllerPath = AssetDatabase.GenerateUniqueAssetPath(folder + "/DavidIdle.controller");
            var controller = AnimatorController.CreateAnimatorControllerAtPath(controllerPath);
            var state = controller.layers[0].stateMachine.AddState("Boxing Idle");
            state.motion = idle;
            controller.layers[0].stateMachine.defaultState = state;
            Undo.RecordObject(animator, "Connect David idle");
            animator.runtimeAnimatorController = controller;
            animator.applyRootMotion = false;
            EditorUtility.SetDirty(animator);
            PrefabUtility.RecordPrefabInstancePropertyModifications(animator);
            AssetDatabase.SaveAssets();
            UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(fighter.scene);
            Selection.activeGameObject = fighter;
            EditorUtility.DisplayDialog("Idle connected", "Save the scene and press Play. This sets up idle only; punches, movement and materials are separate steps.", "OK");
        }
    }
}
