using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Assertions;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class VerifyEmei
{
    public static void Run()
    {
        PlayerSettings.colorSpace = ColorSpace.Linear;
        ShaderUtil.allowAsyncCompilation = false;
        AudioListener.volume = 0;
        AssetDatabase.DeleteAsset("Assets/本地URP.asset");
        AssetDatabase.DeleteAsset("Assets/本地渲染器.asset");
        var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
        ResourceReloader.ReloadAllNullIn(renderer, "Packages/com.unity.render-pipelines.universal");
        AssetDatabase.CreateAsset(renderer, "Assets/本地渲染器.asset");
        var pipeline = UniversalRenderPipelineAsset.Create(renderer);
        pipeline.supportsCameraDepthTexture = true;
        AssetDatabase.CreateAsset(pipeline, "Assets/本地URP.asset");
        GraphicsSettings.defaultRenderPipeline = pipeline;
        QualitySettings.renderPipeline = pipeline;
        QualitySettings.skinWeights = SkinWeights.FourBones;
        var manifest = LingMaiJiImport.Folder + "/materials.json";
        File.Move(manifest, manifest + ".disabled");
        var rejected = false;
        try
        {
            LingMaiJiImport.Import();
        }
        catch (FileNotFoundException)
        {
            rejected = true;
        }
        finally
        {
            File.Move(manifest + ".disabled", manifest);
        }
        Assert.IsTrue(rejected, "缺少材质说明时必须明确拒绝导入");
        LingMaiJiImport.Import();
        // 重复导入必须复用材质与预制体，不产生第二套资产。
        LingMaiJiImport.Import();
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(LingMaiJiImport.PrefabPath);
        var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var meshes = instance.GetComponentsInChildren<SkinnedMeshRenderer>().OrderBy(r => r.name).ToArray();
        Assert.AreEqual(3, meshes.Length, "Unity 没有正确导入三级蒙皮模型");
        var lod = instance.GetComponent<LODGroup>();
        Assert.AreEqual(3, lod.GetLODs().Length, "距离层级缺失");
        var triangles = meshes.Select(r => r.sharedMesh.triangles.Length / 3).ToArray();
        Debug.Log("Unity 三级三角面：" + string.Join(", ", triangles));
        Assert.IsTrue(triangles[0] == 154536 && triangles[1] < 85000 && triangles[2] < 38000, "Unity 距离网格面数错误");
        foreach (var mesh in meshes)
        {
            Assert.IsTrue(mesh.sharedMesh.bindposes.Length >= 150, "Unity 关节映射丢失");
            Assert.IsTrue(Vector3.Distance(mesh.transform.lossyScale, Vector3.one) < .0001f, "FBX 对象层级残留单位缩放");
            var restPoints = mesh.sharedMesh.vertices.Select(v => mesh.transform.TransformPoint(v)).ToArray();
            var height = restPoints.Max(v => v.y) - restPoints.Min(v => v.y);
            Debug.Log(mesh.name + " 实际静态高度：" + height + "，动画包围高度：" + mesh.bounds.size.y);
            Assert.IsTrue(height > 1.95f && height < 1.97f, "Unity 米制尺寸错误");
            Assert.IsTrue(mesh.sharedMesh.boneWeights.All(w => Mathf.Abs(w.weight0 + w.weight1 + w.weight2 + w.weight3 - 1) < .0002f), "Unity 蒙皮权重错误");
            Assert.IsTrue(mesh.sharedMaterials.All(m => m.shader.name == "Universal Render Pipeline/Lit"), "材质未转换到 URP");
            Assert.IsTrue(mesh.sharedMaterials.All(m => m.shader.isSupported), "URP 材质不能在本机渲染");
        }
        var catalog = JsonUtility.FromJson<LingMaiJiImport.MaterialCatalog>(File.ReadAllText(LingMaiJiImport.Folder + "/materials.json"));
        foreach (var record in catalog.materials)
        {
            var material = AssetDatabase.LoadAssetAtPath<Material>(LingMaiJiImport.Folder + "/材质/" + record.name + ".mat");
            Assert.AreApproximatelyEqual(1 - record.roughness, material.GetFloat("_Smoothness"), "材质粗糙度没有转换");
            if (record.texture.Length > 0)
                Assert.IsNotNull(material.GetTexture("_BaseMap"), "Unity 丢失底色贴图");
            if (record.transparent)
                Assert.IsTrue(material.IsKeywordEnabled("_SURFACE_TYPE_TRANSPARENT") && material.renderQueue == 3000, "眼球透明通道丢失");
        }
        var clips = AssetDatabase.LoadAllAssetsAtPath(LingMaiJiImport.ModelPath).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
        Assert.AreEqual(11, clips.Length, "Unity 没有保存十一种独立动作");
        foreach (var label in new[] { "眨眼", "微笑", "凝神", "关节检查", "行走", "奔跑" })
        {
            var clip = clips.Single(c => c.name.Contains(label));
            var sample = new Mesh();
            clip.SampleAnimation(instance, 0);
            meshes[0].BakeMesh(sample);
            var start = sample.vertices;
            var maximum = 0f;
            foreach (var fraction in new[] { .25f, .5f, .75f })
            {
                clip.SampleAnimation(instance, clip.length * fraction);
                meshes[0].BakeMesh(sample);
                maximum = Mathf.Max(maximum, sample.vertices.Select((v, i) => Vector3.Distance(v, start[i])).Max());
            }
            Assert.IsTrue(maximum > .0005f, "Unity 动作没有产生实际变形：" + label);
            clip.SampleAnimation(instance, clip.length);
            meshes[0].BakeMesh(sample);
            Assert.IsTrue(sample.vertices.Where((v, i) => Vector3.Distance(v, start[i]) > .0001f).Count() == 0, "Unity 动作没有复位：" + label);
            UnityEngine.Object.DestroyImmediate(sample);
        }
        var camera = new GameObject("本地静音预览相机").AddComponent<Camera>();
        camera.transform.position = new Vector3(-3, 2.9f, 6);
        camera.transform.LookAt(new Vector3(0, 1, 0));
        camera.fieldOfView = 24;
        camera.backgroundColor = new Color(.10f, .14f, .16f);
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.GetUniversalAdditionalCameraData();
        var light = new GameObject("预览主光").AddComponent<Light>();
        light.type = LightType.Directional;
        light.transform.rotation = Quaternion.Euler(35, 145, 0);
        light.intensity = 1.4f;
        light.color = new Color(1, .9f, .8f);
        RenderSettings.ambientMode = AmbientMode.Flat;
        RenderSettings.ambientLight = new Color(.25f, .3f, .35f);
        var output = Environment.GetEnvironmentVariable("LINGMAIJI_PREVIEW_OUT");
        Directory.CreateDirectory(output);
        var target = new RenderTexture(960, 960, 24);
        camera.targetTexture = target;
        // 新建 URP 管线的首个渲染请求用于初始化，验收从下一帧开始。
        lod.ForceLOD(0);
        RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        for (var level = 0; level < 3; level++)
        {
            lod.ForceLOD(level);
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            RenderTexture.active = target;
            var image = new Texture2D(960, 960, TextureFormat.RGB24, false);
            image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
            image.Apply();
            File.WriteAllBytes(Path.Combine(output, "emei-unity-lod" + level + ".jpg"), image.EncodeToJPG(88));
            Assert.IsTrue(image.GetPixels().Count(c => c.r > .2f && c.g > .2f && c.b > .2f) > 10000, "本地渲染没有显示角色");
            Assert.IsTrue(image.GetPixels().Count(c => c.r > .15f && c.b > c.r * 1.15f && c.g > c.r * 1.15f) > 1000, "渲染缺少青黛织物，可能仍显示临时着色器");
            Assert.IsTrue(image.GetPixels().Count(c => c.r > .55f && c.g > .55f && c.b > .5f) > 10000, "渲染缺少月白衣料");
            UnityEngine.Object.DestroyImmediate(image);
        }
        lod.ForceLOD(-1);
        camera.targetTexture = null;
        RenderTexture.active = null;
        UnityEngine.Object.DestroyImmediate(target);
        var report = "{\n  \"Unity版本\": \"" + Application.unityVersion + "\",\n  \"渲染管线\": \"URP 14\",\n  \"三级三角面\": [" + string.Join(", ", triangles) + "],\n  \"独立动作\": 11,\n  \"静音\": true,\n  \"检查结果\": \"通过\"\n}\n";
        File.WriteAllText(Path.Combine(output, "峨嵋Unity检查.json"), report);
        Debug.Log("Unity 本地回读、材质、距离层级、动作变形与静音渲染检查通过。");
    }
}
