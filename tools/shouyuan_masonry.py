"""错缝关墙、券石、铺道与守渊关题额，单位为米。"""
import math
import random

from geometry import Surface,box,stroke


def solid(surface,front,back):
    n=len(front)
    base=len(surface.vertices)
    for point in [*front,*back]:
        surface.vertex(point,{},(0,0))
    surface.faces.extend([tuple(base+i for i in range(n)),tuple(base+n+i for i in reversed(range(n)))])
    surface.faces.extend((base+i,base+n+i,base+n+(i+1)%n,base+(i+1)%n) for i in range(n))


def stone_mesh(surface,name,group,mat,width):
    obj=surface.build(name,group,mat,smooth=False)
    mesh=obj.data
    uv=mesh.uv_layers.active
    for face in mesh.polygons:
        axis=max(range(3),key=lambda k:abs(face.normal[k]))
        for j in face.loop_indices:
            p=mesh.vertices[mesh.loops[j].vertex_index].co
            uv.data[j].uv=(p[(axis+1)%3]*.79,p[(axis+2)%3]*.79)
    bevel=obj.modifiers.new('手凿石沿','BEVEL')
    bevel.width,bevel.segments=width,2
    normals=obj.modifiers.new('保留石面平整','WEIGHTED_NORMAL')
    normals.keep_sharp=True
    return obj


def archway(group,mats):
    rng=random.Random(1256)
    masonry=[Surface(),Surface(),Surface()]
    stone=mats['stone']
    spring,radius,outer,top=2.12,1.95,2.39,5.00
    def opening(z):
        return outer if z<=spring else math.sqrt(max(0,outer*outer-(z-spring)**2))
    for side in (-1,1):
        for j in range(13):
            lo,hi=j*top/13,(j+1)*top/13-.009
            start=opening(lo)
            edges=[start]
            mark=(math.floor(start/.91)*.91+(.42 if j%2 else 0))
            while mark<5.05:
                if mark-start>.34 and mark<4.74:
                    edges.append(mark)
                mark+=.91+rng.uniform(-.065,.065)
            edges.append(5.05)
            for k,end in enumerate(edges[1:]):
                left=edges[k]+.008
                contour=[(left,lo),(end-.008,lo),(end-.008,hi),(left,hi)]
                if k==0:
                    contour=[(opening(lo)+.008,lo),(end-.008,lo),(end-.008,hi)]
                    contour.extend((opening(hi-(hi-lo)*t/6)+.008,hi-(hi-lo)*t/6) for t in range(6))
                if side<0:
                    contour=[(-x,z) for x,z in reversed(contour)]
                face_y=1.16+rng.uniform(-.018,.018)
                solid(rng.choice(masonry),[(x,face_y,z) for x,z in contour],[(x,3.32,z) for x,z in contour])
        for j in range(6):
            zl,zh=j*spring/6,(j+1)*spring/6-.008
            x0,x1=sorted((side*radius,side*outer))
            poly=[(x0,zl),(x1,zl),(x1,zh),(x0,zh)]
            solid(masonry[1],[(x,.975,z) for x,z in poly],[(x,3.34,z) for x,z in poly])
    for j in range(19):
        a,b=math.pi*j/19+.0018,math.pi*(j+1)/19-.0018
        keystone=j==9
        r=outer+(.11 if keystone else 0)
        angles=[a+(b-a)*k/4 for k in range(5)]
        poly=[(r*math.cos(t),spring+r*math.sin(t)) for t in angles]
        poly.extend((radius*math.cos(t),spring+radius*math.sin(t)) for t in reversed(angles))
        solid(masonry[1 if keystone or j%3 else 2],[(x,.91 if keystone else .97,z) for x,z in poly],[(x,3.34,z) for x,z in poly])
    for side in (-1,1):
        # 翼楼收分台基埋入夯土，腰线承接上面的守望亭。
        for z0,z1,a,b in [(-.58,.34,1.97,1.87),(.34,2.60,1.87,1.68),(2.60,2.82,1.74,1.77),(2.82,2.94,1.78,1.78)]:
            def course(radius,z):
                return [(side*7.66+u*radius,3.86+v*radius*.88,z) for u,v in
                        [(-.84,-1),(.84,-1),(1,-.80),(1,.80),(.84,1),(-.84,1),(-1,.80),(-1,-.80)]]
            solid(masonry[1 if z0>=2.60 else 0],course(b,z1),course(a,z0))
        for j in range(8):
            for k in range(7):
                x=side*(5.05+(k+.5)*.95)
                y=2.18+.12*k
                h=.36
                xl,xr=x-.469,x+.469
                z=j*h-(.30 if j==0 else 0)
                solid(masonry[(j+k)%3],[(xl,y,z),(xr,y,z),(xr,y,(j+1)*h-.008),(xl,y,(j+1)*h-.008)],
                      [(xl,y+1.48,z),(xr,y+1.48,z),(xr,y+1.48,(j+1)*h-.008),(xl,y+1.48,(j+1)*h-.008)])
        for k in range(8):
            box('翼墙雉堞',(side*(5.48+k*.82),3.15+.10*k,3.15),(.57,.58,.58),stone,group,.035)
    for i,s in enumerate(masonry):
        stone_mesh(s,['关体错缝青石','拱券与拱脚石','关体夹铁石'][i],group,[stone,mats['stone_light'],mats['关石暗层']][i],.012)
    for x in [-4.70,4.70]:
        box('城台抱角铜线',(x,1.02,4.72),(.29,.18,.51),mats['bronze'],group,.028)
    box('石城出檐压顶',(0,2.17,5.02),(10.30,2.53,.18),mats['stone_light'],group,.038)
    box('关额玄木背板',(0,.884,4.81),(2.12,.135,.46),mats['青云_老榆木'],group,.026)
    for z in [4.610,5.013]:
        box('题额铜缘',(0,.807,z),(2.08,.027,.018),mats['bronze'],group,.004)
    # 就地刻出三个关名字形，移交的源模型无需随包字体。
    chars=[
        [[(.50,.93),(.56,.85)],[(.16,.76),(.11,.62)],[(.15,.74),(.87,.74),(.81,.61)],[(.12,.53),(.87,.53)],[(.63,.70),(.63,.16),(.53,.12)],[(.28,.44),(.39,.32)]],
        [[(.10,.84),(.20,.74)],[(.07,.61),(.18,.53)],[(.09,.23),(.23,.43)],[(.37,.89),(.36,.46),(.30,.22)],[(.46,.77),(.51,.62)],[(.69,.78),(.62,.61)],[(.43,.55),(.71,.55)],[(.573,.83),(.575,.22)],[(.55,.53),(.42,.34)],[(.59,.52),(.71,.34)],[(.81,.88),(.81,.17)]],
        [[(.26,.89),(.39,.78)],[(.71,.9),(.60,.76)],[(.18,.70),(.81,.70)],[(.11,.52),(.88,.52)],[(.51,.67),(.48,.47),(.40,.33),(.24,.20),(.12,.14)],[(.48,.50),(.62,.33),(.77,.22),(.9,.17)]]]
    outlines=Surface()
    for i,glyph in enumerate(chars):
        for path in glyph:
            stroke(outlines,[((i-1)*.54+(u-.5)*.40,.793,4.619+v*.38) for u,v in path],.014,lambda j:{},8)
    outlines.build('关额_守渊关鎏金刻字',group,mats['gold'])


def causeway(group,mats):
    rng=random.Random(8101)
    paving=[Surface(),Surface(),Surface()]
    # 石道进门后缓缓转向第二道哨门，灰浆在缝底连续承托。
    def shift(y):
        t=min(1,max(0,(y-3.25)/7.3))
        return -2.28*t*t*(3-2*t)
    mortar=Surface()
    for row in range(43):
        y=-11+row*.57
        under=[(-3.19+shift(y),y),(3.19+shift(y),y),(3.19+shift(y+.57),y+.57),(-3.19+shift(y+.57),y+.57)]
        solid(mortar,[(x,yy,-.009) for x,yy in under],[(x,yy,-.21) for x,yy in under])
        cuts=[-3.18]
        mark=-3.18+(.61 if row%2 else 1.14)
        while mark<3.00:
            cuts.append(mark)
            mark+=rng.uniform(1.05,1.24)
        cuts.append(3.18)
        for left,right in zip(cuts,cuts[1:]):
            l,r=left+.006,right-.006
            b,t=y+.006,y+.564
            chip=rng.uniform(.014,.042)
            outline=[(l+chip,b),(r-chip*.8,b),(r,b+chip),(r,t-chip*.7),(r-chip,t),(l+chip,t),(l,t-chip),(l,b+chip)]
            solid(rng.choice(paving),[(x+shift(yy),yy,0) for x,yy in outline],[(x+shift(yy),yy,-.14) for x,yy in outline])
    stone_mesh(mortar,'守关石道_灰缝垫层',group,mats['关石暗层'],.0008)
    for i,s in enumerate(paving):
        stone_mesh(s,'守关石道_'+str(i+1),group,[mats['stone'],mats['关石中层'],mats['关石暖层']][i],.008)
    for side in (-1,1):
        curb=Surface()
        for j in range(20):
            y=-11+j*1.21
            x=side*3.30
            poly=[(x-.11,y),(x+.11,y),(x+.11,y+1.195),(x-.11,y+1.195)]
            solid(curb,[(x+shift(yy),yy,.065) for x,yy in poly],[(x+shift(yy),yy,-.12) for x,yy in poly])
        stone_mesh(curb,'排水缘石',group,mats['stone_light'],.018)

    # 八方镇脉铜嵌条贴地，石道的通行面保持连续。
    inlay=Surface()
    for radius,width in [(1.08,.023),(.97,.010)]:
        for j in range(8):
            a,b=(j/8+.0625)*math.tau,((j+1)/8+.0625)*math.tau
            def point(r,t):
                return (.02+r*math.cos(t),-4.86+r*math.sin(t),.0018)
            poly=[point(radius-width,a),point(radius,a),point(radius,b),point(radius-width,b)]
            solid(inlay,poly,[(x,y,-.006) for x,y,z in poly])
    for side in [-1,1]:
        for i in range(3):
            x,y=.02+side*(.59-.14*i),-4.86+.08*i
            poly=[(x-.036,y-.14),(x+.036,y-.14),(x+.036,y+.14),(x-.036,y+.14)]
            solid(inlay,[(x,y,.0018) for x,y in poly],[(x,y,-.006) for x,y in poly])
    stone_mesh(inlay,'八方镇脉_铺心铜嵌条',group,mats['bronze'],.0012)
