"""沿用青云石料底色，为关前砌石与夯土烘入可平铺的矿物颗粒。"""
import bpy
import numpy as np


def dressed_surface(original,label,seed,earth=False):
    rng=np.random.default_rng(seed)
    size=256
    y,x=np.mgrid[:size,:size]/size
    def grain(freq):
        lattice=rng.uniform(-1,1,(freq,freq))
        fy,fx=y*freq,x*freq
        iy,ix=fy.astype(int),fx.astype(int)
        v,u=fy-iy,fx-ix
        u,v=u*u*(3-2*u),v*v*(3-2*v)
        return (lattice[iy,ix]*(1-u)*(1-v)+lattice[(iy+1)%freq,ix]*(1-u)*v+
                lattice[iy,(ix+1)%freq]*u*(1-v)+lattice[(iy+1)%freq,(ix+1)%freq]*u*v)
    broad,vein,crystals,fine=grain(4),grain(11),grain(43),rng.normal(0,.65,(size,size))
    seam=np.exp(-((vein+.23*broad)/.10)**2)
    texture=.13*broad+.072*vein+.046*crystals+.030*fine-.022*seam
    base=np.array(original.diffuse_color[:3])*(np.array([.54,.58,.60]) if not earth else np.array([.47,.52,.46]))
    material=original.copy()
    material.name=label
    nodes=material.node_tree.nodes
    shader=nodes.get('Principled BSDF')
    height=.17*crystals+.095*fine+.035*seam
    for normal in [False,True]:
        rgba=np.ones((size,size,4),dtype=np.float32)
        if normal:
            vectors=np.stack((np.roll(height,1,axis=1)-np.roll(height,-1,axis=1),
                              np.roll(height,1,axis=0)-np.roll(height,-1,axis=0),np.full_like(height,2.0)),axis=2)
            rgba[:,:,:3]=.5+.5*vectors/np.linalg.norm(vectors,axis=2)[:,:,None]
        if not normal:
            rgba[:,:,:3]=np.clip(base[None,None,:]*(1+texture[:,:,None]),0,1)**(1/2.2)
        image=bpy.data.images.new(label+('_切线法线' if normal else '_石色'),size,size,alpha=False)
        image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
        image.pixels.foreach_set(rgba.ravel())
        image.pack()
        node=nodes.new('ShaderNodeTexImage') if normal else shader.inputs['Base Color'].links[0].from_node
        node.image=image
        if normal:
            norm=nodes.new('ShaderNodeNormalMap')
            norm.inputs['Strength'].default_value=.64
            material.node_tree.links.new(node.outputs['Color'],norm.inputs['Color'])
            material.node_tree.links.new(norm.outputs['Normal'],shader.inputs['Normal'])
    return material
