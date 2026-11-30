"""青云境和竹海共用的建筑构件、实面植被与器物。"""
import math
import random

from geometry import Surface, box, collection, ellipsoid, tube, vertical_profile


def beam(name,a,b,width,mats,c,material='wood'):
    return tube(name,[a,b],[width,width],mats[material],c,segments=12)


def stone(name,c,mats,size=(1.4,1.0,1.1),center=(0,0,0),seed=1):
    rng=random.Random(seed)
    surface=Surface()
    n,m=18,10
    phases=[rng.uniform(0,math.tau) for _ in range(4)]
    for j in range(m+1):
        phi=.01+(math.pi-.02)*j/m
        for i in range(n):
            a=math.tau*i/n
            noise=1+.13*math.sin(a*3+phases[0])*math.sin(phi*2+phases[1])+.07*math.cos(a*7+phi*5+phases[2])
            x=size[0]*.5*math.sin(phi)*math.cos(a)*noise
            y=size[1]*.5*math.sin(phi)*math.sin(a)*noise
            z=max(0,size[2]*(.48-.52*math.cos(phi))*noise)
            surface.vertex((x+center[0],y+center[1],z+center[2]),{},(i/n,j/m))
    surface.faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m) for i in range(n)]
    surface.faces += [tuple(reversed(range(n))),tuple(m*n+i for i in range(n))]
    obj=surface.build(name,c,mats['stone'])
    obj.data.materials.append(mats['moss'])
    for polygon in obj.data.polygons:
        if polygon.center.z>center[2]+size[2]*.65 and polygon.normal.z>.25:
            polygon.material_index=1
    return obj


def roof(c,mats,z=2.8,width=3.8,depth=3.1):
    def height(x,y):
        t=abs(x)/(width/2)
        return z+.85*(1-t)**1.15+.18*t**6+.10*(abs(y)/(depth/2))**5*t**3
    surface=Surface()
    nx,ny=24,20
    for j in range(ny+1):
        y=-depth/2+depth*j/ny
        for i in range(nx+1):
            x=-width/2+width*i/nx
            surface.vertex((x,y,height(x,y)),{},(i/nx,j/ny))
    surface.faces=[(j*(nx+1)+i,j*(nx+1)+i+1,(j+1)*(nx+1)+i+1,(j+1)*(nx+1)+i) for j in range(ny) for i in range(nx)]
    obj=surface.build('歇山瓦面',c,mats['roof'])
    mod=obj.modifiers.new('瓦面厚度','SOLIDIFY')
    mod.thickness=.055
    for j in range(ny+1):
        y=-depth/2+depth*j/ny
        for side in [-1,1]:
            points=[(side*width/2*k/12,y,height(side*width/2*k/12,y)+.025) for k in range(13)]
            tube('筒瓦垄',points,[.033]*13,mats['roof'],c,segments=8)
    for y in [-depth/2,depth/2]:
        pts=[(-width/2+width*k/24,y,height(-width/2+width*k/24,y)-.025) for k in range(25)]
        tube('翘檐封边',pts,[.055]*25,mats['wood'],c,segments=10)
    tube('正脊',[(0,-depth/2-.06,z+.91),(0,0,z+.91),(0,depth/2+.06,z+.91)],[.060]*3,mats['stone_light'],c,segments=12)
    for side in [-1,1]:
        tube('鸱吻卷尾',[(0,side*(depth/2-.12),z+.90),(0,side*(depth/2+.07),z+1.01),
                         (0,side*(depth/2+.12),z+1.17),(0,side*(depth/2+.02),z+1.21)],
             [.075,.056,.034,.01],mats['stone_light'],c,segments=12)


def pillar(c,mats,x,y,z=0,height=2.8):
    vertical_profile('覆盆柱础',[(z,.22,.22,x,y),(z+.08,.24,.24,x,y),(z+.16,.18,.18,x,y),(z+.21,.14,.14,x,y)],mats['stone_light'],c,segments=24)
    beam('木柱',(x,y,z+.2),(x,y,z+height),.105,mats,c)
    for dz in [height-.25,height-.08]:
        box('斗拱横栱',(x,y,z+dz),(.48,.19,.10),mats['wood'],c,.022)
        box('斗拱纵栱',(x,y,z+dz+.075),(.19,.42,.08),mats['wood'],c,.022)


def leaf(surface,start,end,width):
    sx,sy,sz=start
    dx,dy,dz=[b-a for a,b in zip(start,end)]
    length=math.hypot(dx,dy)
    ux,uy=(-dy/length,dx/length) if length else (1,0)
    base=len(surface.vertices)
    for j in range(7):
        t=j/6
        spread=width*math.sin(math.pi*t)**.8/2+.0001
        for k in [-1,0,1]:
            surface.vertex((sx+dx*t+k*ux*spread,sy+dy*t+k*uy*spread,
                            sz+dz*t+.035*math.sin(math.pi*t)+(.008 if k==0 else 0)),{},((k+1)/2,t))
    surface.faces.extend((base+j*3+k,base+j*3+k+1,base+(j+1)*3+k+1,base+(j+1)*3+k) for j in range(6) for k in range(2))


def bamboo(c,mats,seed,stems=5,height=3.2):
    rng=random.Random(seed)
    foliage=Surface()
    for index in range(stems):
        x,y=rng.uniform(-.48,.48),rng.uniform(-.38,.38)
        h=height*rng.uniform(.75,1.1)
        leanx,leany=rng.uniform(-.28,.28),rng.uniform(-.25,.25)
        count=int(h/.30)
        points=[(x+leanx*j/count,y+leany*j/count,h*j/count) for j in range(count+1)]
        tube('竹竿',points,[.035*(1-.45*j/count) for j in range(count+1)],mats['bamboo'],c,segments=12)
        for j in range(1,count):
            px,py,pz=points[j]
            r=.036*(1-.45*j/count)
            vertical_profile('竹节',[(pz-.008,r*1.2,r*1.2,px,py),(pz+.008,r*1.2,r*1.2,px,py)],mats['bamboo_joint'],c,segments=12)
            if j<count//3:
                continue
            angle=rng.uniform(0,math.tau)
            end=(px+math.cos(angle)*.58,py+math.sin(angle)*.58,pz+.25)
            beam('竹枝',(px,py,pz),end,.007,mats,c,'bamboo')
            for k in range(7):
                t=.25+k*.10
                start=(px+(end[0]-px)*t,py+(end[1]-py)*t,pz+(end[2]-pz)*t)
                a=angle+(-1 if k%2 else 1)*.75
                leaf(foliage,start,(start[0]+math.cos(a)*.29,start[1]+math.sin(a)*.29,start[2]-.07),.045)
    foliage.build('竹叶_实面叶片',c,mats['leaf'])


def broad_tree(c,mats):
    tube('树干',[(0,0,0),(.05,0,.8),(-.03,0,1.6),(.12,0,2.4)],[.16,.13,.08,.025],mats['wood'],c,segments=16)
    foliage=Surface()
    rng=random.Random(20)
    for j in range(9):
        a=j*2.4
        start=(0,0,1.1+j*.13)
        end=(math.cos(a)*.95,math.sin(a)*.95,2.15+j*.08)
        tube('树枝',[start,end],[.055,.008],mats['wood'],c,segments=10)
        for k in range(55):
            x=end[0]+rng.uniform(-.45,.45)
            y=end[1]+rng.uniform(-.45,.45)
            z=end[2]+rng.uniform(-.1,.4)
            angle=rng.uniform(0,math.tau)
            leaf(foliage,(x,y,z),(x+math.cos(angle)*.24,y+math.sin(angle)*.24,z+.04),.115)
    foliage.build('树冠_实面叶片',c,mats['leaf_light'])


def build_environment(parent,mats):
    entries={}
    def asset(key,label):
        c=collection(key,parent)
        c['名称']=label
        c['类型']='场景模块'
        c['状态']='待可视验收'
        entries[label]=c
        return c
    c=asset('SM_Wall','墙体直段')
    box('石墙基座',(0,0,.14),(2.4,.48,.28),mats['stone'],c)
    box('粉墙',(0,0,1.12),(2.35,.27,1.70),mats['plaster'],c)
    box('墙檐',(0,0,2.01),(2.48,.44,.10),mats['roof'],c)
    for x in [-1.12,1.12]:
        box('压边木柱',(x,0,1.12),(.10,.32,1.76),mats['wood'],c)
    c=asset('SM_WallCorner','墙角')
    box('墙角柱',(0,0,1.15),(.42,.42,2.30),mats['stone_light'],c,.05)
    box('柱头压石',(0,0,2.35),(.55,.55,.14),mats['roof'],c,.04)
    c=asset('SM_Beam','柱梁')
    pillar(c,mats,0,0)
    box('横梁',(0,0,2.73),(2.8,.19,.23),mats['wood'],c,.02)
    c=asset('SM_Roof','屋顶')
    roof(c,mats,0)
    c=asset('SM_Platform','台基')
    for z,sz in [(.08,(3.6,3.2,.16)),(.24,(3.4,3.0,.18)),(.36,(3.6,3.2,.07))]:
        box('须弥石台',(0,0,z),sz,mats['stone_light'],c,.025)
    for x in [-1.3,-.65,0,.65,1.3]:
        box('台侧凹槽',(x,-1.51,.24),(.43,.015,.09),mats['stone'],c,.005)
    c=asset('SM_Steps','石阶')
    for j in range(5):
        box('踏步',(0,j*.28,.07+j*.14),(2.1,.31,.14),mats['stone_light'],c,.02)
    for x in [-1.16,1.16]:
        beam('扶石',(x,-.1,.16),(x,1.4,.93),.09,mats,c,'stone')
    c=asset('SM_Gate','山门')
    for x in [-1.3,1.3]:
        pillar(c,mats,x,0,height=2.85)
    box('山门匾额',(0,-.035,2.52),(1.65,.15,.40),mats['wood'],c,.03)
    for z in [2.34,2.70]:
        box('匾额铜边',(0,-.122,z),(1.61,.015,.02),mats['gold'],c,.002)
    roof(c,mats,2.8,3.8,1.5)
    c=asset('SM_Pavilion','亭子')
    box('亭台',(0,0,.12),(3.0,3.0,.24),mats['stone_light'],c,.03)
    for x in [-1.15,1.15]:
        for y in [-1.15,1.15]:
            pillar(c,mats,x,y,.24,2.6)
    for y in [-1.15,1.15]:
        box('亭上横梁',(0,y,2.75),(2.65,.22,.18),mats['wood'],c)
    for x in [-1.15,1.15]:
        box('亭边坐凳',(x,0,.70),(.35,2.3,.13),mats['wood'],c,.015)
    roof(c,mats,2.82,3.65,3.65)
    for key,label,size,seed in [('SM_RockLarge','大岩石',(2,1.4,1.6),1),('SM_RockMedium','中岩石',(1.1,.8,.8),2),('SM_RockSmall','小岩石',(.55,.40,.35),3)]:
        c=asset(key,label)
        stone(label,c,mats,size,seed=seed)
    c=asset('SM_Cliff','崖壁')
    for j in range(5):
        stone('崖壁岩层',c,mats,(1.4,1,2.6+(j%2)*.5),(j*.72-1.44,0,0),10+j)
    c=asset('SM_Bank','河岸')
    for j in range(7):
        stone('岸边叠石',c,mats,(.75,.65,.35),(j*.48-1.44,.1*math.sin(j),-.06),30+j)
    c=asset('SM_Cave','洞口')
    for j in range(11):
        a=math.pi*j/10
        stone('洞口拱石',c,mats,(.78,.85,.75),(1.3*math.cos(a),0,1.35*math.sin(a)),50+j)
    for key,label,seed,num,height in [('SM_BambooA','竹丛甲',5,5,3.3),('SM_BambooB','竹丛乙',11,3,2.7)]:
        c=asset(key,label)
        bamboo(c,mats,seed,num,height)
    c=asset('SM_Tree','乔木')
    broad_tree(c,mats)
    c=asset('SM_Shrub','灌木')
    foliage=Surface()
    rng=random.Random(60)
    for j in range(75):
        x,y=rng.uniform(-.4,.4),rng.uniform(-.3,.3)
        a=rng.uniform(0,math.tau)
        z=rng.uniform(.05,.4)
        leaf(foliage,(x,y,z),(x+.2*math.cos(a),y+.2*math.sin(a),z+.05),.10)
    foliage.build('灌木叶簇',c,mats['leaf_light'])
    c=asset('SM_Grass','草簇')
    foliage=Surface()
    rng=random.Random(90)
    for j in range(40):
        x,y=rng.uniform(-.2,.2),rng.uniform(-.2,.2)
        leaf(foliage,(x,y,0),(x+rng.uniform(-.15,.15),y+rng.uniform(-.15,.15),rng.uniform(.18,.38)),.028)
    foliage.build('草叶',c,mats['leaf_light'])
    c=asset('SM_Lantern','石灯')
    vertical_profile('石灯台座',[(0,.32,.32,0,0),(.12,.32,.32,0,0),(.18,.23,.23,0,0),(.63,.12,.12,0,0),(.71,.28,.28,0,0)],mats['stone_light'],c,segments=8)
    for x in [-.18,.18]:
        for y in [-.18,.18]:
            box('灯室立柱',(x,y,.89),(.055,.055,.40),mats['stone_light'],c,.007)
    box('灯芯',(0,0,.88),(.10,.10,.18),mats['glow'],c,.02)
    roof(c,mats,1.08,.75,.65)
    c=asset('SM_Crate','木箱')
    for y in [-.30,.30]:
        for j in range(5):
            box('箱面木板',(-.29+j*.145,y,.35),(.135,.045,.64),mats['wood_light'],c,.006)
    for x in [-.33,.33]:
        for j in range(4):
            box('箱侧木板',(x,0,.095+j*.165),(.04,.59,.15),mats['wood'],c,.006)
    for y in [-.32,.32]:
        for z in [.10,.59]:
            box('箱箍',(0,y,z),(.76,.045,.05),mats['bronze'],c,.006)
    c=asset('SM_Barrel','木桶')
    vertical_profile('桶身',[(.02,.25,.25,0,0),(.12,.29,.29,0,0),(.36,.32,.32,0,0),(.62,.29,.29,0,0),(.72,.25,.25,0,0)],mats['wood_light'],c,segments=24)
    for z,r in [(.11,.292),(.35,.324),(.63,.29)]:
        vertical_profile('桶箍',[(z-.018,r,r,0,0),(z+.018,r,r,0,0)],mats['bronze'],c,segments=24)
    for j in range(16):
        a=math.tau*j/16
        tube('桶板接缝',[(r*math.cos(a),r*math.sin(a),z) for z,r in [(.03,.252),(.35,.322),(.71,.252)]],[.003]*3,mats['wood'],c,segments=6)
    c=asset('SM_Altar','供桌')
    box('桌面',(0,0,.92),(1.55,.72,.11),mats['wood'],c,.02)
    for x in [-.59,.59]:
        for y in [-.23,.23]:
            box('桌腿',(x,y,.45),(.085,.085,.90),mats['wood'],c,.01)
    box('牙板',(0,-.28,.76),(1.26,.075,.16),mats['wood_light'],c,.015)
    for x in [-.46,-.23,0,.23,.46]:
        ellipsoid('牙板铜钉',(x,-.325,.77),(.012,.005,.012),mats['bronze'],c,segments=12,rings=8)
    c=asset('SM_Stele','石碑')
    box('碑座',(0,0,.12),(1.0,.65,.24),mats['stone'],c,.05)
    box('碑身',(0,0,.98),(.73,.22,1.58),mats['stone_light'],c,.09)
    for j in range(5):
        for k in range(3):
            box('碑面篆纹',((k-1)*.14,-.119,.68+j*.15),(.052,.008,.085),mats['stone'],c,.005)
    c=asset('SM_WeaponRack','兵器架')
    for x in [-.70,.70]:
        box('架脚',(x,0,.08),(.22,.62,.16),mats['wood'],c,.02)
        box('架柱',(x,0,.80),(.10,.10,1.45),mats['wood'],c,.01)
    for z in [.60,1.25]:
        box('架横档',(0,0,z),(1.65,.13,.11),mats['wood_light'],c,.01)
    for x in [-.45,0,.45]:
        beam('演武长兵',(x,-.09,.12),(x,-.09,1.80),.018,mats,c,'wood_light')
        tube('兵器刃',[(x,-.09,1.72),(x,-.09,1.96)],[.05,.001],mats['bronze'],c,segments=4)
    c=asset('SM_Sign','路牌')
    box('路牌柱',(0,0,.75),(.09,.09,1.50),mats['wood'],c,.015)
    box('路牌板',(0,-.06,1.25),(.80,.055,.23),mats['wood_light'],c,.015)
    surface=Surface()
    for co in [(-.26,-.094,1.23),(.14,-.094,1.23),(.14,-.094,1.19),(.29,-.094,1.25),(.14,-.094,1.31),(.14,-.094,1.27),(-.26,-.094,1.27)]:
        surface.vertex(co,{},(co[0],co[2]))
    surface.faces=[tuple(range(7))]
    surface.build('指路箭纹',c,mats['ivory'],smooth=False)
    return entries
