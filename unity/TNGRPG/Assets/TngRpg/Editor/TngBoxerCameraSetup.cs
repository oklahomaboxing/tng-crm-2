using System;
using TngRpg.Preview;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TngRpg.Editor
{
    public sealed class TngBoxerCameraSetup : EditorWindow
    {
        GameObject fighter;
        Camera gameCamera;
        [MenuItem("Tools/TNG RPG/Frame David camera")]
        static void Open()
        {
            var w = GetWindow<TngBoxerCameraSetup>("Boxing camera");
            w.fighter = Selection.activeGameObject; w.gameCamera = Camera.main;
        }
        void OnGUI()
        {
            EditorGUILayout.HelpBox("Frames the real boxer closer and follows his root during movement. Uses your existing camera; no model, animation, material or audio listener is added.",MessageType.Info);
            fighter = (GameObject)EditorGUILayout.ObjectField("Scene fighter",fighter,typeof(GameObject),true);
            gameCamera = (Camera)EditorGUILayout.ObjectField("Game camera",gameCamera,typeof(Camera),true);
            using(new EditorGUI.DisabledScope(EditorApplication.isPlaying || !fighter || !gameCamera))
                if(GUILayout.Button("Frame boxer and enable follow"))
                    try { Setup(); }
                    catch(Exception e) { EditorUtility.DisplayDialog("Camera setup needs review",e.Message,"OK"); }
        }
        void Setup()
        {
            if(!fighter.scene.IsValid() || !gameCamera.gameObject.scene.IsValid() || gameCamera.gameObject.scene != fighter.scene)
                throw new InvalidOperationException("Choose fighter 1 and its game camera from the same open scene.");
            if(gameCamera.transform==fighter.transform || gameCamera.transform.IsChildOf(fighter.transform))
                throw new InvalidOperationException("Choose an independent game camera, not a camera parented to the fighter.");
            bool hasBounds=false;Bounds bounds=default;
            foreach(var renderer in fighter.GetComponentsInChildren<Renderer>())
            {
                if(!renderer.enabled || !(renderer is SkinnedMeshRenderer || renderer is MeshRenderer))continue;
                if(!hasBounds){bounds=renderer.bounds;hasBounds=true;}else bounds.Encapsulate(renderer.bounds);
            }
            if(!hasBounds || bounds.size.y<.2f)throw new InvalidOperationException("The fighter needs its visible body mesh so the camera can measure his height.");
            Undo.IncrementCurrentGroup();int group=Undo.GetCurrentGroup();Undo.SetCurrentGroupName("Frame boxing camera");
            Undo.RecordObject(gameCamera,"Set boxing camera lens");Undo.RecordObject(gameCamera.transform,"Frame fighter");
            var follow=gameCamera.GetComponent<TngBoxerCamera>();
            if(!follow)follow=Undo.AddComponent<TngBoxerCamera>(gameCamera.gameObject);
            Undo.RecordObject(follow,"Configure camera follow");
            follow.fighter=fighter.transform;follow.localFocus=fighter.transform.InverseTransformPoint(bounds.center);
            follow.fighterHeight=bounds.size.y;follow.depthPadding=Mathf.Max(.15f,bounds.extents.z);
            follow.verticalFill=.62f;follow.screenX=.7f;follow.followSpeed=12;follow.enabled=true;
            gameCamera.orthographic=false;gameCamera.fieldOfView=50;gameCamera.nearClipPlane=.05f;follow.Snap();
            foreach(var obj in new UnityEngine.Object[]{gameCamera,gameCamera.transform,follow})
            {EditorUtility.SetDirty(obj);PrefabUtility.RecordPrefabInstancePropertyModifications(obj);}
            EditorSceneManager.MarkSceneDirty(fighter.scene);Undo.CollapseUndoOperations(group);
            EditorUtility.DisplayDialog("Closer camera ready","Save and Play. David should fill much more of the view and the camera follows him. Check punches and movement, then make a new Web build to update TNGOS. The already uploaded build is unchanged.","OK");
        }
    }
}
