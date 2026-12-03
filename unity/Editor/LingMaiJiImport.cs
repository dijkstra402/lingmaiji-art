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
        public string normalTexture;
        public float normalScale;
        public string surfaceTexture;
        public float metallic;
        public float roughness;
        public float specular;
        public string alphaMode;
        public float[] emissionColor;
        public float emissionStrength;
    }

    [Serializable]
    public sealed class MaterialCatalog
    {
        public MaterialRecord[] materials;
        public int[] triangles;
        public string awakeningMesh;
    }

    [MenuItem("灵脉纪/导入峨嵋守脉剑修")]
    public static void Import()
    {
        ImportAsset(Folder, "CHR_M01_EM01", "峨嵋守脉剑修");
    }

    [MenuItem("灵脉纪/导入镇脉神将")]
    public static void ImportGuardian()
    {
        ImportAsset("Assets/LingMaiJi/GOD_ZM", "GOD_ZM", "镇脉神将");
    }

    [MenuItem("灵脉纪/导入行脚土地")]
    public static void ImportEarthgod()
    {
        ImportAsset("Assets/LingMaiJi/GOD_TD", "GOD_TD", "行脚土地");
    }

    [MenuItem("灵脉纪/导入祝融")]
    public static void ImportZhurong()
    {
        ImportAsset("Assets/LingMaiJi/GOD_ZR", "GOD_ZR", "祝融");
    }

    [MenuItem("灵脉纪/导入玄冥")]
    public static void ImportXuanming()
    {
        ImportAsset("Assets/LingMaiJi/GOD_XM", "GOD_XM", "玄冥");
    }

    [MenuItem("灵脉纪/导入句芒")]
    public static void ImportJumang()
    {
        ImportAsset("Assets/LingMaiJi/GOD_JM", "GOD_JM", "句芒");
    }

    [MenuItem("灵脉纪/导入蓐收")]
    public static void ImportRushou()
    {
        ImportAsset("Assets/LingMaiJi/GOD_RS", "GOD_RS", "蓐收");
    }

    [MenuItem("灵脉纪/导入成女精修底模")]
    public static void ImportFemale()
    {
        ImportAsset("Assets/LingMaiJi/BODY_AdultFemaleRefined", "BODY_AdultFemaleRefined", "成女精修底模");
    }

    [MenuItem("灵脉纪/导入后土")]
    public static void ImportHoutu()
    {
        ImportAsset("Assets/LingMaiJi/GOD_HT", "GOD_HT", "后土");
    }

    static void ImportAsset(string folder, string asset, string displayName)
    {
        var modelPath = folder + "/" + asset + ".fbx";
        if (!File.Exists(modelPath) || !File.Exists(folder + "/materials.json"))
            throw new FileNotFoundException("请先把完整 FBX 导出目录复制到 " + folder);
        var shader = Shader.Find("Universal Render Pipeline/Lit");
        if (shader == null)
            throw new InvalidOperationException("当前工程需要先安装并启用 URP 14。");
        var catalog = JsonUtility.FromJson<MaterialCatalog>(File.ReadAllText(folder + "/materials.json"));
        if (catalog.materials.Any(r => r.surfaceTexture == null || r.alphaMode != "OPAQUE" && r.alphaMode != "MASK" && r.alphaMode != "BLEND"))
            throw new InvalidDataException("材质包格式不一致，请使用当前导出脚本重新生成完整目录。");
        Directory.CreateDirectory(folder + "/材质");
        AssetDatabase.Refresh();
        foreach (var record in catalog.materials)
        {
            var transparent = record.alphaMode == "BLEND";
            var path = folder + "/材质/" + record.name + ".mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material == null)
            {
                material = new Material(shader);
                AssetDatabase.CreateAsset(material, path);
            }
            material.shader = shader;
            var color = new Color(record.color[0], record.color[1], record.color[2], record.color[3]);
            material.SetColor("_BaseColor", PlayerSettings.colorSpace == ColorSpace.Linear ? color.gamma : color);
            material.SetTexture("_BaseMap", record.texture.Length == 0 ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(folder + "/textures/" + record.texture));
            if (record.normalTexture.Length > 0)
            {
                var normalPath = folder + "/textures/" + record.normalTexture;
                var normalImporter = (TextureImporter)AssetImporter.GetAtPath(normalPath);
                if (normalImporter.textureType != TextureImporterType.NormalMap || normalImporter.sRGBTexture)
                {
                    normalImporter.textureType = TextureImporterType.NormalMap;
                    normalImporter.sRGBTexture = false;
                    normalImporter.SaveAndReimport();
                }
                material.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath));
                material.SetFloat("_BumpScale", record.normalScale);
                material.EnableKeyword("_NORMALMAP");
            }
            if (record.normalTexture.Length == 0)
            {
                material.SetTexture("_BumpMap", null);
                material.DisableKeyword("_NORMALMAP");
            }
            material.SetFloat("_Metallic", record.metallic);
            material.SetFloat("_WorkflowMode", record.metallic == 0 ? 0 : 1);
            if (record.metallic == 0)
            {
                material.EnableKeyword("_SPECULAR_SETUP");
                var reflectance = new Color(.08f * record.specular, .08f * record.specular, .08f * record.specular);
                material.SetColor("_SpecColor", PlayerSettings.colorSpace == ColorSpace.Linear ? reflectance.gamma : reflectance);
            }
            if (record.metallic > 0)
                material.DisableKeyword("_SPECULAR_SETUP");
            material.SetFloat("_Smoothness", 1 - record.roughness);
            var surfaceProperty = record.metallic == 0 ? "_SpecGlossMap" : "_MetallicGlossMap";
            material.SetTexture("_SpecGlossMap", null);
            material.SetTexture("_MetallicGlossMap", null);
            material.DisableKeyword("_METALLICSPECGLOSSMAP");
            if (record.surfaceTexture.Length > 0)
            {
                var surfacePath = folder + "/textures/" + record.surfaceTexture;
                var surfaceImporter = (TextureImporter)AssetImporter.GetAtPath(surfacePath);
                surfaceImporter.sRGBTexture = false;
                surfaceImporter.textureCompression = TextureImporterCompression.Uncompressed;
                surfaceImporter.SaveAndReimport();
                material.SetTexture(surfaceProperty, AssetDatabase.LoadAssetAtPath<Texture2D>(surfacePath));
                material.SetFloat("_Smoothness", 1);
                material.SetFloat("_SmoothnessTextureChannel", 0);
                material.DisableKeyword("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A");
                material.EnableKeyword("_METALLICSPECGLOSSMAP");
            }
            if (record.emissionStrength > 0)
            {
                var emission = new Color(record.emissionColor[0], record.emissionColor[1], record.emissionColor[2]);
                material.SetColor("_EmissionColor", (PlayerSettings.colorSpace == ColorSpace.Linear ? emission.gamma : emission) * record.emissionStrength);
                material.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                material.EnableKeyword("_EMISSION");
            }
            if (record.emissionStrength == 0)
            {
                material.SetColor("_EmissionColor", Color.black);
                material.globalIlluminationFlags = MaterialGlobalIlluminationFlags.EmissiveIsBlack;
                material.DisableKeyword("_EMISSION");
            }
            material.SetFloat("_Cull", (float)CullMode.Off);
            material.SetFloat("_Surface", transparent ? 1 : 0);
            material.SetFloat("_SrcBlend", transparent ? (float)BlendMode.SrcAlpha : (float)BlendMode.One);
            material.SetFloat("_DstBlend", transparent ? (float)BlendMode.OneMinusSrcAlpha : (float)BlendMode.Zero);
            material.SetFloat("_ZWrite", transparent ? 0 : 1);
            material.SetFloat("_AlphaClip", record.alphaMode == "MASK" ? 1 : 0);
            material.SetFloat("_AlphaToMask", record.alphaMode == "MASK" ? 1 : 0);
            material.SetFloat("_Cutoff", .5f);
            material.SetOverrideTag("RenderType", transparent ? "Transparent" : record.alphaMode == "MASK" ? "TransparentCutout" : "Opaque");
            material.renderQueue = transparent ? (int)RenderQueue.Transparent : record.alphaMode == "MASK" ? (int)RenderQueue.AlphaTest : (int)RenderQueue.Geometry;
            if (transparent)
                material.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            if (!transparent)
                material.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
            if (record.alphaMode == "MASK")
                material.EnableKeyword("_ALPHATEST_ON");
            if (record.alphaMode != "MASK")
                material.DisableKeyword("_ALPHATEST_ON");
            EditorUtility.SetDirty(material);
        }
        AssetDatabase.SaveAssets();
        // 纹理重导入会刷新依赖模型，全部完成后再统一提交模型配置和材质映射。
        var importer = (ModelImporter)AssetImporter.GetAtPath(modelPath);
        importer.animationType = ModelImporterAnimationType.Generic;
        importer.importAnimation = true;
        importer.importBlendShapes = true;
        importer.importNormals = ModelImporterNormals.Import;
        importer.importBlendShapeNormals = ModelImporterNormals.None;
        importer.animationCompression = ModelImporterAnimationCompression.Off;
        importer.optimizeGameObjects = false;
        importer.globalScale = 1;
        importer.skinWeights = ModelImporterSkinWeights.Standard;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
        foreach (var record in catalog.materials)
            importer.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), record.name), AssetDatabase.LoadAssetAtPath<Material>(folder + "/材质/" + record.name + ".mat"));
        importer.SaveAndReimport();
        var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
        var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
        var renderers = instance.GetComponentsInChildren<SkinnedMeshRenderer>();
        if (!string.IsNullOrEmpty(catalog.awakeningMesh))
            renderers.Single(r => r.name == catalog.awakeningMesh).gameObject.SetActive(false);
        var group = instance.GetComponent<LODGroup>();
        if (group == null)
            group = instance.AddComponent<LODGroup>();
        var heights = new[] { .6f, .25f, .03f };
        group.SetLODs(Enumerable.Range(0, 3).Select(i => new LOD(heights[i], renderers.Where(r => r.name.EndsWith("_LOD" + i)).Cast<Renderer>().ToArray())).ToArray());
        group.RecalculateBounds();
        PrefabUtility.SaveAsPrefabAsset(instance, folder + "/" + displayName + ".prefab");
        UnityEngine.Object.DestroyImmediate(instance);
        AssetDatabase.SaveAssets();
        Debug.Log(displayName + "的 URP 材质、完整动作与三级距离预制体已导入。");
    }
}
