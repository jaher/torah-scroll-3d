import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

/**
 * Blocking asset loader with real AbortController cancellation and clean Retry support.
 * Loads Torah JSON, Ashkenazi STAM scribal font, all 6 Blender GLB models, and all 6 Cycles baked AO maps.
 */
export class AssetLoader {
  constructor(callbacks) {
    this.onProgress = callbacks.onProgress || (() => {});
    this.onStatus = callbacks.onStatus || (() => {});
    this.controller = null;
    this.gltfLoader = new GLTFLoader();
  }

  cancel() {
    if (this.controller) {
      this.controller.abort();
      this.controller = null;
    }
  }

  async loadAll() {
    this.cancel();
    this.controller = new AbortController();
    const signal = this.controller.signal;

    const manifest = [
      { key: "torah",   type: "json", url: "data/torah.json",                label: "Complete Torah text (304,801 letters)" },
      { key: "font",    type: "font", url: "assets/fonts/StamAshkenazCLM.ttf", label: "Ashkenazi STAM scribal font" },
      { key: "bimah",   type: "glb",  url: "assets/models/bimah_table.glb",  label: "Bimah reading table" },
      { key: "etz",     type: "glb",  url: "assets/models/etz_chayim.glb",   label: "Wooden rollers (Atzei Chayim)" },
      { key: "keter",   type: "glb",  url: "assets/models/keter.glb",        label: "Silver Torah crown (Keter)" },
      { key: "tass",    type: "glb",  url: "assets/models/tass.glb",         label: "Silver breastplate (Tass)" },
      { key: "mantle",  type: "glb",  url: "assets/models/mantle.glb",       label: "Velvet mantle (Me'il)" },
      { key: "yad",     type: "glb",  url: "assets/models/yad.glb",          label: "Silver Yad pointer" },
      { key: "bimahAO", type: "tex",  url: "assets/textures/bimah_ao.jpg",      label: "Bimah Cycles AO lightmap" },
      { key: "etzAO",   type: "tex",  url: "assets/textures/etz_chayim_ao.jpg", label: "Atzei Chayim AO lightmap" },
      { key: "keterAO", type: "tex",  url: "assets/textures/keter_ao.jpg",      label: "Keter AO lightmap" },
      { key: "tassAO",  type: "tex",  url: "assets/textures/tass_ao.jpg",       label: "Tass AO lightmap" },
      { key: "mantleAO",type: "tex",  url: "assets/textures/mantle_ao.jpg",     label: "Mantle AO lightmap" },
      { key: "yadAO",   type: "tex",  url: "assets/textures/yad_ao.jpg",        label: "Yad AO lightmap" },
    ];

    const total = manifest.length;
    let done = 0;
    const assets = {};

    const report = (label) => {
      const pct = Math.round((done / total) * 100);
      this.onProgress(pct, done, total);
      if (label) this.onStatus(label);
    };

    report("Loading sanctuary models and Torah text…");

    const loadItem = async (item) => {
      if (signal.aborted) throw new DOMException("Loading cancelled", "AbortError");
      const resp = await fetch(item.url, { signal });
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} loading ${item.label} (${item.url})`);
      }

      if (item.type === "json") {
        assets[item.key] = await resp.json();
      } else if (item.type === "font") {
        const buf = await resp.arrayBuffer();
        if (signal.aborted) throw new DOMException("Loading cancelled", "AbortError");
        const face = new FontFace("StamAshkenazCLM", buf);
        await face.load();
        document.fonts.add(face);
        assets[item.key] = face;
      } else if (item.type === "glb") {
        const buf = await resp.arrayBuffer();
        if (signal.aborted) throw new DOMException("Loading cancelled", "AbortError");
        assets[item.key] = await new Promise((resolve, reject) => {
          this.gltfLoader.parse(buf, "", resolve, reject);
        });
      } else if (item.type === "tex") {
        const blob = await resp.blob();
        if (signal.aborted) throw new DOMException("Loading cancelled", "AbortError");
        const bitmap = await createImageBitmap(blob);
        const tex = new THREE.Texture(bitmap);
        tex.flipY = false; // glTF UV convention
        tex.colorSpace = THREE.NoColorSpace;
        tex.needsUpdate = true;
        assets[item.key] = tex;
      }

      done += 1;
      report(`Loaded ${item.label} (${done}/${total})`);
    };

    await Promise.all(manifest.map(loadItem));

    if (signal.aborted) {
      throw new DOMException("Loading cancelled", "AbortError");
    }

    this.onProgress(100, total, total);
    this.onStatus("Preparing Sefer Torah parchment columns…");
    return assets;
  }
}
