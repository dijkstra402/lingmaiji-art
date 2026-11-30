using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

public static class LingMaiJiImport
{
    public const string Folder = "Assets/LingMaiJi/CHR_M01_EM01";
    public const string ModelPath = Folder + "/CHR_M01_EM01.fbx";
    public const string PrefabPath = Folder + "/峨嵋守脉剑修.prefab";

    [Serializable]
    public sealed class MaterialRecord
    {
        public string name;
        public float[] color;
        public string texture;
        public float metallic;
        public float roughness;
        public bool transparent;
    }

    [Serializable]
    public sealed class MaterialCatalog
    {
        public MaterialRecord[] materials;
    }

    [MenuItem("灵脉纪/导入峨嵋守脉剑修")]
    public static void Import()
    {
        if (!File.Exists(ModelPath) || !File.Exists(Folder + "/materials.json"))
            throw new FileNotFoundException("请先把完整 FBX 导出目录复制到 " + Folder);
        var shader = Shader.Find("Universal Render Pipeline/Lit");
        if (shader == null)
            throw new InvalidOperationException("当前工程需要先安装并启用 URP 14。");
        var catalog = JsonUtility.FromJson<MaterialCatalog>(File.ReadAllText(Folder + "/materials.json"));
        Directory.CreateDirectory(Folder + "/材质");
        AssetDatabase.Refresh();
        var importer = (ModelImporter)AssetImporter.GetAtPath(ModelPath);
        importer.animationType = ModelImporterAnimationType.Generic;
        importer.importAnimation = true;
        importer.animationCompression = ModelImporterAnimationCompression.Off;
        importer.optimizeGameObjects = false;
        importer.globalScale = 1;
        importer.skinWeights = ModelImporterSkinWeights.Standard;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
        foreach (var record in catalog.materials)
        {
            var path = Folder + "/材质/" + record.name + ".mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material == null)
            {
                material = new Material(shader);
                AssetDatabase.CreateAsset(material, path);
            }
            material.shader = shader;
            var color = new Color(record.color[0], record.color[1], record.color[2], record.color[3]);
            material.SetColor("_BaseColor", PlayerSettings.colorSpace == ColorSpace.Linear ? color.gamma : color);
            material.SetTexture("_BaseMap", record.texture.Length == 0 ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(Folder + "/textures/" + record.texture));
            material.SetFloat("_Metallic", record.metallic);
            material.SetFloat("_Smoothness", 1 - record.roughness);
            material.SetFloat("_Cull", (float)CullMode.Off);
            material.SetFloat("_Surface", record.transparent ? 1 : 0);
            material.SetFloat("_SrcBlend", record.transparent ? (float)BlendMode.SrcAlpha : (float)BlendMode.One);
            material.SetFloat("_DstBlend", record.transparent ? (float)BlendMode.OneMinusSrcAlpha : (float)BlendMode.Zero);
            material.SetFloat("_ZWrite", record.transparent ? 0 : 1);
            material.SetOverrideTag("RenderType", record.transparent ? "Transparent" : "Opaque");
            material.renderQueue = record.transparent ? (int)RenderQueue.Transparent : (int)RenderQueue.Geometry;
            if (record.transparent)
                material.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            if (!record.transparent)
                material.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
            EditorUtility.SetDirty(material);
            importer.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), record.name), material);
        }
        importer.SaveAndReimport();
        var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
        var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
        var renderers = instance.GetComponentsInChildren<SkinnedMeshRenderer>();
        var group = instance.GetComponent<LODGroup>();
        if (group == null)
            group = instance.AddComponent<LODGroup>();
        var heights = new[] { .6f, .25f, .03f };
        group.SetLODs(Enumerable.Range(0, 3).Select(i => new LOD(heights[i], renderers.Where(r => r.name.EndsWith("_LOD" + i)).Cast<Renderer>().ToArray())).ToArray());
        group.RecalculateBounds();
        PrefabUtility.SaveAsPrefabAsset(instance, PrefabPath);
        UnityEngine.Object.DestroyImmediate(instance);
        AssetDatabase.SaveAssets();
        Debug.Log("峨嵋剑修的 URP 材质、完整动作与三级距离预制体已导入。");
    }
}
