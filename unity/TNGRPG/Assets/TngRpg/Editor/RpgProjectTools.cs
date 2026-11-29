using System;
using System.IO;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
namespace Tng.Rpg.Editor {
    public static class RpgProjectTools {
        static readonly string[] Required={"TngRpg/Fighters/PlayerFighter","TngRpg/Fighters/OpponentFighter","TngRpg/Environments/BoxingArena","TngRpg/Environments/TrainingGym"};
        [MenuItem("Tools/TNG RPG/1. Create connected game scene")]
        public static void CreateScene() {
            Directory.CreateDirectory("Assets/TngRpg/Generated");
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var go=new GameObject("TngRpgBridge");var api=go.AddComponent<RpgApiClient>();go.AddComponent<RpgHostBridge>().client=api;var renderer=go.AddComponent<RpgWorldRenderer>();renderer.client=api;var ui=go.AddComponent<RpgRuntimeUI>();ui.client=api;ui.world=renderer;
            var camera=new GameObject("Broadcast Camera").AddComponent<Camera>();camera.gameObject.AddComponent<AudioListener>();camera.tag="MainCamera";camera.transform.position=new Vector3(0,1.8f,-5.8f);camera.transform.LookAt(new Vector3(0,1.05f,0));camera.fieldOfView=45;camera.backgroundColor=new Color(.025f,.03f,.045f);camera.clearFlags=CameraClearFlags.SolidColor;
            var light=new GameObject("Arena key light").AddComponent<Light>();light.type=LightType.Directional;light.intensity=1.2f;light.shadows=LightShadows.Soft;light.transform.rotation=Quaternion.Euler(45,-30,0);
            EditorSceneManager.SaveScene(scene,"Assets/TngRpg/Generated/ConnectedRpg.unity");AssetDatabase.Refresh();
            EditorBuildSettings.scenes=new[]{new EditorBuildSettingsScene("Assets/TngRpg/Generated/ConnectedRpg.unity",true)};
            Debug.Log("TNG RPG connection scene created. No placeholder fighters or environment meshes were generated. Import approved Unity AI assets next.");
        }
        [MenuItem("Tools/TNG RPG/2. Validate approved graphics")]
        public static void ValidateAssetsMenu() { ValidateAssets(); }
        public static bool ValidateAssets() {
            var missing=new List<string>();foreach(var path in Required)if(!Resources.Load<GameObject>(path))missing.Add(path+".prefab");
            foreach(var key in new[]{"PlayerFighter","OpponentFighter"}) {
                var prefab=Resources.Load<GameObject>("TngRpg/Fighters/"+key);if(!prefab)continue;var animator=prefab.GetComponentInChildren<Animator>();
                if(!animator||!animator.avatar||!animator.avatar.isHuman||!animator.runtimeAnimatorController)missing.Add(key+": reviewed Humanoid avatar + boxing Animator Controller required");
                else { bool hasAction=false,hasPerform=false;foreach(var parameter in animator.parameters){if(parameter.name=="ActionId"&&parameter.type==AnimatorControllerParameterType.Int)hasAction=true;if(parameter.name=="Perform"&&parameter.type==AnimatorControllerParameterType.Trigger)hasPerform=true;}if(!hasAction||!hasPerform)missing.Add(key+": Animator needs integer ActionId and trigger Perform"); }
            }
            if(missing.Count>0){Debug.LogWarning("TNG RPG graphics not ready:\n"+String.Join("\n",missing));return false;}
            Debug.Log("Required graphics and Humanoid controllers found. Human review of asset provenance, animation quality, materials and mobile performance is still required.");return true;
        }
        [MenuItem("Tools/TNG RPG/3. Build Web client")]
        public static void BuildWeb() {
            if(!ValidateAssets())throw new InvalidOperationException("Import and review the Unity AI graphics first. No placeholder graphics are substituted.");
            if(!File.Exists("Assets/TngRpg/Generated/ConnectedRpg.unity"))CreateScene();
            PlayerSettings.WebGL.compressionFormat=WebGLCompressionFormat.Disabled;
            var output="Builds/WebGL";Directory.CreateDirectory(output);
            var report=BuildPipeline.BuildPlayer(new[]{"Assets/TngRpg/Generated/ConnectedRpg.unity"},output,BuildTarget.WebGL,BuildOptions.None);
            if(report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)throw new Exception("Unity Web build failed. Review the Editor console.");
            Debug.Log("Build complete: Builds/WebGL. Host under /rpg-unity/ and configure VITE_RPG_UNITY_URL=/rpg-unity/index.html. No credentials are written to the build.");
        }
    }
}
