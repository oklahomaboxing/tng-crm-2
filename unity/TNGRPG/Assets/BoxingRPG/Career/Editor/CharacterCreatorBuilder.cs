using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace BoxingRPG.Career.Editor
{
    public static class CharacterCreatorBuilder
    {
        const string Folder = "Assets/TngCharacterCreatorGenerated";
        const string ScenePath = Folder + "/CharacterCreation.unity";

        [MenuItem("Tools/TNG Character Creator/Create starting screen with selected boxer")]
        static void Build()
        {
            if (EditorApplication.isPlaying) { EditorUtility.DisplayDialog("Stop Play", "Stop Play before creating the character screen.", "OK"); return; }
            var selected = Selection.activeGameObject;
            if (!selected || !selected.scene.IsValid() || !selected.GetComponentInChildren<Animator>())
            { EditorUtility.DisplayDialog("Select your boxer", "Select fighter 1 in the Hierarchy. The screen uses a copy of this model and preserves the city scene.", "OK"); return; }
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            if (File.Exists(ScenePath) && !EditorUtility.DisplayDialog("Replace character screen?", "This overwrites only " + ScenePath + ".", "Replace", "Cancel")) return;
            Directory.CreateDirectory(Folder); AssetDatabase.Refresh();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            SceneManager.SetActiveScene(scene);
            var creator = new GameObject("TNG Character Creator").AddComponent<CharacterCreator>();
            var pivot = new GameObject("Boxer Preview"); creator.previewModel = pivot.transform;
            var model = Object.Instantiate(selected); SceneManager.MoveGameObjectToScene(model, scene);
            model.name = "David base appearance"; model.transform.SetParent(pivot.transform, false);
            model.SetActive(true); model.transform.localPosition = Vector3.zero; model.transform.localRotation = Quaternion.identity;
            foreach (var behaviour in model.GetComponentsInChildren<MonoBehaviour>(true)) behaviour.enabled = false;
            foreach (var collider in model.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(collider);
            foreach (var body in model.GetComponentsInChildren<Rigidbody>(true)) Object.DestroyImmediate(body);
            foreach (var cam in model.GetComponentsInChildren<Camera>(true)) Object.DestroyImmediate(cam);
            foreach (var listener in model.GetComponentsInChildren<AudioListener>(true)) Object.DestroyImmediate(listener);
            Bounds bounds = Measure(model);
            model.transform.localScale *= 1.8f / Mathf.Max(.1f, bounds.size.y);
            bounds = Measure(model); model.transform.position -= new Vector3(bounds.center.x, bounds.min.y, bounds.center.z);
            var animator = model.GetComponentInChildren<Animator>();
            animator.applyRootMotion = false; animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            var cameraObject = new GameObject("Character Preview Camera", typeof(Camera), typeof(AudioListener));
            creator.previewCamera = cameraObject.GetComponent<Camera>(); cameraObject.tag = "MainCamera";
            creator.previewCamera.clearFlags = CameraClearFlags.SolidColor;
            creator.previewCamera.backgroundColor = new Color(.025f, .035f, .055f);
            creator.previewCamera.fieldOfView = 34;
            cameraObject.transform.position = new Vector3(0, 1.05f, 4.4f);
            cameraObject.transform.LookAt(new Vector3(0, .95f, 0));
            var key = new GameObject("Preview key", typeof(Light)).GetComponent<Light>();
            key.type = LightType.Directional; key.intensity = 1.3f; key.transform.rotation = Quaternion.Euler(30, 160, 0);
            var fill = new GameObject("Preview fill", typeof(Light)).GetComponent<Light>();
            fill.type = LightType.Directional; fill.intensity = .6f; fill.color = new Color(.55f, .7f, 1);
            fill.transform.rotation = Quaternion.Euler(20, -40, 0);
            RenderSettings.ambientLight = new Color(.3f, .33f, .4f);
            // No city tiles, token changes or graybox world are introduced by this screen.
            EditorSceneManager.SaveScene(scene, ScenePath);
            var oldScenes = new List<Scene>();
            for (int i = 0; i < SceneManager.sceneCount; i++) if (SceneManager.GetSceneAt(i) != scene) oldScenes.Add(SceneManager.GetSceneAt(i));
            foreach (var old in oldScenes) EditorSceneManager.CloseScene(old, true);
            var buildScenes = new List<EditorBuildSettingsScene> { new EditorBuildSettingsScene(ScenePath, true) };
            // Preserve all other scene entries and their enable state for later city linking.
            foreach (var entry in EditorBuildSettings.scenes) if (entry.path != ScenePath) buildScenes.Add(entry);
            EditorBuildSettings.scenes = buildScenes.ToArray();
            Selection.activeGameObject = creator.gameObject;
            EditorUtility.DisplayDialog("Character screen ready", "Press Play to name and preview your boxer, choose height, stance and starter job, then save. The starting location is TNG Boxing (35.569092, -97.664108). No city is loaded yet. Continue stays on this screen until a compatible career scene is linked.", "OK");
        }
        static Bounds Measure(GameObject model)
        {
            var bounds = new Bounds(model.transform.position + Vector3.up * .9f, new Vector3(.5f, 1.8f, .5f));
            bool first = true;
            foreach (var renderer in model.GetComponentsInChildren<Renderer>())
            { if (first) { bounds = renderer.bounds; first = false; } else bounds.Encapsulate(renderer.bounds); }
            return bounds;
        }
    }
}
