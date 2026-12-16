"""Shared entry point: user-facing launcher or subprocess worker."""
from pathlib import Path
import sys
import traceback

def main():
    if Path(sys.executable).stem.casefold()=="workshop-worker" or "--workshop-cli" in sys.argv[1:]:
        import workshop
        return workshop.command_line([v for v in sys.argv[1:] if v!="--workshop-cli"])
    import tkinter as tk
    from workshop_gui import App
    if sys.platform=="win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KCD2.CharacterWorkshop")
    root=tk.Tk()
    if "--check-gui" in sys.argv[1:] or "--check-first-run" in sys.argv[1:]:
        import json,time
        from workshop import ROOT
        root.withdraw()
        a=App(root)
        root.update_idletasks()
        assert a.theme.name in ("dark","light") and a.library_button.winfo_exists()
        assert a.info_button.winfo_exists() and a.window_icon
        assert root.title().endswith("0.4.4") and "alpha" not in root.title().casefold()
        for filename in ("LICENSE.txt","CHANGELOG.md","PROJECT_HANDOFF.md"):
            assert (a.docs_root/filename).is_file()
        if sys.platform=="win32":
            from window_brand import apply_windows_icon,verify_windows_icon
            from workshop import RESOURCE_ROOT
            root.geometry("+18000+18000")
            root.deiconify()
            root.update()
            assert apply_windows_icon(root,RESOURCE_ROOT/"Workshop.ico") and verify_windows_icon(root), "No native CW window icon"
            root.withdraw()
        a.open_docs()
        root.update_idletasks()
        for child in list(root.winfo_children()):
            if isinstance(child,tk.Toplevel) and child.title().endswith(" | Docs"):
                child.destroy()
        if "--check-first-run" in sys.argv[1:]:
            def wait(predicate,seconds):
                end=time.monotonic()+seconds
                while not predicate():
                    root.update()
                    if time.monotonic()>end:raise TimeoutError("Portable smoke test timed out")
                    time.sleep(.025)
                root.update()
            wait(lambda:hasattr(a,"last_setup"),230)
            assert all(status=="Найдено" for _,status,_ in a.last_setup),a.last_setup
            a.setup_window.withdraw()
            a.paths["output"].set(str(ROOT/"Smoke_Exports"))
            a.search_term.set("agnes");a.search_button.invoke()
            wait(lambda:not a.busy,90)
            assert a.matches.exists("ttkc_woman_10")
            a.matches.selection_set("ttkc_woman_10");root.update();a.on_pick()
            a.render.set(False);a.build_button.invoke()
            wait(lambda:not a.busy,150)
            assert a.last and a.last.is_dir(),a.log.get("1.0","end")
            v=json.loads((a.last/"Validation.json").read_text(encoding="utf-8"))
            assert len(v["meshes"])==7 and v["packed_images"]>30,v
            a.library_button.invoke()
            b=a.asset_window
            b.group.set(next(k for k,v in b.labels.items() if v=="female-accessories"))
            b.filter.set("F_HairDecor01_m04");b.export_button.invoke()
            wait(lambda:not b.busy,150)
            assert b.last and len(list((b.last/"Assets").glob("*.blend")))==1,b.log.get("1.0","end")
            b.close()
            (ROOT/"Smoke_Result.json").write_text(json.dumps({"game":True,"blender":True,"converter":True,
                "character_meshes":len(v["meshes"]),"packed_textures":v["packed_images"],"asset_library":True}),
                encoding="utf-8")
        root.destroy()
        return 0
    App(root)
    root.mainloop()
    return 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception:
        if sys.stderr is not None:
            traceback.print_exc()
        else:
            import ctypes
            from pathlib import Path
            message=traceback.format_exc()
            try:(Path(sys.executable).parent/"Workshop-startup.log").write_text(message,encoding="utf-8")
            except OSError:pass
            if not any(a.startswith("--check-") for a in sys.argv[1:]):
                ctypes.windll.user32.MessageBoxW(None,message[-1800:],"KCD2 Character Workshop",0x10)
        raise SystemExit(2)
