"""以五岳高低层次、闭合山窗和玉石镶托制作后土曲面山冠。"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from geometry import Surface,stroke
from xuanming_costume import finish
from zhurong_costume import thin_shell
from zhurong_crown import contour


def make_crown(c,rig,mats):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    mask=next(m for m in body.modifiers if m.type=='MASK')
    masked=mask.show_viewport
    mask.show_viewport=False
    bpy.context.view_layer.update()
    points,faces=[],[]
    for obj in [o for o in c.objects if o.type=='MESH' and (o==body or o.name.startswith(('分层束发_','束发玉簪_')))]:
        mesh=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        mesh.calc_loop_triangles()
        faces.extend(tuple(len(points)+i for i in triangle.vertices) for triangle in mesh.loop_triangles)
        points.extend(obj.matrix_world@v.co for v in mesh.vertices)
    head_surface=BVHTree.FromPolygons(points,faces,all_triangles=True)
    mask.show_viewport=masked
    center_y=rig.data.bones['head'].tail_local.y
    band=Surface()
    radii=np.zeros((9,97))
    for j in range(9):
        z=1.661+.011*j/8
        for i in range(97):
            angle=math.pi+.16+(math.pi-.32)*i/96
            direction=Vector((math.cos(angle),math.sin(angle),0))
            hit,normal,_,_=head_surface.ray_cast(Vector((0,center_y,z))+direction*.3,-direction,.6)
            assert hit is not None,'后土山冠座未落在实际盘发外包面'
            radii[j,i]=(hit-Vector((0,center_y,z))).dot(direction)+.004
    limit=radii.copy()
    for _ in range(32):
        padded=np.pad(radii,1,mode='edge')
        radii=np.maximum(limit,(padded[1:-1,:-2]+padded[1:-1,2:]+padded[:-2,1:-1]+padded[2:,1:-1])*.25)
    for j in range(9):
        for i in range(97):
            angle=math.pi+.16+(math.pi-.32)*i/96
            band.vertex(Vector((0,center_y,1.661+.011*j/8))+Vector((math.cos(angle),math.sin(angle),0))*radii[j,i],{'head':1},(i/96*3,j/8))
    band.faces=[(j*97+i,j*97+i+1,(j+1)*97+i+1,(j+1)*97+i) for j in range(8) for i in range(96)]
    seat=band.build('后土冠_曲面鎏金冠座',c,mats['gold'],rig)
    thin_shell(seat,.0016)
    bevel=next(m for m in seat.modifiers if m.type=='BEVEL')
    weights=seat.data.attributes.new('冠座长边倒角权重','FLOAT','EDGE')
    for edge in seat.data.edges:
        a,b=edge.vertices
        weights.data[edge.index].value=int(a//97==b//97 and a//97 in [0,8] and 2<a%97<94 and 2<b%97<94)
    bevel.limit_method='WEIGHT'
    bevel.edge_weight=weights.name
    bevel.width=.00018
    bevel.segments=3
    seat['运行时保留薄层']=True
    bpy.context.view_layer.update()
    support=BVHTree.FromObject(seat,bpy.context.evaluated_depsgraph_get())
    outer=contour(((-.48,0),(.48,0),(.48,.42),(.20,.48),(0,1),(-.20,.50),(-.48,.46),(-.52,.20)))
    inner=[(a*.61,.18+(t-.18)*.61) for a,t in outer]
    count=len(outer)
    crests,stones,settings,lines=Surface(),Surface(),Surface(),Surface()
    holes,roots,wall_probes,stone_centers=[],[],[],[]
    for k in range(-2,3):
        root,normal,_,_=support.ray_cast(Vector((k*.031,-.4,1.670)),Vector((0,1,0)),.7)
        assert root is not None,'后土山岳冠片没有真实冠座承托'
        normal=Vector((root.x,root.y-center_y,0)).normalized()
        across=Vector((-normal.y,normal.x,0))
        up=Vector((0,0,1))
        height=[.065,.048,.035][abs(k)]
        width=.030 if k==0 else .028

        def position(a,t,lift=0):
            return root+across*(a*width+k*.0018*t*t)+up*(height*t)+normal*(lift+.0012*math.sin(math.pi*t))

        start=len(crests.vertices)
        for lift in [-.0002,.0012]:
            for outline in [outer,inner]:
                for a,t in outline:
                    crests.vertex(position(a,t,lift),{'head':1},(.5+a*.45,t))
        for i in range(count):
            q=(i+1)%count
            crests.faces.extend([(start+i,start+q,start+count+q,start+count+i),
                                 (start+2*count+i,start+3*count+i,start+3*count+q,start+2*count+q),
                                 (start+i,start+2*count+i,start+2*count+q,start+q),
                                 (start+count+i,start+count+q,start+3*count+q,start+3*count+i)])
        roots.append(list(root))
        holes.extend([list(position(a,t)),list(normal)] for a,t in [(0,.48),(-.015,.52),(.015,.56)])
        wall_probes.extend([list(position((outer[i][0]+inner[i][0])*.5,(outer[i][1]+inner[i][1])*.5)),list(normal)] for i in [6,17,25,53,66,74])
        path=outer[47:]+outer[:34]
        trace=[position(a,t,.00135) for a,t in path]
        rings=[]
        for i,point in enumerate(trace):
            tangent=(trace[min(i+1,len(trace)-1)]-trace[max(0,i-1)]).normalized()
            across_wire=(normal-tangent*normal.dot(tangent)).normalized()*.00018
            rings.append((point,across_wire,tangent.cross(across_wire).normalized()*.00018))
        lines.loft(rings,lambda j,a:{'head':1},6)

        gem=position(0,.28,.0013)
        rx=.0048 if k==0 else .0041
        rz=height*.13
        stone_centers.append([*gem,*normal,rx,rz])
        profile=[(.10,-.0004),(.68,-.0004),(1,0),(1,.0005),(.87,.0015),(.60,.0024),(.22,.0029),(.06,.003)]
        start=len(stones.vertices)
        for scale,depth in profile:
            for i in range(48):
                angle=math.tau*i/48
                stones.vertex(gem+across*(rx*scale*math.cos(angle))+up*(rz*scale*math.sin(angle))+normal*depth,
                              {'head':1},(.5+.48*scale*math.cos(angle),.5+.48*scale*math.sin(angle)))
        stones.faces.extend((start+j*48+i,start+j*48+(i+1)%48,start+(j+1)*48+(i+1)%48,start+(j+1)*48+i) for j in range(len(profile)-1) for i in range(48))
        stones.faces.extend([tuple(start+i for i in reversed(range(48))),tuple(start+(len(profile)-1)*48+i for i in range(48))])

        # 镶口具有实际内外壁，底部两枚短铆接回冠片的闭合下缘。
        start=len(settings.vertices)
        rim=[(1.16,-.0007),(1.16,.0012),(1.03,.0015),(1.02,-.0005)]
        for scale,depth in rim:
            for i in range(48):
                angle=math.tau*i/48
                settings.vertex(gem+across*(rx*scale*math.cos(angle))+up*(rz*scale*math.sin(angle))+normal*depth,
                                {'head':1},(i/48,depth*100+.5))
        settings.faces.extend((start+j*48+i,start+j*48+(i+1)%48,start+((j+1)%4)*48+(i+1)%48,start+((j+1)%4)*48+i) for j in range(4) for i in range(48))
        for sign in [-1,1]:
            anchor=position(sign*.11,.045,.0005)
            destination=gem+across*(sign*rx*.70)-up*(rz*.86)-normal*.0003
            stroke(settings,[anchor,anchor.lerp(destination,.5),destination],.00065,lambda j:{'head':1},8)
            rivet=position(sign*.27,.065,.0013)
            settings.loft([(rivet+normal*d,across*r,up*r) for d,r in [(-.0014,.00065),(0,.00065),(.0003,.0012),(.0007,.0011),(.0009,.0005)]],lambda j,a:{'head':1},12)
    crown=crests.build('后土冠_五岳镂空山片',c,mats['gold'],rig)
    finish(crown,.00010)
    weights=crown.data.attributes.new('山尖倒角保护','FLOAT','EDGE')
    for edge in crown.data.edges:
        a,b=edge.vertices
        weights.data[edge.index].value=int(a//count==b//count and not any(34<=i%count<=46 for i in [a,b]))
    bevel=next(m for m in crown.modifiers if m.type=='BEVEL')
    bevel.limit_method='WEIGHT'
    bevel.edge_weight=weights.name
    crown['运行时保留薄层']=True
    crown['通孔探针']=holes
    crown['壁厚探针']=wall_probes
    crown['承托根部']=roots
    crown['山片厚度米']=.0014
    crown['造型']='中岳高耸，四岳依次降低，贯通山窗与下部包金玉心'
    jade=stones.build('后土冠_五岳温玉',c,mats['jade'],rig)
    jade['运行时保留薄层']=True
    jade['玉心探针']=stone_centers
    mount=settings.build('后土冠_包金镶托与双铆',c,mats['gold'],rig)
    mount['运行时保留薄层']=True
    trim=lines.build('后土冠_山脊细金线',c,mats['gold'],rig)
    trim['运行时整理线段']=True
    trim['远景移除']=True
    for obj in [seat,crown,jade,mount,trim]:
        mesh=bmesh.new()
        mesh.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
        mesh.to_mesh(obj.data)
        mesh.free()


if __name__=='__main__':
    path=ROOT/'assets/灵脉纪_后土.blend'
    bpy.ops.wm.open_mainfile(filepath=str(path))
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.window.scene=bpy.data.scenes['后土_编辑']
    c=bpy.data.collections['GOD_HT']
    rig=c.objects['GOD_HT_Rig']
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    for obj in list(c.objects):
        if obj.name in ['后土冠_五叶透雕山冠','后土冠_五嵌黄玉','后土冠_山叶细金脉','后土冠_曲面鎏金冠座','后土冠_五岳镂空山片',
                        '后土冠_五岳温玉','后土冠_包金镶托与双铆','后土冠_山脊细金线']:
            bpy.data.objects.remove(obj,do_unlink=True)
    bpy.context.view_layer.update()
    make_crown(c,rig,{'gold':bpy.data.materials['后土_哑鎏金'],'jade':bpy.data.materials['后土_温润黄玉']})
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    catalog=ROOT/'catalogs/houtu.json'
    data=json.loads(catalog.read_text())
    data.pop('运行时',None)
    data['造型选择']='赭金交领礼服、四合云肩、赤褐长褶裙、五岳镂空山冠与温玉组佩'
    data['基础网格数']=sum(o.type=='MESH' for o in c.objects)
    catalog.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('后土五岳山冠已重建，等待实物与游戏回读检查。',flush=True)
