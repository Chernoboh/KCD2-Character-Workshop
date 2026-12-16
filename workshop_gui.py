"""Windows UI for the local KCD2 Character Workshop."""
from datetime import datetime
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from ui_language import translate, LANGUAGES, GAME_LANG
from workshop_theme import WorkshopTheme
from window_brand import apply_windows_icon
from catalogue import Catalogue, search_key
from workshop import Archive, Index, settings, ROOT, RESOURCE_ROOT, cli_command

CFG = ROOT / "workshop.json"
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
FIND_LIMIT = 250
FAMILIAR_PRESETS = {
    "f_ttkc_woman_10": "Повседневный",
    "f_ttkc_woman_10_m05": "Свадебный",
}


class App:
    def __init__(self, window):
        self.w = window
        self.w.title("KCD2 Character Workshop | 0.4.4")
        self.docs_root=ROOT
        self.window_icon=False
        if sys.platform=="win32" and (RESOURCE_ROOT/"Workshop.ico").is_file():
            try:
                icon=RESOURCE_ROOT/"Workshop.ico"
                self.w.iconbitmap(default=str(icon))
                self.w.iconbitmap(str(icon))
                self.w.bind("<Map>",lambda event:apply_windows_icon(self.w,icon) if event.widget is self.w else None,add="+")
                self.w.after_idle(lambda:apply_windows_icon(self.w,icon))
                self.window_icon=True
            except tk.TclError:
                pass
        self.w.geometry("1050x770")
        self.w.minsize(880, 650)
        self.results = queue.Queue()
        self.busy = False
        self.last = None
        self.catalogue = None
        self.catalogue_path = None
        self.character = None
        self.presets = {}
        self.look = {}
        self.variant_selection = {}
        try:
            self.cfg = settings()
        except (OSError, ValueError):
            self.cfg = {}
        self.lang = self.cfg.get("language","ru") if self.cfg.get("language") in LANGUAGES else "ru"
        self.theme=WorkshopTheme(self.w,self.cfg.get("theme","dark"))
        self.make_ui()
        self.w.after(65, self.poll)
        if not self.cfg.get("setup_checked"):
            self.w.after(280, self.setup_check)

    def t(self, value):
        return translate(self.lang, value)

    def switch_theme(self, _event=None):
        target=next((k for k,label in self.theme_choices.items() if label==self.theme_var.get()),None)
        if target is None or target==self.theme.name:
            return
        self.theme.set(target)
        self.cfg["theme"]=target
        try:
            self.save_config()
        except OSError as exc:
            self.status.set(str(exc))

    def switch_language(self, _event=None):
        target=next((k for k,label in LANGUAGES.items() if label==self.language_var.get()), None)
        if self.busy or not target or self.lang==target:
            return
        query=self.search_term.get()
        render=self.render.get()
        log=self.log.get("1.0","end-1c")
        self.pending_pick=(self.character,self.presets.get(self.outfit_label.get()),dict(self.variant_selection))
        current={k:v.get() for k,v in self.paths.items()}
        self.lang=target
        self.cfg["language"]=target
        try:
            self.save_config()
        except OSError as exc:
            self.status.set(str(exc))
        self.panel.destroy()
        self.character=None
        self.presets={}
        self.look={}
        self.variant_selection={}
        self.make_ui()
        for k,v in current.items():
            self.paths[k].set(v)
        self.search_term.set(query)
        self.render.set(render)
        if log:self.log_text(log)
        if query.strip() or self.pending_pick[0]:
            self.search()

    def setup_check(self):
        if getattr(self,"setup_busy",False):
            return
        self.setup_busy=True
        paths={k:v.get().strip() for k,v in self.paths.items()}
        self.setup_button.configure(state="disabled")
        self.status.set(self.t("Проверяю установку…"))
        def run():
            from converter_setup import install_converter
            from ui_language import verify_setup
            error=None
            chosen=None
            try:
                from workshop import ROOT as install_root
                chosen, _ = install_converter(install_root, paths.get("converter"),
                    status=lambda msg:self.results.put(("setup_status",msg)))
            except (OSError,ValueError) as exc:
                error=str(exc)
            checked=dict(paths)
            if chosen:
                checked["converter"]=str(chosen)
            rows=verify_setup(checked)
            self.results.put(("setup",(rows,paths.get("converter",""),chosen,error)))
        threading.Thread(target=run,daemon=True).start()

    def setup_result(self, result):
        rows,original,chosen,error=result
        changed=self.paths["converter"].get().strip()!=original
        if chosen and not changed:
            self.paths["converter"].set(str(chosen))
        self.setup_busy=False
        self.setup_button.configure(state="normal")
        self.last_setup=rows
        self.status.set(self.t("Установка проверена"))
        win=tk.Toplevel(self.w)
        self.setup_window=win
        win.title(self.t("Установка проверена"))
        win.transient(self.w)
        p=ttk.Frame(win,padding=18)
        p.pack(fill="both",expand=True)
        for label,status,path in rows:
            ttk.Label(p,text=self.t(label)+": "+self.t(status)).pack(anchor="w")
            if path:
                ttk.Label(p,text=path,wraplength=640).pack(anchor="w",pady=(0,5))
        if error:
            ttk.Label(p,text=self.t("Converter download failed. Use Check setup to retry, or select the official portable executable."),
                      wraplength=640).pack(anchor="w",pady=(5,2))
            ttk.Label(p,text=error,wraplength=640).pack(anchor="w")
        if changed or any(status!="Найдено" for _,status,_ in rows):
            ttk.Label(p,text=self.t("Укажи файлы в основном окне и повтори проверку.")).pack(anchor="w",pady=8)
        else:
            try:
                self.cfg["setup_checked"]=True
                self.save_config()
            except OSError as exc:
                self.log_text(str(exc)+"\\n")
        ttk.Button(p,text=self.t("Закрыть"),command=win.destroy,style="Accent.TButton").pack(anchor="e",pady=7)
        self.theme.refresh(win)

    def make_ui(self):
        self.panel=p=ttk.Frame(self.w,padding=(16,14))
        p.pack(fill="both",expand=True)
        p.columnconfigure(0,weight=1)
        p.rowconfigure(1,weight=5,minsize=300)
        p.rowconfigure(3,weight=2,minsize=110)

        header=ttk.Frame(p,style="Header.TFrame",padding=(14,11))
        header.grid(row=0,column=0,sticky="ew",pady=(0,12))
        header.columnconfigure(1,weight=1)
        ttk.Label(header,text="CW",style="Mark.TLabel").grid(row=0,column=0,rowspan=2,sticky="w",padx=(0,12))
        ttk.Label(header,text="KCD2 Character Workshop",style="Header.TLabel").grid(row=0,column=1,sticky="w")
        h=ttk.Frame(header,style="Header.TFrame")
        h.grid(row=1,column=1,sticky="w",pady=(2,0))
        ttk.Label(h,text="0.4.4",style="Badge.TLabel").pack(side="left",padx=(0,9))
        ttk.Label(h,text=self.t("Desktop Workshop")+"  ·  Blender",style="HeaderSub.TLabel").pack(side="left")
        toolbar=ttk.Frame(header,style="Header.TFrame")
        toolbar.grid(row=0,column=2,rowspan=2,sticky="e",padx=(6,0))
        ttk.Label(toolbar,text=self.t("Theme"),style="HeaderSub.TLabel").grid(row=0,column=0,sticky="w",padx=(0,9))
        ttk.Label(toolbar,text=self.t("Language"),style="HeaderSub.TLabel").grid(row=0,column=1,sticky="w")
        self.theme_choices={"dark":self.t("Dark"),"light":self.t("Light")}
        self.theme_var=tk.StringVar(value=self.theme_choices[self.theme.name])
        self.theme_menu=ttk.Combobox(toolbar,textvariable=self.theme_var,values=list(self.theme_choices.values()),width=11,state="readonly")
        self.theme_menu.grid(row=1,column=0,padx=(0,8))
        self.theme_menu.bind("<<ComboboxSelected>>", self.switch_theme)
        self.language_var=tk.StringVar(value=LANGUAGES[self.lang])
        self.languages=ttk.Combobox(toolbar,textvariable=self.language_var,values=list(LANGUAGES.values()),width=12,state="readonly")
        self.languages.grid(row=1,column=1)
        self.languages.bind("<<ComboboxSelected>>", self.switch_language)
        self.info_button=ttk.Button(toolbar,text="ⓘ",width=3,command=self.open_docs)
        self.info_button.grid(row=1,column=2,padx=(8,0))

        split=ttk.Frame(p)
        split.grid(row=1,column=0,sticky="nsew")
        split.columnconfigure(0,weight=5)
        split.columnconfigure(1,weight=2,minsize=270)
        split.rowconfigure(0,weight=1)
        main=ttk.Frame(split,style="Card.TFrame",padding=(12,9))
        main.grid(row=0,column=0,sticky="nsew",padx=(0,10))
        main.columnconfigure(0,weight=1);main.rowconfigure(3,weight=1)
        ttk.Label(main,text=self.t("Character export"),style="Section.Card.TLabel").grid(row=0,column=0,columnspan=2,sticky="w")
        ttk.Label(main,text=self.t("Имя / Soul ID"),style="Help.Card.TLabel").grid(row=1,column=0,columnspan=2,sticky="w",pady=(6,0))
        self.search_term=tk.StringVar()
        entry=ttk.Entry(main,textvariable=self.search_term)
        entry.grid(row=2,column=0,sticky="ew",pady=(2,5))
        entry.bind("<Return>",lambda _:self.search())
        self.search_button=ttk.Button(main,text=self.t("Найти"),command=self.search)
        self.search_button.grid(row=2,column=1,sticky="ew",padx=(7,0),pady=(2,5))
        entry.focus_set()
        pane=ttk.Frame(main,style="Card.TFrame")
        pane.grid(row=3,column=0,columnspan=2,sticky="nsew",pady=(1,3))
        pane.columnconfigure(0,weight=1);pane.rowconfigure(0,weight=1)
        self.matches=ttk.Treeview(pane,columns=("name","soul","status"),show="headings",selectmode="browse",height=5)
        for k,label,width,mn in (("name",self.t("Имя в игре"),185,100),("soul","Soul ID",155,105),
                                 ("status",self.t("Сборка"),145,90)):
            self.matches.heading(k,text=label)
            self.matches.column(k,width=width,minwidth=mn)
        self.matches.grid(row=0,column=0,sticky="nsew")
        sb=ttk.Scrollbar(pane,command=self.matches.yview);sb.grid(row=0,column=1,sticky="ns")
        self.matches.configure(yscrollcommand=sb.set)
        self.matches.bind("<<TreeviewSelect>>",self.on_pick)
        ttk.Label(main,text=self.t("Наряд"),style="Help.Card.TLabel").grid(row=4,column=0,columnspan=2,sticky="w",pady=(3,1))
        self.outfit_label=tk.StringVar()
        self.outfit=ttk.Combobox(main,textvariable=self.outfit_label,state="disabled")
        self.outfit.grid(row=5,column=0,columnspan=2,sticky="ew")
        self.outfit_hint=tk.StringVar(value=self.t("Введи имя или роль, например «горожанка», «стражник» или «торговец»."))
        hint=ttk.Label(main,textvariable=self.outfit_hint,style="Help.Card.TLabel",wraplength=460)
        hint.grid(row=6,column=0,columnspan=2,sticky="ew",pady=(3,0))
        main.bind("<Configure>",lambda e:hint.configure(wraplength=max(180,e.width-28)))

        side=ttk.Frame(split,style="Card.TFrame",padding=(12,9))
        side.grid(row=0,column=1,sticky="nsew")
        side.columnconfigure(0,weight=1)
        ttk.Label(side,text=self.t("Workspace"),style="Section.Card.TLabel").grid(row=0,column=0,columnspan=2,sticky="w")
        self.paths={}
        labels=(("game",self.t("Папка игры")),("blender","Blender 4.5"),("converter","Cryengine Converter"),("output",self.t("Папка результатов")))
        for i,(key,label) in enumerate(labels):
            r=1+i*2
            v=self.paths[key]=tk.StringVar(value=self.cfg.get(key) or (str(ROOT/"Exports") if key=="output" else ""))
            ttk.Label(side,text=label,style="Help.Card.TLabel").grid(row=r,column=0,columnspan=2,sticky="w",pady=(5,0))
            ttk.Entry(side,textvariable=v,width=19).grid(row=r+1,column=0,sticky="ew",pady=(1,1))
            ttk.Button(side,text=self.t("Выбрать"),command=lambda k=key:self.browse(k)).grid(row=r+1,column=1,sticky="ew",padx=(6,0))
        self.setup_button=ttk.Button(side,text=self.t("Проверка установки…"),command=self.setup_check)
        self.setup_button.grid(row=9,column=0,columnspan=2,sticky="ew",pady=(9,2))
        if getattr(self,"setup_busy",False):
            self.setup_button.configure(state="disabled")
        self.render=tk.BooleanVar(value=True)
        ttk.Checkbutton(side,text=self.t("Сделать превью после сборки"),variable=self.render,
                        style="Card.TCheckbutton").grid(row=10,column=0,columnspan=2,sticky="w")

        bar=ttk.Frame(p)
        bar.grid(row=2,column=0,sticky="ew",pady=(10,8))
        self.check_button=ttk.Button(bar,text=self.t("Проверить комплект"),command=lambda:self.export("inspect"))
        self.build_button=ttk.Button(bar,text=self.t("Собрать .blend"),command=lambda:self.export("build"),style="Accent.TButton")
        self.open_button=ttk.Button(bar,text=self.t("Открыть результат"),command=self.open_result)
        self.variant_button=ttk.Button(bar,text=self.t("Варианты внешности…"),command=self.open_variants)
        self.library_button=ttk.Button(bar,text=self.t("Библиотеки ассетов…"),command=self.open_library,style="Accent.TButton")
        for i,b in enumerate((self.build_button,self.check_button,self.variant_button,self.open_button,self.library_button)):
            bar.columnconfigure(i,weight=1 if i in (0,4) else 0)
            b.grid(row=0,column=i,sticky="ew",padx=(0,5 if i<4 else 0))

        logs=ttk.Frame(p,style="Card.TFrame",padding=(12,7))
        logs.grid(row=3,column=0,sticky="nsew")
        logs.columnconfigure(0,weight=1);logs.rowconfigure(1,weight=1)
        ttk.Label(logs,text=self.t("Export log"),style="Section.Card.TLabel").grid(row=0,column=0,sticky="w",pady=(0,4))
        self.log=tk.Text(logs,height=4,wrap="word",state="disabled")
        self.log.grid(row=1,column=0,sticky="nsew")
        scr=ttk.Scrollbar(logs,command=self.log.yview)
        scr.grid(row=1,column=1,sticky="ns")
        self.log.configure(yscrollcommand=scr.set)
        self.status=tk.StringVar(value=self.t("Готово к поиску"))
        ttk.Label(p,textvariable=self.status,style="Status.TLabel").grid(row=4,column=0,sticky="w",pady=(6,0))
        self.theme.refresh(self.w)
        self.set_actions()

    def browse(self, key):
        selected = filedialog.askdirectory(parent=self.w) if key in ("game", "output") else filedialog.askopenfilename(
            parent=self.w, filetypes=[(self.t("Программы Windows"), "*.exe")])
        if selected:
            self.paths[key].set(selected)

    def set_actions(self):
        ready = bool(not self.busy and self.presets)
        complete = set(self.look.get("required", ())) <= self.variant_selection.keys()
        self.variant_button.configure(state="normal" if not self.busy and self.look.get("options") and self.presets else "disabled")
        self.search_button.configure(state="disabled" if self.busy else "normal")
        self.languages.configure(state="disabled" if self.busy else "readonly")
        self.library_button.configure(state="disabled" if self.busy else "normal")
        self.outfit.configure(state="readonly" if ready else "disabled")
        for b in (self.check_button, self.build_button):
            b.configure(state="normal" if ready and complete else "disabled")

    def game(self):
        raw = self.paths["game"].get().strip()
        if not raw:
            raise ValueError(self.t("Укажи папку игры."))
        path = Path(raw).expanduser().resolve()
        return path.parent if path.name.casefold() == "data" else path

    def save_config(self):
        cfg = {**self.cfg, **{k: v.get().strip() for k, v in self.paths.items()}}
        persisted=dict(cfg)
        for k in ("converter","pillow","output"):
            if cfg.get(k):
                path=Path(cfg[k])
                if path.is_absolute() and path.is_relative_to(ROOT):
                    persisted[k]=str(path.relative_to(ROOT))
        CFG.write_text(json.dumps(persisted, ensure_ascii=False, indent=2), encoding="utf-8")
        self.cfg = cfg
        return cfg

    def log_text(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def search(self):
        if self.busy:
            return
        try:
            game = self.game()
            if not (game / "Data").is_dir():
                raise ValueError(self.t("В выбранной папке нет каталога Data."))
            self.save_config()
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))
            return
        query = self.search_term.get().strip()
        self.matches.delete(*self.matches.get_children())
        self.character = None
        self.presets = {}
        self.outfit_label.set("")
        self.look = {}
        self.variant_selection = {}
        self.busy = True
        self.set_actions()
        self.status.set(self.t("Читаю каталог игры…") if self.catalogue_path != (game,GAME_LANG[self.lang]) else self.t("Ищу…"))
        locale=GAME_LANG[self.lang]
        old_catalogue = self.catalogue if self.catalogue_path == (game,locale) else None

        def work():
            try:
                cat = old_catalogue
                if cat is None:
                    arc = Archive(game / "Data")
                    try:
                        cat = Catalogue(Index(arc), game, preferred=locale)
                    finally:
                        arc.close()
                self.results.put(("search", ((game,locale), cat, query, cat.search(query, FIND_LIMIT, role_translation=self.t))))
            except Exception as exc:
                self.results.put(("error", self.t("Ошибка каталога: ")+str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def on_pick(self, _event=None):
        selection = self.matches.selection()
        char = selection[0] if selection else None
        if char == self.character and self.look:
            return
        self.character = char
        self.presets = {}
        self.look = {}
        self.variant_selection = {}
        self.outfit_label.set("")
        if not char or not self.catalogue:
            self.outfit.configure(values=[])
            self.set_actions()
            return
        ward = self.catalogue.wardrobe(char)
        self.look = ward["look"]
        if self.look["status"] == "unsupported":
            hint = self.t("Не удалось получить подтверждённые варианты внешности из игровых правил. Сейв и квест не угадываются.")
        else:
            for rec in ward["outfits"]:
                pid = rec["id"]
                title = FAMILIAR_PRESETS.get(pid.casefold())
                tag = {"base":self.t("Основной"),"related":self.t("Вариант пресета"),"pool":self.t("Из игрового набора")}[rec["kind"]]
                self.presets[f"{self.t(title) if title else tag} · {pid}"] = pid
            hint = self.t("Выбери вариант наряда. Наряд из сохранения или квеста не определяется.")
            if not self.look["required"]:
                defaults = [x for x in ward["outfits"] if x["kind"] == "base"]
                if len(defaults) == 1 and not ward["unresolved_defaults"]:
                    self.outfit_label.set(next(k for k,v in self.presets.items() if v==defaults[0]["id"]))
                self.presets[self.t("Ручной выбор пресета…")] = "__manual__"
                if len(self.presets) == 1:
                    self.outfit_label.set(self.t("Ручной выбор пресета…"))
                    hint = self.t("Нет подтверждённого штатного наряда. Можно указать точный пресет вручную.")
            elif not self.presets:
                hint = self.t("У облика есть варианты, но подходящий инвентарь нельзя вывести из доступных правил.")
            else:
                hint = self.t("Точный облик генерирует игра. Выбери наряд и нажми «Варианты внешности…».")
        self.outfit.configure(values=list(self.presets))
        self.outfit_hint.set(hint)
        if self.look.get("required") and self.presets:
            self.status.set(self.t("Нужно явно выбрать детали внешности"))
        self.set_actions()

    def apply_variants(self, choices):
        if not set(self.look["required"]) <= choices.keys():
            raise ValueError(self.t("Выбери все обязательные детали."))
        for k,v in choices.items():
            if v not in {r["value"] for r in self.look["options"].get(k,())}:
                raise ValueError(self.t("Недоступный вариант: ")+str(v))
        self.variant_selection = dict(choices)
        self.set_actions()
        self.status.set(self.t("Внешность выбрана, это один из вариантов, а не облик из сейва"))

    def open_variants(self):
        if not self.look.get("options") or self.busy:
            return
        win = tk.Toplevel(self.w)
        win.title(self.t("Варианты внешности"))
        win.transient(self.w)
        pane = ttk.Frame(win,padding=14)
        pane.pack(fill="both",expand=True)
        pane.columnconfigure(1,weight=1)
        ttk.Label(pane,text=self.t("Это выбор из игровых ресурсов, а не внешность из сохранения."),wraplength=430).grid(
            row=0,column=0,columnspan=2,sticky="w",pady=(0,8))
        names={"head":self.t("Голова"),"hair":self.t("Волосы"),"body":self.t("Тело"),"beard":self.t("Борода"),"underwear":self.t("Нижняя одежда")}
        fields={}
        for i,k in enumerate(names,1):
            rules=self.look["options"].get(k)
            current=self.look["fixed"].get(k)
            if not rules and not current:
                continue
            required=k in self.look["required"]
            ttk.Label(pane,text=names[k]+(" *" if required else "")).grid(row=i,column=0,sticky="w",padx=(0,8))
            if current:
                ttk.Label(pane,text=current).grid(row=i,column=1,sticky="w",pady=2)
            else:
                var=fields[k]=tk.StringVar(value=self.variant_selection.get(k,""))
                vals=[r["value"] for r in rules]
                if not required:vals=[""]+vals
                ttk.Combobox(pane,textvariable=var,values=vals,state="readonly",width=40).grid(row=i,column=1,sticky="ew",pady=2)
        err=tk.StringVar()
        ttk.Label(pane,textvariable=err).grid(row=6,column=0,columnspan=2,sticky="w",pady=5)
        def apply():
            try:
                self.apply_variants({k:v.get() for k,v in fields.items() if v.get()})
            except ValueError as exc:
                err.set(str(exc))
                return
            win.destroy()
        ttk.Button(pane,text=self.t("Применить"),command=apply).grid(row=7,column=1,sticky="e")
        win.protocol("WM_DELETE_WINDOW",win.destroy)
        self.theme.refresh(win)
        win.grab_set()

    def open_docs(self):
        win=tk.Toplevel(self.w)
        win.title("KCD2 Character Workshop | Docs")
        win.geometry("785x650")
        win.transient(self.w)
        if self.window_icon:win.iconbitmap(str(RESOURCE_ROOT/"Workshop.ico"))
        outer=ttk.Frame(win,padding=14)
        outer.pack(fill="both",expand=True)
        tabs=ttk.Notebook(outer)
        tabs.pack(fill="both",expand=True)
        for file in ("CHANGELOG.md","PROJECT_HANDOFF.md","LICENSE.txt","AI_NOTICE.md"):
            pane=ttk.Frame(tabs,padding=5)
            tabs.add(pane,text=Path(file).stem)
            pane.rowconfigure(0,weight=1);pane.columnconfigure(0,weight=1)
            content=tk.Text(pane,wrap="word")
            content.grid(row=0,column=0,sticky="nsew")
            bar=ttk.Scrollbar(pane,command=content.yview)
            bar.grid(row=0,column=1,sticky="ns")
            content.configure(yscrollcommand=bar.set)
            try:content.insert("end",(self.docs_root/file).read_text(encoding="utf-8-sig"))
            except OSError:content.insert("end",file)
            content.configure(state="disabled")
        self.theme.refresh(win)

    def open_library(self):
        if self.busy:
            return
        from asset_gui import AssetWindow
        self.asset_window=AssetWindow(self)

    def open_result(self):
        target = self.last or Path(self.paths["output"].get())
        if target.is_dir():
            os.startfile(str(target))
        else:
            self.status.set(self.t("Сначала собери персонажа."))

    def export(self, mode):
        if self.busy or not self.character:
            return
        try:
            game = self.game()
            if (game,GAME_LANG[self.lang]) != self.catalogue_path:
                raise ValueError(self.t("Папка игры изменилась. Выполни поиск ещё раз."))
            if not set(self.look.get("required", ())) <= self.variant_selection.keys():
                raise ValueError(self.t("Сначала выбери варианты внешности."))
            outfit = self.presets.get(self.outfit_label.get())
            if not outfit:
                raise ValueError(self.t("Выбери наряд в списке."))
            if outfit == "__manual__":
                from tkinter.simpledialog import askstring
                outfit = (askstring(self.t("Точный пресет"), self.t("Введи ID пресета одежды из игры:"), parent=self.w) or "").strip()
                if not outfit:
                    return
            cfg = self.save_config()
            if mode == "build" and not all(cfg.get(k) for k in ("blender", "converter", "output")):
                raise ValueError(self.t("Для сборки нужны Blender, конвертер и выходная папка."))
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))
            return
        args = cli_command()+["--game", str(game),
                "--character", self.character, "--outfit", outfit]
        for key,value in sorted(self.variant_selection.items()):
            args += ["--variant",f"{key}={value}"]
        if mode == "inspect":
            args += ["--inspect"]
        else:
            args += ["--output", str(Path(cfg["output"]) / datetime.now().strftime("%Y%m%d_%H%M%S_%f"))]
            if self.render.get():
                args += ["--render"]
        self.busy = True
        self.set_actions()
        self.status.set(self.t("Проверяю комплект…") if mode == "inspect" else self.t("Собираю .blend…"))
        self.log_text(f"\n{self.character} / {outfit}\n")

        def work():
            try:
                with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
                                      errors="replace", cwd=ROOT, creationflags=NO_WINDOW) as proc:
                    if mode == "inspect":
                        raw = proc.stdout.read()
                        try:
                            j = json.loads(raw)
                            lines = [self.t("Деталей: ")+str(len(j["parts"])-1)]
                            lines += [f"  {r['kind']} / {r['part']} / {r['component']}" for r in j["parts"]]
                            lines += [self.t("Примечание: ") + s for s in j["warnings"]]
                            self.results.put(("log", "\n".join(lines) + "\n"))
                        except (ValueError, KeyError):
                            self.results.put(("log", raw))
                    else:
                        for line in proc.stdout:
                            if line.startswith("NOTE: Offline candidate selected manually."):
                                self.results.put(("log",self.t("Примечание: собран выбранный вариант, а не облик из сохранения.")+"\n"))
                            else:
                                self.results.put(("log", line))
                            if line.startswith("DONE "):
                                self.results.put(("output", Path(line[5:].strip()).parent))
                    self.results.put(("end", proc.wait()))
            except Exception as exc:
                self.results.put(("error", str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        for _ in range(120):
            try:
                kind, value = self.results.get_nowait()
            except queue.Empty:
                break
            if kind == "search":
                self.catalogue_path, self.catalogue, query, data = value
                for row in data["matches"]:
                    status = {"static":self.t("Есть статическая голова"),"possible":self.t("Нужен выбор варианта"),"unsupported":self.t("Не поддержан")}[row["status"]]
                    label=row["name"] if row["labels"] or not row["role"] else self.t(row["role"]).capitalize()
                    self.matches.insert("", "end", iid=row["soul"], values=(label, row["soul"], status))
                total = data["total"]
                visible = len(data["matches"])
                info = self.t("Найдено: {total}").format(total=total) if total <= visible else self.t("Показано {visible} из {total}. Уточни имя.").format(visible=visible,total=total)
                self.status.set(info if total else self.t("Совпадений нет. Попробуй другое имя или Soul ID."))
                for note in data["notes"]:
                    self.log_text(note + "\n")
                exact = [r for r in data["matches"] if search_key(query) in
                         {search_key(n) for n in r["labels"]}]
                # Do not silently choose an NPC from same-name or generic search results.
                direct=next((r for r in data["matches"] if query.casefold() in (r["soul"].casefold(),r["uuid"].casefold())),None)
                pending=getattr(self,"pending_pick",(None,None,{}))
                self.pending_pick=(None,None,{})
                if pending[0] and self.matches.exists(pending[0]):
                    first=pending[0]
                elif query and (direct or total == 1 or len(exact) == 1 and total <= visible):
                    first=(direct or (exact[0] if exact else data["matches"][0]))["soul"]
                else:
                    first=None
                if first:
                    self.matches.selection_set(first)
                    self.matches.focus(first)
                    self.on_pick()
                    if first==pending[0]:
                        for label,ident in self.presets.items():
                            if ident==pending[1]:
                                self.outfit_label.set(label)
                                break
                        if pending[2]:
                            try:self.apply_variants(pending[2])
                            except ValueError:pass
                elif visible:
                    self.outfit_hint.set(self.t("Выбери персонажа из списка. Soul ID различает одноимённые записи."))
                self.busy = False
            elif kind == "setup_status":
                self.status.set(self.t(value))
            elif kind == "setup":
                self.setup_result(value)
            elif kind == "log":
                self.log_text(value)
            elif kind == "output":
                self.last = value
            elif kind == "end":
                self.busy = False
                self.status.set(self.t("Готово") if value == 0 else self.t("Не завершено. Причина в журнале выше."))
            elif kind == "error":
                self.busy = False
                self.log_text(value + "\n")
                self.status.set(self.t("Ошибка. Причина в журнале выше."))
            self.set_actions()
        self.w.after(65, self.poll)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
