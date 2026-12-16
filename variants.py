"""Enumerate offline candidates, never guess the selections made by a running game."""
from collections import defaultdict
from fnmatch import fnmatchcase
from functools import lru_cache

from workshop import OPS, aget, normid

CLASS_TABLE = "libs/tables/rpg/social_class.xml"
ARCH_TABLE = "libs/tables/rpg/soul_archetype.xml"
CLASS_RULES = "libs/storm/equipment/world/classes.xml"
DEFAULT_LOOK = ("heads.xml", "bodies.xml", "hair.xml", "underwear.xml")
LOOK_KEYS = {"head":"setHead", "body":"setBody", "hair":"setHair",
             "beard":"setBeard", "underwear":"setUnderwear"}
ROLES = {
    "townsman": ("горожанка","горожанин","townswoman","townsman"),
    "villager": ("крестьянка","крестьянин","villager"),
    "housekeeper": ("домработница","housekeeper"),
    "merchant": ("торговец","торговка","купец","merchant"),
    "guard": ("стражник","охранник","guard"),
    "guardleader": ("стражник","начальник стражи","guard"),
    "security": ("стражник","охранник","guard"),
    "soldier": ("солдат","soldier"),
    "soldier_crimeauthority": ("стражник","солдат","guard"),
    "armorer": ("бронник","armorer"),
}
# False: excluded; True: fixed match; "random": match requires a game random draw;
# None: unknown condition. Unsupported runtime branches never enter a candidate list.
def combine(tag, values):
    if not values:
        return None
    if tag == "not":
        return not values[0] if len(values)==1 and type(values[0]) is bool else None
    if tag == "and":
        return False if False in values else None if None in values else "random" if "random" in values else True
    if tag == "or":
        return True if True in values else None if None in values else "random" if "random" in values else False
    return None

class VariantIndex:
    def __init__(self, index):
        self.ix = index
        self.arc = index.a
        self.classes = self._table(CLASS_TABLE, "social_class", "social_class_id")
        self.archetypes = self._table(ARCH_TABLE, "soul_archetype", "soul_archetype_id")
        self.look_rules = []
        self.equip_rules = []
        for f in DEFAULT_LOOK:
            self.look_rules.extend(self._rules("libs/storm/appearance/common/"+f, set(OPS)))
        self.equip_rules.extend(self._rules(CLASS_RULES, {"setInventory"}))
        self.pool = {}
        for op, kind in OPS.items():
            tag = "Clothing" if kind == "Underwear" else kind
            for sex in ("Female","Male"):
                self.pool[op,sex] = {key: aget(x,"Name") for key,es in index.components.items()
                                     if len(matches := [e for e in es if e.tag==tag and index.gender(e)==sex
                                                          and self.is_human_component(e)])==1
                                     for x in matches}
        self.role_by_soul = {s: self.class_name(s) for s in index.ids}

    def _table(self, path, tag, key):
        return {aget(e,key): dict(e.attrib) for e in self.arc.xml(path).iter(tag) if aget(e,key)} if path in self.arc.files else {}

    def _rules(self, path, ops):
        if path not in self.arc.files:
            return []
        rows = []
        for e in self.arc.xml(path).iter("rule"):
            s, o = e.find("selectors"), e.find("operations")
            if s is None or o is None or not len(s):
                continue
            # Explicit root combinator, single nested combinator or Mode=and/or only.
            mode = "and" if len(s)==1 else aget(e,"Mode").casefold()
            if mode not in ("and","or"):
                continue
            for x in o:
                value = aget(x,"preset" if x.tag=="setInventory" else "name")
                if x.tag in ops and value:
                    rows.append((mode, s, x.tag, value, aget(e,"name"), path))
        return rows

    def class_name(self,soul):
        r=self.ix.ids.get(soul,{})
        return self.classes.get(r.get("social_class_id"),{}).get("social_class_name","")

    def human_gender(self,soul):
        r=self.ix.ids.get(soul,{})
        a=self.archetypes.get(r.get("soul_archetype_id"),{})
        if a.get("race_id")!="0":
            return ""
        return {"1":"Male","2":"Female"}.get(a.get("gender_id"),"")

    def keywords(self,soul,sex):
        role=normid(self.role_by_soul.get(soul,""))
        if role=="townsman":
            return ROLES[role][::2] if sex=="Female" else ROLES[role][1::2]
        if role=="villager" and sex in ("Female","Male"):
            return (ROLES[role][sex=="Male"],"villager")
        return ROLES.get(role,())

    def predicate(self,e,soul,sex):
        t=e.tag.casefold()
        if t in ("and","or","not"):
            return combine(t,[self.predicate(x,soul,sex) for x in e])
        value=normid(aget(e,"name"))
        if t=="hasname":
            return fnmatchcase(soul,value) if value else None
        if t=="hassocialclass":
            return normid(self.role_by_soul.get(soul,""))==value if value else None
        if t in ("isman","iswoman"):
            return sex==("Female" if t=="iswoman" else "Male") if sex else None
        if t=="ishuman":
            return bool(sex)
        if t=="hasrandomvalue":
            return "random"
        # Faction containment, location, ages and runtime states are not simulated.
        return None

    def context(self, mode, root, soul, sex):
        return combine(mode,[self.predicate(x,soul,sex) for x in root])

    def is_human_component(self,e):
        return next((normid(aget(x,"Race")) for x in reversed(self.ix.ancestors(e)) if aget(x,"Race")), "")=="human"

    @lru_cache(maxsize=16384)
    def head_gender(self, soul):
        heads={v for op,v,_,_ in self.ix.styles.get(soul,()) if op=="setHead"}
        if len(heads)==1:
            try:
                component=self.ix.choose_component(next(iter(heads)),"Head")
                gender=self.ix.gender(component)
                if gender in ("Male","Female") and self.is_human_component(component):
                    return gender
            except ValueError:
                pass
        return ""

    @lru_cache(maxsize=512)
    def appearance(self, soul):
        ix=self.ix
        exact=defaultdict(list)
        for op,v,rule,path in ix.styles.get(soul,()):
            record=(v,rule,path)
            if record not in exact[op]:
                exact[op].append(record)
        gender=self.head_gender(soul) or self.human_gender(soul)
        if not gender or (exact.get("setHead") and not self.head_gender(soul) and
                           not any(any(ch in v for ch in "*?[") for v,_,_ in exact["setHead"]) and
                           len({v for v,_,_ in exact["setHead"]})==1):
            return {"gender":"","fixed":{},"options":{},"required":[],"status":"unsupported"}
        fixed={}
        options={}
        required=[]
        for key,op in LOOK_KEYS.items():
            recorded=exact.get(op,[])
            distinct={r[0] for r in recorded}
            if len(distinct)==1 and not any(ch in recorded[0][0] for ch in "*?["):
                fixed[key]=recorded[0][0]
                continue
            rows=recorded or [(v,rule,path) for mode,root,kind,v,rule,path in self.look_rules
                               if kind==op and self.context(mode,root,soul,gender) in (True,"random")]
            choices={}
            available=self.pool[op,gender]
            for expr,rule,path in rows:
                pattern=normid(expr)
                for ident,name in available.items():
                    if fnmatchcase(ident,pattern):
                        choices.setdefault(name,{"value":name,"selector":expr,"rule":rule,"file":path})
            if key=="beard" and choices:
                for ident in list(choices):
                    if ident.casefold()=="m_beard_00":
                        break
                else:
                    choices["no_beard"]={"value":"no_beard","selector":"manual absence",
                                         "rule":"preview without beard","file":""}
            if choices:
                options[key]=sorted(choices.values(),key=lambda x:x["value"].casefold())
            if recorded or (not self.head_gender(soul) and key in ("head","body","hair")):
                required.append(key)
        status="selected" if required and all(k in options for k in required) else "static" if not required else "unsupported"
        return dict(gender=gender,fixed=fixed,options=options,required=required,status=status)

    def clothing_leaves(self, preset, seen=(), evidence=()):
        """Follow actual nested inventory references and retain the choosing pool."""
        ident=normid(preset)
        if ident in seen or len(seen)>=30 or ident not in self.ix.inventory:
            return
        n=self.ix.inventory[ident]
        here=evidence+({"inventory":aget(n,"Name"),"mode":aget(n,"Mode") or "default"},)
        for el in n:
            value=aget(el,"Name")
            if not value:
                continue
            if el.tag=="ClothingPresetRef":
                yield value,here
            elif el.tag=="InventoryPresetRef":
                yield from self.clothing_leaves(value,seen+(ident,),here)

    @lru_cache(maxsize=512)
    def outfit_pool(self,soul,gender):
        ix=self.ix
        static,base,alts=ix.outfit_sources(soul)
        roots=[(v,"", "",True) for v in static]
        if not roots:
            roots=[(v,rule,path,self.context(mode,root,soul,gender))
                   for mode,root,kind,v,rule,path in self.equip_rules]
            roots=[r for r in roots if r[3] in (True,"random")]
        found={}
        for inv,rule,path,mode in roots:
            for name,chain in self.clothing_leaves(inv):
                p=ix.outfits.get(normid(name))
                if not p or normid(p["gender"])!=normid(gender):
                    continue
                id=p["name"]
                kind="pool" if rule or len(base)>1 or any(normid(v["mode"])!="default" for v in chain) else "base"
                proof=dict(chain=chain, rule=rule, file=path, condition=mode)
                if id in found:
                    found[id]["sources"].append(proof)
                else:
                    found[id]=dict(id=id,kind=kind,sources=[proof])
        for name in sorted(alts):
            p=ix.outfits.get(normid(name))
            if p and normid(p["gender"])==normid(gender):
                found.setdefault(p["name"],dict(id=p["name"],kind="related",sources=[]))
        return dict(outfits=list(found.values()),inventory=[r[0] for r in roots if r[0]],
                    unresolved_defaults=[n for n in base if normid(n) not in {normid(k) for k in found}])

    def select_appearance(self,soul,explicit):
        info=self.appearance(soul)
        if info["status"]=="unsupported":
            raise ValueError("No verifiable offline appearance candidate for "+soul)
        if missing:=set(info["required"])-explicit.keys():
            raise ValueError("Explicit variant required (not read from game/save): "+", ".join(sorted(missing)))
        chosen={}
        for key,value in explicit.items():
            row=next((x for x in info["options"].get(key,()) if normid(x["value"])==normid(value)),None)
            if not row:
                raise ValueError(f"{key}={value} is not a selectable game candidate for {soul}")
            chosen[LOOK_KEYS[key]]=row
        return chosen,info
