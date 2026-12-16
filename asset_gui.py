"""Workshop UI for independent Blender asset libraries."""
from datetime import datetime
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

from workshop import ROOT, cli_command
from ui_language import GAME_LANG


LABELS={
    "Женские головы":"female-heads","Мужские головы":"male-heads",
    "Женские причёски":"female-hair","Мужские причёски":"male-hair",
    "Женские тела":"female-bodies","Мужские тела":"male-bodies",
    "Вся женская одежда":"female-clothing","Женская одежда без обуви и аксессуаров":"female-garments",
    "Женская обувь":"female-shoes","Женские аксессуары":"female-accessories",
}
SCOPES={"Все варианты":"all","Для генерации NPC":"common",
        "Вне базового набора":"other"}
NO_WINDOW=0x08000000 if sys.platform=="win32" else 0


class AssetWindow:
    def __init__(self, app):
        self.app=app
        self.t=app.t
        self.labels={self.t(k):v for k,v in LABELS.items()}
        self.scopes={self.t(k):v for k,v in SCOPES.items()}
        self.win=w=tk.Toplevel(app.w)
        w.title(self.t("KCD2 Character Workshop | Библиотеки ассетов"))
        w.transient(app.w)
        w.geometry("790x590")
        w.minsize(680,475)
        w.protocol("WM_DELETE_WINDOW",self.close)
        self.busy=False
        self.last=None
        self.queue=queue.Queue()
        self.status=tk.StringVar(value=self.t("Выбери набор"))
        self.group=tk.StringVar(value=next(iter(self.labels)))
        self.scope=tk.StringVar(value=next(iter(self.scopes)))
        self.filter=tk.StringVar()
        root=ttk.Frame(w,padding=16)
        root.pack(fill="both",expand=True)
        root.columnconfigure(1,weight=1);root.rowconfigure(7,weight=1)
        header=ttk.Frame(root,style="Header.TFrame",padding=(13,10))
        header.grid(row=0,columnspan=2,sticky="ew",pady=(0,8))
        ttk.Label(header,text=self.t("Библиотеки ассетов"),style="Header.TLabel").pack(anchor="w")
        ttk.Label(header,text="KCD2 Character Workshop  ·  0.4.4",style="HeaderSub.TLabel").pack(anchor="w")
        ttk.Label(root,text=self.t("По одному .blend на вариант. Без рендеров. Игра остаётся нетронутой."),style="Status.TLabel",wraplength=620).grid(
            row=1,columnspan=2,sticky="w",pady=(0,12))
        for r,(label,var,values) in enumerate((
              (self.t("Набор"),self.group,list(self.labels)),
              (self.t("Что выгрузить"),self.scope,list(self.scopes)),
              (self.t("Поиск по названию или ID"),self.filter,[])),2):
            ttk.Label(root,text=label).grid(row=r,column=0,sticky="w",padx=(0,8))
            field=ttk.Combobox(root,textvariable=var,values=values,state="readonly") if values else ttk.Entry(root,textvariable=var)
            field.grid(row=r,column=1,sticky="ew",pady=3)
        self.count=tk.StringVar()
        ttk.Label(root,text=self.t("Пустое поле выгружает весь выбранный набор."),style="Status.TLabel",wraplength=510).grid(row=5,column=0,columnspan=2,sticky="w")
        ttk.Label(root,textvariable=self.count,style="Badge.TLabel").grid(row=5,column=1,sticky="e")
        for variable in (self.group,self.scope,self.filter):
            variable.trace_add("write",lambda *_:self.count.set(""))
        bar=ttk.Frame(root);bar.grid(row=6,columnspan=2,sticky="ew",pady=8)
        self.list_button=ttk.Button(bar,text=self.t("Проверить список"),command=lambda:self.start(True))
        self.export_button=ttk.Button(bar,text=self.t("Выгрузить набор"),command=lambda:self.start(False),style="Accent.TButton")
        self.open_button=ttk.Button(bar,text=self.t("Открыть результат"),command=self.open_result,state="disabled")
        for b in (self.export_button,self.list_button,self.open_button):
            b.pack(side="left",padx=(0,6))
        logs=ttk.Frame(root);logs.grid(row=7,columnspan=2,sticky="nsew")
        logs.columnconfigure(0,weight=1);logs.rowconfigure(0,weight=1)
        self.log=tk.Text(logs,wrap="word",font=("Consolas",10),state="disabled")
        self.log.grid(row=0,column=0,sticky="nsew")
        sc=ttk.Scrollbar(logs,command=self.log.yview);sc.grid(row=0,column=1,sticky="ns")
        self.log.configure(yscrollcommand=sc.set)
        ttk.Label(root,textvariable=self.status,style="Status.TLabel").grid(row=8,columnspan=2,sticky="w",pady=(7,0))
        self.app.theme.refresh(w)
        w.grab_set()
        self.poll_job=w.after(75,self.poll)

    def close(self):
        if self.busy:
            self.status.set(self.t("Экспорт ещё выполняется. Дождись завершения."))
            return
        if getattr(self,'poll_job',None):self.win.after_cancel(self.poll_job)
        self.win.destroy()

    def open_result(self):
        if self.last and self.last.is_dir():
            os.startfile(str(self.last))

    def text(self,msg):
        self.log.configure(state="normal");self.log.insert("end",msg)
        self.log.see("end");self.log.configure(state="disabled")

    def start(self,inspect):
        if self.busy:
            return
        try:
            game=self.app.game()
            if not (game/"Data").is_dir():
                raise ValueError(self.t("Укажи папку игры в основном окне."))
            cfg=self.app.save_config()
            group=self.labels[self.group.get()];scope=self.scopes[self.scope.get()]
            args=cli_command()+["--game",str(game),"--asset-library",group,
                  "--asset-scope",scope,"--asset-filter",self.filter.get().strip(),"--asset-locale",self.app.lang]
            if inspect:
                args+=["--inspect"]
            else:
                output=Path(cfg.get("output") or ROOT/"Exports").resolve()
                args+=["--output",str(output/"Libraries"/datetime.now().strftime("%Y%m%d_%H%M%S_%f"))]
                if not cfg.get("blender") or not cfg.get("converter"):
                    raise ValueError(self.t("Укажи Blender и конвертер в основном окне."))
        except (ValueError,OSError) as exc:
            self.status.set(str(exc))
            return
        self.busy=True
        self.list_button.configure(state="disabled");self.export_button.configure(state="disabled")
        self.status.set(self.t("Читаю игровые таблицы…") if inspect else self.t("Собираю библиотеку…"))
        self.text("\n"+self.group.get()+" / "+self.scope.get()+"\n")

        def worker():
            try:
                with subprocess.Popen(args,stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        encoding="utf-8",errors="replace",cwd=ROOT,creationflags=NO_WINDOW) as p:
                    if inspect:
                        raw=p.stdout.read()
                        try:
                            info=json.loads(raw)
                            self.queue.put(("catalogue",(info,group,scope,args[args.index("--asset-filter")+1])))
                        except (ValueError,TypeError):
                            self.queue.put(("log",raw))
                    else:
                        for line in p.stdout:
                            if line.startswith("BATCH_OUT "):
                                self.queue.put(("folder",Path(line[10:].strip())))
                            else:
                                self.queue.put(("log",line))
                    self.queue.put(("end",p.wait()))
            except OSError as exc:
                self.queue.put(("log",str(exc)+"\n"))
                self.queue.put(("end",2))
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        for _ in range(120):
            try:
                k,v=self.queue.get_nowait()
            except queue.Empty:
                break
            if k=="folder":
                self.last=v
                self.open_button.configure(state="normal")
            elif k=="log":
                self.text(v)
            elif k=="catalogue":
                v,group,scope,filter_text=v
                self.info=v
                if (group,scope,filter_text)==(self.labels[self.group.get()],self.scopes[self.scope.get()],self.filter.get().strip()):
                    total=v.get("scope_counts",{}).get("all", v.get("total_in_group",len(v["items"])))
                    self.count.set(self.t("{matched} из {total}").format(matched=len(v["items"]),total=total))
                lines=[self.t("Позиций: {count} · Неразрешённые исходники во всём наборе: {excluded}").format(count=len(v["items"]),excluded=len(v["excluded"]))]
                for row in v["items"][:180]:
                    context=self.t(" · общий игровой набор") if row["generic"] else ""
                    if row["visual_variants_for_mesh"]>1:
                        context+=self.t(" · вариантов этого меша: {count}").format(count=row["visual_variants_for_mesh"])
                    labels=sorted({x["name"] for x in row["exact_references"] if x["name"]})
                    if labels:
                        context+=" · "+", ".join(labels[:4])
                    localized=row.get("item_labels",{})
                    items=localized.get(GAME_LANG[self.app.lang].casefold()) or localized.get("english") or localized.get("russian",[])
                    lines.append(row["component"]+(" · "+", ".join(items[:3]) if items else "")+context)
                if len(v["items"])>180:
                    lines.append(self.t("Показаны первые 180. Экспорт охватит все совпадения."))
                self.text("\n".join(lines)+"\n")
            elif k=="end":
                self.busy=False
                self.status.set({0:self.t("Готово"),3:self.t("Готово частично: проверь отчёт Library.csv")}.get(v,self.t("Ошибка: причина в журнале выше")))
                self.list_button.configure(state="normal");self.export_button.configure(state="normal")
        self.poll_job=self.win.after(75,self.poll)
