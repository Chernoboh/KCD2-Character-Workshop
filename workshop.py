from __future__ import annotations
import argparse, csv, difflib, hashlib, io, json, math, posixpath as pp, re, struct, subprocess, sys, unicodedata, xml.etree.ElementTree as ET, zipfile
from collections import defaultdict
from threading import Lock
_EXTERNAL_LOCK=Lock()
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
RESOURCE_ROOT=Path(__file__).resolve().parent
ROOT=Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else RESOURCE_ROOT
CFG=ROOT/'workshop.json'
VER='0.4.4'
PIN='a648a5435ce1a5a253a0168ec9988ff603ed4b92ddbf30cd0a1987f1b18488f6'
OPS={'setHead':'Head','setBody':'Body','setHair':'Hair','setBeard':'Beard','setUnderwear':'Underwear'}
ALIASES={'agnes':'char_ANEZKA_DROZDOVA','agnes thrush':'char_ANEZKA_DROZDOVA','anežka drozdová':'char_ANEZKA_DROZDOVA','агнес':'char_ANEZKA_DROZDOVA','агнес траш':'char_ANEZKA_DROZDOVA','henry':'player_henry','генри':'player_henry','индржих':'player_henry'}
def norm(s):return str(s).replace('\\','/').replace('//','/').strip('/')
def normid(s):return unicodedata.normalize('NFKC',str(s)).strip().casefold()
def js(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def inline(s):return re.sub(r'[^\w-]+','_',s,flags=re.UNICODE).strip('_')[:85] or 'Character'
def join(base,ref):
 ref=norm(ref)
 if not ref:return base
 if ref.split('/')[0].casefold() in {'humans','objects','characters','textures','engineassets','libs','animals'}:base=''
 out=pp.normpath(pp.join(base,ref))
 if out.startswith('../'):raise ValueError('Unsafe relative resource: '+out)
 return out
def aget(e,k,default=''):
 return next((v for a,v in e.attrib.items() if a.casefold()==k.casefold()),default)
class Archive:
 def __init__(self,data):
  assert data.is_dir(),f'Data not found: {data}'
  self.data=data;self.files={};self.names=defaultdict(set);self.z=[];self.unreadable=[]
  for p in sorted(data.rglob('*.pak'),key=lambda p:(not p.name.casefold().startswith('ipl_'),p.name.casefold(),str(p))):
   try:z=zipfile.ZipFile(p)
   except (zipfile.BadZipFile,OSError):self.unreadable.append(p.name);continue
   self.z.append(z)
   for i in z.infolist():
    n=norm(i.filename);k=n.casefold()
    if i.is_dir() or '..' in PurePosixPath(n).parts or ':' in n:continue
    if not re.search(r'\.(?:xml|cdf|chr|chrparams|skin|skn|mtl|dds(?:\.\d+a?|\.a)?)$',k):continue
    self.files.setdefault(k,(z,i));self.names[pp.basename(k)].add(k)
 def resolve(self,name):
  k=norm(name).casefold()
  for q in (k,'objects/'+k,'objects/characters/'+k):
   if q in self.files:return q
  picks=sorted(x for x in self.names.get(pp.basename(k),()) if x.endswith('/'+k))
  if len(picks)==1:return picks[0]
  if len(picks)>1:raise ValueError(f'Ambiguous asset {name}: {picks[:8]}')
  return None
 def read(self,k,cap=128*1024*1024):
  z,i=self.files[k]
  if i.file_size>cap:raise ValueError('Asset exceeds size limit: '+k)
  return z.read(i)
 def xml(self,k):return ET.fromstring(self.read(k))
 def copy(self,k,out):
  z,i=self.files[k];p=out.joinpath(*PurePosixPath(norm(i.filename)).parts)
  if not p.resolve().is_relative_to(out.resolve()):raise ValueError('Asset path escapes work directory')
  p.parent.mkdir(parents=True,exist_ok=True)
  if not p.exists():p.write_bytes(self.read(k))
  return p
 def source(self,k):return self.files[k][0].filename.name+'::'+self.files[k][1].filename if isinstance(self.files[k][0].filename,Path) else Path(self.files[k][0].filename).name+'::'+self.files[k][1].filename
 def close(self):
  for z in self.z:z.close()
class Index:
 def __init__(self,arc):
  self.a=arc; self.components={};self.ids={};self.styles=defaultdict(list);self.equip=defaultdict(list);self.outfits={};self.inventory={};self.items={};self.problems=[]
  self.cnode=arc.xml('libs/tables/character/charactercomponent.xml')
  self.parents={c:p for p in self.cnode.iter() for c in p}
  for e in self.cnode.iter():
   if aget(e,'Name') and e.tag in ('Head','Body','Hair','Beard','Clothing','Eyes'):self.components.setdefault(normid(aget(e,'Name')),[]).append(e)
  for k in sorted(arc.files):
   b=pp.basename(k)
   if not k.endswith('.xml'):continue
   def table(prefix):return k.startswith('libs/tables/') and b.startswith(prefix)
   if not (table(('soul__','inventorypreset','clothing_preset','item.','item__')) or k.startswith(('libs/storm/appearance/','libs/storm/equipment/'))):continue
   try:r=arc.xml(k)
   except (ET.ParseError,ValueError,OSError) as exc:self.problems.append([k,str(exc)]);continue
   if k.startswith('libs/storm/'):
    for e in r.iter('rule'):
     sels=e.find('selectors');ops=e.find('operations')
     if sels is None or ops is None:continue
     # This offline resolver accepts exact name selector rules, and the stock player predicate.
     # Do not silently run quest, random-distribution or compound runtime predicates.
     tagset={x.tag.casefold() for x in sels.iter() if x is not sels}
     if tagset-{'or','hasname','isplayerhenry','isplayer'}:continue
     if len(list(sels))!=1:continue
     names=[aget(x,'Name') for x in sels.iter() if x.tag.casefold()=='hasname']
     if 'isplayerhenry' in tagset or 'isplayer' in tagset:names.append('player_henry')
     if not names:continue
     for name in set(names):
      for x in ops.iter():
       if x.tag in OPS and aget(x,'name'):self.styles[normid(name)].append((x.tag,aget(x,'name'),aget(e,'name'),k))
       if x.tag=='setInventory' and aget(x,'preset'):self.equip[normid(name)].append((aget(x,'preset'),aget(e,'name'),k))
   elif table('soul__'):
    for x in r.iter('soul'):
     if aget(x,'soul_name'):self.ids[normid(aget(x,'soul_name'))]=dict(x.attrib)
   elif table('clothing_preset'):
    for x in r.iter('clothing_preset'):
     name=aget(x,'clothing_preset_name');guid=aget(x,'clothing_preset_id')
     if name:
      self.outfits[normid(name)]=dict(name=name,gender=aget(x,'gender'),items=[normid(t.text) for t in x.iter('Guid') if t.text])
   elif table('inventorypreset'):
    for x in r.iter('InventoryPreset'):
     if aget(x,'Name'):self.inventory[normid(aget(x,'Name'))]=x
   elif table(('item.','item__')):
    for x in r.iter():
     if aget(x,'Id'):self.items.setdefault(normid(aget(x,'Id')),dict(x.attrib))
 def find(self,q):
  k=normid(q);k=normid(ALIASES.get(k,k))
  if k in self.ids or k in self.styles:return [k]
  exact=[n for n,s in self.ids.items() if k in {normid(s.get('soul_id','')),normid(s.get('skald_character_name',''))}]
  if exact:return sorted(exact)
  return sorted(n for n,s in self.ids.items() if k in n or k in normid(s.get('skald_character_name','')))
 def choose(self,q):
  opts=self.find(q)
  if not opts:raise ValueError('No matching character: '+q)
  if len(opts)!=1:raise ValueError('Select an exact Soul ID, matches: '+', '.join(opts[:25]))
  return opts[0]
 def invwalk(self,id,seen=None,allow_root=True):
  seen=set() if seen is None else seen
  k=normid(id)
  if k in seen:return
  seen.add(k);e=self.inventory.get(k)
  if e is None:return
  for x in e:
   if x.tag=='ClothingPresetRef':yield aget(x,'Name')
   elif x.tag=='InventoryPresetRef':yield from self.invwalk(aget(x,'Name'),seen,False)
 def choose_component(self,name,kind,gender=None):
  entities=self.components.get(normid(name),[])
  tag='Clothing' if kind in ('Clothing','Underwear') else kind
  opts=[e for e in entities if e.tag==tag and (gender is None or self.gender(e)==gender)]
  if len(opts)!=1:raise ValueError(f'Component {name} ({kind}/{gender}) has {len(opts)} exact matches')
  return opts[0]
 def ancestors(self,e):
  out=[e]
  while out[-1] in self.parents:out.append(self.parents[out[-1]])
  return out[::-1]
 def gender(self,e):
  return next((aget(x,'Gender') for x in reversed(self.ancestors(e)) if aget(x,'Gender').casefold() in {'male','female'}),'')
 def comp(self,name,kind,gender):
  e=self.choose_component(name,kind,gender);p='';geos={};feat={};meta={};extra=[]
  for x in self.ancestors(e):
   p=join(p,aget(x,'FilePath'))
   for attr in ('Diffuse','Morphs','HidingGroups'):
    if aget(x,attr):meta[attr]=aget(x,attr)
   for f in x.findall('Features/Feature'):
    if aget(f,'Name'):feat[aget(f,'Name')]=dict(f.attrib)
   for y in x.findall('Elements/*'):
    ref=aget(y,'Model');mat=aget(y,'Material');part=aget(y,'EquipmentPart').casefold()
    if y.tag not in ('SkinElement','VClothElement'):
     if ref:extra.append(dict(tag=y.tag,ref=join(p,ref)))
     continue
    if 'uberlod' in ref.casefold() or 'boundary' in ref.casefold():continue
    if not mat and not ref:continue
    if ref and not ref.casefold().endswith(('.skin','.skn')):
     if ref.casefold() in ('dummy','none'):geos.pop(part,None);continue
     extra.append(dict(tag=y.tag,ref=join(p,ref)));continue
    prev=geos.get(part,{})
    row={**prev,'part':part,'kind':kind,'component':name,'mode':y.tag}
    if ref:row['mesh']=join(p,ref)
    if mat:row['mtl']=join(p,mat)
    elif ref and ref!=prev.get('mesh','') and 'Material' in y.attrib:row.pop('mtl',None)
    if aget(y,'SimBinding'):row['cloth_sim']=join(p,aget(y,'SimBinding'))
    if aget(y,'BodyLayerId'):row['layer']=aget(y,'BodyLayerId')
    geos[part]=row
  return [dict(v,meta=meta,features=feat) for v in geos.values() if 'mesh' in v],extra
 def outfit_sources(self,q):
  iv=list(dict.fromkeys(x[0] for x in self.equip.get(q,[])))
  override=self.ids.get(q,{}).get('inventory_preset_override')
  if override:iv=[override]
  candidates=list(dict.fromkeys(n for v in iv for n in self.invwalk(v)))
  variants=[x['name'] for x in self.outfits.values() if any(normid(x['name']).startswith(normid(c)+'_') for c in candidates)]
  return iv,candidates,variants
 def resolve(self,q,outfit=None,variant=None):
  from variants import VariantIndex
  q=self.choose(q);warn=[];ops={};proof=[]
  vi=VariantIndex(self)
  explicit,info=vi.select_appearance(q,variant or {})
  def provenance(value,rule,k,op,mode):
   return dict(op=op,value=value,rule=rule,source=self.a.source(k) if k else None,mode=mode)
  for op,value,rule,k in self.styles.get(q,[]):
   if op in explicit:continue
   if op in ops and ops[op]!=value:
    raise ValueError(f'Conflicting static rules for {q} {op}: {ops[op]} / {value}')
   ops[op]=value;proof.append(provenance(value,rule,k,op,"fixed"))
  for op,row in explicit.items():
   ops[op]=row["value"]
   proof.append(provenance(row["value"],row["rule"],row["file"],op,"user-selected offline variant") | {"selector":row["selector"]})
  if 'setHead' not in ops:raise ValueError('No deterministic head for this Soul ID. Random/runtime appearance not reconstructed: '+q)
  gender=self.gender(self.choose_component(ops['setHead'],'Head'))
  if gender not in ('Male','Female'):raise ValueError('Only human Female/Male inputs supported')
  _,_,variants=self.outfit_sources(q)
  wardrobe=vi.outfit_pool(q,gender)
  iv=wardrobe["inventory"]
  options={normid(r["id"]):r for r in wardrobe["outfits"]}
  candidates=[r["id"] for r in options.values() if r["kind"]=="base"]
  pooled=[r["id"] for r in options.values() if r["kind"]=="pool"]
  if outfit is None and (pooled or len(candidates)>1 or info["required"]):
   raise ValueError('Choose an exact game clothing preset explicitly: '+', '.join((candidates+pooled)[:20]))
  selected=outfit or (candidates[0] if candidates else None)
  picked=options.get(normid(selected or ""))
  if picked is None and info["required"]:
   raise ValueError("Selected outfit is not linked to this character's offline inventory options")
  if wardrobe["unresolved_defaults"] and not outfit:
   raise ValueError("Default outfit is unresolved; select an exact preset explicitly")
  if explicit or (picked and picked["kind"]=="pool"):
   warn.append("Offline candidate selected manually. Actual generated appearance or quest/save outfit is not reconstructed.")
  components=[]; extras=[]
  for op,name in ops.items():
   kind=OPS[op]
   if normid(name) in ('no_underwear','no_hair','no_beard','none'):continue
   try:r,e=self.comp(name,kind,gender);components+=r;extras+=e
   except ValueError as ex:
    if op in explicit:raise ValueError("Selected component cannot be imported: "+str(ex)) from ex
    warn.append(str(ex))
  scaffold=normid(gender)
  cdf=self.a.resolve(f'humans/{scaffold}/skeleton/{scaffold}.cdf')
  if not cdf:raise ValueError('Missing base skeleton CDF '+gender)
  tree=self.a.xml(cdf)
  skeleton=tree.find('Model').get('File')
  if not any(x['kind']=='Body' for x in components):
   body=next(x for x in tree.iter('Attachment') if x.get('Type')=='CA_SKIN' and x.get('AName')=='body')
   components.append(dict(mesh=body.get('Binding'),mtl=body.get('Material'),kind='Body',part='body',component=f'{scaffold} CDF default',meta={},features={}))
  equip=[]
  if selected:
   if normid(selected) not in self.outfits:raise ValueError('Unknown clothing preset: '+selected)
   record=self.outfits[normid(selected)];selected=record['name']
   if record['gender'].casefold() not in ('male','female') or record['gender']!=gender:raise ValueError('Preset gender is not compatible: '+str(record['gender']))
   for ident in record['items']:
    x=self.items.get(ident,{})
    if not x.get('Clothing'):
     warn.append(f'Excluded non-clothing or unresolved preset item {x.get("Name",ident)}');continue
    name=x['Clothing'];equip.append(name)
    try:r,e=self.comp(name,'Clothing',gender);components+=r;extras+=e
    except ValueError as ex:warn.append(str(ex))
  else:warn.append('No static clothing in this inventory. Use --outfit for a specific player wardrobe; save-game equipment is not read.')
  known=set()
  rows=[]
  head=next((self.a.resolve(x['mesh']) for x in components if x['kind']=='Head'),None)
  for x in components:
   mesh=self.a.resolve(x['mesh'])
   if not mesh and x['kind']=='Beard' and head:
    relocated=pp.join(pp.dirname(head),'beards',pp.basename(x['mesh']))
    if relocated in self.a.files:mesh=relocated;x['resolved_against_head']=head
   if not mesh:
    if any(v["value"]==x["component"] for v in explicit.values()):
     raise ValueError("Selected variant mesh missing: "+x['mesh'])
    warn.append('Missing mesh '+x['mesh']);continue
   mtl=self.a.resolve(x.get('mtl','')) if x.get('mtl') else None
   if x.get('mtl') and not mtl:warn.append('Missing material '+x['mtl'])
   if (mesh,mtl) in known:continue
   known.add((mesh,mtl));rows.append(dict(x,mesh=mesh,mtl=mtl,source=self.a.source(mesh)))
  if not any(x['kind']=='Head' for x in rows):raise ValueError('No resolved head mesh')
  rig=self.a.resolve(skeleton)
  if not rig:raise ValueError('Base skeleton file missing')
  rows.insert(0,dict(kind='Skeleton',part='skeleton',component=gender,mesh=rig,mtl=None,meta={},features={},source=self.a.source(rig)))
  return dict(soul=q,identity=self.ids.get(q,{}),gender=gender,appearance=proof,inventory=iv,default_outfits=candidates,related_outfits=variants,outfit=selected,equipment=equip,parts=rows,unsupported_attachments=extras,warnings=warn,variant_choices=variant or {},
   outfit_proof=picked,appearance_mode=("offline-selected" if explicit or picked and picked["kind"]=="pool" else "static-rule"),
   exact_live_appearance=False)
def cli_command():
 if getattr(sys,"frozen",False):
  return [str(ROOT/"workshop-worker.exe")]
 return [sys.executable,"-u",str(RESOURCE_ROOT/"workshop.py")]

def external_run(args,**kwargs):
 # A frozen Windows process must not expose its private DLL directory to Blender or the converter.
 if sys.platform!="win32" or not getattr(sys,"frozen",False):
  return subprocess.run(args,**kwargs)
 import ctypes
 with _EXTERNAL_LOCK:
  reset=ctypes.windll.kernel32.SetDllDirectoryW
  reset.argtypes=[ctypes.c_wchar_p]
  reset(None)
  try:
   proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,**{
       k:v for k,v in kwargs.items() if k not in ("timeout","capture_output","check")
   },**({"stdout":subprocess.PIPE,"stderr":subprocess.PIPE} if kwargs.get("capture_output") else {}))
  finally:
   reset(str(sys._MEIPASS))
 try:
  with proc:
   try: out,err=proc.communicate(timeout=kwargs.get("timeout"))
   except subprocess.TimeoutExpired:
    proc.kill()
    proc.communicate()
    raise
  result=subprocess.CompletedProcess(args,proc.returncode,out,err)
  if kwargs.get("check"):result.check_returncode()
  return result
 except BaseException:
  if proc.poll() is None:proc.kill()
  raise

def settings():
 c=json.loads(CFG.read_text(encoding='utf-8-sig')) if CFG.exists() else {}
 for k,rel in (("converter","tools/CryengineConverter_2.0.2/cgf-converter.exe"),("pillow","tools/Pillow")):
  if not c.get(k) and (ROOT/rel).exists():c[k]=rel
 c.setdefault("output","Exports")
 for k in ("game","converter","blender","pillow","output"):
  if c.get(k):
   path=Path(c[k]).expanduser()
   c[k]=str(path if path.is_absolute() else ROOT/path)
 if sys.platform=="win32":
  pf=Path(__import__("os").environ.get("ProgramFiles", r"C:\Program Files"))
  pfx=Path(__import__("os").environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
  conventional={
    "game":pfx/"Steam/steamapps/common/KingdomComeDeliverance2",
    "blender":pf/"Blender Foundation/Blender 4.5/blender.exe"}
  for k,path in conventional.items():
   if not c.get(k) and path.exists():c[k]=str(path)
 return c

def get_config(ns):
 c=settings()
 for k in ('game','converter','blender','pillow'):
  if getattr(ns,k,None):c[k]=getattr(ns,k)
 return c

def checked_tools(cfg):
 for k in ('blender','converter'):
  if not cfg.get(k) or not Path(cfg[k]).is_file():
   raise ValueError('Set a valid '+k+' in settings. Converter: tools/CryengineConverter_2.0.2/cgf-converter.exe')
 exe=Path(cfg['converter']).resolve()
 with exe.open("rb") as f:
  digest=hashlib.file_digest(f,"sha256").hexdigest()
 if digest!=PIN:
  raise ValueError('Expected verified Cryengine Converter v2.0.2 (portable Windows binary).')
 return Path(cfg['blender']).resolve(),exe

def blender_build(blender,out,name):
 with (out/'Blender.log').open('w',encoding='utf-8') as log:
  r=external_run([str(blender),'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
                   '--python',str(RESOURCE_ROOT/'assemble.py'),'--',str(out/'Job.json')],stdout=log,
                   stderr=subprocess.STDOUT,cwd=out,timeout=350,
                   creationflags=0x08000000 if sys.platform=='win32' else 0)
 blend=out/(name+'.blend')
 if r.returncode or not blend.is_file():
  raise RuntimeError('Blender assembly failed: '+str(out/'Blender.log'))
 return blend
def normalize_dds(d,pieces):
 b=bytearray(d)
 if b[:4]!=b'DDS ' or len(b)<128:return b
 h,w=struct.unpack_from('<II',b,12);m=struct.unpack_from('<I',b,28)[0];hdr=128
 if b[84:88]==b'DX10' and len(b)>=148:
  dx=struct.unpack_from('<I',b,128)[0];dx={72:71,75:74,78:77,99:98}.get(dx,dx);struct.pack_into('<I',b,128,dx);hdr=148
  bc=8 if dx in (70,71,79,80,81) else (16 if dx in (73,74,76,77,82,83,84,94,95,96,97,98) else None)
 else:bc={b'DXT1':8,b'DXT3':16,b'DXT5':16,b'ATI2':16,b'ATI1':8,b'BC5U':16}.get(bytes(b[84:88]))
 if not bc or not (w and h and 0<m<=18):return b
 sizes=[((max(1,w>>i)+3)//4)*((max(1,h>>i)+3)//4)*bc for i in range(m)]
 p=sorted(pieces,key=len,reverse=True)
 if p and list(map(len,p))==sizes[:len(p)] and len(b)-hdr+sum(map(len,p))==sum(sizes):return b[:hdr]+b''.join(p)+b[hdr:]
 return b
class Extractor:
 def __init__(self,arc,out,c):
  self.arc=arc;self.out=out;self.parts=out/'Source';self.maps=out/'Textures';self.cache={};self.warnings=[]
  if c.get('pillow'):sys.path.insert(0,c['pillow'])
  try:from PIL import Image,ImageOps
  except ImportError:Image=ImageOps=None
  self.im=Image;self.ops=ImageOps
  self.lut=bytes(round(127.5+127.5*math.sqrt(max(0,1-(a/127.5-1)**2-(b/127.5-1)**2))) for a in range(256) for b in range(256))
 def tex(self,k,tag):
  ident=(k,tag=='Bumpmap')
  if ident in self.cache:return self.cache[ident]
  self.arc.copy(k,self.parts);b=self.arc.read(k);sp=[]
  for i in range(1,19):
   q=k+'.'+str(i)
   if q not in self.arc.files:break
   self.arc.copy(q,self.parts);sp.append(self.arc.read(q))
  full=normalize_dds(b,sp)
  if self.im:
   out=self.maps/(pp.splitext(pp.basename(k))[0]+'_'+hashlib.sha1(k.encode()).hexdigest()[:9]+'.png')
   try:
    with self.im.open(io.BytesIO(full)) as im:
     im.load()
     if tag=='Bumpmap':
      r,g=im.convert('RGB').split()[:2];y=self.ops.invert(g)
      z=self.im.frombytes('L',im.size,bytes(self.lut[(a<<8)|b] for a,b in zip(r.tobytes(),y.tobytes())))
      im=self.im.merge('RGB',(r,y,z))
     out.parent.mkdir(parents=True,exist_ok=True);im.save(out)
    self.cache[ident]=str(out);return str(out)
   except Exception as e:self.warnings.append(f'{tag} PNG fallback {k}: {e}')
  out=self.maps/(pp.splitext(pp.basename(k))[0]+'_'+hashlib.sha1(k.encode()).hexdigest()[:9]+'.dds')
  out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(full);self.cache[ident]=str(out);return str(out)
 def material(self,k,features,stack=()):
  if not k or k in stack:return []
  self.arc.copy(k,self.parts)
  try:e=self.arc.xml(k)
  except ET.ParseError:return []
  data=[]
  for m in e.findall('SubMaterials/*') or [e]:
   if m.tag=='MaterialRef':
    n=aget(m,'Name');key=self.arc.resolve(join(pp.dirname(k),n+('' if n.casefold().endswith('.mtl') else '.mtl')))
    if key:data.extend(self.material(key,features,stack+(k,)))
    else:data.append(dict(name=pp.basename(n),maps={},slots={},attrs={}));self.warnings.append('Missing material reference '+n)
    continue
   if m.tag!='Material':continue
   tex={}
   for t in m.findall('Textures/Texture'):
    n=re.sub(r'\.(?:tiff?|png)$','.dds',aget(t,'File'),flags=re.I);tag=aget(t,'Map')
    if not n or not tag:continue
    tkey=self.arc.resolve(join(pp.dirname(k),n))
    if tkey:tex[tag]=self.tex(tkey,tag)
    elif tag=='Diffuse':self.warnings.append('Missing diffuse map '+n)
   slots={}
   sl=m.find('FeatureSlots')
   if sl is not None:
    for s,feature in sl.attrib.items():
     if feature in features and re.fullmatch(r'Slot\d{2}',s):slots[str(int(s[-2:]))]=features[feature].get('Material','')
   data.append(dict(name=aget(m,'Name',Path(k).stem),maps=tex,slots=slots,attrs=m.attrib))
  return data
 def extract(self,job):
  for i,row in enumerate(job['parts']):
   print(f'[{i+1}/{len(job["parts"])}] {row["kind"]}: {row["component"]} / {row["part"]}',flush=True)
   row['local_mesh']=str(self.arc.copy(row['mesh'],self.parts))
   row['local_mtl']=str(self.arc.copy(row['mtl'],self.parts)) if row['mtl'] else ''
   row['materials']=self.material(row['mtl'],row.get('features',{}))
   if row.get('cloth_sim'):
    k=self.arc.resolve(row['cloth_sim'])
    if k:self.arc.copy(k,self.parts)
  job['warnings']=list(dict.fromkeys(job['warnings']+self.warnings))
  job['pillow_available']=self.im is not None
 def convert(self,job,exe):
  def go(z):
   i,row=z
   if row.get('dae') and Path(row['dae']).is_file():return
   dst=self.out/'Converted'/f'{i:02}';dst.mkdir(parents=True,exist_ok=True)
   mesh=Path(row['local_mesh']);cmd=[str(exe),str(mesh),'-dae','-objectdir',str(self.parts),'-out',str(dst)]
   if row['local_mtl']:cmd.extend(('-mtl',row['local_mtl']))
   log=external_run(cmd,cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=140,encoding='utf-8',errors='replace',creationflags=0x08000000 if sys.platform=='win32' else 0)
   (dst/'converter.log').write_text(log.stdout,encoding='utf-8')
   dae=dst/(mesh.stem+'.dae')
   if not dae.exists():
    if row['local_mtl']:
     cmd=cmd[:-2]
     log=external_run(cmd,cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=140,encoding='utf-8',errors='replace',creationflags=0x08000000 if sys.platform=='win32' else 0)
     (dst/'converter_fallback.log').write_text(log.stdout,encoding='utf-8')
     if dae.exists():row['conversion_warning']='Converter material fallback; nodes built from source XML.'
    if not dae.exists():raise RuntimeError('No DAE for '+row['mesh']+'; see '+str(dst/'converter.log'))
   row['dae']=str(dae)
  with ThreadPoolExecutor(4) as pool:list(pool.map(go,enumerate(job['parts'])))
def run(argv=None):
 p=argparse.ArgumentParser(description='KCD2 Character Workshop '+VER)
 for k in ('game','converter','blender','pillow'):p.add_argument('--'+k)
 p.add_argument('--output');p.add_argument('--character');p.add_argument('--outfit');p.add_argument('--find');p.add_argument('--inspect',action='store_true');p.add_argument('--catalog');p.add_argument('--render',action='store_true')
 p.add_argument('--search-json',metavar='NAME');p.add_argument('--outfits-json',metavar='SOUL')
 p.add_argument('--variant',action='append',default=[],metavar='PART=COMPONENT')
 p.add_argument('--asset-library',metavar='GROUP')
 p.add_argument('--asset-scope',choices=['all','common','other'],default='all')
 p.add_argument('--asset-filter',default='')
 p.add_argument('--asset-id',action='append',default=[])
 p.add_argument('--asset-locale',default='ru')
 ns=p.parse_args(argv);cfg=get_config(ns)
 if not cfg.get('game'):p.error('Set --game or game in workshop.json')
 game=Path(cfg['game']).expanduser().resolve();data=(game/'Data') if (game/'Data').is_dir() else game
 if game==data and data.name.casefold()=='data':game=data.parent
 arc=Archive(data)
 try:
  ix=Index(arc)
  if ns.asset_library:
   from asset_library import execute
   return execute(ix,game,cfg,ns)
  def new_catalogue():
   from catalogue import Catalogue
   return Catalogue(ix,game)
  if ns.search_json is not None or ns.find is not None:
   result=new_catalogue().search(ns.search_json if ns.search_json is not None else ns.find)
   if ns.search_json is not None:
    print(json.dumps(result,ensure_ascii=False))
   else:
    for row in result['matches']:
     print(row['soul'],row['skald'],row['name'],sep='\t')
   return 0
  if ns.outfits_json:
   c=new_catalogue()
   if normid(ns.outfits_json) not in c.rows:raise ValueError('No exact Soul ID: '+ns.outfits_json)
   print(json.dumps(c.wardrobe(normid(ns.outfits_json)),ensure_ascii=False));return 0
  if ns.catalog:
   r=Path(ns.catalog).resolve()
   if r.is_relative_to(game) or r.is_relative_to(data):raise ValueError('Catalog must be outside the game')
   with r.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(('Soul','Skald','UUID','Head','Default outfits'))
    for q,s in sorted(ix.ids.items()):
     heads=list(dict.fromkeys(x[1] for x in ix.styles.get(q,[]) if x[0]=='setHead'))
     if not heads:continue
     outs=list(dict.fromkeys(n for a in ix.equip.get(q,[]) for n in ix.invwalk(a[0])))
     w.writerow((q,s.get('skald_character_name'),s.get('soul_id'),','.join(heads),','.join(outs)))
   print('CATALOG',r);return 0
  if not ns.character:p.error('Set --character, --find or --catalog')
  character=ns.character
  if normid(character) not in ix.ids and normid(character) not in ix.styles:
   c=new_catalogue()
   result=c.search(character,limit=2)
   from catalogue import search_key
   exact=[row for row in result['matches'] if search_key(character) in
          {search_key(n) for n in row['labels']}]
   if len(exact)==1:
    character=exact[0]['soul']
   elif len(exact)>1:
    raise ValueError('Ambiguous localized name; select a Soul ID: '+', '.join(r['soul'] for r in exact))
   elif not ix.find(character):
    if result['total']!=1:
     raise ValueError('Select a character via --find: '+character)
    character=result['matches'][0]['soul']
  overrides={}
  for v in ns.variant:
   key,sep,value=v.partition("=")
   if not sep or not key or not value or key in overrides:
    p.error("Unique --variant PART=COMPONENT required")
   overrides[key]=value
  j=ix.resolve(character,ns.outfit,overrides)
  if ns.inspect:
   print(json.dumps(j,ensure_ascii=False,indent=2));return 0
  blender,exe=checked_tools(cfg)
  base=Path(ns.output or cfg.get('output') or ROOT/'Exports').resolve()
  dirname=inline(j['soul']+'__'+(j['outfit'] or 'BaseModel'))
  if overrides:
   dirname+= '__v'+hashlib.sha256(json.dumps(overrides,sort_keys=True).encode()).hexdigest()[:10]
  out=base/dirname
  if out.is_relative_to(game) or out.is_relative_to(data):raise ValueError('Output must be outside the game')
  if out.exists() and any(out.iterdir()):raise ValueError('Output exists; choose an empty location or a new output base: '+str(out))
  out.mkdir(parents=True,exist_ok=True)
  j.update(version=VER,output=str(out),name=dirname,render=ns.render,
           game_source_policy='Installed base PAK only; exact static rules or explicitly selected offline candidates; no Mods or savegame')
  for note in j["warnings"]:
   print("NOTE:",note,flush=True)
  js(out/'Job.json',j);e=Extractor(arc,out,cfg);e.extract(j);js(out/'Job.json',j)
  print('CONVERT',len(j['parts']),'parts',flush=True);e.convert(j,exe);js(out/'Job.json',j)
 finally:arc.close()
 print('BLENDER',out,flush=True)
 blend=blender_build(blender,out,dirname)
 print('DONE',blend,flush=True);return 0
def command_line(argv=None):
 sys.stdout.reconfigure(encoding='utf-8',errors='replace',line_buffering=True)
 sys.stderr.reconfigure(encoding='utf-8',errors='replace',line_buffering=True)
 try:return run(argv)
 except (ValueError,RuntimeError,OSError,ET.ParseError,subprocess.TimeoutExpired) as e:
  print('ERROR:',e,file=sys.stderr,flush=True)
  return 2

if __name__=='__main__':
 raise SystemExit(command_line())
