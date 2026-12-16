"""Workshop palettes. The same layouts work with either theme."""
import sys
import tkinter as tk
from tkinter import ttk

PALETTES={
    "dark": dict(bg="#171e28",card="#222e3d",header="#1c3248",edge="#34475c",field="#121b25",
                 fg="#edf4fb",muted="#b4c3d4",select="#254f7b",hover="#38536c",button="#2e435a",
                 accent="#1c5e98",accent_hover="#2675b8",blue="#90ccff",disabled="#8a9cad",
                 text_select="#305f8a",badge="#29475f",white="#ffffff"),
    "light":dict(bg="#f7f9fc",card="#ffffff",header="#e4eef8",edge="#c8d6e5",field="#ffffff",
                 fg="#192b3c",muted="#4f6479",select="#cde4fa",hover="#dcecfb",button="#eaf1f8",
                 accent="#1b5b95",accent_hover="#216bac",blue="#235b8b",disabled="#607488",
                 text_select="#c5e1fb",badge="#d3e6f7",white="#ffffff"),
}

class WorkshopTheme:
    def __init__(self,root,theme):
        self.root=root
        self.style=ttk.Style(root)
        for key in PALETTES:
            name="workshop-"+key
            if name not in self.style.theme_names():
                self.style.theme_create(name,parent="clam")
        self.set(theme)

    def set(self,theme):
        self.name=theme if theme in PALETTES else "dark"
        c=self.colors=PALETTES[self.name]
        s=self.style
        s.theme_use("workshop-"+self.name)
        s.configure(".",background=c["bg"],foreground=c["fg"],font=("Segoe UI",10),
                    bordercolor=c["edge"],lightcolor=c["edge"],darkcolor=c["edge"],focuscolor=c["blue"])
        s.configure("Card.TFrame",background=c["card"],bordercolor=c["edge"],borderwidth=1,relief="solid")
        s.configure("Header.TFrame",background=c["header"])
        s.configure("Card.TLabel",background=c["card"],foreground=c["fg"])
        s.configure("Help.Card.TLabel",background=c["card"],foreground=c["muted"])
        s.configure("Section.Card.TLabel",background=c["card"],foreground=c["fg"],font=("Segoe UI",11,"bold"))
        s.configure("Header.TLabel",background=c["header"],foreground=c["fg"],font=("Segoe UI",21,"bold"))
        s.configure("HeaderSub.TLabel",background=c["header"],foreground=c["muted"])
        s.configure("Mark.TLabel",background=c["accent"],foreground=c["white"],font=("Segoe UI",15,"bold"),padding=(8,4))
        s.configure("Badge.TLabel",background=c["badge"],foreground=c["blue"],font=("Segoe UI",9,"bold"),padding=(6,2))
        s.configure("Status.TLabel",foreground=c["muted"])
        s.configure("TButton",background=c["button"],foreground=c["fg"],padding=(9,5),borderwidth=1,
                    relief="flat",shiftrelief=0)
        s.map("TButton",background=[("disabled",c["bg"]),("pressed",c["select"]),("active",c["hover"])],
              foreground=[("disabled",c["disabled"])])
        s.configure("Accent.TButton",background=c["accent"],foreground=c["white"],bordercolor=c["accent"],
                    lightcolor=c["accent"],darkcolor=c["accent"],font=("Segoe UI",10,"bold"),padding=(11,6))
        s.map("Accent.TButton",background=[("disabled",c["button"]),("pressed",c["select"]),("active",c["accent_hover"])],
              foreground=[("disabled",c["disabled"])])
        for kind in ("TCombobox","TEntry"):
            s.configure(kind,fieldbackground=c["field"],background=c["button"],foreground=c["fg"],
                        selectbackground=c["select"],selectforeground=c["fg"],insertcolor=c["fg"],
                        arrowcolor=c["blue"],padding=(5,4))
            s.map(kind,fieldbackground=[("disabled",c["bg"]),("readonly",c["field"])],
                  foreground=[("disabled",c["disabled"]),("readonly",c["fg"])],
                  bordercolor=[("focus",c["blue"])])
        s.configure("Card.TCheckbutton",background=c["card"],foreground=c["fg"],indicatorbackground=c["field"],
                    indicatorforeground=c["blue"],padding=(0,4))
        s.map("Card.TCheckbutton",background=[("active",c["card"])],indicatorbackground=[("selected",c["accent"])])
        s.configure("Treeview",fieldbackground=c["field"],background=c["field"],foreground=c["fg"],rowheight=25)
        s.map("Treeview",background=[("selected",c["select"])],foreground=[("selected",c["fg"])])
        s.configure("Treeview.Heading",background=c["button"],foreground=c["fg"],font=("Segoe UI",10,"bold"),
                    padding=(6,5),relief="flat")
        s.map("Treeview.Heading",background=[("active",c["hover"])])
        s.configure("Vertical.TScrollbar",background=c["button"],troughcolor=c["field"],arrowcolor=c["muted"])
        s.map("Vertical.TScrollbar",background=[("active",c["hover"])])
        for k,v in {"background":c["field"],"foreground":c["fg"],"selectBackground":c["select"],
                    "selectForeground":c["fg"],"font":"{Segoe UI} 10"}.items():
            self.root.option_add("*TCombobox*Listbox."+k,v)
        self.refresh(self.root)

    def refresh(self,w):
        c=self.colors
        if isinstance(w,(tk.Tk,tk.Toplevel)):
            w.configure(background=c["bg"])
            if sys.platform=="win32":
                w.after_idle(lambda w=w:self.native_title(w))
        if isinstance(w,tk.Text):
            w.configure(background=c["field"],foreground=c["fg"],insertbackground=c["fg"],selectbackground=c["text_select"],
                        selectforeground=c["fg"],highlightbackground=c["edge"],highlightcolor=c["blue"],
                        highlightthickness=1,borderwidth=0,padx=10,pady=8,font=("Segoe UI",10))
        if isinstance(w,ttk.Combobox):
            # Also restyle already instantiated (but currently closed) dropdown lists.
            try:
                menu=w.tk.call("ttk::combobox::PopdownWindow",w)
                w.tk.call(menu+".f.l","configure","-background",c["field"],"-foreground",c["fg"],
                          "-selectbackground",c["select"],"-selectforeground",c["fg"])
            except tk.TclError:
                pass
        for item in list(w.winfo_children()):
            self.refresh(item)

    def native_title(self,w):
        if not w.winfo_exists():
            return
        try:
            import ctypes as ct
            from ctypes import wintypes
            ct.windll.user32.GetParent.argtypes=[wintypes.HWND]
            ct.windll.user32.GetParent.restype=wintypes.HWND
            hwnd=ct.windll.user32.GetParent(w.winfo_id()) or w.winfo_id()
            value=ct.c_int(self.name=="dark")
            ct.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd),20,ct.byref(value),ct.sizeof(value))
        except (AttributeError,OSError,tk.TclError):
            pass
