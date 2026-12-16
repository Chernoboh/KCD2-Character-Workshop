# Build a Windows release

From the Source directory on Windows x64 with CPython 3.13 and Tcl/Tk available:

1. Create a build environment, e.g. py -3.13 -m venv .build-venv
2. Install build dependencies:
   .build-venv\Scripts\python.exe -m pip install PyInstaller==6.17.0 Pillow==12.2.0
3. Run:
   .build-venv\Scripts\python.exe -m PyInstaller --distpath BuildDist --workpath BuildWork WorkshopPortable.spec
4. Copy LICENSE.txt, AI_NOTICE.md, CHANGELOG.md, PROJECT_HANDOFF.md, QUICK_START_EN.txt,
   QUICK_START_RU.txt and third_party.txt beside the generated executables. Keep the
   _internal directory and bundled upstream license notices. Do not add a private
   workshop.json, base-game data, or cgf-converter.exe to the public ZIP.

The developer build depends on Python. The packaged end-user build does not need
a system Python installation. The app expects the pinned Cryengine Converter;
do not change either the executable source or checksum without validating both.

For plain-source use, run python workshop_gui.py with Pillow installed. A
developer starting from this zip is free to use their own tools, including an
AI assistant, to inspect and improve the project under LICENSE.txt.
