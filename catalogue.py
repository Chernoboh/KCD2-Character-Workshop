"""Resolve localized names and enumerate explicitly selectable offline outfits."""
from collections import defaultdict
from pathlib import Path
import re
import unicodedata as ud
import xml.etree.ElementTree as ET
import zipfile

LANGS = ("Russian", "English", "Czech")
FIELDS = ("ui_name_string_name", "skald_character_full_name_string_name")
TABLE = "libs/tables/skald/skald_character.xml"


def search_key(text):
    text = ud.normalize("NFKD", text.casefold())
    return " ".join(re.sub(r"[^\w]+|_", " ", "".join(c for c in text if not ud.combining(c))).split())


class Catalogue:
    def __init__(self, index, game, preferred=None):
        from variants import VariantIndex
        self.ix = index
        self.variants = VariantIndex(index)
        self.names = {}
        self.languages = []
        self.notes = []
        skald = {}
        if TABLE in index.a.files:
            for e in index.a.xml(TABLE).iter("skald_character"):
                if s := e.get("skald_character_name"):
                    skald[s.casefold()] = [e.get(f, "").lstrip("@").casefold() for f in FIELDS]
        wanted = {k for keys in skald.values() for k in keys if k}
        available = {p.name.casefold(): p for p in (game / "Localization").glob("*.pak")}
        priorities=tuple(dict.fromkeys((preferred,*LANGS))) if preferred else LANGS
        for lang in priorities:
            path = available.get(f"{lang.lower()}_xml.pak")
            if not path:
                self.notes.append(f"Нет архива локализации: {lang}")
                continue
            try:
                self.names[lang] = self.read_names(path, wanted)
                if self.names[lang]:
                    self.languages.append(lang)
            except (OSError, ValueError, ET.ParseError, zipfile.BadZipFile, RuntimeError) as e:
                self.notes.append(f"Локализация {lang}: {e}")
        self.rows = {}
        for soul in index.ids.keys() | index.styles.keys():
            rec = index.ids.get(soul, {})
            sid = rec.get("skald_character_name", "")
            keys = skald.get(sid.casefold(), [])
            names = {lang: list(dict.fromkeys(t[k] for k in keys if t.get(k)))
                     for lang, t in self.names.items()}
            labels = list(dict.fromkeys(n for lang in priorities for n in names.get(lang, ())))
            static = self.variants.head_gender(soul)
            human = self.variants.human_gender(soul)
            gender = static or human
            keywords = self.variants.keywords(soul,gender)
            name=(labels or [rec.get("soul_name", soul)])[0]
            role=(keywords or ("",))[0]
            self.rows[soul] = dict(soul=soul, skald=sid, uuid=rec.get("soul_id", ""),
                                   labels=labels, name=name, role=role, keywords=keywords,
                                   faction=rec.get("factionName",""), gender=gender,
                                   supported=bool(gender), status="static" if static else "possible" if human else "unsupported")

    @staticmethod
    def read_names(path, wanted, only_file=None):
        out = {}
        with zipfile.ZipFile(path) as z:
            members = [x for x in z.infolist() if x.filename.lower().endswith(".xml")
                       and (only_file is None or x.filename.rsplit("/", 1)[-1].casefold() == only_file)
                       and x.file_size <= 96 * 1024**2]
            for member in sorted(members, key=lambda x: ("text_ui_soul" not in x.filename, x.filename)):
                if wanted <= out.keys():
                    break
                with z.open(member) as f:
                    for _, node in ET.iterparse(f, events=("end",)):
                        if node.tag.rsplit("}", 1)[-1] != "Row":
                            continue
                        cells = ["".join(el.itertext()).strip() for el in node
                                 if el.tag.rsplit("}", 1)[-1] == "Cell"]
                        if len(cells) >= 2 and (k := cells[0].lstrip("@").casefold()) in wanted:
                            val = cells[-1] if cells[-1] else cells[1]
                            if val and val != cells[0] and not val.startswith("@"):
                                out.setdefault(k, val)
                        node.clear()
        return out

    def search(self, query="", limit=100, role_translation=None):
        from workshop import ALIASES, normid
        q = search_key(query)
        raw = normid(query)
        alias = normid(ALIASES.get(raw, ""))
        hits = []
        for soul, row in self.rows.items():
            labels = [search_key(n) for n in row["labels"]]
            ids = [search_key(row[k]) for k in ("soul", "skald", "uuid")]
            if not q:
                if not row["labels"] and not row["role"]:
                    continue
                rank = 0
            elif raw == soul or raw == normid(row["uuid"]):
                rank = 0
            elif q in labels or (alias and alias in (soul, normid(row["skald"]))) or raw == normid(row["skald"]):
                rank = 1
            elif any(s.startswith(q) for s in labels):
                rank = 2
            elif any(all(any(word.startswith(t) for word in s.split()) for t in q.split()) for s in labels):
                rank = 3
            elif any(q in search_key(k) or (role_translation and q in search_key(role_translation(k)))
                     for k in row["keywords"]):
                rank = 4
            elif any(all(any(word.startswith(t) for word in s.split()) for t in q.split()) for s in ids):
                rank = 5
            else:
                continue
            hits.append((rank, not row["supported"], search_key(row["name"]), soul, row))
        hits.sort(key=lambda hit: hit[:4])
        return dict(total=len(hits), languages=self.languages, notes=self.notes,
                    matches=[hit[-1] for hit in hits[:limit]])

    def wardrobe(self, soul):
        data = self.rows[soul]
        look = self.variants.appearance(soul)
        wardrobe = self.variants.outfit_pool(soul, look["gender"]) if look["gender"] else {
            "outfits": [], "inventory": [], "unresolved_defaults": []}
        return dict(character=data, look=look, **wardrobe,
                    runtime_note="A requested candidate is not the appearance generated in a save or quest.")
