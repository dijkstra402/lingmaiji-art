using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Assertions;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class VerifyGuardian
{
    public static void Run()
    {
        var asset = Environment.GetEnvironmentVariable("LINGMAIJI_ASSET") ?? "GOD_ZM";
        var earth = asset == "GOD_TD";
        var fire = asset == "GOD_ZR";
        var water = asset == "GOD_XM";
        var wood = asset == "GOD_JM";
        var metal = asset == "GOD_RS";
        var title = earth ? "行脚土地" : fire ? "祝融" : water ? "玄冥" : wood ? "句芒" : metal ? "蓐收" : "镇脉神将";
        var prefix = earth ? "earthgod" : fire ? "zhurong" : water ? "xuanming" : wood ? "jumang" : metal ? "rushou" : "guardian";
        var folder = "Assets/LingMaiJi/" + asset;
        var skills = earth ? new[] { "缩地", "招财", "土遁" } : fire ? new[] { "炎爆", "火环", "焚天" } : water ? new[] { "冰封", "寒潮", "冰狱" } : wood ? new[] { "万木生", "藤甲", "枝缠" } : metal ? new[] { "金身", "反锋", "天秤" } : new[] { "破阵", "军魂", "守关" };
        Action import = earth ? (Action)LingMaiJiImport.ImportEarthgod : fire ? LingMaiJiImport.ImportZhurong : water ? LingMaiJiImport.ImportXuanming : wood ? LingMaiJiImport.ImportJumang : metal ? LingMaiJiImport.ImportRushou : LingMaiJiImport.ImportGuardian;
        PlayerSettings.colorSpace = ColorSpace.Linear;
        ShaderUtil.allowAsyncCompilation = false;
        AudioListener.volume = 0;
        var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
        ResourceReloader.ReloadAllNullIn(renderer, "Packages/com.unity.render-pipelines.universal");
        AssetDatabase.CreateAsset(renderer, "Assets/本地渲染器.asset");
        var pipeline = UniversalRenderPipelineAsset.Create(renderer);
        pipeline.msaaSampleCount = 4;
        AssetDatabase.CreateAsset(pipeline, "Assets/本地URP.asset");
        GraphicsSettings.defaultRenderPipeline = pipeline;
        QualitySettings.renderPipeline = pipeline;
        QualitySettings.skinWeights = SkinWeights.FourBones;
        var manifest = folder + "/materials.json";
        File.Move(manifest, manifest + ".disabled");
        var rejected = false;
        try
        {
            import();
        }
        catch (FileNotFoundException)
        {
            rejected = true;
        }
        finally
        {
            File.Move(manifest + ".disabled", manifest);
        }
        Assert.IsTrue(rejected, "缺少材质说明必须明确拒绝导入");
        var originalManifest = File.ReadAllText(manifest);
        File.WriteAllText(manifest, originalManifest.Replace("\"surfaceTexture\"", "\"旧表面字段\""));
        rejected = false;
        try
        {
            import();
        }
        catch (InvalidDataException)
        {
            rejected = true;
        }
        finally
        {
            File.WriteAllText(manifest, originalManifest);
        }
        Assert.IsTrue(rejected, "缺少表面图字段的旧材质包没有被拒绝");
        import();
        var importer = (ModelImporter)AssetImporter.GetAtPath(folder + "/" + asset + ".fbx");
        importer.importNormals = ModelImporterNormals.Calculate;
        importer.importBlendShapeNormals = ModelImporterNormals.Calculate;
        importer.SaveAndReimport();
        import();
        importer = (ModelImporter)AssetImporter.GetAtPath(folder + "/" + asset + ".fbx");
        Assert.AreEqual(ModelImporterNormals.Import, importer.importNormals, "重复导入没有恢复源法线");
        Assert.AreEqual(ModelImporterNormals.None, importer.importBlendShapeNormals, "重复导入没有清除形态法线重算");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        var instance = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(folder + "/" + title + ".prefab"));
        var all = instance.GetComponentsInChildren<SkinnedMeshRenderer>(true);
        Assert.AreEqual(4, all.Length, "正常与觉醒重复了身体或缺少距离模型");
        var aura = all.Single(r => r.name == asset + "_AWKFX");
        Assert.IsFalse(aura.gameObject.activeSelf, "正常外观默认显示了觉醒附加网格");
        var levels = all.Where(r => r.name != aura.name).OrderBy(r => r.name).ToArray();
        var catalog = JsonUtility.FromJson<LingMaiJiImport.MaterialCatalog>(File.ReadAllText(manifest));
        Assert.AreEqual(catalog.materials.Length, importer.GetExternalObjectMap().Count, "神灵实际材质映射未完整保存");
        var triangles = levels.Select(r => r.sharedMesh.triangles.Length / 3).ToArray();
        Assert.IsTrue(triangles.SequenceEqual(catalog.triangles.Take(3)), "Unity 距离面数与实际 FBX 不一致");
        var lod = instance.GetComponent<LODGroup>();
        Assert.IsTrue(lod.GetLODs().Select(l => l.renderers.Length).SequenceEqual(new[] { 1, 1, 1 }), "距离层级叠加了多个身体");
        foreach (var mesh in all)
        {
            mesh.forceMatrixRecalculationPerRender = true;
            Assert.IsTrue(mesh.bones.All(b => levels[0].bones.Contains(b)), "觉醒没有共用人物关节");
            Assert.IsTrue(Vector3.Distance(mesh.transform.lossyScale, Vector3.one) < .0001f, "游戏对象残留单位缩放");
            Assert.IsTrue(mesh.sharedMesh.boneWeights.All(w => Mathf.Abs(w.weight0 + w.weight1 + w.weight2 + w.weight3 - 1) < .0002f), "实际游戏权重没有归一化");
            Assert.IsTrue(mesh.sharedMesh.normals.All(n => Mathf.Abs(n.sqrMagnitude - 1) < .001f), "实际游戏法线失效");
            Assert.IsTrue(mesh.sharedMaterials.All(m => m.shader.name == "Universal Render Pipeline/Lit" && m.shader.isSupported), "存在无法渲染的材质");
            Assert.IsTrue(mesh.sharedMaterials.All(m => AssetDatabase.GetAssetPath(m) == folder + "/材质/" + m.name + ".mat"), "神灵实际网格仍绑定FBX内置材质");
        }
        foreach (var record in catalog.materials)
        {
            var material = AssetDatabase.LoadAssetAtPath<Material>(folder + "/材质/" + record.name + ".mat");
            Assert.AreEqual(record.alphaMode == "MASK" ? 1f : 0f, material.GetFloat("_AlphaToMask"), "裁切材质的多重采样覆盖设置错误");
            if (record.texture.Length > 0)
                Assert.IsNotNull(material.GetTexture("_BaseMap"), "底色图片丢失");
            if (metal && record.name == "eyebrow")
            {
                Assert.AreEqual(1024, material.GetTexture("_BaseMap").width, "银灰眉图集宽度丢失");
                Assert.AreEqual(512, material.GetTexture("_BaseMap").height, "银灰眉图集高度丢失");
            }
            if (record.normalTexture.Length > 0)
                Assert.IsTrue(material.IsKeywordEnabled("_NORMALMAP") && material.GetTexture("_BumpMap") != null, "切线法线丢失");
            Assert.AreEqual(record.surfaceTexture.Length > 0, material.IsKeywordEnabled("_METALLICSPECGLOSSMAP"), "表面图关键字与实际数据不符");
            if (record.surfaceTexture.Length > 0)
            {
                var surfacePath = folder + "/textures/" + record.surfaceTexture;
                var surfaceImporter = (TextureImporter)AssetImporter.GetAtPath(surfacePath);
                Assert.IsFalse(surfaceImporter.sRGBTexture, "表面数据被当成颜色读取");
                Assert.AreEqual(TextureImporterCompression.Uncompressed, surfaceImporter.textureCompression, "表面通道遭到有损压缩");
                Assert.IsNotNull(material.GetTexture(record.metallic == 0 ? "_SpecGlossMap" : "_MetallicGlossMap"), "实际材质丢失表面图");
                Assert.AreEqual(1, material.GetFloat("_Smoothness"), "表面图被再次乘以全局光滑度");
                Assert.IsFalse(material.IsKeywordEnabled("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A"), "表面光滑度错误读取了底色透明通道");
            }
            Assert.AreEqual(record.emissionStrength > 0, material.IsKeywordEnabled("_EMISSION"), "发光材质语义错误");
        }
        var clips = AssetDatabase.LoadAllAssetsAtPath(folder + "/" + asset + ".fbx").OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
        Assert.AreEqual(14, clips.Length, "十四种基础、表情与神技动作不完整");
        var hinges = levels[0].bones.Where(b => b.name.StartsWith("armor_waist_")).ToArray();
        Assert.AreEqual(20, hinges.Length, "游戏端缺少基础骨架中的腰甲关节");
        var anchors = hinges.Select(b => b.localPosition).ToArray();
        var restRotations = hinges.Select(b => b.localRotation).ToArray();
        var hingeMovement = 0f;
        foreach (var label in skills.Concat(new[] { "奔跑", "关节检查", "眨眼" }).Concat(fire ? new[] { "握拳" } : Array.Empty<string>()))
        {
            var clip = clips.Single(c => c.name.Contains(label));
            foreach (var level in levels)
            {
                var baked = new Mesh();
                clip.SampleAnimation(instance, 0);
                level.BakeMesh(baked);
                var start = baked.vertices;
                var movement = 0f;
                foreach (var fraction in new[] { .25f, .5f, .75f })
                {
                    clip.SampleAnimation(instance, clip.length * fraction);
                    level.BakeMesh(baked);
                    movement = Mathf.Max(movement, baked.vertices.Select((v, i) => Vector3.Distance(v, start[i])).Max());
                    for (var i = 0; i < hinges.Length; i++)
                    {
                        Assert.IsTrue(Vector3.Distance(anchors[i], hinges[i].localPosition) < .0002f, "腰甲铰链上缘锚点发生位移");
                        hingeMovement = Mathf.Max(hingeMovement, Quaternion.Angle(restRotations[i], hinges[i].localRotation));
                    }
                }
                Assert.IsTrue(movement > .0005f, "实际游戏网格没有变形：" + label + level.name);
                clip.SampleAnimation(instance, clip.length);
                level.BakeMesh(baked);
                Assert.IsTrue(baked.vertices.Where((v, i) => Vector3.Distance(v, start[i]) > .0001f).Count() == 0, "动作首尾没有恢复：" + label);
                UnityEngine.Object.DestroyImmediate(baked);
            }
        }
        if (asset == "GOD_ZM")
            Assert.IsTrue(hingeMovement > 5, "腰甲铰链约束没有烘焙到实际动作");
        var fistTipMovement = 0f;
        var fistJointMovement = 0f;
        var fistReturnError = 0f;
        var fistReferenceError = 0f;
        var wingJointMovement = 0f;
        var wingReturnError = 0f;
        var balanceJointMovement = 0f;
        var balanceReturnError = 0f;
        if (metal)
        {
            var joints = instance.GetComponentsInChildren<Transform>(true);
            var mount = joints.Single(t => t.name == "shield_mount.L");
            Assert.AreEqual("lowerarm02.L", mount.parent.name, "前臂盾架没有绑定真实肘腕关节");
            var balanceBones = joints.Where(t => t.name.StartsWith("balance_", StringComparison.Ordinal)).ToArray();
            Assert.AreEqual(3, balanceBones.Length, "悬衡缺少三处独立铰链");
            var beam = balanceBones.Single(t => t.name == "balance_beam");
            var pans = balanceBones.Where(t => t.name.StartsWith("balance_pan.", StringComparison.Ordinal)).ToArray();
            Assert.IsTrue(pans.All(t => t.parent == beam), "衡盘没有悬接到衡梁");
            aura.gameObject.SetActive(true);
            var balanceMesh = new Mesh();
            balanceJointMovement = float.MaxValue;
            foreach (var label in skills)
            {
                var clip = clips.Single(c => c.name.Contains(label));
                clip.SampleAnimation(instance, 0);
                var rotations = balanceBones.Select(t => t.localRotation).ToArray();
                var shieldStart = mount.position;
                var mountAnchor = mount.localPosition;
                aura.BakeMesh(balanceMesh);
                var rest = balanceMesh.vertices;
                clip.SampleAnimation(instance, clip.length * .5f);
                balanceJointMovement = Mathf.Min(balanceJointMovement, balanceBones.Select((t, i) => Quaternion.Angle(rotations[i], t.localRotation)).Min());
                Assert.IsTrue(Vector3.Distance(shieldStart, mount.position) > .03f, "前臂盾架没有随施法运动");
                Assert.IsTrue(Vector3.Distance(mountAnchor, mount.localPosition) < .00001f, "前臂盾架连接点发生漂移");
                aura.BakeMesh(balanceMesh);
                Assert.IsTrue(balanceMesh.vertices.Select((v, i) => Vector3.Distance(v, rest[i])).Max() > .015f, "实际衡盘没有随铰链运动");
                clips.Single(c => c.name.Contains("站立")).SampleAnimation(instance, 0);
                aura.BakeMesh(balanceMesh);
                balanceReturnError = Mathf.Max(balanceReturnError, balanceMesh.vertices.Select((v, i) => Vector3.Distance(v, rest[i])).Max());
            }
            Assert.IsTrue(balanceJointMovement > 1.7f, "三段神技未驱动全部悬衡铰链");
            Assert.IsTrue(balanceReturnError < .00002f, "切回站立后悬衡仍有残留姿态");
            UnityEngine.Object.DestroyImmediate(balanceMesh);
            aura.gameObject.SetActive(false);
        }
        if (wood)
        {
            var wingBones = instance.GetComponentsInChildren<Transform>(true).Where(t => t.name.StartsWith("wing_", StringComparison.Ordinal)).ToArray();
            Assert.AreEqual(8, wingBones.Length, "句芒缺少八处独立羽翼关节");
            aura.gameObject.SetActive(true);
            var wingMesh = new Mesh();
            wingJointMovement = float.MaxValue;
            foreach (var label in skills)
            {
                var clip = clips.Single(c => c.name.Contains(label));
                clip.SampleAnimation(instance, 0);
                var rotations = wingBones.Select(t => t.localRotation).ToArray();
                aura.BakeMesh(wingMesh);
                var rest = wingMesh.vertices;
                clip.SampleAnimation(instance, clip.length * .5f);
                wingJointMovement = Mathf.Min(wingJointMovement, wingBones.Select((t, i) => Quaternion.Angle(rotations[i], t.localRotation)).Min());
                aura.BakeMesh(wingMesh);
                Assert.IsTrue(wingMesh.vertices.Select((v, i) => Vector3.Distance(v, rest[i])).Max() > .03f, "实际羽片没有随关节运动：" + label);
                clips.Single(c => c.name.Contains("站立")).SampleAnimation(instance, 0);
                aura.BakeMesh(wingMesh);
                wingReturnError = Mathf.Max(wingReturnError, wingMesh.vertices.Select((v, i) => Vector3.Distance(v, rest[i])).Max());
            }
            Assert.IsTrue(wingJointMovement > 1, "实际神技没有驱动全部羽翼关节");
            Assert.IsTrue(wingReturnError < .00002f, "从神技峰值切回站立后羽翼仍未复位");
            UnityEngine.Object.DestroyImmediate(wingMesh);
            aura.gameObject.SetActive(false);
        }
        if (fire)
        {
            var palms = instance.GetComponentsInChildren<Transform>(true).Where(t => t.name.StartsWith("fx_palm.")).ToArray();
            Assert.AreEqual(2, palms.Length, "祝融缺少两处真实掌心施法挂点");
            foreach (var palm in palms)
                Assert.AreEqual("wrist." + palm.name.Last(), palm.parent.name, "掌心挂点未随腕骨绑定");
            foreach (var label in skills)
            {
                var clip = clips.Single(c => c.name.Contains(label));
                clip.SampleAnimation(instance, 0);
                var start = palms.Select(p => p.position).ToArray();
                clip.SampleAnimation(instance, clip.length * .5f);
                Assert.IsTrue(palms.Select((p, i) => Vector3.Distance(p.position, start[i])).Min() > .03f, "实际神技没有驱动掌心挂点：" + label);
            }
            var fist = clips.Single(c => c.name.Contains("握拳"));
            var fingers = levels[0].bones.Where(b => b.name.StartsWith("finger", StringComparison.Ordinal)).ToArray();
            Assert.AreEqual(30, fingers.Length, "完整握拳缺少三十处真实指关节");
            var tips = fingers.Where(b => b.name.Contains("-3.")).ToArray();
            var wrists = tips.Select(b => levels[0].bones.Single(w => w.name == "wrist." + b.name.Last())).ToArray();
            fist.SampleAnimation(instance, 0);
            var openRotations = fingers.Select(b => b.localRotation).ToArray();
            var openTips = tips.Select((b, i) => Quaternion.Inverse(wrists[i].rotation) * (b.position - wrists[i].position)).ToArray();
            fist.SampleAnimation(instance, fist.length * .5f);
            fistJointMovement = fingers.Select((b, i) => Quaternion.Angle(openRotations[i], b.localRotation)).Min();
            var tipMovement = tips.Select((b, i) => Vector3.Distance(openTips[i], Quaternion.Inverse(wrists[i].rotation) * (b.position - wrists[i].position))).ToArray();
            fistTipMovement = tipMovement.Min();
            Assert.IsTrue(fistJointMovement > 5, "握拳没有驱动全部实际指关节");
            // 关节起点可绕原位旋转，位移须对照同一源姿态，不能把它当作指尖设统一行程。
            for (var i = 0; i < tips.Length; i++)
            {
                var expected = float.Parse(Environment.GetEnvironmentVariable("LINGMAIJI_FIST_" + tips[i].name), System.Globalization.CultureInfo.InvariantCulture);
                var error = Mathf.Abs(tipMovement[i] - expected);
                fistReferenceError = Mathf.Max(fistReferenceError, error);
                Assert.IsTrue(error < .0005f, "实际握拳末节偏离源姿态：" + tips[i].name + "，实际米 " + tipMovement[i] + "，源米 " + expected);
            }
            foreach (var reset in new[] { fist, clips.Single(c => c.name.Contains("站立")) })
            {
                reset.SampleAnimation(instance, reset == fist ? fist.length : 0);
                var error = fingers.Select((b, i) => Quaternion.Angle(openRotations[i], b.localRotation)).Max();
                fistReturnError = Mathf.Max(fistReturnError, error);
                Assert.IsTrue(error < .01f, "握拳首尾或切回站立残留指节旋转");
            }
        }
        var eyelids = levels[0].bones.Where(b => b.name.StartsWith("orbicularis03.") || b.name.StartsWith("orbicularis04.")).ToArray();
        Assert.AreEqual(4, eyelids.Length, "上下眼睑应各有两处实际关节");
        var blink = clips.Single(c => c.name.Contains("眨眼"));
        blink.SampleAnimation(instance, 0);
        var eyeCenter = (levels[0].bones.Single(b => b.name == "eye.L").position + levels[0].bones.Single(b => b.name == "eye.R").position) * .5f;
        var lidStart = eyelids.Select(b => b.localPosition).ToArray();
        var lidRotations = eyelids.Select(b => b.localRotation).ToArray();
        blink.SampleAnimation(instance, blink.length * .5f);
        var lidMovement = eyelids.Select((b, i) => Vector3.Distance(b.localPosition, lidStart[i])).ToArray();
        var maxLidNormalError = 0f;
        var maxLidTangentError = 0f;
        var maxSeamNormalError = 0f;
        var seamPairs = 0;
        foreach (var level in levels)
        {
            var mesh = level.sharedMesh;
            Assert.AreEqual(1, mesh.blendShapeCount, "实际合睑修形数量不符");
            var key = Enumerable.Range(0, mesh.blendShapeCount).Single(i => mesh.GetBlendShapeName(i).EndsWith("合睑贴合", StringComparison.Ordinal));
            var morphNormals = new Vector3[mesh.vertexCount];
            var morphPositions = new Vector3[mesh.vertexCount];
            var morphTangents = new Vector3[mesh.vertexCount];
            mesh.GetBlendShapeFrameVertices(key, 0, morphPositions, morphNormals, morphTangents);
            Assert.IsTrue(morphNormals.Any(n => n.sqrMagnitude > .00000001f), "闭眼形态缺少真实姿态的法线矫正");
            var vertices = mesh.vertices;
            Assert.IsTrue(Enumerable.Range(0, vertices.Length).Where(i => {
                var p = level.transform.TransformPoint(vertices[i]) - eyeCenter;
                return Mathf.Abs(p.x) > .07f || Mathf.Abs(p.y) > .05f || Mathf.Abs(p.z) > .05f;
            }).All(i => morphNormals[i].sqrMagnitude < .00000001f && morphTangents[i].sqrMagnitude < .00000001f), "合睑覆盖了眼部以外的源方向");
            blink.SampleAnimation(instance, blink.length * .5f);
            var surface = new Mesh();
            level.BakeMesh(surface);
            var actualNormals = surface.normals;
            var actualTangents = surface.tangents;
            var posedVertices = surface.vertices;
            var baseNormals = mesh.normals;
            var groups = Enumerable.Range(0, vertices.Length).GroupBy(i => (vertices[i], baseNormals[i], posedVertices[i])).Select(g => g.ToArray()).ToArray();
            var unique = new HashSet<int>(groups.Where(g => g.Length == 1).Select(g => g[0]));
            var seams = groups.Where(g => g.Length > 1 && g.Any(i => morphNormals[i].sqrMagnitude > .00000001f)).ToArray();
            seamPairs += seams.Sum(g => g.Length - 1);
            maxSeamNormalError = Mathf.Max(maxSeamNormalError, seams.Max(g => g.Max(i => Vector3.Angle(actualNormals[g[0]], actualNormals[i]))));
            Assert.IsTrue(maxSeamNormalError < 1, "合睑连续表面的拆点法线断开：" + maxSeamNormalError);
            surface.RecalculateNormals();
            surface.RecalculateTangents();
            var referenceNormals = surface.normals;
            var referenceTangents = surface.tangents;
            var changing = Enumerable.Range(0, vertices.Length).Where(i => morphPositions[i].sqrMagnitude > 1e-12f && unique.Contains(i)).ToArray();
            maxLidNormalError = Mathf.Max(maxLidNormalError, changing.Max(i => Vector3.Angle(actualNormals[i], referenceNormals[i])));
            maxLidTangentError = Mathf.Max(maxLidTangentError, changing.Max(i => Vector3.Angle(actualTangents[i], referenceTangents[i])));
            UnityEngine.Object.DestroyImmediate(surface);
            Assert.IsTrue(maxLidNormalError < 1 && maxLidTangentError < 1, "合睑连续区域方向偏离实际变形曲面：" + maxLidNormalError + "／" + maxLidTangentError);
            foreach (var clip in clips)
            {
                foreach (var t in new[] { 0f, 9f / 24f, 10f / 24f, 11f / 24f, .5f, 13f / 24f, 14f / 24f, 15f / 24f, 1f })
                {
                    clip.SampleAnimation(instance, clip.length * t);
                    var strength = clip == blink ? Mathf.Max(0, 1 - Mathf.Abs(24 * t - 12) / 4) : 0;
                    var expected = strength * 100;
                    Assert.IsTrue(Mathf.Abs(level.GetBlendShapeWeight(key) - expected) < .03f, "游戏端闭眼矫正与骨架动作不一致");
                }
            }
        }
        blink.SampleAnimation(instance, blink.length * .5f);
        var maxAngleError = 0f;
        var maxTravelError = 0f;
        for (var i = 0; i < eyelids.Length; i++)
        {
            var reference = Environment.GetEnvironmentVariable("LINGMAIJI_BLINK_" + eyelids[i].name).Split(',');
            var culture = System.Globalization.CultureInfo.InvariantCulture;
            maxAngleError = Mathf.Max(maxAngleError, Mathf.Abs(Quaternion.Angle(lidRotations[i], eyelids[i].localRotation) - float.Parse(reference[0], culture)));
            maxTravelError = Mathf.Max(maxTravelError, Mathf.Abs(lidMovement[i] - float.Parse(reference[1], culture)));
        }
        Assert.IsTrue(maxAngleError < .02f && maxTravelError < .000015f, "游戏睑骨偏离源动作的闭合弧线");
        clips.Single(c => c.name.Contains("站立")).SampleAnimation(instance, 0);
        var camera = new GameObject("神将静音预览相机").AddComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.10f, .14f, .16f);
        camera.GetUniversalAdditionalCameraData();
        var light = new GameObject("神将预览主光").AddComponent<Light>();
        light.type = LightType.Directional;
        light.transform.rotation = Quaternion.Euler(35, 145, 0);
        light.intensity = 1.4f;
        light.color = water ? new Color(.86f, .94f, 1) : wood ? new Color(.96f, 1, .90f) : new Color(1, .9f, .8f);
        var ambient = new SphericalHarmonicsL2();
        ambient.AddAmbientLight(new Color(.22f, .26f, .30f));
        RenderSettings.ambientProbe = ambient;
        var output = Environment.GetEnvironmentVariable("LINGMAIJI_PREVIEW_OUT");
        Directory.CreateDirectory(output);
        var target = new RenderTexture(960, 960, 24) { antiAliasing = 4 };
        camera.targetTexture = target;
        camera.transform.position = new Vector3(-3, 2.9f, 6);
        camera.transform.LookAt(new Vector3(0, 1.1f, 0));
        camera.fieldOfView = 24;
        lod.ForceLOD(0);
        RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        var emissionDifference = 0f;
        var skinDifference = 0f;
        var surfaceDifference = 0f;
        var eyeDifference = 0f;
        var handDifference = 0f;
        var cutoutDifference = 0f;
        var normalPixels = Array.Empty<Color>();
        var awakeningPixels = 0;
        var viewCount = fire ? 35 : metal ? 23 : 13;
        var skin = AssetDatabase.LoadAssetAtPath<Material>(folder + "/材质/" + (earth ? "行脚_皮肤" : fire ? "祝融_皮肤" : water ? "玄冥_皮肤" : wood ? "句芒_皮肤" : metal ? "蓐收_皮肤" : "镇脉_皮肤") + ".mat");
        Assert.IsTrue(skin.IsKeywordEnabled("_NORMALMAP") && skin.GetTexture("_BumpMap") != null, "神将肤质法线没有进入实际材质");
        for (var view = 0; view < viewCount; view++)
        {
            light.transform.rotation = Quaternion.Euler(35, metal && view == 14 ? 325 : 145, 0);
            clips.Single(c => c.name.Contains("站立")).SampleAnimation(instance, 0);
            aura.gameObject.SetActive(view == 6);
            lod.ForceLOD(view < 3 ? view : 0);
            camera.transform.position = new Vector3(-3, 2.9f, 6);
            camera.transform.LookAt(new Vector3(0, 1.1f, 0));
            camera.fieldOfView = 24;
            if (view == 3)
            {
                camera.transform.position = new Vector3(-.32f, 1.99f, 1.4f);
                camera.transform.LookAt(new Vector3(0, earth ? 1.76f : 1.88f, 0));
            }
            if (view == 4)
            {
                camera.transform.position = new Vector3(-.3f, 1.55f, 1.65f);
                camera.transform.LookAt(new Vector3(0, 1.30f, 0));
            }
            if (view == 5)
            {
                camera.transform.position = earth ? new Vector3(-2.45f, 2.58f, -4.9f) : new Vector3(-3, 2.9f, -6);
                camera.transform.LookAt(new Vector3(0, 1.1f, 0));
            }
            if (view >= 7 && view <= 9)
            {
                var clip = clips.Single(c => c.name.Contains(skills[view - 7]));
                clip.SampleAnimation(instance, clip.length * .5f);
            }
            if (view >= 10)
            {
                camera.transform.position = new Vector3(-.13f, earth ? 1.78f : 1.74f, earth ? 1.12f : .65f);
                camera.transform.LookAt(new Vector3(0, earth ? 1.64f : 1.68f, 0));
                camera.fieldOfView = 22;
            }
            if (view >= 11 && view <= 12)
            {
                var clip = clips.Single(c => c.name.Contains(new[] { "眨眼", "微笑" }[view - 11]));
                clip.SampleAnimation(instance, clip.length * .5f);
            }
            if (fire && view >= 13 && view <= 15)
            {
                camera.transform.position = new Vector3(-.015f, 1.712f, .56f);
                camera.transform.LookAt(new Vector3(0, 1.704f, .13f));
                camera.fieldOfView = 18;
                if (view >= 14)
                {
                    var clip = clips.Single(c => c.name.Contains("眨眼"));
                    clip.SampleAnimation(instance, clip.length * (view == 14 ? .5f : 10f / 24f));
                }
            }
            if (view == 16)
            {
                camera.transform.position = new Vector3(-.12f, 1.90f, .85f);
                camera.transform.LookAt(new Vector3(0, 1.835f, .04f));
                camera.fieldOfView = 18;
            }
            if (view == 17)
            {
                camera.transform.position = new Vector3(-.55f, 1.76f, .2f);
                camera.transform.LookAt(new Vector3(0, 1.73f, .02f));
                camera.fieldOfView = 22;
            }
            if (view >= 18 && view <= 19)
            {
                var joints = instance.GetComponentsInChildren<Transform>(true);
                var elbow = joints.Single(t => t.name == "lowerarm01.R").position;
                var wrist = joints.Single(t => t.name == "wrist.R").position;
                var axis = (wrist - elbow).normalized;
                var center = Vector3.Lerp(elbow, wrist, .69f);
                var front = Vector3.ProjectOnPlane(Vector3.forward, axis).normalized;
                camera.transform.position = center + (front * (view == 18 ? 1 : -1) + axis * .25f).normalized * .42f;
                camera.transform.LookAt(center);
                camera.fieldOfView = 21;
            }
            if (view == 20 || view == 22)
            {
                camera.transform.position = new Vector3(view == 20 ? -.20f : .20f, 1.10f, view == 20 ? 1.15f : -1.15f);
                camera.transform.LookAt(new Vector3(0, 1.037f, 0));
                camera.fieldOfView = 24;
            }
            if (view == 21)
            {
                camera.transform.position = new Vector3(-.025f, 1.065f, .58f);
                camera.transform.LookAt(new Vector3(0, 1.037f, .13f));
                camera.fieldOfView = 24;
            }
            if (view >= 23 && view <= 24)
            {
                var clip = clips.Single(c => c.name.Contains("关节检查"));
                clip.SampleAnimation(instance, clip.length * .5f);
                camera.transform.position = new Vector3(.35f, .77f, view == 23 ? 2.4f : -2.4f);
                camera.transform.LookAt(new Vector3(0, .70f, 0));
                camera.fieldOfView = 24;
            }
            if (view >= 25 && view <= 27)
            {
                var ankle = instance.GetComponentsInChildren<Transform>(true).Single(t => t.name == "foot.R").position;
                camera.transform.position = ankle + (view == 27 ? new Vector3(-.12f, .08f, .58f) : new Vector3(-.22f, .13f, view == 25 ? 1f : -1f));
                camera.transform.LookAt(ankle + (view == 27 ? new Vector3(0, -.035f, .10f) : new Vector3(0, .076f, .04f)));
                camera.fieldOfView = 24;
            }
            if (view >= 28 && view <= 29)
            {
                camera.transform.position = view == 28 ? new Vector3(0, 1.69f, .69f) : new Vector3(-.95f, 1.69f, .16f);
                camera.transform.LookAt(new Vector3(0, 1.665f, view == 28 ? 0 : .06f));
                camera.fieldOfView = 23;
            }
            if (view >= 32)
            {
                var clip = clips.Single(c => c.name.Contains("握拳"));
                clip.SampleAnimation(instance, clip.length * (view == 34 ? 10.5f / 24f : .5f));
            }
            if (view >= 30)
            {
                var joints = instance.GetComponentsInChildren<Transform>(true);
                var wrist = joints.Single(t => t.name == "wrist.R").position;
                var forward = (joints.Single(t => t.name == "finger3-1.R").position - wrist).normalized;
                var across = (joints.Single(t => t.name == "finger2-1.R").position - joints.Single(t => t.name == "finger5-1.R").position).normalized;
                var dorsal = Vector3.Cross(forward, across).normalized;
                var handBones = new HashSet<int>(Enumerable.Range(0, levels[0].bones.Length).Where(i => levels[0].bones[i].name.EndsWith(".R", StringComparison.Ordinal) && (levels[0].bones[i].name.StartsWith("wrist.", StringComparison.Ordinal) || levels[0].bones[i].name.StartsWith("metacarpal", StringComparison.Ordinal) || levels[0].bones[i].name.StartsWith("finger", StringComparison.Ordinal))));
                var weights = levels[0].sharedMesh.boneWeights;
                var posed = new Mesh();
                levels[0].BakeMesh(posed);
                var bounds = new Bounds(wrist, Vector3.zero);
                var vertices = posed.vertices;
                for (var i = 0; i < vertices.Length; i++)
                {
                    var w = weights[i];
                    var influence = (handBones.Contains(w.boneIndex0) ? w.weight0 : 0) + (handBones.Contains(w.boneIndex1) ? w.weight1 : 0) + (handBones.Contains(w.boneIndex2) ? w.weight2 : 0) + (handBones.Contains(w.boneIndex3) ? w.weight3 : 0);
                    if (influence > .1f)
                        bounds.Encapsulate(levels[0].transform.TransformPoint(vertices[i]));
                }
                camera.transform.position = bounds.center + (dorsal * (view == 30 || view == 32 ? -1 : 1) + forward * .12f + across * .12f).normalized * (view >= 32 ? .46f : .56f);
                camera.transform.LookAt(bounds.center);
                camera.fieldOfView = 35;
                UnityEngine.Object.DestroyImmediate(posed);
            }
            if (metal && view >= 13 && view <= 16)
            {
                if (view == 16)
                {
                    var run = clips.Single(c => c.name.Contains("奔跑"));
                    run.SampleAnimation(instance, run.length * .25f);
                }
                var waist = instance.GetComponentsInChildren<Transform>(true).Single(t => t.name == "root");
                var index = Array.IndexOf(levels[0].bones, waist);
                var center = waist.TransformPoint(levels[0].sharedMesh.bindposes[index].MultiplyPoint3x4(levels[0].transform.InverseTransformPoint(new Vector3(0, 1.050f, 0))));
                camera.transform.position = center + (view == 15 ? new Vector3(-.02f, .015f, .58f) : new Vector3(view == 14 ? .22f : -.22f, .06f, view == 14 ? -1.10f : 1.10f));
                camera.transform.LookAt(center + (view == 15 ? Vector3.forward * .13f : Vector3.zero));
                camera.fieldOfView = 24;
            }
            if (metal && view >= 17 && view <= 18)
            {
                var joints = instance.GetComponentsInChildren<Transform>(true);
                var anchor = joints.Single(t => t.name == (view == 17 ? "spine01" : "shield_mount.L"));
                var elbow = joints.Single(t => t.name == "lowerarm01.L").position;
                var wrist = joints.Single(t => t.name == "wrist.L").position;
                var front = view == 17 ? Vector3.forward : (anchor.position - Vector3.Lerp(wrist, elbow, .5f)).normalized;
                var center = view == 17 ? new Vector3(0, 1.375f, .15f) : anchor.position + (elbow - wrist).normalized * .065f + front * .055f;
                camera.transform.position = center + front * .40f + Vector3.up * .025f;
                camera.transform.LookAt(center);
                camera.fieldOfView = view == 17 ? 22 : 32;
                light.transform.rotation = Quaternion.LookRotation(-front + Vector3.down * .4f);
            }
            if (metal && view == 19)
            {
                camera.transform.position = new Vector3(-.015f, 1.725f, .55f);
                camera.transform.LookAt(new Vector3(0, 1.724f, .13f));
                camera.fieldOfView = 20;
            }
            if (metal && view == 20)
            {
                camera.transform.position = new Vector3(-.55f, 1.84f, .38f);
                camera.transform.LookAt(new Vector3(0, 1.78f, 0));
                camera.fieldOfView = 30;
                light.transform.rotation = Quaternion.LookRotation(new Vector3(.8f, -.3f, -.5f));
            }
            if (metal && view >= 21)
            {
                if (view == 22)
                {
                    var joint = clips.Single(c => c.name.Contains("关节检查"));
                    joint.SampleAnimation(instance, joint.length * .5f);
                }
                var joints = instance.GetComponentsInChildren<Transform>(true);
                var shoulder = joints.Single(t => t.name == "upperarm01.R").position;
                var elbow = joints.Single(t => t.name == "lowerarm01.R").position;
                var spine = joints.Single(t => t.name == "spine02").position;
                var center = Vector3.Lerp(shoulder, elbow, .30f);
                var side = (shoulder - spine).normalized;
                var direction = (side * .5f + Vector3.forward * (view == 21 ? .85f : -.85f) + Vector3.up * .15f).normalized;
                camera.transform.position = center + direction * .70f;
                camera.transform.LookAt(center);
                camera.fieldOfView = 27;
                light.transform.rotation = Quaternion.LookRotation(-direction + Vector3.down * .3f);
            }
            // 觉醒首次启用先完成一次完整角色离线渲染，截图不读取尚未更新的首帧。
            if ((water || wood || metal) && view == 6)
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
            RenderTexture.active = target;
            var image = new Texture2D(960, 960, TextureFormat.RGB24, false);
            image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
            image.Apply();
            var pixels = image.GetPixels();
            if (metal && view == 19)
            {
                var brow = AssetDatabase.LoadAssetAtPath<Material>(folder + "/材质/eyebrow.mat");
                brow.SetFloat("_AlphaToMask", 0);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                cutoutDifference = image.GetPixels().Select((c, i) => Mathf.Abs(c.r - pixels[i].r) + Mathf.Abs(c.g - pixels[i].g) + Mathf.Abs(c.b - pixels[i].b)).Average();
                Assert.IsTrue(cutoutDifference > .00001f, "裁切多重采样没有参与实际眉丝着色");
                File.WriteAllBytes(Path.Combine(output, prefix + "-unity-19-关闭裁切抗锯齿.jpg"), image.EncodeToJPG(92));
                brow.SetFloat("_AlphaToMask", 1);
                image.SetPixels(pixels);
                image.Apply();
            }
            if ((water || wood || metal) && view == 0)
                normalPixels = pixels;
            if ((water || wood || metal) && view == 6)
            {
                var background = normalPixels[0];
                awakeningPixels = pixels.Where((color, i) =>
                    Mathf.Abs(normalPixels[i].r - background.r) + Mathf.Abs(normalPixels[i].g - background.g) + Mathf.Abs(normalPixels[i].b - background.b) < .01f &&
                    Mathf.Abs(color.r - normalPixels[i].r) + Mathf.Abs(color.g - normalPixels[i].g) + Mathf.Abs(color.b - normalPixels[i].b) > .03f).Count();
                Assert.IsTrue(awakeningPixels >= 1800, "觉醒外观被身体挡住，轮廓外可见像素不足：" + awakeningPixels);
            }
            if (view >= 30)
            {
                var strength = skin.GetFloat("_BumpScale");
                skin.SetFloat("_BumpScale", 0);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                var difference = image.GetPixels().Select((c, i) => Mathf.Abs(c.r - pixels[i].r) + Mathf.Abs(c.g - pixels[i].g) + Mathf.Abs(c.b - pixels[i].b)).Average();
                Assert.IsTrue(difference > .000001f, "掌指肤纹没有参与实际游戏着色");
                handDifference = Mathf.Max(handDifference, difference);
                skin.SetFloat("_BumpScale", strength);
                image.SetPixels(pixels);
                image.Apply();
            }
            if (fire && view == 28)
            {
                var surface = skin.GetTexture("_SpecGlossMap");
                Assert.IsNotNull(surface, "皮肤没有实际分区表面图");
                var uniform = new Texture2D(2, 2, TextureFormat.RGBA32, false, true);
                uniform.LoadImage(File.ReadAllBytes(folder + "/textures/" + catalog.materials.Single(m => m.name == "祝融_皮肤").surfaceTexture));
                var reflectance = uniform.GetPixel(0, 0);
                reflectance.a = .40f;
                uniform.Reinitialize(1, 1, TextureFormat.RGBA32, false);
                uniform.SetPixel(0, 0, reflectance);
                uniform.Apply();
                skin.SetTexture("_SpecGlossMap", uniform);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                surfaceDifference = image.GetPixels().Select((c, i) => Mathf.Abs(c.r - pixels[i].r) + Mathf.Abs(c.g - pixels[i].g) + Mathf.Abs(c.b - pixels[i].b)).Average();
                Assert.IsTrue(surfaceDifference > .00001f, "分区粗糙度没有参与实际肤质着色");
                File.WriteAllBytes(Path.Combine(output, prefix + "-unity-统一肤质.jpg"), image.EncodeToJPG(90));
                skin.SetTexture("_SpecGlossMap", surface);
                UnityEngine.Object.DestroyImmediate(uniform);
                image.SetPixels(pixels);
                image.Apply();
            }
            File.WriteAllBytes(Path.Combine(output, prefix + "-unity-" + view + ".jpg"), image.EncodeToJPG(90));
            Debug.Log("静音镜头 " + view + " 的模型颜色覆盖像素 " + pixels.Count(c => Mathf.Abs(c.r - .10f) + Mathf.Abs(c.g - .14f) + Mathf.Abs(c.b - .16f) > .12f));
            Assert.IsTrue(pixels.Count(c => Mathf.Abs(c.r - .10f) + Mathf.Abs(c.g - .14f) + Mathf.Abs(c.b - .16f) > .12f) > pixels.Length * .03f, "预览没有显示实际模型，镜头 " + view);
            Assert.IsTrue(pixels.Count(c => c.r > .8f && c.b > .8f && c.g < .1f) < pixels.Length * .01f, "预览存在材质错误粉色");
            if (view == 6)
            {
                var glowing = aura.sharedMaterials.Where(m => m.IsKeywordEnabled("_EMISSION")).ToArray();
                Assert.IsTrue(glowing.Length > 0, "实际神环材质未保留发光开关");
                var emission = glowing.Select(m => m.GetColor("_EmissionColor")).ToArray();
                foreach (var material in glowing)
                    material.SetColor("_EmissionColor", Color.black);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                emissionDifference = image.GetPixels().Select((c, i) => Mathf.Abs(c.r - pixels[i].r) + Mathf.Abs(c.g - pixels[i].g) + Mathf.Abs(c.b - pixels[i].b)).Average();
                Assert.IsTrue(emissionDifference > .00001f, "发光参数没有参与实际渲染");
                for (var i = 0; i < glowing.Length; i++)
                    glowing[i].SetColor("_EmissionColor", emission[i]);
            }
            if (view == 10)
            {
                var strength = skin.GetFloat("_BumpScale");
                skin.SetFloat("_BumpScale", 0);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                skinDifference = image.GetPixels().Select((c, i) => Mathf.Abs(c.r - pixels[i].r) + Mathf.Abs(c.g - pixels[i].g) + Mathf.Abs(c.b - pixels[i].b)).Average();
                Assert.IsTrue(skinDifference > .000001f, "肤质法线没有参与实际面部着色");
                skin.SetFloat("_BumpScale", strength);
            }
            if (fire && view == 13)
            {
                var eye = AssetDatabase.LoadAssetAtPath<Material>(folder + "/材质/祝融_赤金眼球.mat");
                Assert.IsTrue(eye.IsKeywordEnabled("_NORMALMAP") && eye.GetTexture("_BumpMap") != null, "虹膜细纹未进入实际材质");
                Assert.IsFalse(eye.IsKeywordEnabled("_EMISSION"), "虹膜不应自发光");
                var strength = eye.GetFloat("_BumpScale");
                eye.SetFloat("_BumpScale", 0);
                RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
                image.ReadPixels(new Rect(0, 0, 960, 960), 0, 0);
                image.Apply();
                eyeDifference = image.GetPixels().Select((c, i) => Mathf.Abs(c.r - pixels[i].r) + Mathf.Abs(c.g - pixels[i].g) + Mathf.Abs(c.b - pixels[i].b)).Average();
                Assert.IsTrue(eyeDifference > .0000001f, "虹膜细纹没有参与实际着色");
                eye.SetFloat("_BumpScale", strength);
            }
            UnityEngine.Object.DestroyImmediate(image);
        }
        camera.targetTexture = null;
        RenderTexture.active = null;
        UnityEngine.Object.DestroyImmediate(target);
        var cultureInfo = System.Globalization.CultureInfo.InvariantCulture;
        var hingeLabel = asset == "GOD_ZM" ? "腰甲铰链" : "基础腰甲关节";
        var report = "{\n" +
            "  \"Unity版本\": \"" + Application.unityVersion + "\",\n" +
            "  \"独立动作\": 14,\n" +
            "  \"" + hingeLabel + "\": 20,\n" +
            "  \"预览视角\": " + viewCount + ",\n" +
            "  \"形态法线\": \"闭眼实际姿态逆蒙皮矫正，静止部位保留源方向\",\n" +
            "  \"连续区域法线最大误差度\": " + maxLidNormalError.ToString(cultureInfo) + ",\n" +
            "  \"连续区域切线最大误差度\": " + maxLidTangentError.ToString(cultureInfo) + ",\n" +
            "  \"拆点法线最大跳变度\": " + maxSeamNormalError.ToString(cultureInfo) + ",\n" +
            "  \"拆点检查对数\": " + seamPairs + ",\n" +
            "  \"睑骨位移最大误差米\": " + maxTravelError.ToString(cultureInfo) + ",\n" +
            "  \"发光像素差异\": " + emissionDifference.ToString(cultureInfo) + ",\n" +
            "  \"肤质法线像素差异\": " + skinDifference.ToString(cultureInfo) + ",\n" +
            (metal ? "  \"裁切抗锯齿像素差异\": " + cutoutDifference.ToString(cultureInfo) + ",\n" : "") +
            ((water || wood || metal) ? "  \"觉醒轮廓外可见像素\": " + awakeningPixels + ",\n" : "") +
            (metal ? "  \"悬衡关节峰值最小角度\": " + balanceJointMovement.ToString(cultureInfo) + ",\n" : "") +
            (metal ? "  \"悬衡切回站立最大误差米\": " + balanceReturnError.ToString(cultureInfo) + ",\n" : "") +
            (wood ? "  \"羽翼关节峰值最小角度\": " + wingJointMovement.ToString(cultureInfo) + ",\n" : "") +
            (wood ? "  \"羽翼切回站立最大误差米\": " + wingReturnError.ToString(cultureInfo) + ",\n" : "") +
            (fire ? "  \"虹膜法线像素差异\": " + eyeDifference.ToString(cultureInfo) + ",\n" : "") +
            (fire ? "  \"分区肤质像素差异\": " + surfaceDifference.ToString(cultureInfo) + ",\n" : "") +
            (fire ? "  \"掌指法线像素差异\": " + handDifference.ToString(cultureInfo) + ",\n" : "") +
            (fire ? "  \"握拳末节最小位移米\": " + fistTipMovement.ToString(cultureInfo) + ",\n" : "") +
            (fire ? "  \"握拳最小指节转角度\": " + fistJointMovement.ToString(cultureInfo) + ",\n" : "") +
            (fire ? "  \"握拳复位最大误差度\": " + fistReturnError.ToString(cultureInfo) + ",\n" : "") +
            (fire ? "  \"握拳末节位移最大参考误差米\": " + fistReferenceError.ToString(cultureInfo) + ",\n" : "") +
            "  \"静音\": true,\n" +
            "  \"检查结果\": \"通过\"\n}\n";
        File.WriteAllText(Path.Combine(output, title + "Unity检查.json"), report);
        Debug.Log(title + "本地 Unity 普通与觉醒、三级距离、实际骨骼动作和静音预览检查通过。");
    }
}
