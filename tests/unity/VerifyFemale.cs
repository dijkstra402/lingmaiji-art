using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Assertions;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class VerifyFemale
{
    public static void Run()
    {
        AudioListener.volume = 0;
        PlayerSettings.colorSpace = ColorSpace.Linear;
        ShaderUtil.allowAsyncCompilation = false;
        QualitySettings.skinWeights = SkinWeights.FourBones;
        AssetDatabase.DeleteAsset("Assets/本地URP.asset");
        AssetDatabase.DeleteAsset("Assets/本地渲染器.asset");
        var rendererData = ScriptableObject.CreateInstance<UniversalRendererData>();
        ResourceReloader.ReloadAllNullIn(rendererData, "Packages/com.unity.render-pipelines.universal");
        AssetDatabase.CreateAsset(rendererData, "Assets/本地渲染器.asset");
        var pipeline = UniversalRenderPipelineAsset.Create(rendererData);
        pipeline.msaaSampleCount = 4;
        AssetDatabase.CreateAsset(pipeline, "Assets/本地URP.asset");
        GraphicsSettings.defaultRenderPipeline = pipeline;
        QualitySettings.renderPipeline = pipeline;
        LingMaiJiImport.ImportFemale();
        const string folder = "Assets/LingMaiJi/BODY_AdultFemaleRefined";
        var catalog = JsonUtility.FromJson<LingMaiJiImport.MaterialCatalog>(File.ReadAllText(folder + "/materials.json"));
        var modelImporter = (ModelImporter)AssetImporter.GetAtPath(folder + "/BODY_AdultFemaleRefined.fbx");
        Assert.AreEqual(catalog.materials.Length, modelImporter.GetExternalObjectMap().Count, "成女模型没有保存全部材质映射");
        Assert.IsTrue(modelImporter.animationCompression == ModelImporterAnimationCompression.Off && modelImporter.importNormals == ModelImporterNormals.Import, "模型配置在纹理重导入时丢失");
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(folder + "/成女精修底模.prefab");
        var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var lod = instance.GetComponent<LODGroup>();
        Assert.AreEqual(3, lod.GetLODs().Length, "成女三级距离模型不完整");
        var meshes = instance.GetComponentsInChildren<SkinnedMeshRenderer>().OrderBy(m => m.name).ToArray();
        Assert.AreEqual(3, meshes.Length, "成女底模意外包含额外人物网格");
        var clips = AssetDatabase.LoadAllAssetsAtPath(folder + "/BODY_AdultFemaleRefined.fbx").OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
        Assert.AreEqual(11, clips.Length, "成女十一种动作未完整导入");
        var poseCount = 0;
        foreach (var mesh in meshes)
        {
            mesh.forceMatrixRecalculationPerRender = true;
            Assert.AreEqual(187, mesh.bones.Length, "成女完整骨架缺失");
            var skinSlot = Array.FindIndex(mesh.sharedMaterials, m => m.name == "剑修_皮肤");
            var rest = mesh.sharedMesh.vertices.Select(p => mesh.transform.TransformPoint(p)).ToArray();
            var top = mesh.sharedMesh.GetTriangles(skinSlot).Max(i => rest[i].y);
            Debug.Log(mesh.name + " 真实皮肤高度：" + top);
            Assert.IsTrue(top > 1.695f && top < 1.705f, "成女真实身高被替换为成男缩放");
            Assert.IsTrue(mesh.sharedMesh.boneWeights.All(w => Mathf.Abs(w.weight0 + w.weight1 + w.weight2 + w.weight3 - 1) < .0002f), "成女权重未归一化");
            Assert.IsTrue(mesh.sharedMaterials.All(m => m.shader.name == "Universal Render Pipeline/Lit" && m.shader.isSupported), "成女标准材质丢失");
            Assert.IsTrue(mesh.sharedMaterials.All(m => AssetDatabase.GetAssetPath(m) == folder + "/材质/" + m.name + ".mat"), "成女实际网格仍绑定FBX内置材质");
            Assert.AreEqual(1, mesh.sharedMesh.blendShapeCount, "成女合睑修形未导入");
            foreach (var clip in clips)
            {
                var sample = new Mesh();
                clip.SampleAnimation(instance, 0);
                mesh.BakeMesh(sample);
                var start = sample.vertices;
                var maximum = 0f;
                foreach (var fraction in new[] { 0f, .25f, .5f, .75f, 1f })
                {
                    clip.SampleAnimation(instance, clip.length * fraction);
                    mesh.BakeMesh(sample);
                    Assert.IsTrue(sample.vertices.All(p => !float.IsNaN(p.x) && !float.IsInfinity(p.x) && !float.IsNaN(p.y) && !float.IsInfinity(p.y) && !float.IsNaN(p.z) && !float.IsInfinity(p.z)), "成女动作出现无效坐标");
                    maximum = Mathf.Max(maximum, sample.vertices.Select((p, i) => Vector3.Distance(p, start[i])).Max());
                    poseCount++;
                }
                Assert.IsTrue(maximum > .0003f, "成女动作没有真实变形：" + clip.name);
                if (!clip.name.Contains("倒地"))
                    Assert.IsTrue(sample.vertices.Where((p, i) => Vector3.Distance(p, start[i]) > .0001f).Count() == 0, "成女动作没有复位：" + clip.name);
                UnityEngine.Object.DestroyImmediate(sample);
            }
        }
        foreach (var record in catalog.materials.Where(r => r.texture.Length > 0))
        {
            var material = AssetDatabase.LoadAssetAtPath<Material>(folder + "/材质/" + record.name + ".mat");
            Assert.IsNotNull(material.GetTexture("_BaseMap"), "成女底色贴图丢失：" + record.name);
            if (record.alphaMode != "OPAQUE")
            {
                var textureImporter = (TextureImporter)AssetImporter.GetAtPath(folder + "/textures/" + record.texture);
                Assert.IsTrue(textureImporter.textureType == TextureImporterType.Default && textureImporter.alphaSource == TextureImporterAlphaSource.FromInput, "眉睫或眼球透明通道导入错误：" + record.name);
            }
        }
        var idle = clips.Single(c => c.name.Contains("站立"));
        var blink = clips.Single(c => c.name.Contains("眨眼"));
        blink.SampleAnimation(instance, blink.length * .5f);
        Assert.IsTrue(meshes.All(m => m.GetBlendShapeWeight(0) > 99.9f), "成女闭眼峰值未驱动实际形态");
        idle.SampleAnimation(instance, 0);
        Assert.IsTrue(meshes.All(m => m.GetBlendShapeWeight(0) < .001f), "成女表情切换未复位");
        RenderSettings.ambientLight = new Color(.19f, .21f, .23f);
        foreach (var lightSpec in new[] { new Vector4(28, -35, 0, 2.0f), new Vector4(25, 135, 0, 1.2f) })
        {
            var light = new GameObject("成女检查灯").AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = lightSpec.w;
            light.transform.rotation = Quaternion.Euler(lightSpec.x, lightSpec.y, lightSpec.z);
        }
        var camera = new GameObject("成女检查相机").AddComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.13f, .16f, .17f);
        camera.nearClipPlane = .03f;
        camera.farClipPlane = 30;
        camera.allowMSAA = true;
        camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
        var target = new RenderTexture(960, 960, 24) { antiAliasing = 4 };
        target.Create();
        var image = new Texture2D(960, 960, TextureFormat.RGB24, false);
        var output = Environment.GetEnvironmentVariable("LINGMAIJI_PREVIEW_OUT");
        var pupilLuminance = 0f;
        for (var view = 0; view < 8; view++)
        {
            idle.SampleAnimation(instance, 0);
            lod.ForceLOD(view < 3 ? view : 0);
            camera.fieldOfView = view < 3 ? 32 : 24;
            camera.transform.position = view < 3 ? new Vector3(-1.3f, 1.6f, 3.4f) : new Vector3(-.28f, 1.63f, 1.0f);
            camera.transform.LookAt(view < 3 ? new Vector3(0, .88f, 0) : new Vector3(0, 1.59f, .035f));
            if (view == 4)
            {
                camera.transform.position = new Vector3(-.85f, 1.63f, .35f);
                camera.transform.LookAt(new Vector3(0, 1.59f, .035f));
            }
            if (view == 5)
                blink.SampleAnimation(instance, blink.length * .5f);
            if (view == 6)
            {
                var smile = clips.Single(c => c.name.Contains("微笑"));
                smile.SampleAnimation(instance, smile.length * .5f);
            }
            if (view == 7)
            {
                camera.transform.position = new Vector3(-.55f, 1.75f, -.85f);
                camera.transform.LookAt(new Vector3(0, 1.65f, -.045f));
            }
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            RenderTexture.active = target;
            image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
            image.Apply();
            if (view == 3)
            {
                foreach (var eyeBone in meshes[0].bones.Where(b => b.name == "eye.L" || b.name == "eye.R"))
                {
                    var point = camera.WorldToViewportPoint(eyeBone.position);
                    var darkest = 1f;
                    for (var y = -4; y <= 4; y++)
                        for (var x = -4; x <= 4; x++)
                        {
                            var pixel = image.GetPixel((int)(point.x * 960) + x, (int)(point.y * 960) + y);
                            darkest = Mathf.Min(darkest, pixel.grayscale);
                        }
                    pupilLuminance = Mathf.Max(pupilLuminance, darkest);
                }
            }
            File.WriteAllBytes(Path.Combine(output, "female-unity-" + view + ".jpg"), image.EncodeToJPG(88));
        }
        Assert.IsTrue(pupilLuminance < .25f, "实际近景没有出现深色瞳孔，眼球透明效果未完成");
        File.WriteAllText(Path.Combine(output, "成女精修Unity检查.json"), "{\"检查结果\":\"通过\",\"骨骼数\":187,\"动作数\":11,\"动作采样姿态\":" + poseCount + ",\"静音视角\":8,\"实际材质映射\":" + catalog.materials.Length + ",\"瞳孔中心采样亮度\":" + pupilLuminance.ToString(System.Globalization.CultureInfo.InvariantCulture) + "}");
        Debug.Log("成女精修底模的三级网格、完整动作、合睑与八个静音视角检查通过。");
    }
}
