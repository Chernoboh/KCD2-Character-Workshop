from pathlib import Path
import bpy, json, math, sys, re, collections
from mathutils import Vector
P=Path(sys.argv[sys.argv.index('--')+1]);D=json.loads(P.read_text(encoding='utf-8-sig'));W=P.parent
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.name=D['soul'];sc.unit_settings.system='METRIC'
def coll(name):
 c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
model=coll('01 Character'); studio=coll('02 Preview');studio.hide_select=True
hidden=coll('03 Hidden source layers');hidden.hide_render=True;hidden.hide_viewport=True
def move(o,c):
 for a in list(o.users_collection):a.objects.unlink(o)
 c.objects.link(o)
def import_part(row):
 cur=set(bpy.data.objects)
 bpy.ops.wm.collada_import(filepath=row['dae'],custom_normals=True)
 bpy.context.view_layer.update()
 found=list(set(bpy.data.objects)-cur)
 rigs=[o for o in found if o.type=='ARMATURE']
 meshes=[o for o in found if o.type=='MESH']
 if len(rigs)!=1 or not meshes:raise RuntimeError('No single source rig and mesh for '+row['mesh'])
 return rigs[0],meshes
parts=[(row,*import_part(row)) for row in D['parts']]
base,rig,stubs=parts[0]
if base['kind']!='Skeleton':raise RuntimeError('First entry is not the base rig')
for o in stubs:bpy.data.objects.remove(o,do_unlink=True)
move(rig,model);rig.name=D['soul']+' | KCD2 skeleton';rig.data.display_type='STICK';rig['KCD2 source']=base['source']
defs={};extra={};aliases=0;mapby={}
inv=rig.matrix_world.inverted()
def defn(o,b):return inv@o.matrix_world@b.matrix_local
for b in rig.data.bones:defs[b.name]=(defn(rig,b),b.parent.name if b.parent else None,b.length)
canonical=len(defs)
for i,(row,arm,meshes) in enumerate(parts[1:]):
 mapping={}
 used={o.vertex_groups[g.group].name for o in meshes for v in o.data.vertices for g in v.groups if g.weight>1e-6}
 parents={b.name:b.parent.name if b.parent else None for b in arm.data.bones}
 # Ignore purely unused branches when possible, while preserving all ancestors of weighted bones.
 work=set(used)
 for n in tuple(used):
  while parents.get(n):
   n=parents[n];work.add(n)
 for b in sorted(arm.data.bones,key=lambda x:len(x.parent_recursive)):
  if b.name not in work:continue
  mat=defn(arm,b);par=mapping.get(b.parent.name) if b.parent else None;name=b.name
  d=defs.get(name)
  if d and ((d[0].translation-mat.translation).length>.0015 or (d[1] and par and d[1]!=par)):
   name=(b.name[:44]+f'~{i:02}').strip()
   if name in defs:raise RuntimeError('Bone alias collision '+name)
   aliases+=1
  if name not in defs:
   defs[name]=(mat,par,b.length)
   extra[name]=defs[name]
  mapping[b.name]=name
 mapby[i]=mapping
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT');eb=rig.data.edit_bones
for n,(m,parent,length) in extra.items():
 b=eb.new(n);b.head=m.translation;b.tail=b.head+m.to_3x3()@Vector((0,max(length,.005),0));b.align_roll(m.to_3x3()@Vector((0,0,1)))
for n,(_,p,_) in extra.items():
 if p and p in eb:eb[n].parent=eb[p]
bpy.ops.object.mode_set(mode='OBJECT')
IMG={};matwarn=[]
def image(n,nc=False):
 if not n:return None
 k=(n,nc)
 if k in IMG:return IMG[k]
 try:
  im=bpy.data.images.load(n,check_existing=False)
  if not im.size[0]:bpy.data.images.remove(im);return None
  if nc:im.colorspace_settings.name='Non-Color'
  im.pack();IMG[k]=im;return im
 except RuntimeError as e:matwarn.append(str(e));return None
def tx(mat,n,label,pos,nc=False):
 im=image(n,nc)
 if not im:return None
 node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.label=label;node.image=im;node.location=pos;return node
PALETTE={
 'Linen_orange_dark':(1.76,.49,.108),'Linen_orange':(2.03,.72,.20),'Linen_natural':(1.30,1.23,1.04),
 'Nubuck_yellow_dark':(.46,.29,.12),'Nubuck_yellow':(.72,.46,.17),'Gold':(1.43,.94,.18),
 'Cotton_Grey_Purple':(.57,.33,.60),'Full_Grain_03_tan_light':(.94,.63,.36),'Cotton_Red_Light':(1.38,.26,.17),
 'Scratched_brighter':(1.11,1.07,.95),'Full_Grain_01_brown_light':(.68,.39,.19),
 'Basic_brown_medium':(.69,.42,.19),'Basic_brown_worn':(.93,.65,.31),'Full_Grain_03_black':(.075,.063,.056),
 'Flower_blue_lighter':(.64,.51,2.18),'Flower_yellow':(2.10,1.19,.075),'Flower_green':(.15,.55,.062),
 'Flower_red_pinkish':(2.08,.12,.79),'Pattern_12_bridal':(1.32,1.30,1.25),'Cotton_White_Cold':(1.20,1.18,1.15),
 'Satin_plain_silver_whiter':(1.14,1.13,1.08),'Velvet_Black_purple':(.16,.135,.19),'Polished':(.9,.89,.86),
 'Felt_White_Darker':(.85,.83,.76),'Pearl_purple':(.82,.77,.94),'Wood_fine_beige':(.88,.79,.64)}

def dye_for(name):
 if name in PALETTE:return PALETTE[name]
 low=name.casefold()
 colors=[
 ('nodraw',(1.,1.,1.)),('crimson',(1.31,.27,.25)),('red',(1.28,.32,.28)),('green',(.64,.82,.39)),
 ('blue',(.44,.60,1.33)),('purple',(.74,.50,1.04)),('orange',(1.58,.81,.36)),('yellow',(1.37,1.01,.36)),
 ('black',(.20,.19,.19)),('brown',(.71,.49,.30)),('browinsh',(.72,.56,.41)),('capuccino',(.77,.57,.40)),
 ('beige',(1.00,.85,.66)),('tan',(1.02,.82,.57)),('white',(1.20,1.18,1.11)),('natural',(1.02,.94,.79)),
 ('grey',(.69,.70,.70)),('gray',(.69,.70,.70)),('brass',(1.20,.93,.35)),('iron',(.79,.84,.88)),('pewter',(.94,.94,.91)),
 ('hammered',(.88,.87,.82))]
 for mode,c in colors:
  if mode not in low:continue
  scale=.73 if 'dark' in low and mode!='black' else (1.24 if 'light' in low or 'bright' in low else 1.)
  return tuple(x*scale for x in c)
 return (1.,1.,1.)

def palette_nodes(mat,d,obj,main):
 slots={int(k):v for k,v in d.get('slots',{}).items()}
 if not slots or not main:return False
 mat['Game feature slots']=json.dumps(slots,ensure_ascii=False)
 ns=mat.node_tree.nodes;ls=mat.node_tree.links
 seed=tx(mat,d['maps'].get('Detail'),'Game clothing ID mask',(-1080,20),True)
 if seed:
  seed.interpolation='Closest';sep=ns.new('ShaderNodeSeparateColor');sep.location=(-880,20)
  ls.new(seed.outputs['Color'],sep.inputs[0]);w=[]
  for i,s in enumerate(sep.outputs[:3]):
   a=ns.new('ShaderNodeMath');a.operation='MULTIPLY';a.inputs[1].default_value=2.;a.location=(-700,140-i*120);ls.new(s,a.inputs[0])
   r=ns.new('ShaderNodeMath');r.operation='ROUND';r.location=(-540,140-i*120);ls.new(a.outputs[0],r.inputs[0])
   if i:
    a=ns.new('ShaderNodeMath');a.operation='MULTIPLY';a.inputs[1].default_value=3**i;a.location=(-380,140-i*120);ls.new(r.outputs[0],a.inputs[0]);w.append(a.outputs[0])
   else:w.append(r.outputs[0])
  top=w[0]
  for i,x in enumerate(w[1:]):
   n=ns.new('ShaderNodeMath');n.operation='ADD';n.location=(-210,60-i*145);ls.new(top,n.inputs[0]);ls.new(x,n.inputs[1]);top=n.outputs[0]
 else:
  candidate=None
  for c in obj.data.color_attributes:
   for attr in ('color','color_srgb'):
    if not len(c.data):continue
    values=[round(getattr(e,attr)[2]*255)-224 for e in c.data]
    frac=sum(i in slots for i in values)/len(values)
    if candidate is None or frac>candidate[0]:candidate=(frac,values,c.domain)
  if not candidate or candidate[0]<.95:return False
  frac,values,domain=candidate
  dst=obj.data.attributes.get('CW_feature_id') or obj.data.attributes.new('CW_feature_id','FLOAT',domain)
  dst.data.foreach_set('value',[max(0,i) for i in values])
  n=ns.new('ShaderNodeAttribute');n.attribute_name=dst.name;n.label='Game vertex color B - 224';n.location=(-660,10);top=n.outputs['Fac']
  mat['Feature coding']='Vertex color; verified slot match '+str(round(frac*100,2))+'%'
 n=ns.new('ShaderNodeMath');n.operation='DIVIDE';n.inputs[1].default_value=26.;n.location=(-20,25);ls.new(top,n.inputs[0])
 node=ns.new('ShaderNodeValToRGB');node.label='Workshop approximation of KCD2 feature dye';node.location=(180,20);ls.new(n.outputs[0],node.inputs[0])
 ramp=node.color_ramp;ramp.interpolation='CONSTANT'
 for i in range(27):
  color=(*dye_for(slots.get(i,'')),1.)
  if i==0:ramp.elements[0].color=color
  elif i==26:ramp.elements[-1].position=(i-.23)/26.;ramp.elements[-1].color=color
  else:ramp.elements.new((i-.23)/26.).color=color
 n=ns.new('ShaderNodeMixRGB');n.blend_type='MULTIPLY';n.inputs[0].default_value=1;n.location=(460,285)
 ls.new(main.outputs['Color'],n.inputs[1]);ls.new(node.outputs['Color'],n.inputs[2])
 bs=ns.get('Principled BSDF')
 ls.new(n.outputs[0],bs.inputs['Base Color'])
 nodraw=[i for i,k in slots.items() if k.casefold()=='nodraw']
 if nodraw:
  vis=ns.new('ShaderNodeValToRGB');vis.label='Game NoDraw feature slots';vis.location=(200,-270)
  ls.new(node.inputs[0].links[0].from_socket,vis.inputs[0]);ramp=vis.color_ramp;ramp.interpolation='CONSTANT'
  for i in range(27):
   c=(0.,0.,0.,1.) if i in nodraw else (1.,1.,1.,1.)
   if i==0:ramp.elements[0].color=c
   elif i==26:ramp.elements[-1].position=(i-.23)/26.;ramp.elements[-1].color=c
   else:ramp.elements.new((i-.23)/26.).color=c
  src=bs.inputs['Alpha']
  if src.is_linked:
   prev=src.links[0].from_socket
   mult=ns.new('ShaderNodeMath');mult.operation='MULTIPLY';mult.location=(510,-210)
   ls.new(prev,mult.inputs[0]);ls.new(vis.outputs[0],mult.inputs[1]);ls.new(mult.outputs[0],src)
  else:ls.new(vis.outputs[0],src)
 return True
def render_material(row,d,obj):
 name=d.get('name','default');maps=d.get('maps',{})
 m=bpy.data.materials.new(name);m.use_nodes=True;m['Source material']=row.get('mtl') or ''
 ns=m.node_tree.nodes;ls=m.node_tree.links;bs=ns.get('Principled BSDF');bs.location=(710,250);ns.get('Material Output').location=(1030,250)
 kind=row['kind'];low=name.casefold()
 base=(.63,.43,.32,1.) if kind in ('Head','Body') else ((.17,.085,.035,1.) if kind in ('Hair','Beard') else (.58,.56,.52,1.))
 m.diffuse_color=base;bs.inputs['Base Color'].default_value=base;bs.inputs['Roughness'].default_value=.57
 if low in ('proxy','overlay','eye_water') or low.endswith('_proxy'):
  t=ns.new('ShaderNodeBsdfTransparent');ls.new(t.outputs[0],ns.get('Material Output').inputs[0]);return m
 if kind=='Body' or low=='head':bs.inputs['Subsurface Weight'].default_value=.06
 color=tx(m,maps.get('Diffuse'),'Game diffuse',(-630,360))
 if color:
  ls.new(color.outputs['Color'],bs.inputs['Base Color'])
  if kind in ('Hair','Beard') and 'strap' not in low:
   dye=row.get('meta',{}).get('Diffuse','#5A3622').lstrip('#')
   if re.fullmatch(r'[0-9a-fA-F]{6}',dye):
    raw=[int(dye[i:i+2],16)/255 for i in (0,2,4)]
    tint=tuple(min(1.4,max(.07,x*1.50)) for x in raw)
    n=ns.new('ShaderNodeMixRGB');n.blend_type='MULTIPLY';n.inputs[0].default_value=1;n.inputs[2].default_value=(*tint,1.)
    n.location=(230,305);ls.new(color.outputs['Color'],n.inputs[1]);ls.new(n.outputs[0],bs.inputs['Base Color'])
  if low=='eyes':
   # RGB is the complete eyeball (sclera, limbus, iris and pupil).
   # A is a packed iris mask, not the transparency of the eyeball.
   color.image.alpha_mode='CHANNEL_PACKED'
   color.label='Game eye RGB | alpha = iris mask'
   bs.inputs['Roughness'].default_value=.28
   bs.inputs['IOR'].default_value=1.38
   bs.inputs['Specular IOR Level'].default_value=.32
   bs.inputs['Coat Weight'].default_value=.16
   bs.inputs['Coat Roughness'].default_value=.14
  if low=='lashes':
   # Game texture alpha defines strands. The cards must not shade as glossy skin.
   color.label='Game eyelash opacity'
   ls.remove(bs.inputs['Base Color'].links[0])
   bs.inputs['Base Color'].default_value=(.018,.009,.005,1)
   bs.inputs['Roughness'].default_value=.76
   bs.inputs['Specular IOR Level'].default_value=.11
  attrs=d.get('attrs',{});cut=float(attrs.get('AlphaTest') or 0)
  alpha=(kind in ('Hair','Beard') and 'strap' not in low) or low=='lashes' or 'hairdecor' in row['mesh'] or 'wreath' in row['mesh']
  if cut>0 and not alpha:
   n=ns.new('ShaderNodeMath');n.operation='GREATER_THAN';n.inputs[1].default_value=cut;ls.new(color.outputs['Alpha'],n.inputs[0]);ls.new(n.outputs[0],bs.inputs['Alpha'])
  elif alpha:ls.new(color.outputs['Alpha'],bs.inputs['Alpha'])
  palette_nodes(m,d,obj,color)
 normal=tx(m,maps.get('Bumpmap'),'Game normal',(-620,-255),True)
 if normal:
  n=ns.new('ShaderNodeNormalMap');n.location=(320,-215);n.inputs['Strength'].default_value=.17 if low=='eyes' else .60
  ls.new(normal.outputs['Color'],n.inputs['Color']);ls.new(n.outputs[0],bs.inputs['Normal'])
 for i,tag in enumerate(('Specular','Detail','Custom','Opacity','Emittance','Heightmap','[1] Custom')):
  if not (tag=='Detail' and 'Game feature slots' in m):tx(m,maps.get(tag),'Game '+tag,(-650,-510-i*225),True)
 return m
report=[];outputs=[]
for i,(row,arm,meshes) in enumerate(parts[1:]):
 mapping=mapby[i]
 for o in meshes:
  move(o,model);o.name=' | '.join((row['kind'],row['part'],Path(row['mesh']).stem))
  o['Game source']=row['source'];o['Game component']=row['component'];o['Game mesh']=row['mesh']
  world=o.matrix_world.copy();o.parent=rig;o.matrix_parent_inverse=rig.matrix_world.inverted();o.matrix_world=world
  mods=[m for m in o.modifiers if m.type=='ARMATURE'] or [o.modifiers.new('KCD2 source weights','ARMATURE')]
  for md in mods:md.object=rig
  for g in o.vertex_groups:
   if g.name in mapping and mapping[g.name]!=g.name:g.name=mapping[g.name]
  olds=[s.material.name if s.material else '' for s in o.material_slots] or ['']
  idx=[f.material_index for f in o.data.polygons]
  data=row['materials'] or [dict(name='base',maps={},slots={},attrs={})]
  built=[render_material(row,m,o) for m in data]
  def matidx(n,i):
   k=re.sub(r'[^a-z0-9]','',n.casefold())
   pos=sorted(((len(re.sub(r'[^a-z0-9]','',m['name'].casefold())),j) for j,m in enumerate(data) if re.sub(r'[^a-z0-9]','',m['name'].casefold()) in k),reverse=True)
   if pos:return pos[0][1]
   x=re.search(r'material(\d+)(?:\.\d+)?$',n.casefold())
   if x and int(x.group(1))<len(built):return int(x.group(1))
   return min(i,len(built)-1)
  o.data.materials.clear()
  for j,n in enumerate(olds):o.data.materials.append(built[matidx(n,j)])
  for f,j in zip(o.data.polygons,idx):
   f.material_index=min(j,len(olds)-1);f.use_smooth=True
  weighted=sum(any(g.weight>1e-7 for g in v.groups) for v in o.data.vertices)
  used={o.vertex_groups[g.group].name for v in o.data.vertices for g in v.groups if g.weight>1e-6}
  unmatched=sorted(used-set(rig.data.bones.keys()))
  if unmatched or not o.data.uv_layers or not weighted:raise RuntimeError(f'Bad import {o.name}; unmatched={unmatched}, UV={len(o.data.uv_layers)}, weights={weighted}')
  report.append(dict(label=o.name,mesh=row['mesh'],vertices=len(o.data.vertices),faces=len(o.data.polygons),uv_layers=len(o.data.uv_layers),weighted=weighted,unmatched=unmatched,weight_bones=len(used)))
  outputs.append((row,o))
 bpy.data.objects.remove(arm,do_unlink=True)
bpy.context.view_layer.update()
def coords(o):
 e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());v=e.data.vertices
 return [e.matrix_world@v[i].co for i in range(0,len(v),max(1,len(v)//120))]
bones=rig.pose.bones
trans=next((bones[n] for n in ('Hips','hips','Pelvis') if n in bones),None);delta={}
if trans:
 pre={o.name:coords(o) for _,o in outputs}
 trans.location.x+=.025;bpy.context.view_layer.update()
 delta={o.name:max(((p-q).length for p,q in zip(pre[o.name],coords(o))),default=0.) for _,o in outputs}
 trans.location.x-=.025;bpy.context.view_layer.update()
 # Head and main body must move with the base skeleton; note partial assembly branches in diagnostics.
 for kind in (set(r['kind'] for r,o in outputs) if D.get('asset_library') else ('Head','Body')):
  if not any(v>.002 for n,v in delta.items() if n.startswith(kind+' |')):
   raise RuntimeError(kind+' did not follow base hip movement')
if D.get('asset_library') and not trans:raise RuntimeError('No base hip bone')
def save_library_asset():
 from mathutils import Quaternion
 for m in list(bpy.data.materials):
  if m.users==0:bpy.data.materials.remove(m)
 for im in list(bpy.data.images):
  if im.users==0:bpy.data.images.remove(im)
 used={node.image for _,o in outputs for m in o.data.materials if m and m.use_nodes
       for node in m.node_tree.nodes if node.type=='TEX_IMAGE' and node.image}
 if any(im.source=='FILE' and not im.packed_file for im in used):
  raise RuntimeError('Unpacked texture in library asset: '+str([im.name for im in used if not im.packed_file]))
 pts=[o.matrix_world@Vector(b) for _,o in outputs for b in o.bound_box]
 low=Vector([min(p[k] for p in pts) for k in range(3)])
 high=Vector([max(p[k] for p in pts) for k in range(3)])
 for area in bpy.context.screen.areas:
  if area.type=='VIEW_3D':
   space=area.spaces.active;space.overlay.show_overlays=False
   space.shading.type='SOLID';space.shading.color_type='MATERIAL'
   view=space.region_3d;view.view_distance=max(.35,(high-low).length*1.35)
   view.view_location=(high+low)*.5
   view.view_rotation=Vector((0,-1,0)).to_track_quat('-Z','Y')
   view.view_perspective='ORTHO'
 rig.hide_set(True)
 bpy.ops.object.select_all(action='DESELECT')
 meta=D['asset_metadata']
 model.name=meta['component']
 model.asset_mark()
 model.asset_data.description='KCD2 game asset: '+meta['component']
 model.asset_data.tags.new('KCD2')
 sc['Workshop Version']=D['version']
 sc['Workshop Asset']=meta['component']
 sc['Game source mesh']=json.dumps(meta['geometry'],ensure_ascii=False)
 bpy.data.texts.new('SOURCE | KCD2 Character Workshop').write(json.dumps(meta,ensure_ascii=False,indent=2))
 result=dict(meshes=report,base_bones=canonical,rig_bones=len(rig.data.bones),attachment_aliases=aliases,
             pose_delta_m=delta,packed_images=sum(im.packed_file is not None for im in bpy.data.images),
             warnings=D['warnings']+matwarn)
 (W/'Validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(W/(D['name']+'.blend')),compress=True)
if D.get('asset_library'):
 save_library_asset()
else:
 garments={r['part'] for r,o in outputs if r['kind']=='Clothing'}
 wardrobe_hiding={g.casefold() for row,o in outputs if row['kind']=='Clothing'
                  for g in row.get('meta',{}).get('HidingGroups','').split()}
 # The assembled Rose dress clips through the static smock without the game's morph.
 # Keep the complete weighted source smock, but disable it in this preview combination.
 rose_dress=any(row['kind']=='Clothing' and row['component'].casefold().startswith('f_simpledressrose_')
                for row,o in outputs)
 for row,o in outputs:
  if row['kind']=='Underwear' and ('legs' in garments or
       (rose_dress and row['component'].casefold()=='f_underwear01_m03')):
   move(o,hidden);continue
  if row['kind']!='Body' or not garments:continue
  # Custom female bodies resolve to part=torso instead of the CDF's part=body.
  # Use the same non-destructive preview mask only when the outfit requests body hiding.
  base_body=row['part']=='body' or (row['part']=='torso' and 'femalebodyclevage' in wardrobe_hiding)
  if D['gender']=='Female' and 'torso' in garments and 'waist' in garments and base_body:
   orig=o.copy();orig.data=o.data.copy();hidden.objects.link(orig);orig.name=o.name+' | full source'
   pts=[o.matrix_world@v.co for v in o.data.vertices];lim=1.226
   keep=[i for i,p in enumerate(pts) if p.z>1.328 or abs(p.x)>.482 or (p.z>lim and p.y>-.025 and abs(p.x)<.201)]
   vg=o.vertex_groups.new(name='CW preview visibility');vg.add(keep,1.,'REPLACE')
   mod=o.modifiers.new('Wardrobe visibility (preview only)','MASK');mod.vertex_group=vg.name
  if D['gender']=='Male':
   part=row['part'];cover=(part=='torso' and 'torso' in garments) or (part=='arms' and 'torso' in garments) or (part=='legs' and bool({'legs','waist'}&garments)) or (part=='feet' and 'feet' in garments)
   if cover:move(o,hidden)
 for im in list(bpy.data.images):
  if im.users==0:bpy.data.images.remove(im)
 def obj(name,data):
  o=bpy.data.objects.new(name,data);studio.objects.link(o);return o
 def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
 bpy.context.view_layer.update()
 maxz=max((o.matrix_world@Vector(b)).z for r,o in outputs if r['kind']=='Head' for b in o.bound_box)
 frame=max(1.86,maxz+.28)
 cameras=[]
 for tag,p,t,scale in (('Front',(0,4,.9),(0,0,frame/2-.08),frame),('Profile',(4,0,.9),(0,0,frame/2-.08),frame),('Face',(0,3,maxz-.18),(0,0,maxz-.18),.48)):
  d=bpy.data.cameras.new(tag);d.type='ORTHO';d.ortho_scale=scale;o=obj(tag,d);o.location=p;aim(o,t);cameras.append(o)
 for name,energy,p,size,color in (('Key',220,(-2.2,3.8,3),3.0,(1,.91,.84)),('Fill',125,(2,2,2.1),3,(.82,.9,1)),('Rim',175,(1,-2,2.5),2,(1,.96,.85))):
  l=bpy.data.lights.new(name,'AREA');l.energy=energy;l.shape='DISK';l.size=size;l.color=color;o=obj(name,l);o.location=p;aim(o,(0,0,.9))
 sc.world=bpy.data.worlds.new('Slate backdrop');sc.world.use_nodes=True
 bg=sc.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.105,.13,.16,1);bg.inputs[1].default_value=.47
 sc.render.engine='CYCLES';sc.cycles.samples=10;sc.cycles.use_denoising=True
 sc.render.resolution_x=540;sc.render.resolution_y=720;sc.render.resolution_percentage=100
 sc.camera=cameras[0];sc.render.image_settings.file_format='PNG';sc.render.filepath='//Front.png'
 for area in bpy.context.screen.areas:
  if area.type=='VIEW_3D':
   s=area.spaces.active;s.overlay.show_overlays=False;s.shading.type='SOLID';s.shading.color_type='MATERIAL'
   v=s.region_3d;v.view_distance=2.95;v.view_location=(0,0,frame/2-.08);v.view_rotation=cameras[0].rotation_euler.to_quaternion();v.view_perspective='ORTHO'
 bpy.ops.object.select_all(action='DESELECT')
 sc['Workshop Version']=D['version'];sc['Soul']=D['soul'];sc['Outfit']=D['outfit'] or ''
 sc['Pipeline limits']='Static preset only. Materials and hiding are approximations. No game cloth, face animation or round trip.'
 if rose_dress:
  sc['Preview layer note']='Rose dress: static smock hidden to prevent intersection; original weighted layer remains in Hidden source layers.'
 text=bpy.data.texts.new('READ ME | KCD2 Character Workshop')
 text.write(json.dumps({k:D[k] for k in ('soul','gender','outfit','equipment','warnings')},ensure_ascii=False,indent=2)+'\n\nStatic Blender reconstruction from this installed game; bundled textures packed. Unsupported runtime state is not reconstructed.')
 r= dict(meshes=report,base_bones=canonical,rig_bones=len(rig.data.bones),attachment_aliases=aliases,pose_delta_m=delta,packed_images=sum(im.packed_file is not None for im in bpy.data.images),warnings=D['warnings']+matwarn)
 (W/'Validation.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(W/(D['name']+'.blend')),compress=True)
 if D['render']:
  for cam in cameras:
   sc.camera=cam;sc.render.filepath=str(W/(cam.name+'.png'));bpy.ops.render.render(write_still=True)

