"""在釉下绘制循环的缠枝莲纹，保留落笔轻重与细枝留白。"""
import math

import bpy
import numpy as np


def lotus_band(glaze):
    width,height=512,192
    ink=np.zeros((height,width),dtype=np.float32)

    def brush(curve,thickness,opacity):
        points=np.array(curve,dtype=float)*[width,height]
        t=np.linspace(0,1,58)[:,None]
        points=(1-t)**3*points[0]+3*t*(1-t)**2*points[1]+3*t*t*(1-t)*points[2]+t**3*points[3]
        for i,(a,b) in enumerate(zip(points,points[1:])):
            radius=thickness*(.44+.56*math.sin(math.pi*(i+.5)/57)**.58)
            for offset in (-width,0,width):
                left=max(0,math.floor(min(a[0],b[0])+offset-radius-1))
                right=min(width,math.ceil(max(a[0],b[0])+offset+radius+1))
                bottom=max(0,math.floor(min(a[1],b[1])-radius-1))
                top=min(height,math.ceil(max(a[1],b[1])+radius+1))
                if left>=right or bottom>=top:
                    continue
                y,x=np.mgrid[bottom:top,left:right]
                dx,dy=b-a
                u=np.clip(((x+.5-offset-a[0])*dx+(y+.5-a[1])*dy)/(dx*dx+dy*dy),0,1)
                coverage=np.clip(radius+.5-np.hypot(x+.5-offset-a[0]-u*dx,y+.5-a[1]-u*dy),0,1)
                region=ink[bottom:top,left:right]
                np.maximum(region,coverage*opacity,out=region)

    brush([(0,.36),(.16,.32),(.28,.60),(.46,.50)],2.55,.89)
    brush([(.46,.50),(.69,.36),(.84,.405),(1,.36)],2.1,.87)
    brush([(.20,.43),(.21,.63),(.08,.72),(.09,.61)],1.65,.84)
    brush([(.09,.61),(.095,.49),(.19,.53),(.20,.43)],2.4,.77)
    brush([(.15,.55),(.145,.57),(.132,.595),(.113,.604)],.9,.60)
    brush([(.65,.43),(.67,.19),(.77,.19),(.83,.22)],2.0,.9)
    brush([(.83,.22),(.73,.24),(.73,.39),(.65,.43)],2.4,.78)
    brush([(.88,.39),(.91,.48),(.95,.60),(1.024,.52)],1.85,.91)
    brush([(1.024,.52),(1.048,.47),(1.002,.44),(.995,.475)],1.35,.79)
    # 花冠五瓣分用向外、向上的运笔方向，节间只留短蕊。
    for tip,first,second in [
        ((.41,.71),(.405,.57),(.37,.66)),((.489,.81),(.455,.63),(.47,.77)),
        ((.551,.72),(.52,.58),(.548,.69)),((.363,.60),(.394,.51),(.355,.54)),
        ((.595,.60),(.533,.51),(.577,.58))]:
        brush([(.468,.495),first,second,tip],2.6,.91)
        brush([tip,(tip[0]+.013,tip[1]-.08),(.49,.545),(.475,.50)],1.6,.74)
    brush([(.437,.515),(.458,.467),(.485,.463),(.513,.53)],2.2,.86)
    for x in (.449,.47,.493):
        brush([(x,.505),(x-.009,.538),(x-.006,.566),(x-.005,.58)],.95,.75)
    y,x=np.mgrid[:height,:width]
    v=(y+.5)/height
    borders=.70*np.exp(-((v-.08)/.008)**2)+.42*np.exp(-((v-.115)/.005)**2)+.72*np.exp(-((v-.91)/.008)**2)
    coverage=np.maximum(ink,borders)
    grain=np.random.default_rng(77).normal(0,.009,(height,width))+.021*np.sin(math.tau*(x/width*2+v))
    rgba=np.ones((height,width,4),dtype=np.float32)
    base=np.array([.41,.62,.53])*(1+grain[:,:,None])
    rgba[:,:,:3]=base*(1-coverage[:,:,None])+np.array([.155,.335,.313])*coverage[:,:,None]
    image=bpy.data.images.new('缠枝莲_釉下笔意',width,height,alpha=False)
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    mat=glaze.copy()
    mat.name='青瓷_釉下缠枝莲'
    texture=mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node
    texture.image=image
    return mat
