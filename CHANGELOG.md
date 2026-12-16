# KCD2 Character Workshop: development log

## 0.4.4
Removed the pre-release label from the application UI and executable metadata. The square CW icon is embedded in the EXE and used by the running Windows window. Added the in-app documentation button, project source, MIT license, AI disclosure and a continuation handoff.

## 0.4.3
Made a portable Windows x64 distribution with bundled Python, Pillow and Tcl/Tk. The first-run check locates KCD2 and Blender and downloads the official portable Cryengine Converter 2.0.2 when needed. The download is checked against the pinned SHA-256 before use. From a clean directory, verified setup, full Agnes export and a separate wreath export. The result also opened in Blender 5.0.1.

## 0.4.2
Added a Steam-inspired dark palette and a light palette, persisted preferences, and 14 interface languages. Checked language and theme switches, preserved NPC/outfit selection, and tested localized single and batch outputs.

## 0.4.1
Rebuilt the Blender eye material using the game's diffuse RGB rather than using the iris mask as sclera opacity; softened lash highlights. Checked close-ups of Agnes and Katherine. Added setup detection, RU/EN and female garment, footwear and wearable accessory libraries. Catalogued 348 clothing variants in KCD2 1.5.6. Verified all 21 footwear entries and a representative clothing/accessory batch, not all 348 finished Blender assets.

## 0.4
Added batch heads, hair and body exports with packed textures, no preview renders, and source/validation reports. Exported 59 female head variants using 55 distinct meshes on the tested game installation. Moved the converter into the Workshop dependency layout.

## 0.3
Added role search, procedural appearance candidates and explicit variant/preset selection. Tested two appearances for a Kuttenberg townswoman, a guard and a merchant. Did not infer appearances from a save.

## 0.2
Connected localized names to game records and added the wardrobe list. Tested Katherine and Rosa Ruthard, and regression-checked Agnes.

## 0.1 and prototypes
Traced original NPC assets through the game archive and Blender pipeline. Extracted Agnes Thrush's everyday outfit with her floral headpiece and her wedding outfit with the separate bridal wreath. Generalized the importer and checked Agnes, Henry and two Bylany gamblers.

## Summary
Workshop now exports original installed NPC assets to Blender, one character or one selected library at a time. Export back into the game, save-specific appearances, facial morphs, cloth physics and exact in-game material/hiding rules are not supported by this release.
