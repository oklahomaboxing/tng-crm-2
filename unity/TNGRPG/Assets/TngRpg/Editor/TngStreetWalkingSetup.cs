using System;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using TngRpg.Preview;

namespace TngRpg.Editor
{
    public static class TngStreetWalkingSetup
    {
        [MenuItem("Tools/TNG RPG/Set up grounded street walking")]
        static void Setup()
        {
            if (EditorApplication.isPlaying)
            { EditorUtility.DisplayDialog("Stop Play first", "Stop Play and select fighter 1 in the Hierarchy.", "OK"); return; }
            var fighter = Selection.activeGameObject;
            var movement = fighter ? fighter.GetComponent<TngBoxerMovement>() : null;
            if (!fighter || !fighter.scene.IsValid() || !movement)
            { EditorUtility.DisplayDialog("Select the fighter", "Select fighter 1 with its existing Tng Boxer Movement component.", "OK"); return; }
            var serialized = new SerializedObject(movement);
            if (serialized.FindProperty("useGroundedWalking") == null || serialized.FindProperty("groundController") == null)
            { EditorUtility.DisplayDialog("Updated movement script missing", "Reimport the package with Select All, including Runtime/TngBoxerMovement.cs, and wait for compilation.", "OK"); return; }
            if ((fighter.transform.lossyScale - Vector3.one).sqrMagnitude > .001f || Vector3.Dot(fighter.transform.up, Vector3.up) < .99f)
            { EditorUtility.DisplayDialog("Keep the rig upright at scale 1", "Apply model scale in the import settings. The movement target must be upright with world scale 1,1,1.", "OK"); return; }
            if (fighter.GetComponent<Rigidbody>())
            { EditorUtility.DisplayDialog("Existing Rigidbody needs review", "This setup uses Character Controller movement. Review/remove the existing Rigidbody before installing a second physics driver.", "OK"); return; }
            foreach (var collider in fighter.GetComponents<Collider>())
                if (!(collider is CharacterController) && !collider.isTrigger)
                { EditorUtility.DisplayDialog("Existing solid collider needs review", "Keep one solid player body. Review the existing collider before adding a Character Controller.", "OK"); return; }
            bool found = false; Bounds bounds = default;
            foreach (var renderer in fighter.GetComponentsInChildren<Renderer>())
            {
                if (!renderer.enabled || !(renderer is SkinnedMeshRenderer || renderer is MeshRenderer)) continue;
                if (!found) { bounds = renderer.bounds; found = true; } else bounds.Encapsulate(renderer.bounds);
            }
            if (!found || bounds.size.y < 1f || bounds.size.y > 2.7f)
            { EditorUtility.DisplayDialog("Check character dimensions", "The visible boxer should have realistic meter-scale height. Review model import units before applying physics.", "OK"); return; }
            Undo.IncrementCurrentGroup(); int group = Undo.GetCurrentGroup(); Undo.SetCurrentGroupName("Set up grounded street walking");
            var controller = fighter.GetComponent<CharacterController>();
            if (!controller) controller = Undo.AddComponent<CharacterController>(fighter);
            Undo.RecordObject(controller, "Configure player capsule");
            controller.height = bounds.size.y;
            controller.radius = Mathf.Clamp(bounds.size.y * .14f, .22f, .34f);
            controller.center = fighter.transform.InverseTransformPoint(bounds.center);
            controller.skinWidth = .035f; controller.stepOffset = .28f; controller.slopeLimit = 45f;
            controller.minMoveDistance = 0; controller.detectCollisions = true; controller.enabled = true;
            Undo.RecordObject(movement, "Use grounded movement");
            serialized.Update();
            serialized.FindProperty("movementTarget").objectReferenceValue = fighter.transform;
            serialized.FindProperty("groundController").objectReferenceValue = controller;
            serialized.FindProperty("useGroundedWalking").boolValue = true;
            serialized.FindProperty("limitToTrainingArea").boolValue = true;
            serialized.FindProperty("halfWidth").floatValue = 20;
            serialized.FindProperty("halfDepth").floatValue = 20;
            serialized.ApplyModifiedProperties();
            int enabled = 0, seen = 0;
            foreach (var component in UnityEngine.Object.FindObjectsByType<MonoBehaviour>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                if (!component || !component.isActiveAndEnabled || component.GetType().FullName != "CesiumForUnity.Cesium3DTileset") continue;
                seen++;
                var property = component.GetType().GetProperty("createPhysicsMeshes");
                if (property == null || !property.CanWrite) continue;
                try
                {
                    if (!(bool)property.GetValue(component))
                    { Undo.RecordObject(component, "Enable Cesium street physics"); property.SetValue(component, true); EditorUtility.SetDirty(component); PrefabUtility.RecordPrefabInstancePropertyModifications(component); if (component.gameObject.scene.IsValid()) EditorSceneManager.MarkSceneDirty(component.gameObject.scene); }
                    enabled++;
                }
                catch (Exception e) { Debug.LogWarning("Could not enable tileset physics. Enable Create Physics Meshes manually: " + e.Message, component); }
            }
            EditorUtility.SetDirty(controller); EditorUtility.SetDirty(movement);
            PrefabUtility.RecordPrefabInstancePropertyModifications(controller); PrefabUtility.RecordPrefabInstancePropertyModifications(movement);
            EditorSceneManager.MarkSceneDirty(fighter.scene); Undo.CollapseUndoOperations(group);
            EditorUtility.DisplayDialog("Grounded walking configured", "Save and Play. Wait for the street collider before moving. The test area is 20 m in each direction. Cesium tilesets with physics enabled: " + enabled + "/" + seen + ". If waiting persists, inspect Create Physics Meshes and the Console. Animations and map tokens were not changed.", "OK");
        }
    }
}
