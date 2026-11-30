using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace BoxingRPG.Career.Editor
{
    public static class CareerPrototypeBuilder
    {
        const string Folder = "Assets/TngCareerGenerated";
        const string ScenePath = Folder + "/TngCareer.unity";

        [MenuItem("Tools/TNG RPG Career/Create new career scene")]
        static void Build()
        {
            if (EditorApplication.isPlaying) { EditorUtility.DisplayDialog("Stop Play", "Stop Play mode before generating the career scene.", "OK"); return; }
            var selected = Selection.activeGameObject;
            if (!selected || !selected.scene.IsValid() || !selected.GetComponentInChildren<Animator>())
            { EditorUtility.DisplayDialog("Select David", "Select your working fighter in the Hierarchy. This creates a new scene with a copy of him; the original remains intact.", "OK"); return; }
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            if (File.Exists(ScenePath) && !EditorUtility.DisplayDialog("Replace generated scene?", "This overwrites only " + ScenePath + ". Keep a copy first if you edited that generated scene.", "Replace generated scene", "Cancel")) return;
            Directory.CreateDirectory(Folder); AssetDatabase.Refresh();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            SceneManager.SetActiveScene(scene);
            var gameRoot = new GameObject("TNG Career / offline prototype");
            var game = gameRoot.AddComponent<CareerGame>();
            var ground = Material("Ground", new Color(.12f, .15f, .18f));
            var brick = Material("Brick", new Color(.32f, .19f, .15f));
            var red = Material("TNG Red", new Color(.7f, .035f, .07f));
            var light = Material("Concrete", new Color(.54f, .55f, .52f));
            var canvas = Material("Ring canvas", new Color(.08f, .23f, .36f));
            Box("Neighborhood ground", new Vector3(0, -.3f, 0), new Vector3(58, .6f, 58), ground);
            Box("North south street", new Vector3(0, .01f, 0), new Vector3(8, .03f, 55), light);
            Box("Cross street", new Vector3(0, .03f, 0), new Vector3(55, .03f, 7), light);
            // Solid boundary prevents wandering beyond the authored collision surface.
            Box("North boundary", new Vector3(0, 1.5f, 28), new Vector3(58, 3, 1), brick);
            Box("South boundary", new Vector3(0, 1.5f, -28), new Vector3(58, 3, 1), brick);
            Box("East boundary", new Vector3(28, 1.5f, 0), new Vector3(1, 3, 58), brick);
            Box("West boundary", new Vector3(-28, 1.5f, 0), new Vector3(1, 3, 58), brick);

            var player = new GameObject("Career Player");
            var model = UnityEngine.Object.Instantiate(selected);
            SceneManager.MoveGameObjectToScene(model, scene);
            model.name = "David / visual only"; model.transform.SetParent(player.transform, false);
            model.transform.localPosition = Vector3.zero; model.transform.localRotation = Quaternion.identity;
            foreach (var behaviour in model.GetComponentsInChildren<MonoBehaviour>(true)) behaviour.enabled = false;
            foreach (var body in model.GetComponentsInChildren<Rigidbody>(true)) UnityEngine.Object.DestroyImmediate(body);
            foreach (var collider in model.GetComponentsInChildren<Collider>(true)) UnityEngine.Object.DestroyImmediate(collider);
            foreach (var camera in model.GetComponentsInChildren<Camera>(true)) UnityEngine.Object.DestroyImmediate(camera);
            foreach (var listener in model.GetComponentsInChildren<AudioListener>(true)) UnityEngine.Object.DestroyImmediate(listener);
            Bounds bounds = BoundsOf(model);
            float factor = 1.8f / Mathf.Max(.1f, bounds.size.y);
            model.transform.localScale *= factor;
            bounds = BoundsOf(model); model.transform.position -= new Vector3(bounds.center.x, bounds.min.y, bounds.center.z);
            var controller = player.AddComponent<CharacterController>();
            controller.height = 1.8f; controller.radius = .28f; controller.center = Vector3.up * .9f;
            controller.stepOffset = .25f; controller.skinWidth = .035f;
            game.player = player.transform; game.controller = controller;
            game.animator = model.GetComponentInChildren<Animator>();
            if (game.animator) { game.animator.applyRootMotion = false; game.animator.cullingMode = AnimatorCullingMode.AlwaysAnimate; }
            var cameraObject = new GameObject("Career Camera", typeof(Camera), typeof(AudioListener));
            cameraObject.tag = "MainCamera"; game.viewCamera = cameraObject.GetComponent<Camera>();
            game.viewCamera.fieldOfView = 55; game.viewCamera.farClipPlane = 350;
            game.streetSpawn = Anchor("Street spawn", new Vector3(0, .2f, -7));
            player.transform.position = game.streetSpawn.position;
            cameraObject.transform.position = player.transform.position + new Vector3(0, 5, -7);
            cameraObject.transform.LookAt(player.transform.position + Vector3.up);

            game.locations = new[]
            {
                Place(CareerPlace.Gym, "TNG Boxing", new Vector3(-10, 0, 8), new Vector3(0, 0, 85), brick, canvas),
                Place(CareerPlace.Warehouse, "Warehouse", new Vector3(10, 0, 8), new Vector3(35, 0, 85), brick, light),
                Place(CareerPlace.Home, "Home", new Vector3(-10, 0, -12), new Vector3(70, 0, 85), brick, light),
                Place(CareerPlace.Arena, "Arena", new Vector3(10, 0, -12), new Vector3(105, 0, 85), brick, canvas)
            };
            var rival = GameObject.CreatePrimitive(PrimitiveType.Capsule); rival.name = "Prototype rival / placeholder";
            rival.GetComponent<Renderer>().sharedMaterial = red;
            UnityEngine.Object.DestroyImmediate(rival.GetComponent<Collider>());
            var rivalRoot = new GameObject("Exhibition rival"); rival.transform.SetParent(rivalRoot.transform, false);
            rival.transform.localPosition = Vector3.up; game.opponent = rivalRoot.transform; rivalRoot.SetActive(false);
            var sun = new GameObject("Career sunlight", typeof(Light)); sun.GetComponent<Light>().type = LightType.Directional;
            sun.GetComponent<Light>().intensity = 1.2f; sun.transform.rotation = Quaternion.Euler(45, -25, 0);
            RenderSettings.ambientLight = new Color(.5f, .55f, .65f);
            Label("OFFLINE CAREER PROTOTYPE", new Vector3(0, 3.5f, 22), red);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.SaveAssets();
            // Isolate play mode from the original scene's cameras, player scripts and Cesium world.
            var close = new List<Scene>();
            for (int i = 0; i < SceneManager.sceneCount; i++) if (SceneManager.GetSceneAt(i) != scene) close.Add(SceneManager.GetSceneAt(i));
            foreach (var old in close) EditorSceneManager.CloseScene(old, true);
            Selection.activeGameObject = gameRoot;
            SetEntry();
            EditorUtility.DisplayDialog("Career scene created", "Press Play. Walk to a labeled doorway and press E. Complete work, two drills, rest and your first exhibition. This is an OFFLINE prototype with placeholder scenery. The new career is now the shared build entry. Your old scenes are saved and disabled in the shared build list.", "OK");
        }

        [MenuItem("Tools/TNG RPG Career/Use career as build entry")]
        static void SetEntry()
        {
            if (EditorApplication.isPlaying || !File.Exists(ScenePath)) { EditorUtility.DisplayDialog("Create the career scene first", "Stop Play and create the new career scene before changing the build entry.", "OK"); return; }
            var existing = EditorBuildSettings.scenes;
            var backup = new List<BuildScene>();
            foreach (var item in existing) backup.Add(new BuildScene { path = item.path, enabled = item.enabled });
            string backupPath = Folder + "/PreviousBuildScenes.json";
            if (!File.Exists(backupPath)) File.WriteAllText(backupPath, JsonUtility.ToJson(new BuildBackup { scenes = backup.ToArray() }, true));
            var scenes = new List<EditorBuildSettingsScene> { new EditorBuildSettingsScene(ScenePath, true) };
            foreach (var scene in existing) if (scene.path != ScenePath) scenes.Add(new EditorBuildSettingsScene(scene.path, false));
            EditorBuildSettings.scenes = scenes.ToArray(); AssetDatabase.Refresh();
            EditorUtility.DisplayDialog("Career is the build entry", "The new career scene is the only enabled scene in the shared Build Profiles scene list. Older scenes remain saved and are disabled. Check any profile-specific scene override before building. This does not upload or replace your website.", "OK");
        }
        [Serializable] sealed class BuildBackup { public BuildScene[] scenes; }
        [Serializable] sealed class BuildScene { public string path; public bool enabled; }

        static Bounds BoundsOf(GameObject model)
        {
            var renderers = model.GetComponentsInChildren<Renderer>();
            var bounds = new Bounds(model.transform.position + Vector3.up, new Vector3(.6f, 1.8f, .6f));
            bool first = true;
            foreach (var renderer in renderers) { if (first) { bounds = renderer.bounds; first = false; } else bounds.Encapsulate(renderer.bounds); }
            return bounds;
        }
        static Material Material(string name, Color color)
        {
            string path = Folder + "/" + name.Replace(" ", "") + ".mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!material)
            {
                var shader = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
                material = new Material(shader); AssetDatabase.CreateAsset(material, path);
            }
            material.color = color; EditorUtility.SetDirty(material); return material;
        }
        static GameObject Box(string name, Vector3 position, Vector3 size, Material material)
        {
            var box = GameObject.CreatePrimitive(PrimitiveType.Cube); box.name = name;
            box.transform.position = position; box.transform.localScale = size;
            box.GetComponent<Renderer>().sharedMaterial = material; return box;
        }
        static Transform Anchor(string name, Vector3 position)
        {
            var anchor = new GameObject(name); anchor.transform.position = position; return anchor.transform;
        }
        static void Label(string text, Vector3 position, Material unused)
        {
            var label = new GameObject(text, typeof(TextMesh)); label.transform.position = position;
            label.transform.rotation = Quaternion.identity;
            var mesh = label.GetComponent<TextMesh>(); mesh.text = text; mesh.characterSize = .18f;
            mesh.fontSize = 40; mesh.anchor = TextAnchor.MiddleCenter; mesh.color = Color.white;
        }
        static CareerLocation Place(CareerPlace type, string name, Vector3 exterior, Vector3 interior, Material wall, Material floor)
        {
            // Simple authored geometry: exterior facade plus a separate interior test room.
            Box(name + " exterior", exterior + new Vector3(0, 2.5f, 4), new Vector3(8, 5, 6), wall);
            var door = new GameObject(name + " entrance"); door.transform.position = exterior;
            var location = door.AddComponent<CareerLocation>(); location.place = type; location.displayName = name;
            Label(name + " / E", exterior + Vector3.up * 2.8f, wall);
            Box(name + " floor", interior + Vector3.down * .25f, new Vector3(18, .5f, 18), floor);
            Box(name + " back wall", interior + new Vector3(0, 2, 9), new Vector3(18, 4, .4f), wall);
            Box(name + " front wall", interior + new Vector3(0, 2, -9), new Vector3(18, 4, .4f), wall);
            Box(name + " left wall", interior + new Vector3(-9, 2, 0), new Vector3(.4f, 4, 18), wall);
            Box(name + " right wall", interior + new Vector3(9, 2, 0), new Vector3(.4f, 4, 18), wall);
            location.arrival = Anchor(name + " arrival", interior + new Vector3(0, .2f, -3));
            Label(name, interior + new Vector3(0, 3, 8.7f), wall);
            if (type == CareerPlace.Gym)
            {
                var bag = GameObject.CreatePrimitive(PrimitiveType.Cylinder); bag.name = "Heavy bag / prototype";
                bag.transform.position = interior + new Vector3(0, 1.5f, -1.2f); bag.transform.localScale = new Vector3(.65f, .8f, .65f);
                bag.GetComponent<Renderer>().sharedMaterial = wall;
            }
            if (type == CareerPlace.Warehouse)
                for (int i = 0; i < 4; i++) Box("Parcel stack", interior + new Vector3(-5 + i * 3, .6f, 4), new Vector3(1, 1.2f, 1), wall);
            if (type == CareerPlace.Arena)
            {
                Box("Exhibition ring canvas", interior + Vector3.up * .04f, new Vector3(11, .08f, 11), floor);
                foreach (float x in new[] { -5.5f, 5.5f })
                    foreach (float z in new[] { -5.5f, 5.5f })
                        Box("Ring post", interior + new Vector3(x, .9f, z), new Vector3(.22f, 1.8f, .22f), wall);
                foreach (float height in new[] { .55f, 1f, 1.45f })
                {
                    foreach (float side in new[] { -5.5f, 5.5f })
                    {
                        Box("Ring rope", interior + new Vector3(side, height, 0), new Vector3(.06f, .06f, 11), wall);
                        Box("Ring rope", interior + new Vector3(0, height, side), new Vector3(11, .06f, .06f), wall);
                    }
                }
            }
            if (type == CareerPlace.Home) Box("Starter bed", interior + new Vector3(4, .4f, 4), new Vector3(2, .8f, 3), floor);
            return location;
        }
    }
}
