"""仙侠角色的头脸曲面、裁片服装、手指骨骼与显式蒙皮。"""
import math

import bpy
from mathutils import Vector

from geometry import Surface, blend_weights, box, collection, ellipsoid, ribbon, tube, vertical_profile


def make_rig(name, target):
    data = bpy.data.armatures.new(name + '_Skeleton')
    rig = bpy.data.objects.new(name + '_Rig', data)
    target.objects.link(rig)
    rig.show_in_front = True
    data.display_type = 'OCTAHEDRAL'
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')

    def bone(key, head, tail, parent=None):
        result = data.edit_bones.new(key)
        result.head, result.tail = head, tail
        if parent:
            result.parent = data.edit_bones[parent]
        return result

    bone('root', (0,0,0), (0,0,.14))
    bone('pelvis', (0,0,.88), (0,0,1.01), 'root')
    bone('spine', (0,0,1.01), (0,0,1.20), 'pelvis')
    bone('chest', (0,0,1.20), (0,0,1.40), 'spine')
    bone('neck', (0,0,1.40), (0,0,1.54), 'chest')
    bone('head', (0,0,1.54), (0,0,1.84), 'neck')
    bone('jaw', (0,-.025,1.665), (0,-.09,1.60), 'head')
    bone('hair', (0,.055,1.81), (0,.075,1.53), 'head')
    bone('hair_tip', (0,.075,1.53), (0,.08,1.25), 'hair')
    for s, side in [(1,'L'),(-1,'R')]:
        bone('eye.'+side, (s*.043,-.060,1.728), (s*.043,-.12,1.728), 'head')
        bone('clavicle.'+side, (s*.035,0,1.38), (s*.20,0,1.37), 'chest')
        bone('upper_arm.'+side, (s*.20,0,1.37), (s*.40,0,1.16), 'clavicle.'+side)
        bone('forearm.'+side, (s*.40,0,1.16), (s*.54,0,.99), 'upper_arm.'+side)
        bone('hand.'+side, (s*.54,0,.99), (s*.585,-.002,.935), 'forearm.'+side)
        for finger in range(5):
            start = Vector((s*(.56 if finger == 0 else .58), -.045 if finger == 0 else -.027+(finger-1)*.018, .965 if finger == 0 else .937))
            direction = Vector((s*.48,-.42 if finger == 0 else 0,-.78)).normalized()
            length = [.054,.071,.079,.073,.058][finger]
            for j in range(3):
                parent = 'hand.'+side if j == 0 else f'finger{finger}.{j-1}.{side}'
                bone(f'finger{finger}.{j}.{side}', start+direction*(j/3)*length,
                     start+direction*((j+1)/3)*length, parent)
        bone('thigh.'+side, (s*.088,0,.90), (s*.095,-.018,.50), 'pelvis')
        bone('shin.'+side, (s*.095,-.018,.50), (s*.095,.012,.12), 'thigh.'+side)
        bone('foot.'+side, (s*.095,.012,.12), (s*.095,-.12,.055), 'shin.'+side)
        bone('toe.'+side, (s*.095,-.12,.055), (s*.095,-.20,.045), 'foot.'+side)
        bone('robe.'+side, (s*.11,0,1.02), (s*.14,0,.60), 'pelvis')
        bone('robe_tip.'+side, (s*.14,0,.60), (s*.17,0,.35), 'robe.'+side)
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    rig['单位'] = '米'
    rig['正面'] = '负Y轴'
    rig['绑定方式'] = '显式分配归一化权重'
    return rig


def torso_weight(z):
    if z < 1.03:
        return {'pelvis':1}
    if z < 1.20:
        return blend_weights('spine','chest',(z-1.03)/.17)
    return {'chest':1}


def make_body(c, rig, mats):
    rows = [(.86,.13,.09),(.91,.15,.105),(.98,.128,.09),(1.05,.118,.08),
            (1.13,.145,.095),(1.23,.185,.105),(1.32,.207,.10),
            (1.38,.208,.085),(1.425,.14,.07),(1.46,.058,.052),(1.54,.054,.05),(1.60,.053,.049)]
    vertical_profile('身体_躯干', [(z,rx,ry,0,0) for z,rx,ry in rows], mats['skin'], c, rig,
                     lambda j,a: {'neck':1} if rows[j][0]>1.44 else torso_weight(rows[j][0]), 32)
    for s, side in [(1,'L'),(-1,'R')]:
        leg_z = [.12,.23,.38,.46,.50,.54,.65,.79,.89]
        leg_radius = [.038,.05,.057,.047,.048,.055,.075,.085,.077]
        vertical_profile('身体_腿.'+side, [(z,r,r*.88,s*.095, .012 if z<.3 else -.012) for z,r in zip(leg_z,leg_radius)],
                         mats['skin'], c, rig,
                         lambda j,a: blend_weights('shin.'+side,'thigh.'+side,max(0,min(1,(leg_z[j]-.44)/.13))),24)
        shoulder, elbow, wrist = [Vector(v) for v in [(s*.20,0,1.37),(s*.40,0,1.16),(s*.54,0,.99)]]
        points = [shoulder.lerp(elbow,j/4) if j<=4 else elbow.lerp(wrist,(j-4)/4) for j in range(9)]
        tube('身体_手臂.'+side,points,[.074,.073,.064,.052,.044,.053,.047,.037,.031],mats['skin'],c,rig,
             lambda j,a: blend_weights('upper_arm.'+side,'forearm.'+side,max(0,min(1,(j/8-.4)/.25))),24)
        ellipsoid('身体_手掌.'+side,(s*.566,-.002,.957),(.037,.039,.045),mats['skin'],c,rig,'hand.'+side)
        for finger in range(5):
            chain = [rig.data.bones[f'finger{finger}.{j}.{side}'] for j in range(3)]
            centers = [chain[0].head_local] + [b.tail_local for b in chain]
            tube(f'身体_手指{finger}.{side}', centers, [.011,.010,.008,.004], mats['skin'],c,rig,
                 lambda j,a,f=finger,si=side: {f'finger{f}.{min(j,2)}.{si}':1},12)


def make_face(c, rig, mats, kind):
    surface = Surface()
    n, m = 56, 32
    for j in range(m+1):
        phi = .003 + (math.pi-.006)*j/m
        z = 1.71 - .15*math.cos(phi)
        jaw = .80 + .20 * min(1, max(0,(z-1.59)/.12))
        for i in range(n):
            theta = math.tau*i/n
            face_width={'hero':.98,'messenger':1.06,'astronomer':.94,'monk':1.10}[kind]
            x = .108 * math.sin(phi)*math.cos(theta)*jaw*face_width
            y = .090 * math.sin(phi)*math.sin(theta)
            front = max(0,-math.sin(theta))**10
            nose = .021*math.exp(-(x/.017)**2-((z-1.74)/.045)**2)
            nose += .035*math.exp(-(x/.018)**2-((z-1.695)/.015)**2)
            cheeks = .009*math.exp(-((abs(x)-.059)/.025)**2-((z-1.69)/.028)**2)
            socket = .010*math.exp(-((abs(x)-.044)/.023)**2-((z-1.728)/.017)**2)
            mouth = .004*math.exp(-(x/.035)**2-((z-1.650)/.009)**2)
            y -= front*(nose+cheeks-socket-mouth)
            surface.vertex((x,y,z),blend_weights('jaw','head',max(0,min(1,(z-1.59)/.085))),(i/n,j/m))
    surface.faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m) for i in range(n)]
    surface.faces += [tuple(reversed(range(n))),tuple(m*n+i for i in range(n))]
    surface.build('头部_鼻梁眼窝颧骨',c,mats['skin'],rig)
    for s,side in [(1,'L'),(-1,'R')]:
        ellipsoid('耳廓.'+side,(s*.103,0,1.702),(.017,.012,.029),mats['skin'],c,rig,'head')
        ellipsoid('耳甲腔.'+side,(s*.114,-.008,1.703),(.004,.005,.016),mats['lips'],c,rig,'head')
        ellipsoid('眼白.'+side,(s*.043,-.080,1.728),(.017,.012,.0058),mats['sclera'],c,rig,'eye.'+side,32)
        ellipsoid('虹膜.'+side,(s*.043,-.092,1.728),(.0048,.0015,.0048),mats['iris'],c,rig,'eye.'+side)
        for upper in [True,False]:
            points=[(s*.043+.017*math.cos(t),-.092,1.728+(.0055 if upper else -.0045)*math.sin(t)) for t in [k*math.pi/12 for k in range(13)]]
            tube('眼睑.'+side+str(upper),points,[.0024 if upper else .0015]*13,mats['skin'],c,rig,lambda j,a:{'head':1},8)
        tube('眉毛.'+side,[(s*.024,-.083,1.750),(s*.038,-.090,1.756),
                           (s*.055,-.087,1.755),(s*.067,-.079,1.750)],
             [.001,.0028,.0023,.0008],mats['hair'],c,rig,lambda j,a:{'head':1},8)
        ellipsoid('鼻翼.'+side,(s*.014,-.105,1.687),(.008,.007,.0045),mats['skin'],c,rig,'head',20,10)
        ellipsoid('鼻孔.'+side,(s*.012,-.111,1.683),(.003,.001,.0018),mats['lips'],c,rig,'head',16,8)
    for upper in [True,False]:
        points = [(x,-.091- .006*(1-abs(x)/.028),1.650+(.002 if upper else -.002)*(1-abs(x)/.028)) for x in [-.028,-.02,-.008,0,.008,.02,.028]]
        tube('上唇' if upper else '下唇',points,[.001,.0018,.0022,.0015,.0022,.0018,.001],mats['lips'],c,rig,lambda j,a:{('head' if upper else 'jaw'):1},8)
    if kind=='monk':
        for dx,dz in [(-.012,0),(0,0),(.012,0),(-.006,.012),(.006,.012),(0,.024)]:
            ellipsoid('戒疤',(dx,-.066,1.801+dz),(.003,.002,.003),mats['lips'],c,rig,'head',12,8)


def make_hair(c,rig,mats,kind):
    if kind=='monk':
        return
    surface=Surface()
    n,m=48,16
    for j in range(m+1):
        for i in range(n):
            theta=math.tau*i/n
            maxphi=1.20+.50*(1+math.sin(theta))
            phi=.004+maxphi*j/m
            surface.vertex((.112*math.sin(phi)*math.cos(theta),.096*math.sin(phi)*math.sin(theta)+.004,
                            1.71+.16*math.cos(phi)),{'head':1},(i/n,j/m))
    surface.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    surface.build('发冠_发际曲面',c,mats['hair'],rig)
    ellipsoid('束发髻',(0,.028,1.884),(.051,.042,.059),mats['hair'],c,rig,'head')
    tube('玉冠环',[(.05*math.cos(t),.028+.04*math.sin(t),1.879) for t in [j*math.tau/32 for j in range(33)]],
         [.007]*33,mats['gold'],c,rig,lambda j,a:{'head':1},10)
    tube('玉簪',[(-.087,.028,1.886),(.088,.028,1.886)],[.005,.005],mats['jade'],c,rig,lambda j,a:{'head':1},10)
    tail=[(0,.082,1.82),(0,.11,1.72),(0,.105,1.58),(0,.095,1.43),(.025,.08,1.29)]
    tube('长发束',tail,[.039,.041,.036,.025,.004],mats['hair'],c,rig,
         lambda j,a: blend_weights('hair','hair_tip',max(0,min(1,(j-1)/2))),24)
    for s in [-1,1]:
        ribbon('鬓发',[(s*.077,-.067,1.79),(s*.092,-.076,1.72),(s*.093,-.065,1.60),(s*.09,-.02,1.52)],
               [.025,.022,.015,.002],mats['hair'],c,rig,lambda j:{'head':1})
    for i in range(9):
        x=(i-4)*.009
        tube('发束刻线',[(x,.117,1.78),(x,.143,1.65),(x,.13,1.51),(x+.012,.109,1.36)],
             [.0011]*4,mats['blue_cloth'],c,rig,
             lambda j,a: blend_weights('hair','hair_tip',j/3),6)


def make_clothes(c,rig,mats,kind):
    main={'hero':'jade_cloth','messenger':'ivory','astronomer':'violet','monk':'saffron'}[kind]
    second='blue_cloth' if kind!='monk' else 'ivory'
    rows=[(.88,.154,.112),(1.00,.139,.095),(1.08,.134,.095),(1.20,.18,.111),
          (1.32,.224,.113),(1.40,.21,.092),(1.435,.13,.073)]
    vertical_profile('内衫_立体裁片',[(z,x,y,0,-.002) for z,x,y in rows],mats[second],c,rig,
                     lambda j,a:torso_weight(rows[j][0]),40)
    mantle=[(1.30,.275,.14,0,0),(1.37,.285,.135,0,0),(1.43,.275,.12,0,0),(1.465,.063,.058,0,0)]
    vertical_profile('披肩_肩颈连接',mantle,mats[main],c,rig,lambda j,a:{'chest':1},48)
    tube('披肩压边',[(.276*math.cos(t),.142*math.sin(t),1.301) for t in [j*math.tau/48 for j in range(49)]],
         [.0024]*49,mats['gold'],c,rig,lambda j,a:{'chest':1},8)
    for s,side in [(1,'L'),(-1,'R')]:
        skirt=[(1.045,.145,.104,0,0),(.96,.173,.124,0,0),(.82,.185,.145,0,0),
               (.65,.20,.16,0,0),(.48,.23,.18,0,0),(.36,.247,.18,0,0)]
        start,end=(-math.pi/2+.08,math.pi/2-.08) if s==1 else (math.pi/2+.08,3*math.pi/2-.08)
        def skirt_weights(j,a,side=side):
            if j==0:
                return {'pelvis':1}
            return blend_weights('robe.'+side,'robe_tip.'+side,max(0,min(1,(j-2)/3)))
        vertical_profile('外袍_开衩裙片.'+side,skirt,mats[main],c,rig,skirt_weights,32,start,end)
        for theta in [start,end]:
            tube('袍边金线.'+side,[(rx*math.cos(theta),ry*math.sin(theta)-.002,z) for z,rx,ry,x,y in skirt],
                 [.0035]*6,mats['gold'],c,rig,lambda j,a:skirt_weights(j,0),8)
        for k in range(5):
            angle=start+(end-start)*(k+1)/6
            tube('袍褶.'+side,[(rx*math.cos(angle)*1.008,ry*math.sin(angle)*1.008,z) for z,rx,ry,x,y in skirt],
                 [.002]*6,mats[second],c,rig,lambda j,a:skirt_weights(j,0),6)
        shoulder,elbow,endp=[Vector(v) for v in [(s*.17,0,1.365),(s*.40,0,1.16),(s*.486,0,1.055)]]
        points=[shoulder.lerp(elbow,j/4) if j<=4 else elbow.lerp(endp,(j-4)/3) for j in range(8)]
        tube('宽袖.'+side,points,[.087,.096,.097,.092,.095,.105,.111,.107],mats[main],c,rig,
             lambda j,a:blend_weights('upper_arm.'+side,'forearm.'+side,max(0,min(1,(j-2)/3))),32)
        tube('袖口织锦.'+side,[points[-2].lerp(points[-1],.60),points[-1]],[.114,.111],mats['gold'],c,rig,
             lambda j,a:{'forearm.'+side:1},32)
        bootrows=[(.035,.059,.13,s*.095,-.065),(.065,.060,.14,s*.095,-.065),(.105,.051,.095,s*.095,-.025),
                  (.16,.045,.043,s*.095,.008),(.27,.055,.051,s*.095,.005),(.36,.063,.054,s*.095,-.003)]
        vertical_profile('云履.'+side,bootrows,mats['leather'],c,rig,
                         lambda j,a:{('foot.'+side if j<3 else 'shin.'+side):1},32)
        vertical_profile('靴口织边.'+side,[(.345,.064,.055,s*.095,-.003),(.363,.064,.055,s*.095,-.003)],mats['gold'],c,rig,
                         lambda j,a:{'shin.'+side:1},32)
        trouser_z=[.32,.39,.46,.50,.54,.65,.79,.91]
        trouser_r=[.065,.067,.057,.058,.065,.086,.097,.090]
        vertical_profile('贴身裤.'+side,[(z,r,r*.90,s*.095,-.012) for z,r in zip(trouser_z,trouser_r)],
                         mats[second],c,rig,
                         lambda j,a:blend_weights('shin.'+side,'thigh.'+side,max(0,min(1,(trouser_z[j]-.44)/.13))),24)
    vertical_profile('束腰织带',[(1.005,.153,.111,0,0),(1.065,.148,.109,0,0)],mats['leather'],c,rig,
                     lambda j,a:{'pelvis':1},48)
    for z in [1.009,1.060]:
        tube('腰带金边',[(.153*math.cos(t),.112*math.sin(t),z) for t in [j*math.tau/48 for j in range(49)]],
             [.0028]*49,mats['gold'],c,rig,lambda j,a:{'pelvis':1},8)
    ribbon('右交领',[(.13,-.088,1.426),(.080,-.122,1.34),(.008,-.125,1.23),(-.070,-.111,1.105)],
           [.068,.074,.068,.044],mats['ivory'],c,rig,lambda j:torso_weight([1.426,1.34,1.23,1.105][j]))
    ribbon('交领压边',[(.148,-.092,1.426),(.108,-.128,1.34),(.035,-.130,1.23),(-.052,-.116,1.105)],
           [.011]*4,mats['gold'],c,rig,lambda j:torso_weight([1.426,1.34,1.23,1.105][j]))
    ribbon('前襟',[(0,-.119,1.01),(0,-.141,.84),(0,-.166,.62),(0,-.188,.39)],
           [.075,.075,.065,.055],mats[second],c,rig,lambda j:{'pelvis':1} if j==0 else {'robe.L':.5,'robe.R':.5})
    ellipsoid('腰间玉扣',(0,-.124,1.035),(.030,.011,.028),mats['jade'],c,rig,'pelvis')
    tube('玉佩系绳',[(.105,-.08,1.025),(.13,-.10,.91),(.12,-.135,.82)],[.003]*3,mats['gold'],c,rig,
         lambda j,a:{'pelvis':1},10)
    ellipsoid('随身玉佩',(.12,-.14,.80),(.024,.007,.034),mats['jade'],c,rig,'pelvis')
    for x in [.11,.118,.126,.134]:
        tube('玉佩流苏',[(x,-.14,.77),(x,-.14,.70)],[.0017,.0012],mats['gold'],c,rig,lambda j,a:{'pelvis':1},6)
    if kind=='monk':
        for j in range(28):
            theta=math.tau*j/28
            ellipsoid('菩提念珠',(.16*math.cos(theta),.10*math.sin(theta)-.012,1.31-.08*max(0,-math.sin(theta))),
                      (.012,.012,.012),mats['wood'],c,rig,'chest',12,8)
    if kind=='messenger':
        ribbon('信使斜挎带',[(-.16,-.10,1.37),(-.05,-.135,1.23),(.06,-.135,1.08),(.16,-.12,.97)],
               [.032]*4,mats['leather'],c,rig,lambda j:torso_weight([1.37,1.23,1.08,.97][j]))
        box('信使皮囊',(.18,-.02,.97),(.13,.09,.16),mats['wood_light'],c,.02,rig,'pelvis')
        box('皮囊翻盖',(.18,-.073,1.005),(.13,.01,.09),mats['leather'],c,.008,rig,'pelvis')
    if kind=='astronomer':
        for z in [1.16,1.23,1.30]:
            for x in [-.12,.12]:
                ellipsoid('星纹铜钉',(x,-.11,z),(.005,.003,.005),mats['gold'],c,rig,'chest',12,8)


def sword(c,rig,mats):
    surface=Surface()
    for z,width in [(0,.012),(.05,.019),(.68,.022),(.78,0)]:
        for x,y in [(-width,0),(0,-.004),(width,0),(0,.004)]:
            surface.vertex((x-.19,y+.125,z+.85),{'chest':1},(x,z))
    surface.faces=[(j*4+i,j*4+(i+1)%4,(j+1)*4+(i+1)%4,(j+1)*4+i) for j in range(3) for i in range(4)]
    surface.build('青云剑刃',c,mats['gold'],rig,smooth=False)
    box('剑格',(-.19,.125,.88),(.14,.025,.024),mats['bronze'],c,.008,rig,'chest')
    tube('缠绳剑柄',[(-.19,.125,.70),(-.19,.125,.87)],[.015,.015],mats['leather'],c,rig,lambda j,a:{'chest':1},16)
    for z in [.72+i*.013 for i in range(11)]:
        tube('剑柄绕线',[(-.19+.016*math.cos(t),.125+.016*math.sin(t),z) for t in [j*math.tau/12 for j in range(13)]],
             [.002]*13,mats['gold'],c,rig,lambda j,a:{'chest':1},6)


def make_character(key,label,kind,mats,parent):
    c=collection(key,parent)
    c['名称']=label
    c['类型']='带骨骼角色'
    c['状态']='待可视验收'
    rig=make_rig(key,c)
    make_body(c,rig,mats)
    make_face(c,rig,mats,kind)
    make_hair(c,rig,mats,kind)
    make_clothes(c,rig,mats,kind)
    if kind=='hero':
        sword(c,rig,mats)
    return c,rig
