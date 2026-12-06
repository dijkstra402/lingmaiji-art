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
        var isHoutu = Environment.GetEnvironmentVariable("LINGMAIJI_ASSET") == "GOD_HT";
        var asset = isHoutu ? "GOD_HT" : "BODY_AdultFemaleRefined";
        var title = isHoutu ? "后土" : "成女精修底模";
        var expectedBones = isHoutu ? 204 : 187;
        var expectedClips = isHoutu ? 14 : 11;
        if (isHoutu)
            LingMaiJiImport.ImportHoutu();
        if (!isHoutu)
            LingMaiJiImport.ImportFemale();
        var folder = "Assets/LingMaiJi/" + asset;
        var catalog = JsonUtility.FromJson<LingMaiJiImport.MaterialCatalog>(File.ReadAllText(folder + "/materials.json"));
        var modelImporter = (ModelImporter)AssetImporter.GetAtPath(folder + "/" + asset + ".fbx");
        Assert.AreEqual(catalog.materials.Length, modelImporter.GetExternalObjectMap().Count, "成女模型没有保存全部材质映射");
        Assert.IsTrue(modelImporter.animationCompression == ModelImporterAnimationCompression.Off && modelImporter.importNormals == ModelImporterNormals.Import, "模型配置在纹理重导入时丢失");
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(folder + "/" + title + ".prefab");
        var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var lod = instance.GetComponent<LODGroup>();
        Assert.AreEqual(3, lod.GetLODs().Length, "成女三级距离模型不完整");
        var allMeshes = instance.GetComponentsInChildren<SkinnedMeshRenderer>(true);
        Assert.AreEqual(isHoutu ? 4 : 3, allMeshes.Length, "人物与觉醒网格数量不符");
        var meshes = allMeshes.Where(m => m.name.Contains("_LOD")).OrderBy(m => m.name).ToArray();
        Assert.AreEqual(3, meshes.Length, "成女底模意外包含额外人物网格");
        var clips = AssetDatabase.LoadAllAssetsAtPath(folder + "/" + asset + ".fbx").OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
        Assert.AreEqual(expectedClips, clips.Length, "人物动作未完整导入");
        var poseCount = 0;
        var clothNormalError = 0f;
        foreach (var mesh in meshes)
        {
            mesh.forceMatrixRecalculationPerRender = true;
            Assert.AreEqual(expectedBones, mesh.bones.Length, "成女完整骨架缺失");
            var skinSlot = Array.FindIndex(mesh.sharedMaterials, m => m.name == (isHoutu ? "后土_皮肤" : "剑修_皮肤"));
            var rest = mesh.sharedMesh.vertices.Select(p => mesh.transform.TransformPoint(p)).ToArray();
            var top = mesh.sharedMesh.GetTriangles(skinSlot).Max(i => rest[i].y);
            Debug.Log(mesh.name + " 真实皮肤高度：" + top);
            Assert.IsTrue(top > 1.695f && top < 1.705f, "成女真实身高被替换为成男缩放");
            Assert.IsTrue(mesh.sharedMesh.boneWeights.All(w => Mathf.Abs(w.weight0 + w.weight1 + w.weight2 + w.weight3 - 1) < .0002f), "成女权重未归一化");
            Assert.IsTrue(mesh.sharedMaterials.All(m => m.shader.name == "Universal Render Pipeline/Lit" && m.shader.isSupported), "成女标准材质丢失");
            Assert.IsTrue(mesh.sharedMaterials.All(m => AssetDatabase.GetAssetPath(m) == folder + "/材质/" + m.name + ".mat"), "成女实际网格仍绑定FBX内置材质");
            Assert.AreEqual(isHoutu ? 88 : 1, mesh.sharedMesh.blendShapeCount, "合睑或褶裙动作修形未完整导入");
            Assert.IsTrue(mesh.sharedMesh.GetBlendShapeName(0).Contains("合睑贴合"), "实际合睑形态顺序不符");
            if (isHoutu)
            {
                var skinVertices = mesh.sharedMesh.GetTriangles(skinSlot).Distinct().ToArray();
                foreach (var label in new[] { "裙态_奔跑_7", "裙态_关节检查_13", "裙态_倒地_19" })
                {
                    var shape = Enumerable.Range(0, mesh.sharedMesh.blendShapeCount).Single(i => mesh.sharedMesh.GetBlendShapeName(i).EndsWith(label, StringComparison.Ordinal));
                    var points = new Vector3[mesh.sharedMesh.vertexCount];
                    var normals = new Vector3[points.Length];
                    var tangents = new Vector3[points.Length];
                    mesh.sharedMesh.GetBlendShapeFrameVertices(shape, 0, points, normals, tangents);
                    Assert.IsTrue(normals.Any(p => p.sqrMagnitude > 1e-8f) && tangents.Any(p => p.sqrMagnitude > 1e-8f), "布料修形缺少实际方向差量：" + label);
                    Assert.IsTrue(skinVertices.All(i => normals[i].sqrMagnitude < 1e-10f && tangents[i].sqrMagnitude < 1e-10f), "布料修形覆盖了身体方向：" + label);
                }
                var run = clips.Single(c => c.name.Contains("奔跑"));
                run.SampleAnimation(instance, run.length * .25f);
                var posed = new Mesh();
                mesh.BakeMesh(posed);
                var actualNormals = posed.normals;
                var positions = posed.vertices;
                var source = mesh.sharedMesh.vertices;
                var baseNormals = mesh.sharedMesh.normals;
                var unique = new System.Collections.Generic.HashSet<int>(Enumerable.Range(0, source.Length).GroupBy(i => (source[i], baseNormals[i], positions[i])).Where(g => g.Count() == 1).Select(g => g.Single()));
                var root = Array.FindIndex(mesh.bones, b => b.name == "root_motion");
                var weights = mesh.sharedMesh.boneWeights;
                var runShape = Enumerable.Range(0, mesh.sharedMesh.blendShapeCount).Single(i => mesh.sharedMesh.GetBlendShapeName(i).EndsWith("裙态_奔跑_7", StringComparison.Ordinal));
                var delta = new Vector3[source.Length];
                mesh.sharedMesh.GetBlendShapeFrameVertices(runShape, 0, delta, null, null);
                var changing = Enumerable.Range(0, source.Length).Where(i => unique.Contains(i) && weights[i].weight0 > .99999f && weights[i].boneIndex0 == root && delta[i].sqrMagnitude > 1e-10f).ToArray();
                Assert.IsTrue(changing.Length > 0, "没有实际布料方向检查点");
                posed.RecalculateNormals();
                var reference = posed.normals;
                clothNormalError = Mathf.Max(clothNormalError, changing.Max(i => Vector3.Angle(actualNormals[i], reference[i])));
                Assert.IsTrue(clothNormalError < 1, "布料实际法线偏离变形曲面：" + clothNormalError);
                UnityEngine.Object.DestroyImmediate(posed);
            }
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
        // 离屏渲染与后续像素投影必须使用同一宽高比，不能沿用屏幕比例。
        camera.aspect = (float)target.width / target.height;
        var image = new Texture2D(960, 960, TextureFormat.RGB24, false);
        var output = Environment.GetEnvironmentVariable("LINGMAIJI_PREVIEW_OUT");
        var pupilLuminance = 0f;
        var clothingSamples = 0;
        var hairDifference = 1f;
        var skinDifference = 0f;
        var viewCount = isHoutu ? 23 : 8;
        var aura = isHoutu ? allMeshes.Single(m => m.name == "GOD_HT_AWKFX") : null;
        if (isHoutu)
        {
            Assert.IsFalse(aura.gameObject.activeSelf, "后土常态默认显示了觉醒山嶂");
            Assert.IsTrue(aura.bones.All(b => meshes[0].bones.Contains(b)), "后土觉醒没有共享同一骨架");
            Assert.IsTrue(new[] { "厚德", "地动", "归土" }.All(label => clips.Any(c => c.name.Contains(label))), "后土策划神技缺失");
            var baked = new Mesh();
            foreach (var label in new[] { "厚德", "地动", "归土" })
            {
                var skill = clips.Single(c => c.name.Contains(label));
                skill.SampleAnimation(instance, 0);
                aura.BakeMesh(baked);
                var start = baked.vertices;
                skill.SampleAnimation(instance, skill.length * .5f);
                aura.BakeMesh(baked);
                Assert.IsTrue(baked.vertices.Select((p, i) => Vector3.Distance(p, start[i])).Max() > .0003f, "后土觉醒神技没有实际蒙皮运动：" + label);
                idle.SampleAnimation(instance, 0);
                aura.BakeMesh(baked);
                Assert.IsTrue(baked.vertices.Select((p, i) => Vector3.Distance(p, start[i])).Max() < .00001f, "后土觉醒切回站立存在残留：" + label);
            }
            UnityEngine.Object.DestroyImmediate(baked);
        }
        for (var view = 0; view < viewCount; view++)
        {
            idle.SampleAnimation(instance, 0);
            lod.ForceLOD(view < 3 ? view : 0);
            var fullBody = view < 3 || view >= 8;
            camera.fieldOfView = fullBody ? 32 : 24;
            camera.transform.position = fullBody ? new Vector3(-1.3f, 1.6f, 3.4f) : new Vector3(-.28f, 1.63f, 1.0f);
            camera.transform.LookAt(fullBody ? new Vector3(0, .88f, 0) : new Vector3(0, 1.59f, .035f));
            if (isHoutu)
                aura.gameObject.SetActive(view == 8);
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
            if (view >= 9 && view <= 11)
            {
                var skill = clips.Single(c => c.name.Contains(new[] { "厚德", "地动", "归土" }[view - 9]));
                skill.SampleAnimation(instance, skill.length * .5f);
            }
            if (view == 12)
            {
                camera.fieldOfView = 26;
                camera.transform.position = new Vector3(-.34f, 1.0f, 1.2f);
                camera.transform.LookAt(new Vector3(0, .89f, .05f));
            }
            if (view == 13)
            {
                var run = clips.Single(c => c.name.Contains("奔跑"));
                run.SampleAnimation(instance, run.length * .25f);
                camera.transform.position = new Vector3(-.9f, .9f, 1.9f);
                camera.transform.LookAt(new Vector3(0, .55f, .02f));
            }
            if (view == 14)
            {
                var knee = clips.Single(c => c.name.Contains("关节检查"));
                knee.SampleAnimation(instance, knee.length * .5f);
                camera.transform.position = new Vector3(-1.2f, .8f, 2.1f);
                camera.transform.LookAt(new Vector3(0, .55f, .02f));
            }
            if (view == 15)
            {
                var fall = clips.Single(c => c.name.Contains("倒地"));
                fall.SampleAnimation(instance, fall.length * .75f);
                var posed = new Mesh();
                meshes[0].BakeMesh(posed);
                var bounds = new Bounds(meshes[0].transform.TransformPoint(posed.vertices[0]), Vector3.zero);
                foreach (var point in posed.vertices)
                    bounds.Encapsulate(meshes[0].transform.TransformPoint(point));
                camera.transform.position = bounds.center + new Vector3(-1.4f, 1.6f, 2.1f);
                camera.transform.LookAt(bounds.center);
                UnityEngine.Object.DestroyImmediate(posed);
                var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
                floor.name = "倒地检查地面";
                floor.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(.22f, .24f, .23f) };
            }
            if (view == 16)
            {
                GameObject.Find("倒地检查地面").SetActive(false);
                camera.fieldOfView = 26;
                camera.transform.position = new Vector3(0, .97f, 1.1f);
                camera.transform.LookAt(new Vector3(0, .88f, .13f));
            }
            if (view == 17)
            {
                camera.fieldOfView = 28;
                camera.transform.position = new Vector3(-.55f, 1.52f, .76f);
                camera.transform.LookAt(new Vector3(0, 1.42f, .02f));
            }
            if (view == 18)
            {
                camera.fieldOfView = 28;
                camera.transform.position = new Vector3(.50f, 1.55f, -.75f);
                camera.transform.LookAt(new Vector3(0, 1.43f, -.02f));
            }
            if (view == 19 || view == 20)
            {
                camera.fieldOfView = 24;
                camera.transform.position = view == 19 ? new Vector3(0, 1.76f, .67f) : new Vector3(-.46f, 1.76f, .46f);
                camera.transform.LookAt(new Vector3(0, 1.70f, .015f));
            }
            if (view == 21)
            {
                camera.fieldOfView = 24;
                camera.transform.position = new Vector3(-.39f, 1.70f, .37f);
                camera.transform.LookAt(new Vector3(-.047f, 1.64f, .034f));
            }
            if (view == 22)
            {
                camera.fieldOfView = 24;
                camera.transform.position = new Vector3(-.28f, 1.82f, -.57f);
                camera.transform.LookAt(new Vector3(0, 1.70f, -.025f));
            }
            // 新建管线的首次完整渲染用于初始化材质资源，正式截图从下一帧开始。
            if (view == 0)
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            RenderTexture.active = target;
            image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
            image.Apply();
            if (isHoutu && view < 3)
            {
                var background = image.GetPixel(0, 0);
                foreach (var point in new[] { new Vector3(0, 1.2f, 0), new Vector3(0, .7f, 0), new Vector3(.06f, .45f, 0) })
                {
                    var projected = camera.WorldToViewportPoint(instance.transform.TransformPoint(point));
                    var pixel = image.GetPixel((int)(projected.x * image.width), (int)(projected.y * image.height));
                    var difference = Mathf.Abs(pixel.r - background.r) + Mathf.Abs(pixel.g - background.g) + Mathf.Abs(pixel.b - background.b);
                    Assert.IsTrue(difference > .12f, "全身预览衣装漏绘：层级" + view + "，采样位置" + point);
                    clothingSamples++;
                }
                var originalPixels = image.GetPixels();
                var hairMaterials = meshes[view].sharedMaterials.Where(m => m.name == "hair" || m.name == "墨发_发际绒层").ToArray();
                Assert.AreEqual(2, hairMaterials.Length, "实际距离网格缺少底发或发际材质");
                var hairColors = hairMaterials.Select(m => m.GetColor("_BaseColor")).ToArray();
                for (var i = 0; i < hairMaterials.Length; i++)
                    hairMaterials[i].SetColor("_BaseColor", new Color(16, 0, 16, hairColors[i].a));
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                hairDifference = Mathf.Min(hairDifference, image.GetPixels().Select((color, i) => Mathf.Abs(color.r - originalPixels[i].r) + Mathf.Abs(color.g - originalPixels[i].g) + Mathf.Abs(color.b - originalPixels[i].b)).Average());
                for (var i = 0; i < hairMaterials.Length; i++)
                    hairMaterials[i].SetColor("_BaseColor", hairColors[i]);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                var restoredDifference = image.GetPixels().Select((color, i) => Mathf.Abs(color.r - originalPixels[i].r) + Mathf.Abs(color.g - originalPixels[i].g) + Mathf.Abs(color.b - originalPixels[i].b)).Average();
                Assert.IsTrue(restoredDifference < .00001f, "首张全身预览与材质恢复后的画面不一致：层级" + view);
                Assert.IsTrue(hairDifference > .0001f, "实际全身预览未绘制头发：层级" + view);
            }
            if (view == 3)
            {
                var skin = meshes[0].sharedMaterials.Single(m => m.name == (isHoutu ? "后土_皮肤" : "剑修_皮肤"));
                Assert.IsTrue(skin.IsKeywordEnabled("_METALLICSPECGLOSSMAP") && skin.GetTexture("_SpecGlossMap") != null, "成女分区表面图未进入实际材质");
                var originalPixels = image.GetPixels();
                var surface = skin.GetTexture("_SpecGlossMap");
                var uniform = new Texture2D(2, 2, TextureFormat.RGBA32, false, true);
                uniform.LoadImage(File.ReadAllBytes(folder + "/textures/" + catalog.materials.Single(m => m.name == skin.name).surfaceTexture));
                var reflectance = uniform.GetPixel(0, 0);
                reflectance.a = .37f;
                uniform.Reinitialize(1, 1, TextureFormat.RGBA32, false);
                uniform.SetPixel(0, 0, reflectance);
                uniform.Apply();
                skin.SetTexture("_SpecGlossMap", uniform);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                skinDifference = image.GetPixels().Select((color, i) => Mathf.Abs(color.r - originalPixels[i].r) + Mathf.Abs(color.g - originalPixels[i].g) + Mathf.Abs(color.b - originalPixels[i].b)).Average();
                skin.SetTexture("_SpecGlossMap", surface);
                UnityEngine.Object.DestroyImmediate(uniform);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                var restoredDifference = image.GetPixels().Select((color, i) => Mathf.Abs(color.r - originalPixels[i].r) + Mathf.Abs(color.g - originalPixels[i].g) + Mathf.Abs(color.b - originalPixels[i].b)).Average();
                Assert.IsTrue(skinDifference > .00001f && restoredDifference < .00001f, "肤质未实际参与近景着色或恢复后画面不一致");
                var eyeRecord = catalog.materials.Single(m => m.name.StartsWith("棕色眼球_CC0"));
                var eyeTexture = new Texture2D(2, 2, TextureFormat.RGBA32, false);
                eyeTexture.LoadImage(File.ReadAllBytes(folder + "/textures/" + eyeRecord.texture));
                var posed = new Mesh();
                meshes[0].BakeMesh(posed);
                var eyeVertices = posed.vertices;
                var eyeUvs = posed.uv;
                var pupilPoints = posed.GetTriangles(Array.FindIndex(meshes[0].sharedMaterials, m => m.name == eyeRecord.name)).Distinct().Where(i =>
                {
                    var uv = eyeUvs[i];
                    var color = eyeTexture.GetPixel((int)(Mathf.Repeat(uv.x, 1) * eyeTexture.width), (int)(Mathf.Repeat(uv.y, 1) * eyeTexture.height));
                    return color.a > .99f && Mathf.Max(color.r, color.g, color.b) < .06f;
                }).Select(i => meshes[0].transform.TransformPoint(eyeVertices[i])).ToArray();
                foreach (var eyeBone in meshes[0].bones.Where(b => b.name == "eye.L" || b.name == "eye.R"))
                {
                    var points = pupilPoints.Where(p => Vector3.Distance(p, eyeBone.position) < .02f && p.z > eyeBone.position.z).ToArray();
                    Assert.IsTrue(points.Length > 8, "实际眼球没有找到不透明深色瞳孔表面");
                    var point = camera.WorldToViewportPoint(points.Aggregate(Vector3.zero, (a, b) => a + b) / points.Length);
                    var darkest = 1f;
                    for (var y = -4; y <= 4; y++)
                        for (var x = -4; x <= 4; x++)
                        {
                            var pixel = image.GetPixel((int)(point.x * 960) + x, (int)(point.y * 960) + y);
                            darkest = Mathf.Min(darkest, pixel.grayscale);
                        }
                    pupilLuminance = Mathf.Max(pupilLuminance, darkest);
                }
                UnityEngine.Object.DestroyImmediate(eyeTexture);
                UnityEngine.Object.DestroyImmediate(posed);
            }
            File.WriteAllBytes(Path.Combine(output, (isHoutu ? "houtu" : "female") + "-unity-" + view + ".jpg"), image.EncodeToJPG(88));
        }
        Assert.IsTrue(pupilLuminance < .25f, "实际近景没有出现深色瞳孔，眼球透明效果未完成");
        File.WriteAllText(Path.Combine(output, (isHoutu ? "后土" : "成女精修") + "Unity检查.json"), "{\"检查结果\":\"通过\",\"骨骼数\":" + expectedBones + ",\"动作数\":" + expectedClips + ",\"动作采样姿态\":" + poseCount + ",\"静音视角\":" + viewCount + ",\"衣装可见采样\":" + clothingSamples + ",\"头发着色最小像素差\":" + (isHoutu ? hairDifference : 0).ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\"肤质反射像素差\":" + skinDifference.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\"实际材质映射\":" + catalog.materials.Length + ",\"瞳孔中心采样亮度\":" + pupilLuminance.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\"布料最大法线误差度\":" + clothNormalError.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\"网格内存估值字节\":" + allMeshes.Sum(m => UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(m.sharedMesh)) + "}");
        Debug.Log(title + "的三级网格、完整动作、合睑与" + viewCount + "个静音视角检查通过。");
    }
}
