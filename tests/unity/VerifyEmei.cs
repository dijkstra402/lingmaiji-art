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
        pipeline.msaaSampleCount = 4;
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
        var originalJson = File.ReadAllText(manifest);
        var invalidCatalog = JsonUtility.FromJson<LingMaiJiImport.MaterialCatalog>(originalJson);
        invalidCatalog.materials[0].alphaMode = "无效";
        File.WriteAllText(manifest, JsonUtility.ToJson(invalidCatalog));
        rejected = false;
        try
        {
            LingMaiJiImport.Import();
        }
        catch (InvalidDataException)
        {
            rejected = true;
        }
        finally
        {
            File.WriteAllText(manifest, originalJson);
        }
        Assert.IsTrue(rejected, "旧格式或无效透明方式必须明确拒绝导入");
        LingMaiJiImport.Import();
        var modelImporter = (ModelImporter)AssetImporter.GetAtPath(LingMaiJiImport.ModelPath);
        modelImporter.importNormals = ModelImporterNormals.Calculate;
        modelImporter.SaveAndReimport();
        // 重复导入必须复用材质与预制体，不产生第二套资产。
        LingMaiJiImport.Import();
        Assert.AreEqual(ModelImporterNormals.Import, ((ModelImporter)AssetImporter.GetAtPath(LingMaiJiImport.ModelPath)).importNormals, "重新导入没有恢复原始网格法线");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(LingMaiJiImport.PrefabPath);
        var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var meshes = instance.GetComponentsInChildren<SkinnedMeshRenderer>().OrderBy(r => r.name).ToArray();
        Assert.AreEqual(3, meshes.Length, "Unity 没有正确导入三级蒙皮模型");
        var lod = instance.GetComponent<LODGroup>();
        Assert.AreEqual(3, lod.GetLODs().Length, "距离层级缺失");
        var triangles = meshes.Select(r => r.sharedMesh.triangles.Length / 3).ToArray();
        var catalog = JsonUtility.FromJson<LingMaiJiImport.MaterialCatalog>(File.ReadAllText(LingMaiJiImport.Folder + "/materials.json"));
        Debug.Log("Unity 三级三角面：" + string.Join(", ", triangles));
        Assert.IsTrue(triangles.SequenceEqual(catalog.triangles) && triangles[1] < triangles[0] * .55f && triangles[2] < triangles[0] * .25f, "Unity 距离网格面数错误");
        foreach (var mesh in meshes)
        {
            // 同次更新内连续渲染动作时，要求原生蒙皮逐次重算骨骼矩阵。
            mesh.forceMatrixRecalculationPerRender = true;
            Assert.IsTrue(mesh.sharedMesh.bindposes.Length >= 150, "Unity 关节映射丢失");
            Assert.IsTrue(Vector3.Distance(mesh.transform.lossyScale, Vector3.one) < .0001f, "FBX 对象层级残留单位缩放");
            var restPoints = mesh.sharedMesh.vertices.Select(v => mesh.transform.TransformPoint(v)).ToArray();
            var height = restPoints.Max(v => v.y) - restPoints.Min(v => v.y);
            Debug.Log(mesh.name + " 实际静态高度：" + height + "，动画包围高度：" + mesh.bounds.size.y);
            var skinSlot = Array.FindIndex(mesh.sharedMaterials, m => m.name == "剑修_皮肤");
            var skinTop = mesh.sharedMesh.GetTriangles(skinSlot).Max(i => restPoints[i].y);
            Assert.IsTrue(skinTop > 1.815f && skinTop < 1.825f && Mathf.Abs(restPoints.Min(v => v.y)) < .001f, "Unity 人体米制尺寸或脚底位置错误");
            Assert.IsTrue(mesh.sharedMesh.boneWeights.All(w => Mathf.Abs(w.weight0 + w.weight1 + w.weight2 + w.weight3 - 1) < .0002f), "Unity 蒙皮权重错误");
            var normals = mesh.sharedMesh.normals;
            Assert.IsTrue(normals.Length == mesh.sharedMesh.vertexCount && normals.All(v => Mathf.Abs(v.sqrMagnitude - 1) < .001f), "Unity 网格法线缺失或不是单位向量");
            Assert.IsTrue(mesh.sharedMaterials.All(m => m.shader.name == "Universal Render Pipeline/Lit"), "材质未转换到 URP");
            Assert.IsTrue(mesh.sharedMaterials.All(m => m.shader.isSupported), "URP 材质不能在本机渲染");
        }
        foreach (var record in catalog.materials)
        {
            var material = AssetDatabase.LoadAssetAtPath<Material>(LingMaiJiImport.Folder + "/材质/" + record.name + ".mat");
            Assert.AreApproximatelyEqual(1 - record.roughness, material.GetFloat("_Smoothness"), "材质粗糙度没有转换");
            Assert.AreEqual(record.metallic == 0, material.IsKeywordEnabled("_SPECULAR_SETUP"), "非金属高光工作流错误");
            if (record.metallic == 0)
            {
                var specular = material.GetColor("_SpecColor");
                Assert.AreApproximatelyEqual(.08f * record.specular, PlayerSettings.colorSpace == ColorSpace.Linear ? specular.linear.r : specular.r, "源材质高光强度丢失");
            }
            if (record.texture.Length > 0)
                Assert.IsNotNull(material.GetTexture("_BaseMap"), "Unity 丢失底色贴图");
            if (record.name == "剑修_皮肤")
            {
                var skinTexture = material.GetTexture("_BaseMap");
                Assert.IsTrue(skinTexture.width == 2048 && skinTexture.height == 2048, "Unity 缩小了近景皮肤底色");
            }
            if (record.normalTexture.Length > 0)
            {
                Assert.IsTrue(material.IsKeywordEnabled("_NORMALMAP"), "Unity 没有启用切线空间法线");
                Assert.IsNotNull(material.GetTexture("_BumpMap"), "Unity 法线贴图缺失");
                Assert.AreApproximatelyEqual(record.normalScale, material.GetFloat("_BumpScale"), "Unity 法线强度错误");
                var normalImporter = (TextureImporter)AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(material.GetTexture("_BumpMap")));
                Assert.IsTrue(normalImporter.textureType == TextureImporterType.NormalMap && !normalImporter.sRGBTexture, "法线被作为普通颜色图片导入");
            }
            if (record.alphaMode == "MASK")
                Assert.IsTrue(material.IsKeywordEnabled("_ALPHATEST_ON") && material.renderQueue == 2450, "发际没有使用写入深度的裁切材质");
            if (record.alphaMode == "BLEND")
                Assert.IsTrue(material.IsKeywordEnabled("_SURFACE_TYPE_TRANSPARENT") && material.renderQueue == 3000, "眼球透明通道丢失");
        }
        var clips = AssetDatabase.LoadAllAssetsAtPath(LingMaiJiImport.ModelPath).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
        Assert.AreEqual(11, clips.Length, "Unity 没有保存十一种独立动作");
        foreach (var label in new[] { "眨眼", "微笑", "凝神", "关节检查", "行走", "奔跑", "挥剑" })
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
        foreach (var label in new[] { "行走", "奔跑" })
        {
            var clip = clips.Single(c => c.name.Contains(label));
            var strength = label == "奔跑" ? 1f : .625f;
            clip.SampleAnimation(instance, clip.length * .75f);
            foreach (var side in new[] { "L", "R" })
            {
                var sash = meshes[0].bones.Single(b => b.name == "sash0." + side);
                var panel = meshes[0].bones.Single(b => b.name == "cloth_front0." + side);
                var delta = sash.position - panel.position;
                Assert.IsTrue(Mathf.Abs(delta.y + .020f * strength) < .0002f && Mathf.Abs(new Vector2(delta.x, delta.z).magnitude - .010f * strength) < .0002f, "游戏端没有保留飘带位置修正：" + label + side);
            }
            clip.SampleAnimation(instance, 0);
        }
        var runClip = clips.Single(c => c.name.Contains("奔跑"));
        var jointClip = clips.Single(c => c.name.Contains("关节检查"));
        jointClip.SampleAnimation(instance, jointClip.length / 2);
        Quaternion DeformRotation(string name)
        {
            var index = Array.FindIndex(meshes[0].bones, bone => bone.name == name);
            Assert.IsTrue(index >= 0, "游戏模型缺少袖肘关节：" + name);
            return (meshes[0].bones[index].localToWorldMatrix * meshes[0].sharedMesh.bindposes[index]).rotation;
        }
        Assert.IsTrue(Quaternion.Angle(DeformRotation("sleeve_elbow.L"), Quaternion.Slerp(DeformRotation("upperarm02.L"), DeformRotation("lowerarm01.L"), .5f)) < .1f, "游戏端没有保留袖肘半角动作");
        jointClip.SampleAnimation(instance, 0);
        var swingClip = clips.Single(c => c.name.Contains("挥剑"));
        swingClip.SampleAnimation(instance, swingClip.length / 2);
        var shoulder = meshes[0].bones.Single(b => b.name == "upperarm01.R").position;
        var elbow = meshes[0].bones.Single(b => b.name == "lowerarm01.R").position;
        Assert.IsTrue((elbow.x - shoulder.x) * shoulder.x > 0 && elbow.y > shoulder.y, "Unity 挥剑动作把右上臂转向胸部");
        swingClip.SampleAnimation(instance, 0);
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
        var ambient = new SphericalHarmonicsL2();
        ambient.AddAmbientLight(new Color(.22f, .26f, .30f));
        RenderSettings.ambientProbe = ambient;
        var output = Environment.GetEnvironmentVariable("LINGMAIJI_PREVIEW_OUT");
        Directory.CreateDirectory(output);
        var target = new RenderTexture(960, 960, 24) { antiAliasing = 4 };
        camera.targetTexture = target;
        // 新建 URP 管线的首个渲染请求用于初始化，验收从下一帧开始。
        lod.ForceLOD(0);
        RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        var fabricDifference = 0f;
        var poseDifference = 0f;
        var swingPixels = Array.Empty<Color>();
        for (var view = 0; view < 13; view++)
        {
            var level = view < 3 ? view : 0;
            if (view == 3)
            {
                camera.transform.position = new Vector3(-.32f, 1.75f, 1.1f);
                camera.transform.LookAt(new Vector3(0, 1.72f, .04f));
            }
            if (view == 4)
            {
                var point = meshes[0].bones.Single(b => b.name == "finger3-1.L").position;
                camera.fieldOfView = 30;
                camera.transform.position = point + new Vector3(-.38f, .27f, -.04f);
                camera.transform.LookAt(point);
            }
            if (view == 5)
            {
                var point = (meshes[0].bones.Single(b => b.name == "wrist.R").position + meshes[0].bones.Single(b => b.name == "finger3-3.R").position) / 2;
                camera.transform.position = point + new Vector3(.12f, .23f, .42f);
                camera.transform.LookAt(point);
            }
            if (view == 6)
            {
                camera.transform.position = new Vector3(-.75f, .44f, 1.1f);
                camera.transform.LookAt(new Vector3(-.10f, .15f, .04f));
            }
            if (view == 7)
            {
                var point = (meshes[0].bones.Single(b => b.name == "upperarm01.L").position + meshes[0].bones.Single(b => b.name == "lowerarm01.L").position) / 2 + new Vector3(0, 0, .075f);
                camera.nearClipPlane = .01f;
                camera.fieldOfView = 26;
                camera.transform.position = point + new Vector3(0, .015f, .22f);
                camera.transform.LookAt(point);
            }
            if (view >= 8 && view <= 9)
            {
                var clip = view == 8 ? swingClip : jointClip;
                clip.SampleAnimation(instance, clip.length / 2);
                camera.fieldOfView = 26;
                camera.transform.position = new Vector3(-1, 1.85f, 2.1f);
                camera.transform.LookAt(new Vector3(.04f, 1.43f, 0));
            }
            if (view == 10)
            {
                jointClip.SampleAnimation(instance, 0);
                camera.fieldOfView = 24;
                camera.transform.position = new Vector3(-.95f, 1.75f, .35f);
                camera.transform.LookAt(new Vector3(0, 1.71f, .02f));
            }
            if (view == 11)
            {
                jointClip.SampleAnimation(instance, 0);
                camera.fieldOfView = 26;
                camera.transform.position = new Vector3(-.48f, 1.34f, 1.4f);
                camera.transform.LookAt(new Vector3(0, 1.25f, .02f));
            }
            if (view == 12)
            {
                runClip.SampleAnimation(instance, runClip.length * .75f);
                camera.fieldOfView = 36;
                camera.transform.position = new Vector3(-.7f, 1.35f, 1.5f);
                camera.transform.LookAt(new Vector3(0, .95f, 0));
            }
            lod.ForceLOD(level);
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            RenderTexture.active = target;
            var image = new Texture2D(960, 960, TextureFormat.RGB24, false);
            image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
            image.Apply();
            File.WriteAllBytes(Path.Combine(output, view < 3 ? "emei-unity-lod" + level + ".jpg" : new[] { "emei-unity-face.jpg", "emei-unity-hand.jpg", "emei-unity-grip.jpg", "emei-unity-boots.jpg", "emei-unity-fabric.jpg", "emei-unity-swing.jpg", "emei-unity-elbow.jpg", "emei-unity-profile.jpg", "emei-unity-torso.jpg", "emei-unity-run.jpg" }[view - 3]), image.EncodeToJPG(88));
            Assert.IsTrue(image.GetPixels().Count(c => c.r > .2f && c.g > .2f && c.b > .2f) > 10000, "本地渲染没有显示角色");
            if (view < 3)
            {
                Assert.IsTrue(image.GetPixels().Count(c => c.r > .15f && c.b > c.r * 1.15f && c.g > c.r * 1.15f) > 1000, "渲染缺少青黛织物，可能仍显示临时着色器");
                Assert.IsTrue(image.GetPixels().Count(c => c.r > .55f && c.g > .55f && c.b > .5f) > 10000, "渲染缺少月白衣料");
            }
            if ((view >= 3 && view <= 5) || view == 10)
                Assert.IsTrue(image.GetPixels().Count(c => c.r > c.g * 1.05f && c.g > .25f) > 10000, "头脸或手部近景没有正确显示肤色");
            if (view == 6)
                Assert.IsTrue(image.GetPixels().Count(c => c.b > c.r * 1.15f && c.g > c.r * 1.15f) > 10000, "云履近景没有显示青黛织物");
            if (view == 7)
            {
                var normalPixels = image.GetPixels();
                var fabrics = new[] { "峨嵋_月白绢", "峨嵋_青黛绫", "峨嵋_墨青内衫" }.Select(name => AssetDatabase.LoadAssetAtPath<Material>(LingMaiJiImport.Folder + "/材质/" + name + ".mat")).ToArray();
                foreach (var material in fabrics)
                    material.DisableKeyword("_NORMALMAP");
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                fabricDifference = image.GetPixels().Select((color, i) => Mathf.Abs(color.r - normalPixels[i].r) + Mathf.Abs(color.g - normalPixels[i].g) + Mathf.Abs(color.b - normalPixels[i].b)).Average();
                foreach (var material in fabrics)
                    material.EnableKeyword("_NORMALMAP");
                Assert.IsTrue(fabricDifference > .0001f && fabricDifference < .1f, "织物法线没有参与实际着色或对照渲染异常");
            }
            if (view == 8)
                swingPixels = image.GetPixels();
            if (view == 9)
            {
                poseDifference = image.GetPixels().Select((color, i) => Mathf.Abs(color.r - swingPixels[i].r) + Mathf.Abs(color.g - swingPixels[i].g) + Mathf.Abs(color.b - swingPixels[i].b)).Average();
                Assert.IsTrue(poseDifference > .001f, "挥剑与屈肘预览复用了静态蒙皮缓存");
            }
            UnityEngine.Object.DestroyImmediate(image);
        }
        lod.ForceLOD(-1);
        camera.targetTexture = null;
        RenderTexture.active = null;
        UnityEngine.Object.DestroyImmediate(target);
        var report = "{\n  \"Unity版本\": \"" + Application.unityVersion + "\",\n  \"渲染管线\": \"URP 14\",\n  \"三级三角面\": [" + string.Join(", ", triangles) + "],\n  \"织物法线对照差异\": " + fabricDifference.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\n  \"独立动作\": 11,\n  \"挥剑方向\": \"右肘从肩外侧抬起\",\n  \"预览视角\": 13,\n  \"动作预览差异\": " + poseDifference.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\n  \"飘带位置修正\": \"行走与奔跑实际骨骼位移通过\",\n  \"网格法线\": \"原始法线、单位向量与导入恢复通过\",\n  \"静音\": true,\n  \"检查结果\": \"通过\"\n}\n";
        File.WriteAllText(Path.Combine(output, "峨嵋Unity检查.json"), report);
        Debug.Log("Unity 本地回读、材质、距离层级、动作变形与静音渲染检查通过。");
    }
}
