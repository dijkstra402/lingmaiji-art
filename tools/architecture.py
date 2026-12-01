"""青云木构的分片瓦、檐口与承托，使用共享图片材质。"""
import math

import bpy
import numpy as np
from mathutils import Vector

from geometry import Surface, box, stroke


def make_architecture_materials(mats):
    y,x=np.mgrid[0:512,0:512]/512
    rng=np.random.default_rng(703)
    for key,label,color,roughness in [('tile_ceramic','青云_青灰陶瓦',(.047,.075,.076),.74),('beam_wood','青云_老榆木',(.075,.038,.019),.78)]:
        fine=rng.normal(0,1,(512,512))
        local_x=(x*4)%1
        local_y=(y*4)%1
        shade=rng.uniform(.82,1.13,(4,4)).repeat(128,0).repeat(128,1)
        cloud=np.sin(math.tau*(x*7+.3*np.sin(y*math.tau*3)))*np.cos(y*math.tau*9)
        height=.08*fine+.12*cloud
        grain=1+.035*cloud+.012*fine
        if key=='tile_ceramic':
            edge=np.exp(-np.minimum.reduce([local_x,1-local_x,local_y,1-local_y])*48)
            grain=(grain+.05*edge)*shade
        if key=='beam_wood':
            fiber=np.sin(math.tau*(x*48+.45*np.sin(y*math.tau*2)+.12*np.sin(y*math.tau*7)))
            grain=1+.13*fiber+.025*fine+.05*cloud
            height=.16*fiber+.035*fine
        dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.5
        dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.5
        vectors=np.stack([-dx,-dy,np.ones_like(x)],axis=2)
        vectors/=np.linalg.norm(vectors,axis=2)[:,:,None]
        material=bpy.data.materials.new(label)
        material.use_nodes=True
        shader=material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Specular IOR Level'].default_value=.35
        for normal in [False,True]:
            pixels=np.ones((512,512,4),dtype=np.float32)
            pixels[:,:,:3]=vectors*.5+.5 if normal else np.clip(np.array(color)[None,None,:]**(1/2.2)*grain[:,:,None],0,1)
            image=bpy.data.images.new(label+('_切线法线' if normal else '_底色'),512,512,alpha=False)
            image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
            image.pixels.foreach_set(pixels.ravel())
            image.pack()
            texture=material.node_tree.nodes.new('ShaderNodeTexImage')
            texture.image=image
            if normal:
                normal_map=material.node_tree.nodes.new('ShaderNodeNormalMap')
                normal_map.inputs['Strength'].default_value=.35
                material.node_tree.links.new(texture.outputs['Color'],normal_map.inputs['Color'])
                material.node_tree.links.new(normal_map.outputs['Normal'],shader.inputs['Normal'])
            if not normal:
                material.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
        mats[key]=material


def shell(surface,grid,uvs,offset,side=1,triangulate=False):
    """同片内共用边界顶点，保留顶底厚度与平直断面。"""
    base=len(surface.vertices)
    nj,nk=len(grid),len(grid[0])
    for layer in [0,1]:
        for j,row in enumerate(grid):
            for k,point in enumerate(row):
                surface.vertex(Vector(point)+Vector(offset)*layer,{},uvs[j][k])
    top=[(base+j*nk+k,base+(j+1)*nk+k,base+(j+1)*nk+k+1,base+j*nk+k+1) for j in range(nj-1) for k in range(nk-1)]
    if side<0:
        top=[tuple(reversed(face)) for face in top]
    # 搭接薄层共用对角线，避免非平面四边形在两层选择相反切分。
    if triangulate:
        top=[triangle for a,b,c,d in top for triangle in [(a,b,c),(a,c,d)]]
    surface.faces.extend(top)
    surface.faces.extend(tuple(i+nj*nk for i in reversed(face)) for face in top)
    boundary=[j*nk for j in range(nj)]+[(nj-1)*nk+k for k in range(1,nk)]+[j*nk+nk-1 for j in range(nj-2,-1,-1)]+list(range(nk-2,0,-1))
    if side<0:
        boundary.reverse()
    hard=range(len(surface.faces),len(surface.faces)+len(boundary))
    for a,b in zip(boundary,boundary[1:]+boundary[:1]):
        surface.faces.append((base+a,base+a+nj*nk,base+b+nj*nk,base+b))
    return hard


def roof(c,mats,z=2.8,width=3.8,depth=3.1):
    scale=min(1,width/3.8)
    half=width/2
    columns=max(3,round(depth/(.18*max(.5,scale))))
    rows=max(3,round(half/(.25*max(.5,scale))))
    pitch=depth/columns
    def height(t,y):
        return z+scale*(.82*(1-t)**1.2+.035*(1-t)+.015*t**8+.17*(abs(y)/(depth/2))**6*t**3)
    pans,caps,drips,ends,relief=Surface(),Surface(),Surface(),Surface(),Surface()
    hard_pans,hard_caps,hard_drips,hard_ends=set(),set(),set(),set()
    for side in [-1,1]:
        for column in range(columns+1):
            center=-depth/2+pitch*column
            for row in range(rows):
                start=max(.018*scale/half,row/rows)
                end=min(1,(row+1)/rows+.045*scale/half)
                samples=sorted({t for t in [start,row/rows+.045*scale/half,(row+.5)/rows,min(1,(row+1)/rows),end] if start<=t<=end})
                slot=(column*7+row*11+(0 if side<0 else 5))%16
                for cover in [False,True]:
                    if not cover and column==columns:
                        continue
                    grid,uvs=[],[]
                    count=17 if cover else 7
                    for t in samples:
                        along=(t-start)/(end-start)
                        points,coordinates=[],[]
                        for k in range(count):
                            u=k/(count-1)
                            y=center-.039*scale*math.cos(u*math.pi) if cover else center+pitch/2+(u-.5)*pitch*.99
                            section=(.040+.039*math.sin(u*math.pi))*scale if cover else .026*scale*(2*u-1)**2
                            points.append((side*half*t,y,height(t,y)+section+.012*scale*along))
                            coordinates.append(((slot%4+.025+.95*u)/4,(slot//4+.025+.95*along)/4))
                        grid.append(points)
                        uvs.append(coordinates)
                    hard=shell(caps if cover else pans,grid,uvs,(0,0,-.009*scale),side,triangulate=True)
                    (hard_caps if cover else hard_pans).update(hard)
            if column<columns:
                grid,uvs=[],[]
                for j in range(4):
                    points,coordinates=[],[]
                    for k in range(7):
                        u=k/6
                        y=center+pitch/2+(u-.5)*pitch*.88*(1-.72*(j/3)**1.4)
                        points.append((side*(half+.016*scale*j/3),y,height(1,y)+.021*scale-.075*scale*j/3))
                        coordinates.append(((column%4+.04+.92*u)/4,(.04+.92*j/3)/4))
                    grid.append(points)
                    uvs.append(coordinates)
                hard_drips.update(shell(drips,grid,uvs,(-side*.009*scale,0,0),side))
            radius=.047*scale
            cz=height(1,center)+.033*scale
            base=len(ends.vertices)
            for offset,r in [(.002,.046),(.020,.047),(.024,.043)]:
                for k in range(32):
                    a=k/32*math.tau
                    ends.vertex((side*(half+offset*scale),center+r*scale*math.cos(a),cz+r*scale*math.sin(a)),{},(.125+.10*math.cos(a),.125+.10*math.sin(a)))
            faces=[(base+j*32+k,base+j*32+(k+1)%32,base+(j+1)*32+(k+1)%32,base+(j+1)*32+k) for j in range(2) for k in range(32)]+[tuple(base+k for k in reversed(range(32))),tuple(base+64+k for k in range(32))]
            hard_ends.update([len(ends.faces)+len(faces)-2,len(ends.faces)+len(faces)-1])
            ends.faces.extend(tuple(reversed(face)) if side<0 else face for face in faces)
            for curl in [-1,1]:
                points=[]
                count=13 if scale<.5 else 21
                for k in range(count):
                    t=k/(count-1)
                    a=t*math.pi*1.75
                    r=radius*(.50-.32*t)
                    points.append((side*(half+.025*scale),center+curl*(radius*.19+r*math.cos(a)),cz+curl*r*math.sin(a)))
                stroke(relief,points,.002*scale,lambda j:{},segments=5 if scale<.5 else 6)
    for surface,name,hard in [(pans,'青云瓦面_搭接板瓦',hard_pans),(caps,'青云瓦面_分节筒瓦',hard_caps),(drips,'青云檐端_滴水',hard_drips),(ends,'青云檐端_圆瓦当',hard_ends),(relief,'青云檐端_卷云压纹',set())]:
        obj=surface.build(name,c,mats['tile_ceramic'])
        for polygon in obj.data.polygons:
            polygon.use_smooth=polygon.index not in hard
        obj['屋顶宽深米']=[width,depth]
    c['板瓦片数']=2*columns*rows
    c['筒瓦片数']=2*(columns+1)*rows
    c['瓦当数']=2*(columns+1)
    c['滴水数']=2*columns
    c['屋面分片行列']=[rows,columns]
    wood=mats['beam_wood']
    deck,rafters,purlins,fascias=Surface(),Surface(),Surface(),Surface()
    hard_deck,hard_fascias=set(),set()
    for side in [-1,1]:
        grid=[[(side*half*j/16,-depth/2+depth*k/12,height(j/16,-depth/2+depth*k/12)-.035*scale) for k in range(13)] for j in range(17)]
        uvs=[[(k/12,j/16) for k in range(13)] for j in range(17)]
        hard_deck.update(shell(deck,grid,uvs,(0,0,-.025*scale),side))
        for column in range(0,columns+1,2):
            y=-depth/2+column*pitch
            points=[(side*half*j/12,y,height(j/12,y)-.10*scale) for j in range(13)]
            stroke(rafters,points,.030*scale,lambda j:{},segments=10)
        for t in [.18,.52,.84]:
            points=[(side*half*t,-depth/2+depth*j/8,height(t,-depth/2+depth*j/8)-.18*scale) for j in range(9)]
            stroke(purlins,points,.065*scale,lambda j:{},segments=16)
        for y in [-depth/2,depth/2]:
            grid=[[(side*half*j/24,y+offset,height(j/24,y)-.025*scale) for offset in [-.034*scale,.034*scale]] for j in range(25)]
            hard_fascias.update(shell(fascias,grid,[[(0,j/4),(1,j/4)] for j in range(25)],(0,0,-.14*scale),side))
    for surface,name,hard in [(deck,'青云木构_望板',hard_deck),(rafters,'青云木构_檐椽',set()),(purlins,'青云木构_檩木',set()),(fascias,'青云木构_博缝板',hard_fascias)]:
        obj=surface.build(name,c,wood)
        for polygon in obj.data.polygons:
            polygon.use_smooth=polygon.index not in hard
    box('青云屋脊_脊座',(0,0,z+.88*scale),(.135*scale,depth+.09*scale,.105*scale),mats['tile_ceramic'],c,.008*scale)
    ridge=Surface()
    hard=set()
    for row in range(max(2,round(depth/(.26*scale)))):
        count=max(2,round(depth/(.26*scale)))
        grid=[[(.083*scale*math.cos(k/8*math.pi),-depth/2+depth*(row+j/3)/count,z+.925*scale+.073*scale*math.sin(k/8*math.pi)+.009*scale*j/3) for k in range(9)] for j in range(4)]
        uvs=[[((row%4+.03+.94*k/8)/4,(.03+.94*j/3)/4) for k in range(9)] for j in range(4)]
        hard.update(shell(ridge,grid,uvs,(0,0,-.009*scale)))
    obj=ridge.build('青云屋脊_分节脊瓦',c,mats['tile_ceramic'])
    for polygon in obj.data.polygons:
        polygon.use_smooth=polygon.index not in hard
    for side in [-1,1]:
        outline=[(-.15,.88),(.02,.88),(.18,1.04),(.22,1.20),(.15,1.27),(.055,1.23),(.035,1.16),(.11,1.19),(.12,1.14),(.06,1.08),(-.10,1.02)]
        ornament=Surface()
        for x in [-.034,.034]:
            for y,h in outline:
                ornament.vertex((x*scale,side*(depth/2+y*scale),z+h*scale),{},(y+.2,h-.85))
        n=len(outline)
        ornament.faces=[tuple(reversed(range(n))),tuple(n+k for k in range(n))]+[(k,(k+1)%n,n+(k+1)%n,n+k) for k in range(n)]
        if side<0:
            ornament.faces=[tuple(reversed(face)) for face in ornament.faces]
        obj=ornament.build('青云屋脊_卷云脊饰',c,mats['tile_ceramic'],smooth=False)
        bevel=obj.modifiers.new('脊饰收棱','BEVEL')
        bevel.width,bevel.segments=.006*scale,3
        obj.modifiers.new('脊饰面积加权法线','WEIGHTED_NORMAL').mode='FACE_AREA'
