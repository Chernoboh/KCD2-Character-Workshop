# KCD2 Character Workshop | handoff for a developer or AI assistant

## Start here
Read this file, CHANGELOG.md, AI_NOTICE.md and LICENSE.txt. Review the current source and confirm any stated constraints before making changes. The owner chose an offline utility for original KCD2 assets and an NPC overhaul workflow. Retain the proven exporter as a fallback; a prototype is not a reason to break a working export.

## Current baseline
- Release 0.4.4 is a portable Windows x64 application. The GUI launches a separate bundled worker. Python, Pillow and Tcl/Tk ship with the program. Cryengine Converter 2.0.2 is fetched from its official GitHub release when missing, verified by a pinned SHA-256 and stored locally.
- Tested against Kingdom Come: Deliverance II 1.5.6 and Blender 4.5 LTS for building .blend files through COLLADA. A finished .blend was reopened in Blender 5.0.1. Do not claim that Blender 5.x runs the exporter: it removed the importer this pipeline calls.
- Each result should retain original meshes, UVs and weights, a usable rig, packed textures and provenance. The preview-only body mask is not the game's exact hiding rule. For editing, work on the full source body rather than baking that preview mask.
- Named NPC game rules usually specify more of their appearance than generic world NPC rules. The generic libraries contain candidate game assets, not a reconstruction of a specific character from a save. Never quietly substitute one for the other.
- Female heads are grouped by game components and materials; visual variants can share a mesh. Replacing such a mesh may also change named NPCs who use it. Use the library report to find known references. The 59 entries/55 meshes describe the tested catalog, not every possible face appearance in the running game.
- Installed base game archives are read-only input. Do not read unrelated mods/saves by default. Write to separate export folders. Public builds do not include extracted meshes, game textures, saves, private configuration, or the converter itself.

## Source map
- workshop.py: PAK/XML indexing, character and outfit resolution, extraction, dependencies and Blender invocation.
- catalogue.py and variants.py: localized names, role/filter searches and explicit appearance candidates.
- asset_library.py: batch catalogues, grouping, manifests and export pipeline.
- assemble.py: Blender scene builder, rigs, source UVs/weights, materials, texture packing, and approximate preview masking.
- workshop_gui.py, asset_gui.py, workshop_theme.py, ui_language.py and locales/: desktop GUI, themes and translations.
- converter_setup.py: pinned first-run converter download and verification.
- portable_entry.py and WorkshopPortable.spec: GUI/worker executables and bundled resources.
- BUILDING.md: reproducible build entry point. End-user files and notices sit in the release root.

## Recommended next work
1. Prove a tiny, reversible export back into KCD2. Use Agnes's everyday floral headpiece, make an obvious small geometry change without replacing its source rig, and package the changed asset as a separate test mod. Confirm it appears on Agnes, follows her head, and disappears when the mod is disabled. Do not promise this works until tested in the game. Keep this effort out of the known-good exporter until proven.
2. Consider a separate route for building with Blender 5.x, replacing the dependence on built-in COLLADA import. Compare geometry, UVs, per-vertex weights, skeletal bind transforms, packed textures and reopen behavior against the 4.5 output before changing the supported version range.
3. Improve fidelity and breadth incrementally: game eye tint, clothing layers and physically simulated cloth; missing or nonstandard clothing components; catalog coverage metrics; save-specific appearance only if an exact source can be demonstrated. A standalone Blender approximation is acceptable when it is marked as such.
4. Keep release claims honest. Distinguish catalogued entries from tested exports, shared geometry from different appearances, and a Blender-ready asset from an in-game-ready asset.

## Regression checklist
- Export Agnes everyday and wedding; verify the different wreaths.
- Resolve Katherine and Rosa by localized names. Open generated files and check packed textures, source UVs and original weighted rig.
- Pick a procedural townswoman or beggar candidate explicitly; verify the report identifies it as a selection, not the live NPC.
- Batch-export representative head, body, footwear and accessory files without previews. Check failed entries are listed rather than silently skipped.
- Test first run in a clean writable folder. Isolate any downloads to the verified official converter asset. Re-run offline with a valid local copy.
- Check dark/light and language persistence; verify the selected character and outfit survive a language change.
- Keep the released folder and old user outputs intact. Test changes with the actual GUI and, for reverse export, in the game.

## Для следующей сессии
Стабильная база сейчас: извлечение из оригинальных архивов, понятный каталог и переносимый запуск. Ближайшая цель Overhaul — доказать обратный импорт на одном небольшом меше, а не переписывать экспортёр. Помни: повседневный и свадебный венки Агнес разные; процедурная прохожая из каталога не равна конкретной прохожей из сейва; Blender 5.x пока открывает результат, но не заменяет 4.5 LTS на этапе сборки. Проверяй вывод по реальным игровым данным и не подменяй отсутствующие ассеты. Исходники и этот файл можно передать любой нейросети для продолжения работы над своим форком.
