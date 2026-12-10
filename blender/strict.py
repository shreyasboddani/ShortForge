"""Explicit manifest director using ShortForge's original detailed Blender rig and kit."""
import hashlib
import json
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Euler, Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0,str(Path(__file__).resolve().parent))
from scene import area, box, cone, disk, ellipsoid, label, material, pivot, torus
from journey import rig, colors
from look import character
import kit

AXIS=Matrix(((1.,0.,0.),(0.,0.,1.),(0.,1.,0.)))
ZERO=(0,0,0)


def v(value):
    return AXIS @ Vector(value)


def rotation(value):
    return (AXIS @ Euler(tuple(math.radians(x) for x in value),'XYZ').to_matrix() @ AXIS).to_euler()


def color(s):
    # Hex input is sRGB; Blender material inputs use scene-linear values.
    def linear(c):
        return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
    return tuple(linear(int(s[i:i+2],16)/255.) for i in (1,3,5))


def mix(a,b,t):
    return [x+(y-x)*t for x,y in zip(a,b)]


def ease(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)


def set_pose(node,position,angles):
    node.location=v(position)
    node.rotation_euler=rotation(angles)


def set_parent(node,parent):
    node.parent=parent
    node.matrix_parent_inverse=Matrix.Identity(4)


def hide_tree(node,hidden):
    node.hide_render=hidden
    for child in node.children:
        hide_tree(child,hidden)


def shape(parent,p,assets):
    kind=p['shape']
    pos=v(p['position'])
    dimensions=v(p['size'])
    if kind in ('kit','asset'):
        anchor=pivot(kind,pos,parent)
        anchor.rotation_euler=rotation(p['rotation_degrees'])
        anchor.scale=dimensions
        before=set(bpy.data.objects)
        if kind=='kit':
            builder=kit.BUILDERS[p['kit_id']]
            seed=int.from_bytes(hashlib.blake2s(json.dumps(p,sort_keys=True).encode(),digest_size=4).digest(),'big')
            builder(0,0,p['kit_color'],p['kit_text'],random.Random(seed))
        else:
            bpy.ops.import_scene.gltf(filepath=assets[p['asset_id']]['path'])
        bpy.context.view_layer.update()
        created=set(bpy.data.objects)-before
        if not created:
            raise RuntimeError(f'Empty {kind} geometry: {p}')
        for obj in created:
            if obj.parent not in created:
                old=obj.matrix_world.copy()
                set_parent(obj,anchor)
                obj.matrix_basis=old
        return anchor
    mat=material('Authored surface '+p['color'],color(p['color']),p['metallic'],p['roughness'],p['emission'])
    if kind=='box':
        obj=box('Molded geometry',pos,dimensions,mat,min(.035,min(dimensions)*.12),parent)
    elif kind=='sphere':
        obj=ellipsoid('Rounded geometry',pos,dimensions*.5,mat,parent)
    elif kind=='cylinder':
        obj=disk('Cylinder',pos,.5,1,mat,parent)
        obj.scale=dimensions
    elif kind=='cone':
        obj=cone('Cone',pos,.5,1,mat,parent)
        obj.scale=dimensions
    elif kind=='torus':
        obj=torus('Ring',pos,.375,.125,mat,parent)
        obj.scale=dimensions
    elif kind=='capsule':
        obj=pivot('Capsule',pos,parent)
        r=min(dimensions.x,dimensions.y)*.5
        h=max(0.,dimensions.z-2*r)
        if h>.0001:
            disk('Capsule middle',(0,0,0),r,h,mat,obj)
        for side in (-1,1):
            ellipsoid('Rounded end',(0,0,side*h*.5),(dimensions.x*.5,dimensions.y*.5,r),mat,obj)
    else:
        raise ValueError('Unsupported geometry '+kind)
    obj.rotation_euler=rotation(p['rotation_degrees'])
    return obj


def avatar(spec,appearance,assets):
    m=colors('day')
    m['authored_coat']=material('Authored fabric',color(appearance['shirt']),roughness=.68)
    # Reuse actual legacy geometry, not substitute boxes for the face and joints.
    look=dict(jacket='authored_coat',silhouette=appearance['hair_style'],strict_wardrobe=True,
              body_scale=1.15*appearance['body_scale'],head_scale=appearance['head_scale'],
              skin_rgb=color(appearance['skin']),hair_rgb=color(appearance['hair_color']),
              eye_rgb=color(appearance['eye_color']))
    actor=rig('left',m,0,'coast',look)
    root,torso,head,eyes,pupils,brows,mouth,arms,elbows,hands,legs,feet,knees=actor
    root.name=appearance['name']
    pants=material('Authored trousers',color(appearance['pants']),roughness=.72)
    shoes=material('Authored shoes',color(appearance['shoes']),roughness=.48)
    for o in root.children_recursive:
        if o.type=='MESH':
            if 'trouser leg' in o.name:
                o.data.materials.clear();o.data.materials.append(pants)
            elif 'Laced boot' in o.name:
                o.data.materials.clear();o.data.materials.append(shoes)
    character(actor,m,'coast','left',appearance['hair_style'])
    # The authored head geometry origin is the center of the face.
    face_origin=pivot('Face geometry origin',(0,-.013,.225),head)
    for p in appearance['hair']+appearance['face_details']:
        shape(face_origin,p,assets)
    for p in appearance['accessories']:
        shape(root,p,assets)
    joints={'head':head,'torso':torso}
    for i,side in enumerate(('left','right')):
        joints.update({side+'_arm':arms[i],side+'_elbow':elbows[i],side+'_wrist':hands[i],
                       side+'_leg':legs[i],side+'_knee':knees[i],side+'_ankle':feet[i]})
    return dict(root=root,rig=actor,joints=joints,spec=spec,hands=dict(zip(('left','right'),hands)))


def ik(first,second,target,pole,upper,lower,weight=1.):
    parent=first.parent
    direction=parent.matrix_world.inverted()@target-first.location
    distance=direction.length
    if distance<1e-5:
        return distance
    axis=direction.normalized()
    d=min(upper+lower-.001,max(abs(upper-lower)+.001,distance))
    bend=pole-axis*pole.dot(axis)
    if bend.length<.0001:
        pole=Vector((1,0,0)) if abs(axis.x)<.9 else Vector((0,1,0))
        bend=pole-axis*pole.dot(axis)
    bend.normalize()
    along=(upper*upper-lower*lower+d*d)/(2*d)
    offset=axis*along+bend*math.sqrt(max(0.,upper*upper-along*along))
    q1=offset.normalized().to_track_quat('-Z','Y')
    q2=(q1.inverted()@(axis*d-offset)).normalized().to_track_quat('-Z','Y')
    first.rotation_euler=first.rotation_euler.to_quaternion().slerp(q1,weight).to_euler()
    second.rotation_euler=second.rotation_euler.to_quaternion().slerp(q2,weight).to_euler()
    bpy.context.view_layer.update()
    return abs(distance-d)


def face(actor,cue,frame):
    _,_,head,_,_,brows,mouth,*_=actor['rig']
    expression=actor['spec']['expression']
    h={'surprised':.028,'scared':.024,'happy':.014}.get(expression,.009)
    w={'happy':.068,'smirk':.058,'surprised':.036,'scared':.040}.get(expression,.054)
    if cue and cue[2]:
        w=max(.025,cue[0]*.31);h=max(.006,cue[1]*.32)
    mouth.scale.x=w;mouth.scale.z=h
    for i,brow in enumerate(brows):
        brow.rotation_euler.y=(-1 if i==0 else 1)*({'angry':-.28,'determined':-.16,'sad':.23,'worried':.19}.get(expression,0))
        brow.location.z=.345 if expression in ('surprised','scared') else .325
    for i,corner in enumerate(head.get('mouth_corners',())):
        corner.location.z=.108+(.012 if expression in ('happy','smirk') else -.012 if expression in ('sad','worried') else 0)
        corner.scale=(.020,.014,.012)
    teeth=head.get('teeth')
    if teeth is not None:
        teeth.scale=(1,1,1) if cue and cue[2] and h>.023 else (.001,)*3
    # Short deterministic blinks do not change the chosen expression.
    for lid in head.get('lids_top',()):
        lid.location.z=.256 if frame%113 in (75,76,77) else .292


def camera_mask(cam,fov,aspect):
    # Camera-local opaque strips around a keyhole aperture, independent of lighting.
    d=.20
    hh=math.tan(math.radians(fov)/2)*d
    hw=hh*aspect
    verts=[];faces=[]
    def quad(x0,y0,x1,y1):
        if x1<=x0:return
        i=len(verts)
        verts.extend(((x0,y0,-d),(x1,y0,-d),(x1,y1,-d),(x0,y1,-d)))
        faces.append((i,i+1,i+2,i+3))
    for row in range(200):
        y0=-hh+2*hh*row/200;y1=-hh+2*hh*(row+1)/200
        y=(y0+y1)/2
        r=hw*.53;cy=hh*.17
        half=math.sqrt(max(0,r*r-(y-cy)**2)) if abs(y-cy)<r else 0
        if -hh*.58<y<cy:half=max(half,hw*.115)
        quad(-hw*1.01,y0,-half,y1);quad(half,y0,hw*1.01,y1)
    mesh=bpy.data.meshes.new('Keyhole aperture');mesh.from_pydata(verts,[],faces);mesh.update()
    mask=bpy.data.objects.new('Keyhole matte',mesh);bpy.context.collection.objects.link(mask);mask.parent=cam
    m=bpy.data.materials.new('Black aperture');m.use_nodes=True
    nodes=m.node_tree.nodes;nodes.clear()
    out=nodes.new('ShaderNodeOutputMaterial');shader=nodes.new('ShaderNodeEmission')
    shader.inputs['Color'].default_value=(.002,.002,.002,1)
    m.node_tree.links.new(shader.outputs[0],out.inputs['Surface']);mesh.materials.append(m)


def main(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit._cache.clear()
    scene=bpy.context.scene
    scene.render.engine='BLENDER_EEVEE'
    scene.eevee.taa_render_samples=job['samples']
    scene.render.resolution_x=job['width'];scene.render.resolution_y=job['height']
    scene.render.resolution_percentage=100;scene.render.fps=30
    scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=95
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
    timed=job['timed'];beat=timed['beat'];assets=job['assets']
    spec=next(s for s in job['manifest']['sets'] if s['id']==beat['set_id'])
    world=bpy.data.worlds.new('Authored world');world.use_nodes=True;scene.world=world
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(*color(spec['background']),1);bg.inputs[1].default_value=.55
    root=pivot('Exact set '+spec['place'],ZERO)
    for piece in spec['pieces']:shape(root,piece,assets)
    actors={a['cast_id']:avatar(a,next(c for c in job['manifest']['cast'] if c['id']==a['cast_id']),assets) for a in beat['actors']}
    props={};defs={p['id']:p for p in job['manifest']['props']}
    for p in spec['objects']+beat['objects']:
        anchor=pivot('Prop '+p['object_id'],ZERO)
        states={}
        for name,pieces in defs[p['object_id']]['states'].items():
            group=pivot('State '+name,ZERO,anchor)
            for piece in pieces:shape(group,piece,assets)
            states[name]=group
        props[p['object_id']]=dict(root=anchor,states=states,spec=p)
    labels=[]
    for item in beat['labels']:
        text=label(item['text'],ZERO,.23,material('Exact label',color(item['color']),glow=.8))
        labels.append((text,item))
    effects=[]
    for item in beat['effects']:
        node=pivot('Authored effect',ZERO)
        for piece in item['pieces']:shape(node,piece,assets)
        effects.append((node,item))
    cam=bpy.data.objects.new('Exact camera',bpy.data.cameras.new('Vertical lens'))
    bpy.context.collection.objects.link(cam);scene.camera=cam
    cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=36
    cam.data.lens=18/math.tan(math.radians(beat['camera']['fov_degrees'])/2)
    cam.data.clip_start=.05;cam.data.clip_end=300
    if beat['camera']['mask']=='keyhole':
        camera_mask(cam,beat['camera']['fov_degrees'],job['width']/job['height'])
    center=v(beat['camera']['look_at'])
    light=color(spec['lighting'])
    area('Soft key',center+Vector((-4,-5,5)),center,1000,light,5)
    area('Warm rim',center+Vector((3,4,4)),center,700,(1,.83,.68),4)
    area('Soft fill',center+Vector((4,-3,2)),center,300,(.72,.84,1),4)
    begin=timed['start_frame'];count=timed['end_frame']-begin
    words=timed['words'];issues={}
    def issue(code,who,frame):
        k=(code,who)
        if k not in issues:issues[k]={'code':code,'detail':who,'first_frame':frame,'frames':0}
        issues[k]['frames']+=1
    def start(i):return min(timed['end_frame']-1,max(begin,math.ceil(words[i]['start']*30)))
    def end(i):return min(timed['end_frame'],max(start(i)+1,math.ceil(words[i]['end']*30)))
    def progress(e,frame):
        a,b=start(e['word_start']),end(e['word_end'])
        return ease((frame-a)/max(1,b-a-1)) if b-a>1 else 1.
    def active(e,frame):return start(e['word_start'])<=frame<end(e['word_end'])
    output=Path(job['output'])
    for i in range(count):
        frame=begin+i
        scene.frame_set(i+1)
        poses={k:{'position':a['spec']['position'][:],'yaw':a['spec']['facing_degrees'],
                  'joints':dict(a['spec']['initial_joints'])} for k,a in actors.items()}
        for k,a in actors.items():
            for j,node in a['joints'].items():node.rotation_euler=rotation(poses[k]['joints'].get(j,ZERO))
            set_pose(a['root'],poses[k]['position'],(0,poses[k]['yaw'],0))
        for n,event in enumerate(beat['actions']):
            if frame<start(event['word_start']):continue
            actor=actors[event['actor_id']];pose=poses[event['actor_id']];t=progress(event,frame)
            plan=timed['motion_frames'].get(str(n))
            if plan:
                target=plan['frames'][min(frame-plan['start'],len(plan['frames'])-1)]
                pose['position']=target['position'];pose['yaw']=target['yaw']
                set_pose(actor['root'],pose['position'],(0,pose['yaw'],0))
                bpy.context.view_layer.update()
                # Native legs are shorter than the experimental rig; allow pelvis drop.
                drop=0.
                for side in ('left','right'):
                    hip=actor['joints'][side+'_leg'];p=actor['root'].matrix_world.inverted()@v(target[side+'_foot'])
                    d=p-hip.location
                    max_z=math.sqrt(max(.015,.444**2-d.x*d.x-d.y*d.y))
                    drop=max(drop,-d.z-max_z)
                actor['root'].location.z-=min(.13,max(0.,drop))*actor['root'].scale.z
                bpy.context.view_layer.update()
                for side in ('left','right'):
                    hip=actor['joints'][side+'_leg'];knee=actor['joints'][side+'_knee'];foot=actor['joints'][side+'_ankle']
                    err=ik(hip,knee,v(target[side+'_foot']),Vector((0,-1,0)),.219,.226)
                    foot.rotation_euler=(hip.rotation_euler.to_quaternion()@knee.rotation_euler.to_quaternion()).inverted().to_euler()
                    if err>.04:issue('foot_ik_unreachable',event['actor_id']+':'+side,frame)
                    if frame<end(event['word_end']) and actor['spec'][side+'_hand'] is None and side+'_arm' not in event['joints']:
                        actor['joints'][side+'_arm'].rotation_euler.x=.28*math.sin((frame-start(event['word_start']))*.25)*math.sin(math.pi*t)*(1 if side=='left' else -1)
            else:
                if event['end_position'] is not None:pose['position']=mix(pose['position'],event['end_position'],t)
                if event['end_facing_degrees'] is not None:
                    diff=(event['end_facing_degrees']-pose['yaw']+180)%360-180;pose['yaw']+=diff*t
                set_pose(actor['root'],pose['position'],(0,pose['yaw'],0))
            for joint,angles in event['joints'].items():
                pose['joints'][joint]=mix(pose['joints'].get(joint,ZERO),angles,t)
                actor['joints'][joint].rotation_euler=rotation(pose['joints'][joint])
            bpy.context.view_layer.update()
            if event['reach_hand'] is not None:
                s=event['reach_hand'];target=v(event['reach_point'])
                err=ik(actor['joints'][s+'_arm'],actor['joints'][s+'_elbow'],target,v(event['reach_pole']),.267,.257,t)
                if t>.98 and err>.04:issue('unreachable_hand_target',event['actor_id']+':'+s,frame)
        owners={p:(a['cast_id'],side) for a in beat['actors'] for side in ('left','right') if (p:=a[side+'_hand']) is not None}
        for id,p in props.items():
            placement=p['spec'];state=placement['state'];pos=placement['position'];rot=placement['rotation_degrees']
            for change in beat['state_changes']:
                if change['object_id']==id and frame>=start(change['word_index']):state=change['state']
            for move in beat['prop_moves']:
                if move['object_id']==id and frame>=start(move['word_start']):
                    t=progress(move,frame);pos=mix(pos,move['end_position'],t);rot=mix(rot,move['end_rotation_degrees'],t)
            for change in beat['hand_changes']:
                if change['object_id']==id and frame>=start(change['word_index']):
                    owners.pop(id,None)
                    if change['cast_id'] is not None:owners[id]=(change['cast_id'],change['hand'])
                    pos=change['position'];rot=change['rotation_degrees']
            owner=owners.get(id)
            set_parent(p['root'],actors[owner[0]]['hands'][owner[1]] if owner else root)
            set_pose(p['root'],pos,rot)
            for name,node in p['states'].items():hide_tree(node,name!=state)
        for id,actor in actors.items():
            cues=timed['mouth_frames'].get(id)
            face(actor,cues[i] if cues else None,frame)
        c=beat['camera'];t=i/max(1,count-1)
        cam.location=v(mix(c['position'],c['end_position'],t) if c['end_position'] is not None else c['position'])
        target=v(mix(c['look_at'],c['end_look_at'],t) if c['end_look_at'] is not None else c['look_at'])
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        bpy.context.view_layer.update()
        for text,item in labels:
            text.location=actors[item['cast_id']]['root'].matrix_world@Vector((0,0,2.04))
            text.rotation_euler=cam.rotation_euler;text.hide_render=not active(item,frame)
        for node,item in effects:hide_tree(node,not active(item,frame))
        subject=c['subject_id']
        point=(actors[subject]['root'].matrix_world@Vector((0,0,.9))) if subject in actors else props[subject]['root'].matrix_world.translation
        projected=world_to_camera_view(scene,cam,point)
        if projected.z<=0 or not (0<=projected.x<=1 and 0<=projected.y<=1):issue('subject_outside_frame',subject,frame)
        if job.get('start',1)<=i+1<=job.get('end',count):
            scene.render.filepath=str(output/f'frame-{i+1:04}.jpg')
            bpy.ops.render.render(write_still=True)
    (output/'strict-diagnostics.json').write_text(json.dumps({'frames':count,'issues':list(issues.values())},indent=2),encoding='utf-8')


if __name__=='__main__':
    main(json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text(encoding='utf-8')))
