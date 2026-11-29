using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TngRpg.Editor
{
    /// <summary>Places the authored venue mesh and assigns its supplied URP/Standard surfaces.</summary>
    public static class TngVenueAssetSetup
    {
        const string Root = "Assets/TngRpg/Venue/";
        [Serializable] sealed class MaterialList { public MaterialSpec[] materials; }
        [Serializable] sealed class MaterialSpec
        {
            public string name, texture;
            public float[] color;
            public float roughness, metallic, emission, tileX, tileY;
            public bool normal;
        }
        [MenuItem("Tools/TNG RPG/Place authored TNG gym and ring")]
        static void Place()
        {
            if (EditorApplication.isPlaying) { EditorUtility.DisplayDialog("Stop Play first", "Save and stop Play before placing the venue.", "OK"); return; }
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(Root + "TNGBoxingVenue.fbx");
            var metadata = AssetDatabase.LoadAssetAtPath<TextAsset>(Root + "materials.json");
            var shader = Shader.Find("Universal Render Pipeline/Lit");
            if (!shader) shader = Shader.Find("Standard");
            if (!model || !metadata || !shader) { EditorUtility.DisplayDialog("Venue files missing", "Import the entire Assets/TngRpg/Venue folder and its textures before running setup.", "OK"); return; }
            var selected = Selection.activeGameObject;
            bool moveFighter = selected && selected.scene.IsValid() && selected.GetComponentInChildren<Animator>();
            const string generated = "Assets/TngRpgGenerated";
            if (!AssetDatabase.IsValidFolder(generated)) AssetDatabase.CreateFolder("Assets", "TngRpgGenerated");
            const string folder = generated + "/VenueMaterials";
            if (!AssetDatabase.IsValidFolder(folder)) AssetDatabase.CreateFolder(generated, "VenueMaterials");
            string normalPath = Root + "Textures/SurfaceNormal.png";
            var normalImporter = AssetImporter.GetAtPath(normalPath) as TextureImporter;
            if (normalImporter && normalImporter.textureType != TextureImporterType.NormalMap)
            { normalImporter.textureType = TextureImporterType.NormalMap; normalImporter.SaveAndReimport(); }
            var normal = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            var materials = new Dictionary<string, Material>();
            var specs = JsonUtility.FromJson<MaterialList>(metadata.text);
            foreach (var spec in specs.materials)
            {
                string path = folder + "/" + spec.name + ".mat";
                var material = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (!material)
                {
                    material = new Material(shader); material.name = spec.name;
                    bool textured = !string.IsNullOrEmpty(spec.texture);
                    Color color = textured ? Color.white : new Color(spec.color[0], spec.color[1], spec.color[2]);
                    if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", color);
                    if (material.HasProperty("_Color")) material.SetColor("_Color", color);
                    if (textured)
                    {
                        var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(Root + "Textures/" + spec.texture + ".png");
                        foreach (string property in new[] { "_BaseMap", "_MainTex" }) if (material.HasProperty(property))
                        { material.SetTexture(property, texture); material.SetTextureScale(property, new Vector2(spec.tileX, spec.tileY)); }
                    }
                    if (material.HasProperty("_Metallic")) material.SetFloat("_Metallic", spec.metallic);
                    if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", 1 - spec.roughness);
                    if (material.HasProperty("_Glossiness")) material.SetFloat("_Glossiness", 1 - spec.roughness);
                    if (spec.normal && normal && material.HasProperty("_BumpMap"))
                    { material.SetTexture("_BumpMap", normal); material.SetFloat("_BumpScale", .25f); material.EnableKeyword("_NORMALMAP"); }
                    if (spec.emission > 0 && material.HasProperty("_EmissionColor"))
                    { material.SetColor("_EmissionColor", color * spec.emission); material.EnableKeyword("_EMISSION"); }
                    AssetDatabase.CreateAsset(material, path);
                }
                materials.Add(spec.name, material); // Preserve user edits to previously generated materials.
            }
            var venue = (GameObject)PrefabUtility.InstantiatePrefab(model);
            Undo.RegisterCreatedObjectUndo(venue, "Place TNG venue"); venue.name = "TNG Boxing Venue";
            foreach (var renderer in venue.GetComponentsInChildren<Renderer>(true))
            {
                var slots = renderer.sharedMaterials;
                for (int i = 0; i < slots.Length; i++) if (slots[i] && materials.TryGetValue(slots[i].name, out var replacement)) slots[i] = replacement;
                renderer.sharedMaterials = slots; PrefabUtility.RecordPrefabInstancePropertyModifications(renderer);
            }
            if (moveFighter)
                foreach (var marker in venue.GetComponentsInChildren<Transform>(true)) if (marker.name == "TNG_GymSpawn")
                { Undo.RecordObject(selected.transform, "Place fighter on training floor"); selected.transform.position = marker.position; PrefabUtility.RecordPrefabInstancePropertyModifications(selected.transform); break; }
            AssetDatabase.SaveAssets(); EditorSceneManager.MarkSceneDirty(venue.scene); Selection.activeGameObject = venue;
            EditorUtility.DisplayDialog("Venue placed", "Save and inspect the materials, scale, lighting and camera. TNG_GymSpawn and TNG_RingSpawn mark floor and canvas heights. This places real environment geometry; it does not start a bout or change the live build.", "OK");
        }
    }
}
