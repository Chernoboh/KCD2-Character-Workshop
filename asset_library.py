"""Export catalogued original game assets without creating a character or rendering previews."""
from collections import defaultdict
import csv
from fnmatch import fnmatchcase
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from workshop import ROOT, VER, Extractor, aget, inline, js, normid, checked_tools, blender_build

GROUPS={
 "female-heads":("Female","Head"), "male-heads":("Male","Head"),
 "female-hair":("Female","Hair"), "male-hair":("Male","Hair"),
 "female-bodies":("Female","Body"), "male-bodies":("Male","Body"),
 "female-clothing":("Female","Clothing"), "female-garments":("Female","Clothing"),
 "female-shoes":("Female","Clothing"), "female-accessories":("Female","Clothing"),
}
OP={"Head":"setHead","Hair":"setHair","Body":"setBody"}
CLOTHING_TYPES={"female-shoes":"shoes","female-accessories":"accessories",
                "female-garments":"garments"}
ACCESSORY_PARTS={"head","neck","face","waist","ears","finger","hands"}


def human(index,e):
    return next((aget(x,"Race").casefold() for x in reversed(index.ancestors(e)) if aget(x,"Race")), "")=="human"


def stable(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))


def wearable_bucket(parts):
    slots={r["part"].casefold() for r in parts}
    if slots and slots <= {"feet"}:
        return "shoes"
    if slots and slots <= ACCESSORY_PARTS:
        return "accessories"
    return "garments"


def clothing_sources(ix,gender):
    """Trace actual female equipment presets without simulating a random choice."""
    from variants import VariantIndex
    v=VariantIndex(ix)
    preset_clothing={}
    game_items=defaultdict(list)
    no_wearable=[]
    for item in ix.items.values():
        n=item.get("Name") or item.get("Id") or ""
        comp=normid(item.get("Clothing",""))
        if comp and n:
            game_items[comp].append(n)
    for k,outfit in ix.outfits.items():
        if normid(outfit["gender"])!=normid(gender):
            continue
        preset_clothing[k]={normid(ix.items[i].get("Clothing","")) for i in outfit["items"] if i in ix.items} - {""}
    resolutions={}
    def leaves(root):
        if root not in resolutions:
            records=[]
            for item,chain in v.clothing_leaves(root):
                for comp in sorted(preset_clothing.get(normid(item),())):
                    records.append((comp,item,chain))
            resolutions[root]=records
        return resolutions[root]
    shared=defaultdict(dict)
    references=defaultdict(list)
    souls=[q for q in ix.ids if v.human_gender(q)==gender]
    for q in souls:
        roots=set(x[0] for x in ix.equip.get(q,()))
        if override:=ix.ids[q].get("inventory_preset_override"):
            roots={override}
        for root in sorted(roots):
            for comp,preset,_ in leaves(root):
                rec=(q,preset)
                if rec not in references[comp]:
                    references[comp].append(rec)
    for mode,root,_kind,preset,rule,path in v.equip_rules:
        if not any(v.context(mode,root,q,gender) in (True,"random") for q in souls):
            continue
        for comp,clothing,chain in leaves(preset):
            evidence=dict(inventory=preset,clothing_preset=clothing,rule=rule,file=path,chain=chain)
            shared[comp].setdefault((preset,clothing,rule),evidence)
    for comp in sorted(game_items):
        if comp not in {"ring","necklace","pouch"}:
            continue
        components=[e for e in ix.components.get(comp,[]) if e.tag=="Clothing"]
        if not any(ix.gender(e)==gender and human(ix,e) for e in components):
            no_wearable.append(dict(component=comp,items=sorted(set(game_items[comp])),
                              reason="Item category has no dedicated female wearable mesh in CharacterComponent"))
    return references,shared,game_items,no_wearable


def localized_item_labels(ix,game,preferred="russian"):
    from catalogue import Catalogue
    keys=defaultdict(set)
    for row in ix.items.values():
        if comp:=row.get("Clothing"):
            key=normid(row.get("UIName","").lstrip("@"))
            if key:
                keys[normid(comp)].add(key)
    lang_maps={}
    warnings=[]
    lookup={p.name.casefold():p for p in (game/"Localization").glob("*.pak")}
    wanted=set().union(*keys.values())
    for name in dict.fromkeys((preferred.casefold(),"russian","english")):
        if path:=lookup.get(name+"_xml.pak"):
            try:
                lang_maps[name]=Catalogue.read_names(path,wanted,"text_ui_items.xml")
            except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,ET.ParseError) as e:
                warnings.append(name+": "+str(e))
    out={comp:{lang:sorted({table[k] for k in ks if k in table}) for lang,table in lang_maps.items()}
         for comp,ks in keys.items()}
    return out,warnings


def catalogue_groups(ix, group, npc_names=None, item_labels=None):
    if group not in GROUPS:
        raise ValueError("Unknown asset library: "+group)
    gender,kind=GROUPS[group]
    op=OP.get(kind)
    clothing=kind=="Clothing"
    clothing_refs,clothing_pool,item_names,metadata_only=clothing_sources(ix,gender) if clothing else ({},{},{},[])
    names=npc_names or {}
    labels=item_labels or {}
    uses=defaultdict(set)
    pool_templates={}
    filename={"Head":"heads.xml","Hair":"hair.xml","Body":"bodies.xml"}.get(kind,"")
    rule_file="libs/storm/appearance/common/"+filename
    if filename and rule_file in ix.a.files:
        for rule in ix.a.xml(rule_file).iter("rule"):
            selectors=rule.find("selectors")
            operations=rule.find("operations")
            if selectors is None or operations is None or len(selectors)!=1:
                continue
            if selectors[0].tag!=("isWoman" if gender=="Female" else "isMan"):
                continue
            for el in operations.findall(op):
                value=aget(el,"name")
                if value:
                    pool_templates[value.casefold()]=aget(rule,"name")
    for soul,records in ix.styles.items():
        for o,value,_rule,_source in records:
            if o==op and not any(ch in value for ch in "*?["):
                uses[value.casefold()].add(soul)
    rows={}
    excluded=[]
    placeholders={"head","f_head","hair","f_hair","body","f_body","no_hair","none"}
    for key,nodes in sorted(ix.components.items()):
        candidates=[e for e in nodes if e.tag==kind and ix.gender(e)==gender and human(ix,e)]
        if not candidates or key in placeholders:
            continue
        name=aget(candidates[0],"Name")
        if len(candidates)!=1:
            excluded.append({"component":name,"reason":"ambiguous component definitions"})
            continue
        try:
            parts,_=ix.comp(name,kind,gender)
            if not parts:
                raise ValueError("no skinned mesh")
            resolved=[]
            for row in parts:
                mesh=ix.a.resolve(row["mesh"])
                material=ix.a.resolve(row.get("mtl","")) if row.get("mtl") else None
                if not mesh:
                    raise ValueError("missing mesh: "+row["mesh"])
                if row.get("mtl") and not material:
                    raise ValueError("missing material: "+row["mtl"])
                resolved.append(dict(row,mesh=mesh,mtl=material,source=ix.a.source(mesh)))
        except ValueError as exc:
            excluded.append({"component":name,"reason":str(exc)})
            continue
        resolved.sort(key=lambda r:(r["part"],r["mesh"],r.get("mtl") or ""))
        bucket=wearable_bucket(resolved) if clothing else ""
        if group in CLOTHING_TYPES and bucket!=CLOTHING_TYPES[group]:
            continue
        geo=[(r["part"],r["mesh"]) for r in resolved]
        # Never merge identical geometry with different source materials, dyes or metadata.
        signature=stable([{k:r.get(k) for k in ("part","mesh","mtl","meta","features","layer","cloth_sim")} for r in resolved])
        if signature not in rows:
            rows[signature]=dict(id=inline(name)+"_"+sha256(signature.encode()).hexdigest()[:8],
                component=name,aliases=[],parts=resolved,geometry=geo,
                mesh_group=sha256(stable(geo).encode()).hexdigest()[:12],generic=False,
                pool_rules=[],exact_references=[],equipment_references=[],item_names=[],item_labels={},
                bucket=bucket,asset_warnings=["No source material for "+r["part"]+": "+r["mesh"]
                                             for r in resolved if not r["mtl"]] if clothing else [])
        item=rows[signature]
        if name!=item["component"]:
            item["aliases"].append(name)
        for template,rule in pool_templates.items():
            if fnmatchcase(key,template):
                item["generic"]=True
                source=dict(pattern=template,rule=rule,file=rule_file)
                if source not in item["pool_rules"]:
                    item["pool_rules"].append(source)
        item["exact_references"].extend(
            {"soul":s,"component":name,"name":names.get(s,"")} for s in sorted(uses[key]))
        if clothing:
            for evidence in clothing_pool.get(key,{}).values():
                item["generic"]=True
                if evidence not in item["pool_rules"]:
                    item["pool_rules"].append(evidence)
            item["equipment_references"].extend(
                dict(soul=s,preset=pr,component=name,name=names.get(s,"")) for s,pr in clothing_refs.get(key,()))
            item["item_names"]=sorted(set(item["item_names"])|set(item_names.get(key,())))
            for lang,texts in labels.get(key,{}).items():
                item["item_labels"][lang]=sorted(set(item["item_labels"].get(lang,()))|set(texts))
    geometry=defaultdict(int)
    for row in rows.values():
        geometry[row["mesh_group"]]+=1
    for row in rows.values():
        row["visual_variants_for_mesh"]=geometry[row["mesh_group"]]
    return dict(group=group,gender=gender,kind=kind,items=list(rows.values()),
                excluded=excluded,metadata_only=metadata_only)


def select(data,scope,filter_text="",exact_ids=None):
    items=data["items"]
    q=normid(filter_text)
    def matches(row):
        return not q or any(q in normid(i) for i in [row["component"],row["id"],*row["aliases"],*row["item_names"],
                 *(r["name"] for r in row["exact_references"]+row["equipment_references"]),
                 *(r["preset"] for r in row["equipment_references"]),
                 *(label for texts in row["item_labels"].values() for label in texts),
                 *(part["mesh"] for part in row["parts"])])
    rows=[r for r in items if (scope=="all" or (scope=="common" and r["generic"]) or
          (scope=="other" and not r["generic"])) and matches(r)]
    if exact_ids:
        wanted={normid(i) for i in exact_ids}
        chosen=[r for r in rows if wanted.intersection({normid(r["id"]),normid(r["component"]),
                                                        *(normid(v) for v in r["aliases"])})]
        covered={normid(v) for r in chosen for v in (r["id"],r["component"],*r["aliases"])}
        if missing:=wanted-covered:
            raise ValueError("Not in the selected asset library: "+", ".join(sorted(missing)))
        return chosen
    return rows


def write_csv(out,rows):
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(("ID","Component","Aliases","Generic rule","Mesh variants","Mesh files","Material files",
                         "Exact Soul IDs","Names","Item IDs","Localized item names","Wearable category","Inventory Soul IDs",
                         "Inventory presets","Status","File","Warnings","Error"))
        for r in rows:
            writer.writerow((r["id"],r["component"],"; ".join(r["aliases"]),r["generic"],
                r["visual_variants_for_mesh"],"; ".join(m for _,m in r["geometry"]),
                "; ".join(p["mtl"] or "" for p in r["parts"]),
                "; ".join(sorted({x["soul"] for x in r["exact_references"]})),
                "; ".join(sorted({x["name"] for x in r["exact_references"] if x["name"]})),
                "; ".join(r["item_names"]),"; ".join(sorted({t for texts in r["item_labels"].values() for t in texts})),r["bucket"],
                "; ".join(sorted({x["soul"] for x in r["equipment_references"]})),
                "; ".join(sorted({x["preset"] for x in r["equipment_references"]})),
                r["status"],r.get("file",""),
                "; ".join(r.get("validation",{}).get("warnings",r.get("asset_warnings",[]))),r.get("error","")))


def execute(ix,game,cfg,ns):
    from catalogue import Catalogue
    from ui_language import GAME_LANG
    preferred=GAME_LANG.get(ns.asset_locale,"Russian")
    c=Catalogue(ix,game,preferred=preferred)
    names={q:r["name"] for q,r in c.rows.items() if r["labels"]}
    if ns.asset_library not in GROUPS:
        raise ValueError("Unknown asset library: "+ns.asset_library)
    labels,notes=localized_item_labels(ix,game,preferred) if GROUPS[ns.asset_library][1]=="Clothing" else ({},[])
    data=catalogue_groups(ix,ns.asset_library,names,labels)
    rows=select(data,ns.asset_scope,ns.asset_filter,ns.asset_id)
    if ns.inspect:
        scopes={k:len(select(data,k)) for k in ("all","common","other")}
        print(json.dumps({**data,"scope_counts":scopes,"items":rows,"localization_warnings":notes},ensure_ascii=False))
        return 0
    if not rows:
        raise ValueError("No matching asset entries")
    blender,exe=checked_tools(cfg)
    base=Path(ns.output or cfg.get("output") or ROOT/"Exports").resolve()
    out=(base/("Assets_"+data["group"])).resolve()
    if out.is_relative_to(game) or out.is_relative_to(ix.a.data.resolve()):
        raise ValueError("Output must be outside the game")
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose a new output directory: "+str(out))
    if shutil.disk_usage(next(x for x in (out,*out.parents) if x.exists())).free<1024**3:
        raise ValueError("Free at least 1 GB on the output disk")
    out.mkdir(parents=True,exist_ok=True)
    (out/"Assets").mkdir()
    gender=data["gender"]
    g=gender.casefold()
    cdf=ix.a.resolve(f"humans/{g}/skeleton/{g}.cdf")
    if not cdf:
        raise ValueError("Missing skeleton CDF for "+gender)
    model=ix.a.xml(cdf).find("Model")
    skeleton=ix.a.resolve(model.get("File","")) if model is not None else None
    if not skeleton:
        raise ValueError("Missing skeleton for "+gender)
    base_row=dict(kind="Skeleton",part="skeleton",component=gender,mesh=skeleton,mtl=None,
              meta={},features={},source=ix.a.source(skeleton))
    report=dict(version=VER,group=data["group"],scope=ns.asset_scope,matched=len(rows),
                total_in_group=len(data["items"]),excluded=data["excluded"],
                metadata_only=data["metadata_only"],localization_warnings=notes,items=[])
    with tempfile.TemporaryDirectory(prefix="_build_",dir=out) as d:
        work=Path(d)
        e=Extractor(ix.a,work,cfg)
        cached_skel=None
        log_errors=out/"Errors"
        for n,entry in enumerate(rows,1):
            print(f'ASSET {n}/{len(rows)} {entry["component"]}',flush=True)
            folder=work/entry["id"]
            folder.mkdir()
            e.out=folder
            e.warnings=[]
            name=entry["id"]
            j=dict(version=VER,output=str(folder),name=name,render=False,asset_library=True,
                   asset_metadata=entry,soul=name,gender=gender,outfit=None,equipment=[],
                   warnings=list(entry["asset_warnings"]),
                   parts=[dict(cached_skel or base_row),*(dict(p) for p in entry["parts"])])
            row=dict(entry,status="failed")
            try:
                e.extract(j)
                e.convert(j,exe)
                cached_skel=dict(j["parts"][0])
                # Keep the cached skeleton DAE for later entries; other converted parts use per-entry folders.
                js(folder/"Job.json",j)
                result=blender_build(blender,folder,name)
                validation=json.loads((folder/"Validation.json").read_text(encoding="utf-8"))
                if not validation["packed_images"]:
                    if data["kind"]!="Clothing" or any(p["mtl"] for p in entry["parts"]):
                        raise ValueError("No textures packed; see Blender log")
                    validation["warnings"].append("Original geometry exported without textures; no source material defined")
                dst=out/"Assets"/(name+".blend")
                shutil.move(result,dst)
                row.update(status="ok",file="Assets/"+dst.name,validation=validation)
            except (OSError,ValueError,RuntimeError,ET.ParseError,subprocess.TimeoutExpired) as exc:
                description=str(exc)
                row["error"]=description.replace(str(folder),entry["id"])
                log_errors.mkdir(exist_ok=True)
                output=[row["error"]]
                if (folder/"Blender.log").is_file():
                    output.append((folder/"Blender.log").read_text(encoding="utf-8",errors="replace")[-14000:])
                for f in (folder/"Converted").rglob("*log"):
                    output.append(f.name+": "+f.read_text(encoding="utf-8",errors="replace")[-2400:])
                (log_errors/(name+".txt")).write_text("\n".join(output),encoding="utf-8")
                print("SKIP",entry["component"],row["error"],flush=True)
            report["items"].append(row)
            report["exported"]=sum(r["status"]=="ok" for r in report["items"])
            report["failed"]=n-report["exported"]
            js(out/"Library.json",report)
            write_csv(out/"Library.csv",report["items"])
    print(f'LIBRARY {report["exported"]} / {len(rows)}, errors: {report["failed"]}',flush=True)
    print("BATCH_OUT",out,flush=True)
    return 3 if report["failed"] else 0
