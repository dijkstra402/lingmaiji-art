"""在 Blender 回读时让眼睑矫正和骨架播放同一段动作。"""
import bpy


def lod_meshes(meshes,fmt,asset='GOD_ZM'):
    # 带形态动画的 GLB 导入后，原节点名属于空物体，实际蒙皮网格保留数据块名。
    named={(obj.data.name if fmt=='glb' else obj.name):obj for obj in meshes if obj.type=='MESH'}
    return [named[asset+'_LOD'+str(level)] for level in range(3)]


def play_action(rig,meshes,label,fmt):
    action=next(a for a in bpy.data.actions if a.name.endswith('_'+label) and a.slots[0].target_id_type=='OBJECT')
    motion=rig.animation_data_create()
    for track in motion.nla_tracks:
        track.mute=True
    motion.action=action
    motion.action_slot=action.slots[0]
    if fmt=='source':
        return action
    for mesh in meshes:
        keys=mesh.data.shape_keys
        if not keys:
            continue
        animations=keys.animation_data
        if fmt=='glb':
            # 原生导入将同一动作里的三个形态通道放入各网格自己的动作槽。
            strip=next(strip for track in animations.nla_tracks for strip in track.strips if strip.action==action)
            for track in animations.nla_tracks:
                track.mute=True
            animations.action=strip.action
            animations.action_slot=strip.action_slot
            continue
        clip=bpy.data.actions[keys.name+'|'+action.name.rsplit('|',1)[-1]]
        animations.action=clip
        animations.action_slot=clip.slots[0]
    return action
