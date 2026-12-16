# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata
from PyInstaller.utils.win32.versioninfo import VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct

root=Path(SPECPATH)
datas=[(str(root / 'assemble.py'),'.'),
       (str(root / 'locales'),'locales'),(str(root / 'Workshop.ico'),'.')]
datas+=copy_metadata('Pillow')
version=VSVersionInfo(
    ffi=FixedFileInfo(filevers=(0,4,4,0),prodvers=(0,4,4,0),mask=0x3f,flags=0,OS=0x40004,fileType=0x1,subtype=0,date=(0,0)),
    kids=[StringFileInfo([StringTable('040904b0',[StringStruct('ProductName','KCD2 Character Workshop'),
      StringStruct('FileDescription','KCD2 Character Workshop'),StringStruct('FileVersion','0.4.4'),
      StringStruct('ProductVersion','0.4.4')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])
a=Analysis([str(root/'portable_entry.py')],pathex=[str(root)],binaries=[],datas=datas,
           hiddenimports=['PIL.DdsImagePlugin','PIL.PngImagePlugin','PIL.JpegImagePlugin'],hookspath=[],runtime_hooks=[],excludes=[])
pyz=PYZ(a.pure)
gui=EXE(pyz,a.scripts,[],exclude_binaries=True,name='KCD2 Character Workshop',console=False,
        strip=False,upx=False,version=version,icon=str(root/'Workshop.ico'))
worker=EXE(pyz,a.scripts,[],exclude_binaries=True,name='workshop-worker',console=True,
           strip=False,upx=False,version=version,icon=str(root/'Workshop.ico'))
coll=COLLECT(gui,worker,a.binaries,a.datas,strip=False,upx=False,name='KCD2 Character Workshop')
