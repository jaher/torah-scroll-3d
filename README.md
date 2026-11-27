# Sefer Torah 3D

**Live Site:** **https://jaher.github.io/torah-scroll-3d/**

A photorealistic interactive Three.js **Sefer Torah** (Torah scroll) resting on a synagogue bimah reading table — containing the **complete Five Books of Moses** (Genesis, Exodus, Leviticus, Numbers, and Deuteronomy — all **54 parshiyot**, **5,846 verses**, and **304,801 Masoretic consonantal letters**) rendered in authentic Ashkenazi **STAM** scribal script with **42 lines per column**, animated scroll unrolling, and Hebrew voice reading with synchronized word highlighting and a gliding silver *Yad* pointer.

![Bimah Hero View](screenshots/bimah-hero.png)

## Screenshots

| Reading View (Genesis 1:1) | Ashkenazi STAM Klaf Close-Up |
| :---: | :---: |
| ![Reading View](screenshots/reading-view.png) | ![Klaf Close-Up](screenshots/klaf-closeup.png) |

| Silver Keter & Tass Breastplate | Unrolled to Deuteronomy (Parshat Ha'Azinu) |
| :---: | :---: |
| ![Silver Ornaments](screenshots/silver-ornaments.png) | ![Deuteronomy Reading](screenshots/deuteronomy-reading.png) |

## Features

- **Complete Torah Text**: Full public-domain Masoretic consonantal text of the Five Books of Moses fetched from the Sefaria API (`Miqra according to the Masorah`, written *Ketiv* form, no vowels or cantillation marks, with traditional *petuchah* and *setumah* paragraph breaks and 4-line book dividers), bundled in [`data/torah.json`](data/torah.json).
- **Authentic Ashkenazi Scribal Presentation**: Rendered at high DPI onto aged calfskin parchment (*klaf*) using Yoram Gnat's open-source Ashkenazi Sofer STAM font (`StamAshkenazCLM`, complete with scribal *tagin*), 42 justified lines per column (*amud*), faint dry-point scribal ruling lines (*sirtut*), and sewn parchment sheet seams (*yiriot*) with sinew stitch marks.
- **Physically Animated Scroll Unrolling**: Unrolling and rolling across all 241 columns smoothly rotates both wooden rollers (*Atzei Chayim*) and transfers the wound parchment thickness between the right and left rolls (thin right / thick left at Genesis 1; thick right / thin left at Deuteronomy 34).
- **Handcrafted 3D Ritual Regalia (*Klei Kodesh*)**:
  - **Bimah Reading Table (*Shulhan*)** — dark cathedral walnut cabinetwork with brass inlay and a draped crimson velvet cover (*mappah*) with gold bullion fringe.
  - **Wooden Rollers (*Atzei Chayim*)** — lathe-turned walnut handles, silver ferrules, and ogee-profiled flange discs with concentric silver/ivory inlay.
  - **Silver Torah Crown (*Keter*)** — openwork Baroque sterling silver arches, beaded medallions with 24k gold floral rosettes, interior hanging bells (*pa'amonim*), and golden orb finial.
  - **Silver Breastplate (*Tass*)** — hammered antique repoussé shield with engraved Ten Commandments (*Luchot*), twin classical columns, pierced golden miniature crown, `שבת` festival plaque, and silver chain.
  - **Velvet Mantle (*Me'il*)** — folded crimson velvet embroidered with metallic gold bullion (`כתר תורה`, Crown, Tablets of the Law, Star of David, and laurel vines).
  - **Silver Pointer (*Yad*)** — openwork pommel, spiral-fluted grip, beaded cuff, and sculpted pointing hand that hovers above the parchment and glides right-to-left tracking each spoken word.
- **Navigation & Exploration**:
  - **Orbit Mode** + **First-Person Walk Mode** (WASD / Arrow keys + mouse look + Q/E height) + quick camera angle presets.
  - **5 Books / 54 Parshiyot / Chapter & Verse** navigation drawer with live parsha filter and interactive column scrubber.
  - **Click any visible column** on the 3D parchment to select it and inspect its Book, Parsha, and Chapter:Verse range.
- **Hebrew Voice Reading**:
  - Reads aloud in Hebrew via the browser Web Speech API (`he-IL` / `he` voice) with a clear on-screen fallback notice if no Hebrew voice is installed.
  - Synchronized word and verse highlighting on both the 3D parchment and the live Hebrew ticker, paired with the gliding silver *Yad* pointer.
  - Controls for Play/Pause, reading speed (`0.55×`–`1.60×`), Read Parsha, Read Selection, and Voice On/Off toggle.
- **Gated Asset Loading**: The scene stays behind a loading overlay until every model, lightmap, font, and text asset has loaded, with real `AbortController` **Cancel** and **Retry** controls.

## Architecture & Pipeline

- **Zero-build static site**: Plain HTML, CSS, and ES Modules with Three.js (`0.170.0`) loaded via CDN import map.
- **Blender Modeling & Cycles AO Baking**: Reproducible headless Blender Python scripts under [`scripts/blender/`](scripts/blender/) generate all 6 `.glb` models and bake Cycles Ambient Occlusion lightmaps (`assets/textures/*_ao.jpg`). Live rendering runs 100% in Three.js in the browser.
- **Local Development**:
  ```bash
  python3 -m http.server 8000
  ```
  Then open `http://localhost:8000/`.

## Credits & Licenses

- **Torah Text**: Public-domain Masoretic Hebrew text (*Miqra according to the Masorah*) sourced via the [Sefaria API](https://www.sefaria.org/).
- **Scribal Font**: `StamAshkenazCLM.ttf` by Yoram Gnat / Culmus Project (GNU GPL v2 with Font Embedding Exception; see [`assets/fonts/StamAshkenazCLM-LICENSE.txt`](assets/fonts/StamAshkenazCLM-LICENSE.txt)).
