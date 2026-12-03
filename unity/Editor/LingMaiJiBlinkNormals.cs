using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

sealed class LingMaiJiBlinkNormals : AssetPostprocessor
{
    AnimationClip blink;

    void OnPostprocessAnimation(GameObject root, AnimationClip clip)
    {
        if (clip.name.Contains("眨眼"))
            blink = clip;
    }

    void OnPostprocessModel(GameObject model)
    {
        if (!assetPath.StartsWith("Assets/LingMaiJi/GOD_", StringComparison.Ordinal) && !assetPath.StartsWith("Assets/LingMaiJi/BODY_AdultFemaleRefined/", StringComparison.Ordinal))
            return;
        if (blink == null)
            throw new InvalidDataException("角色导入缺少眨眼动作");
        var rest = model.GetComponentsInChildren<Transform>(true).Select(t => (bone: t, position: t.localPosition, rotation: t.localRotation, scale: t.localScale)).ToArray();
        blink.SampleAnimation(model, blink.length * .5f);
        foreach (var renderer in model.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            var mesh = renderer.sharedMesh;
            if (mesh.blendShapeCount == 0)
                continue;
            var name = mesh.GetBlendShapeName(0);
            var weight = mesh.GetBlendShapeFrameWeight(0, 0);
            var positions = new Vector3[mesh.vertexCount];
            mesh.GetBlendShapeFrameVertices(0, 0, positions, null, null);
            var normals = new Vector3[mesh.vertexCount];
            var tangents = new Vector3[mesh.vertexCount];
            var lids = renderer.bones.Select(b => b.name.StartsWith("orbicularis03.") || b.name.StartsWith("orbicularis04.")).ToArray();
            var weights = mesh.boneWeights;
            var moved = positions.Select((p, i) => p.sqrMagnitude > 1e-14f ||
                lids[weights[i].boneIndex0] && weights[i].weight0 > 1e-5f ||
                lids[weights[i].boneIndex1] && weights[i].weight1 > 1e-5f ||
                lids[weights[i].boneIndex2] && weights[i].weight2 > 1e-5f ||
                lids[weights[i].boneIndex3] && weights[i].weight3 > 1e-5f).ToArray();
            var triangles = mesh.triangles;
            var affected = ExpandNeighbors(moved, triangles);
            // 从真实闭眼几何取得方向，再逆蒙皮回静止空间；静止部件保留原法线。
            var surface = new Mesh();
            renderer.BakeMesh(surface);
            var sourcePoints = mesh.vertices;
            var eyeCenters = renderer.bones.Where(b => b.name == "eye.L" || b.name == "eye.R").Select(b => b.position).ToArray();
            var baseNormals = mesh.normals;
            RecalculateSurface(surface, sourcePoints, baseNormals, triangles);
            var targetNormals = surface.normals;
            var targetTangents = surface.tangents;
            var baseTangents = mesh.tangents;
            var bindposes = mesh.bindposes;
            var matrices = renderer.bones.Select((bone, i) => renderer.transform.worldToLocalMatrix * bone.localToWorldMatrix * bindposes[i]).ToArray();
            for (var i = 0; i < positions.Length; i++)
            {
                // 远景长三角面会把邻接扩展到额部；未移动的邻点只在眼眶周围参与方向整理。
                if (!affected[i] || !moved[i] && !eyeCenters.Any(center => (renderer.transform.TransformPoint(sourcePoints[i]) - center).sqrMagnitude < .043f * .043f))
                    continue;
                var matrix = Matrix4x4.identity;
                for (var row = 0; row < 3; row++)
                    for (var column = 0; column < 3; column++)
                        matrix[row, column] = matrices[weights[i].boneIndex0][row, column] * weights[i].weight0 +
                            matrices[weights[i].boneIndex1][row, column] * weights[i].weight1 +
                            matrices[weights[i].boneIndex2][row, column] * weights[i].weight2 +
                            matrices[weights[i].boneIndex3][row, column] * weights[i].weight3;
                var inverse = matrix.inverse;
                normals[i] = inverse.MultiplyVector(targetNormals[i]).normalized - baseNormals[i];
                tangents[i] = inverse.MultiplyVector((Vector3)targetTangents[i]).normalized - (Vector3)baseTangents[i];
            }
            UnityEngine.Object.DestroyImmediate(surface);
            var otherShapes = new List<(string name, float weight, Vector3[] points, Vector3[] normals, Vector3[] tangents)>();
            for (var shape = 1; shape < mesh.blendShapeCount; shape++)
            {
                var shapePoints = new Vector3[mesh.vertexCount];
                var shapeNormals = new Vector3[mesh.vertexCount];
                var shapeTangents = new Vector3[mesh.vertexCount];
                mesh.GetBlendShapeFrameVertices(shape, 0, shapePoints, null, null);
                var cloth = new Mesh { indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
                cloth.vertices = sourcePoints.Select((point, i) => point + shapePoints[i]).ToArray();
                cloth.triangles = triangles;
                cloth.uv = mesh.uv;
                RecalculateSurface(cloth, sourcePoints, baseNormals, triangles);
                var clothNormals = cloth.normals;
                var clothTangents = cloth.tangents;
                var changing = ExpandNeighbors(shapePoints.Select(point => point.sqrMagnitude > 1e-14f).ToArray(), triangles);
                for (var i = 0; i < shapePoints.Length; i++)
                {
                    if (!changing[i])
                        continue;
                    shapeNormals[i] = clothNormals[i] - baseNormals[i];
                    shapeTangents[i] = (Vector3)clothTangents[i] - (Vector3)baseTangents[i];
                }
                UnityEngine.Object.DestroyImmediate(cloth);
                otherShapes.Add((mesh.GetBlendShapeName(shape), mesh.GetBlendShapeFrameWeight(shape, 0), shapePoints, shapeNormals, shapeTangents));
            }
            mesh.ClearBlendShapes();
            mesh.AddBlendShapeFrame(name, weight, positions, normals, tangents);
            foreach (var shape in otherShapes)
                mesh.AddBlendShapeFrame(shape.name, shape.weight, shape.points, shape.normals, shape.tangents);
        }
        blink.SampleAnimation(model, 0);
        foreach (var state in rest)
        {
            state.bone.localPosition = state.position;
            state.bone.localRotation = state.rotation;
            state.bone.localScale = state.scale;
        }
    }

    static bool[] ExpandNeighbors(bool[] moved, int[] triangles)
    {
        // 只读取初始影响集合，避免把方向整理扩散到静止部件。
        var affected = (bool[])moved.Clone();
        for (var i = 0; i < triangles.Length; i += 3)
        {
            if (!moved[triangles[i]] && !moved[triangles[i + 1]] && !moved[triangles[i + 2]])
                continue;
            affected[triangles[i]] = true;
            affected[triangles[i + 1]] = true;
            affected[triangles[i + 2]] = true;
        }
        return affected;
    }

    static void RecalculateSurface(Mesh surface, Vector3[] sourcePoints, Vector3[] baseNormals, int[] triangles)
    {
        var evaluatedPoints = surface.vertices;
        var map = new int[evaluatedPoints.Length];
        var groups = new Dictionary<(Vector3, Vector3, Vector3), int>();
        var joinedPoints = new List<Vector3>();
        // 只在参照中连接同源、同方向、同求值位置的拆点，保留硬边与闭眼接触层。
        for (var i = 0; i < map.Length; i++)
        {
            var point = (sourcePoints[i], baseNormals[i], evaluatedPoints[i]);
            if (groups.TryGetValue(point, out var index))
            {
                map[i] = index;
                continue;
            }
            map[i] = joinedPoints.Count;
            groups.Add(point, map[i]);
            joinedPoints.Add(evaluatedPoints[i]);
        }
        var joined = new Mesh { indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
        joined.vertices = joinedPoints.ToArray();
        joined.triangles = triangles.Select(i => map[i]).ToArray();
        joined.RecalculateNormals();
        var smoothNormals = joined.normals;
        surface.normals = map.Select(i => smoothNormals[i]).ToArray();
        UnityEngine.Object.DestroyImmediate(joined);
        surface.RecalculateTangents();
    }

}
