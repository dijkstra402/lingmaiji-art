"""按神将的额骨、眉间和鼻翼位置设计肤纹，位移以毫米计。"""
import numpy as np


def relief(x,z):
    height=np.zeros(np.broadcast_shapes(x.shape,z.shape),dtype=np.float32)
    for center,span,depth,phase in [(1.7378,.046,.19,.35),(1.7478,.039,.12,1.3)]:
        axis=center+.0025*np.sin(np.pi*x/span)**2+.00065*np.sin(98*x+phase)
        d=(z-axis)/.00105
        fade=np.maximum(0,1-(x/span)**2)**2*(.72+.28*np.cos(92*x+phase)**2)
        height+=depth*fade*(.23*np.exp(-((d-1.55)/1.4)**2)-np.exp(-d*d))

    for side in [-1,1]:
        # 眉间纹起于眉头内侧，向额肌展开。左右长度与转折略有不同。
        t=np.clip((z-1.712)/(.024+.0015*side),0,1)
        axis=.0045+.0038*t+.0025*t*t+.00045*side
        d=(side*x-axis)/.00135
        height+=.23*np.maximum(0,np.sin(np.pi*t))**1.5*(.22*np.exp(-((d-1.2)/1.6)**2)-np.exp(-d*d))

        # 鼻唇沟从鼻翼外缘向口角绕行，颊侧隆起较宽，靠近唇红之前收束。
        t=np.clip((1.6545-z)/(.046+.0015*side),0,1)
        axis=.0166+.0195*(1-(1-t)**1.75)+.0006*side*np.sin(np.pi*t)
        d=(side*x-axis)/(.0014+.0012*t)
        height+=.42*np.maximum(0,np.sin(np.pi*t))**1.3*(.30*np.exp(-((d-1.35)/1.9)**2)-np.exp(-d*d))
    return height


def tint_exposed_skin(body):
    mesh=body.data
    coords=np.empty(len(mesh.vertices)*3,dtype=np.float32)
    mesh.vertices.foreach_get('co',coords)
    x,y,z=coords.reshape(-1,3).T
    front=np.clip((-.102-y)/.030,0,1)
    cheek=np.exp(-((abs(x)-.049)/.022)**2-((z-1.670)/.018)**2)
    forehead=np.exp(-(x/.039)**2-((z-1.742)/.014)**2)
    wing=np.exp(-((abs(x)-.018)/.006)**2-((z-1.651)/.008)**2)
    eye=np.sqrt(((abs(x)-.033)/.024)**2+((z-1.700)/.013)**2)
    lip=np.sqrt((x/.030)**2+((z-1.621)/.014)**2)
    fade=np.clip((np.minimum(eye,lip)-1)/.35,0,1)
    wear=(front*front*(3-2*front)*fade*fade*(3-2*fade)*(.84*cheek+.42*forehead+.6*wing))
    across=np.minimum(abs(x)/.034,1.35)
    moustache=np.exp(-((abs(x)-.017)/.017)**4-((z-1.6368-.0023*np.sin(np.pi*across)+.0085*across**1.65)/.0047)**2)
    chin=np.exp(-(x/.028)**4-((z-1.593-.005*np.exp(-(x/.012)**2))/.0085)**2)
    shade=(moustache+chin)*front*fade*fade*(3-2*fade)
    pigment=mesh.color_attributes['面部艺术色']
    colors=np.empty(len(pigment.data)*4,dtype=np.float32)
    pigment.data.foreach_get('color',colors)
    indices=np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',indices)
    colors.reshape(-1,4)[:,:3]*=1-wear[indices,None]*np.array([.015,.066,.084],dtype=np.float32)
    colors.reshape(-1,4)[:,:3]*=1-shade[indices,None]*np.array([.105,.076,.054],dtype=np.float32)
    pigment.data.foreach_set('color',colors)
