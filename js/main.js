import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { AssetLoader } from "./assetLoader.js";
import { buildTorahLayout } from "./torahLayout.js";
import { KlafRenderer } from "./klafRenderer.js";
import { TorahScrollRig } from "./scrollMesh.js";
import { TorahVoiceReader } from "./voiceReader.js";

/**
 * Sefer Torah 3D — Main Live Three.js Sanctuary Experience.
 * Features:
 * - Blocking load gate with real Cancel & Retry controls
 * - Photorealistic sanctuary bimah lighting, procedural warm PMREM environment, soft PCF shadows
 * - Complete 5-book / 54-parsha / 304,801-letter interactive unrolling Sefer Torah
 * - Orbit mode + First-Person Walk mode (WASD/Arrows + mouse look)
 * - Click any visible column to select & inspect its Book / Parsha / Chapter:Verse range
 * - Synchronized Hebrew voice reading with live klaf word highlighting & gliding silver Yad pointer
 */

const TABLE_SLOPE_RAD = (5.0 * Math.PI) / 180.0;
const TABLE_TOP_Y = 0.905;

// Camera presets (world space)
const CAMERA_PRESETS = {
  reading:   { pos: [0.04, 1.66,  1.16], target: [-0.02, 0.96,  0.00] },
  hero:      { pos: [0.78, 1.68,  1.42], target: [-0.04, 0.95, -0.02] },
  closeup:   { pos: [0.00, 1.32,  0.48], target: [0.00,  1.00,  0.04] },
  ornaments: { pos: [-1.14, 1.42, 0.72], target: [-0.62, 0.96, -0.08] },
  overhead:  { pos: [0.00, 2.22,  0.24], target: [0.00,  0.96,  0.00] },
};

// ===== DOM Elements =====
const els = {
  canvasWrap: document.getElementById("canvas-wrap"),
  loadGate: document.getElementById("load-gate"),
  loadBar: document.getElementById("load-progress-bar"),
  loadTrack: document.querySelector(".load-progress-track"),
  loadStatus: document.getElementById("load-status-text"),
  loadPercent: document.getElementById("load-percent"),
  loadError: document.getElementById("load-error-msg"),
  btnCancel: document.getElementById("btn-load-cancel"),
  btnRetry: document.getElementById("btn-load-retry"),

  hud: document.getElementById("hud"),
  locBookHe: document.getElementById("loc-book-he"),
  locSummary: document.getElementById("loc-summary"),
  btnToggleNav: document.getElementById("btn-toggle-nav"),
  navDrawer: document.getElementById("nav-drawer"),
  btnModeOrbit: document.getElementById("btn-mode-orbit"),
  btnModeWalk: document.getElementById("btn-mode-walk"),
  walkHint: document.getElementById("walk-hint"),
  selectCamera: document.getElementById("select-camera"),

  bookTabs: document.getElementById("book-tabs"),
  selectChapter: document.getElementById("select-chapter"),
  selectVerse: document.getElementById("select-verse"),
  btnJumpVerse: document.getElementById("btn-jump-verse"),
  parshaSearch: document.getElementById("parsha-search"),
  parshaList: document.getElementById("parsha-list"),
  scrollStatsText: document.getElementById("scroll-stats-text"),

  columnSlider: document.getElementById("column-slider"),
  scrubberCurrent: document.getElementById("scrubber-current"),
  btnRollPrev: document.getElementById("btn-roll-prev"),
  btnRollNext: document.getElementById("btn-roll-next"),

  columnToast: document.getElementById("column-toast"),
  toastColTitle: document.getElementById("toast-col-title"),
  toastColMeta: document.getElementById("toast-col-meta"),
  btnToastClose: document.getElementById("btn-toast-close"),
  btnToastRead: document.getElementById("btn-toast-read"),

  btnVoiceToggle: document.getElementById("btn-voice-toggle"),
  btnPlayPause: document.getElementById("btn-play-pause"),
  btnReadParsha: document.getElementById("btn-read-parsha"),
  btnReadSelection: document.getElementById("btn-read-selection"),
  speedSlider: document.getElementById("speed-slider"),
  speedVal: document.getElementById("speed-val"),
  voiceFallback: document.getElementById("voice-fallback-banner"),
  activeVerseRef: document.getElementById("active-verse-ref"),
  activeVerseText: document.getElementById("active-verse-text"),
};

// ===== Application State =====
let renderer, scene, camera, controls;
let layout, klaf, scrollRig, voiceReader;
let yadObj, yadTargetPos = new THREE.Vector3(0.18, 0.145, 0.16);
let yadRestPos = new THREE.Vector3(0.32, 0.145, 0.24);
let cameraMode = "orbit"; // "orbit" | "walk"
let walkKeys = new Set();
let walkYaw = 0, walkPitch = -0.35;
let isWalkDragging = false, lastPointer = { x: 0, y: 0 };
let camLerp = null; // { toPos, toTarget, alpha }

let selectedBookIdx = 0;
let selectedVerseIdx = 0;
let selectedColIdx = 0;
let isSliderDragging = false;
let pointerDownPos = { x: 0, y: 0 };
const raycaster = new THREE.Raycaster();
const clock = new THREE.Clock();

// ===== Load Gate & Bootstrapping =====
const loader = new AssetLoader({
  onProgress: (pct) => {
    els.loadBar.style.width = `${pct}%`;
    els.loadTrack.setAttribute("aria-valuenow", String(pct));
    els.loadPercent.textContent = `${pct}%`;
  },
  onStatus: (msg) => {
    els.loadStatus.textContent = msg;
  },
});

async function startLoading() {
  els.loadError.classList.add("hidden");
  els.btnRetry.classList.add("hidden");
  els.btnCancel.classList.remove("hidden");
  els.loadBar.style.width = "0%";
  els.loadPercent.textContent = "0%";

  try {
    const assets = await loader.loadAll();
    // Build Torah layout & 3D scene BEFORE lifting load gate
    layout = buildTorahLayout(assets.torah);
    initThreeScene(assets);
    initNavigationUI();
    initVoiceUI();

    // Reveal live scene cleanly
    els.hud.classList.remove("hidden");
    els.loadGate.classList.add("fade-out");
    setTimeout(() => els.loadGate.classList.add("hidden"), 480);

    // Expose safe debug/verification handle on window for headless testing
    window.__TORAH_APP__ = {
      ready: true,
      totalColumns: layout.totalColumns,
      totalLetters: layout.meta.letters,
      totalParshiyot: layout.parshiyot.length,
      jumpToPreset: (name) => moveCameraToPreset(name, true),
      jumpToParsha: (idx) => jumpToParsha(idx, true),
      jumpToColumn: (c) => scrollRig.scrollToColumn(c, true),
      setNavCollapsed: (v) => {
        els.navDrawer.classList.toggle("collapsed", v);
        els.btnToggleNav.classList.toggle("active", !v);
      },
    };

    animate();
  } catch (err) {
    els.btnCancel.classList.add("hidden");
    els.btnRetry.classList.remove("hidden");
    if (err && err.name === "AbortError") {
      els.loadStatus.textContent = "Loading cancelled.";
      els.loadError.textContent = "Asset loading was cancelled. Click Retry Loading to enter the sanctuary.";
    } else {
      els.loadStatus.textContent = "Loading failed.";
      els.loadError.textContent = err?.message || String(err);
    }
    els.loadError.classList.remove("hidden");
  }
}

els.btnCancel.addEventListener("click", () => loader.cancel());
els.btnRetry.addEventListener("click", () => startLoading());

// ===== Procedural Warm Synagogue Sanctuary Environment Map (PMREM) =====
function buildSanctuaryEnvironment(threeRenderer) {
  const pmrem = new THREE.PMREMGenerator(threeRenderer);
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x16100c);

  // Warm sanctuary dome
  const dome = new THREE.Mesh(
    new THREE.SphereGeometry(12, 32, 16),
    new THREE.MeshBasicMaterial({ color: 0x261a12, side: THREE.BackSide })
  );
  envScene.add(dome);

  // Overhead warm golden brass chandelier softboxes (creates luminous reflections on sterling silver Keter, Tass & Yad!)
  const addPanel = (color, pos, scale, rot) => {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(scale[0], scale[1]),
      new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide })
    );
    m.position.set(...pos);
    m.rotation.set(...rot);
    envScene.add(m);
  };

  addPanel(0xfff1d2, [0, 6.2, 0.5],     [4.2, 4.2], [Math.PI / 2, 0, 0]);
  addPanel(0xffd28e, [4.6, 3.2, 2.2],   [3.0, 2.4], [0, -Math.PI / 3, 0]);
  addPanel(0xffc97d, [-4.8, 3.0, 1.8],  [3.0, 2.4], [0, Math.PI / 3, 0]);
  // Subtle cool clerestory window rim from back-left for crisp silver specular depth
  addPanel(0x9bb8d9, [-3.6, 4.8, -5.2], [3.6, 2.2], [0.4, 0.45, 0]);
  addPanel(0xffe1a8, [2.5, 2.6, -5.0],  [2.8, 2.0], [0.2, -0.3, 0]);

  const rt = pmrem.fromScene(envScene, 0.04);
  pmrem.dispose();
  return rt.texture;
}

// ===== Build Architectural Sanctuary Backdrop (Floor + Wainscoting + Columns + Hanging Warm Lamp) =====
function buildSanctuaryRoom() {
  const room = new THREE.Group();
  room.name = "SanctuaryBackdrop";

  // Procedural warm limestone & wood parquet sanctuary floor
  const fc = document.createElement("canvas");
  fc.width = 512;
  fc.height = 512;
  const fctx = fc.getContext("2d");
  fctx.fillStyle = "#2b1d14";
  fctx.fillRect(0, 0, 512, 512);
  for (let y = 0; y < 512; y += 32) {
    for (let x = 0; x < 512; x += 64) {
      const shade = 36 + ((x * 7 + y * 13) % 16);
      fctx.fillStyle = `rgb(${shade + 12}, ${shade - 4}, ${shade - 14})`;
      fctx.fillRect(x + 1, y + 1, 62, 30);
    }
  }
  const floorTex = new THREE.CanvasTexture(fc);
  floorTex.colorSpace = THREE.SRGBColorSpace;
  floorTex.wrapS = floorTex.wrapT = THREE.RepeatWrapping;
  floorTex.repeat.set(9, 9);

  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(18, 18),
    new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.72, metalness: 0.04 })
  );
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  room.add(floor);

  // Subtle elevated Bimah wooden platform rug beneath the reading table
  const platform = new THREE.Mesh(
    new THREE.BoxGeometry(3.4, 0.08, 2.5),
    new THREE.MeshStandardMaterial({ color: 0x26150d, roughness: 0.65 })
  );
  platform.position.set(0, -0.04, 0);
  platform.receiveShadow = true;
  room.add(platform);

  // Distant dark oak sanctuary walls & fluted architectural pilasters (warm depth for 360° orbit & Walk mode)
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x1b130e, roughness: 0.85, side: THREE.BackSide });
  const enclosure = new THREE.Mesh(new THREE.CylinderGeometry(8.5, 8.5, 7.5, 32, 1, true), wallMat);
  enclosure.position.y = 3.75;
  room.add(enclosure);

  const colMat = new THREE.MeshStandardMaterial({ color: 0x2d1c12, roughness: 0.55 });
  const brassMat = new THREE.MeshStandardMaterial({ color: 0xcfa24a, roughness: 0.3, metalness: 0.88 });
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    const cx = Math.cos(a) * 7.8;
    const cz = Math.sin(a) * 7.8;
    const pil = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.19, 6.2, 18), colMat);
    pil.position.set(cx, 3.1, cz);
    room.add(pil);
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.17, 0.18, 18), brassMat);
    cap.position.set(cx, 5.9, cz);
    room.add(cap);
  }

  // Warm glowing hanging sanctuary chandelier / Ner Tamid brass lantern overhead (visible when looking up!)
  const lanternGroup = new THREE.Group();
  lanternGroup.position.set(0, 2.75, -0.15);
  const chain = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 2.2, 10), brassMat);
  chain.position.y = 1.1;
  lanternGroup.add(chain);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.32, 0.018, 14, 42), brassMat);
  ring.rotation.x = Math.PI / 2;
  lanternGroup.add(ring);
  const bulbMat = new THREE.MeshBasicMaterial({ color: 0xffe9bc });
  for (let k = 0; k < 6; k++) {
    const ka = (k / 6) * Math.PI * 2;
    const globe = new THREE.Mesh(new THREE.SphereGeometry(0.045, 16, 12), bulbMat);
    globe.position.set(Math.cos(ka) * 0.32, 0.05, Math.sin(ka) * 0.32);
    lanternGroup.add(globe);
  }
  room.add(lanternGroup);

  return room;
}

// ===== Procedural Crimson Velvet Weave Texture for Bimah Cloth =====
let _velvetTex = null;
function getCrimsonVelvetTexture() {
  if (_velvetTex) return _velvetTex;
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext("2d");
  // Deep royal burgundy-crimson base with subtle plush velvet sheen waves
  const g = ctx.createRadialGradient(256, 256, 30, 256, 256, 340);
  g.addColorStop(0, "#63101d");
  g.addColorStop(0.65, "#4c0a14");
  g.addColorStop(1, "#38070f");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 512, 512);
  const img = ctx.getImageData(0, 0, 512, 512);
  const d = img.data;
  let s = 9187;
  const rand = () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
  for (let y = 0; y < 512; y++) {
    const rib = Math.sin(y * 0.65) * 4.5;
    for (let x = 0; x < 512; x++) {
      const idx = (y * 512 + x) * 4;
      const n = (rand() - 0.5) * 14 + rib;
      d[idx]     = Math.max(15, Math.min(255, d[idx] + n));
      d[idx + 1] = Math.max(2,  Math.min(255, d[idx + 1] + n * 0.25));
      d[idx + 2] = Math.max(4,  Math.min(255, d[idx + 2] + n * 0.35));
    }
  }
  ctx.putImageData(img, 0, 0);
  _velvetTex = new THREE.CanvasTexture(c);
  _velvetTex.colorSpace = THREE.SRGBColorSpace;
  _velvetTex.wrapS = _velvetTex.wrapT = THREE.RepeatWrapping;
  _velvetTex.repeat.set(3, 2);
  return _velvetTex;
}

// ===== Apply Cycles Baked AO Map + Physical Velvet/Metal Material Refinement =====
function applyBakedAO(root, aoTex, intensity = 0.65) {
  root.traverse((child) => {
    if (child.isMesh) {
      child.castShadow = true;
      child.receiveShadow = true;
      const hasUV1 = Boolean(child.geometry.attributes.uv1);
      const mats = Array.isArray(child.material) ? child.material : [child.material];
      for (const m of mats) {
        const isBimahVelvet = m.name && /BimahCrimsonVelvet/i.test(m.name);
        const isMantle = m.name && /VelvetMantleGold/i.test(m.name);

        if (isBimahVelvet) {
          // Blender procedural noise doesn't export to glTF baseColor; apply lush crimson velvet map!
          m.color.setHex(0xffffff);
          m.map = getCrimsonVelvetTexture();
          m.roughness = 0.90;
          m.metalness = 0.0;
          if ("sheen" in m) {
            m.sheen = 0.65;
            m.sheenRoughness = 0.68;
            m.sheenColor = new THREE.Color(0x9e1c2e);
          }
          // Skip flat-cloth AO projection seams; real PCF shadow map casts crisp scroll/ornament contact shadows!
          m.aoMap = null;
        } else if (isMantle) {
          if (aoTex && hasUV1) {
            m.aoMap = aoTex;
            m.aoMapIntensity = 0.28;
          }
          if ("sheen" in m) {
            m.sheen = 0.55;
            m.sheenRoughness = 0.65;
            m.sheenColor = new THREE.Color(0xa61d31);
          }
          m.emissive = new THREE.Color(0x1a0307);
          m.emissiveIntensity = 0.65;
        } else if (aoTex && hasUV1) {
          m.aoMap = aoTex;
          m.aoMapIntensity = intensity;
        }
        m.envMapIntensity = m.metalness > 0.5 ? 1.45 : 0.88;
        m.needsUpdate = true;
      }
    }
  });
}

// ===== Initialize Live Three.js Scene =====
function initThreeScene(assets) {
  renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  els.canvasWrap.appendChild(renderer.domElement);

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x110b08);
  scene.fog = new THREE.FogExp2(0x110b08, 0.085);
  scene.environment = buildSanctuaryEnvironment(renderer);

  camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.04, 40);
  const initPreset = CAMERA_PRESETS.reading;
  camera.position.set(...initPreset.pos);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.065;
  controls.minDistance = 0.34;
  controls.maxDistance = 4.6;
  controls.maxPolarAngle = Math.PI * 0.485;
  controls.target.set(...initPreset.target);
  controls.update();

  // ===== Warm Sanctuary Lighting Rig =====
  // 1. Soft hemisphere bounce (warm sanctuary ceiling + dark mahogany floor)
  const hemi = new THREE.HemisphereLight(0xffe8c6, 0x2b1b12, 0.65);
  scene.add(hemi);

  // 2. Main overhead warm Bimah Chandelier SpotLight with soft shadows
  const keySpot = new THREE.SpotLight(0xffe4b8, 3.3, 9.5, Math.PI * 0.40, 0.60, 1.25);
  keySpot.position.set(0.22, 2.75, 0.48);
  keySpot.target.position.set(0.0, 0.92, 0.0);
  keySpot.castShadow = true;
  keySpot.shadow.mapSize.set(2048, 2048);
  keySpot.shadow.bias = -0.00025;
  keySpot.shadow.normalBias = 0.012;
  keySpot.shadow.radius = 3.2;
  scene.add(keySpot, keySpot.target);

  // 3. Warm candle-amber accent lights flanking left & right (glints on silver Keter, Tass & gold embroidery)
  const leftSconce = new THREE.PointLight(0xffc478, 2.1, 4.8, 1.5);
  leftSconce.position.set(-1.35, 1.68, 0.55);
  scene.add(leftSconce);

  const rightSconce = new THREE.PointLight(0xffcb84, 2.1, 4.8, 1.5);
  rightSconce.position.set(1.38, 1.66, 0.50);
  scene.add(rightSconce);

  // 4. Subtle cool clerestory window rim light from behind for crisp silver separation
  const rimLight = new THREE.DirectionalLight(0xb2c9e8, 0.72);
  rimLight.position.set(-1.6, 2.8, -2.2);
  scene.add(rimLight);

  // ===== Sanctuary Backdrop =====
  scene.add(buildSanctuaryRoom());

  // ===== Bimah Reading Table (Blender GLB + Cycles AO) =====
  const bimahObj = assets.bimah.scene;
  applyBakedAO(bimahObj, assets.bimahAO, 0.65);
  scene.add(bimahObj);

  // ===== Sloped Tabletop Rig (matches exact 5° Bimah reading surface!) =====
  const tableTopRig = new THREE.Group();
  tableTopRig.name = "BimahTableTopRig";
  tableTopRig.position.set(0, TABLE_TOP_Y, 0);
  tableTopRig.rotation.x = TABLE_SLOPE_RAD;
  scene.add(tableTopRig);

  // ===== Complete Dynamic Sefer Torah Scroll =====
  klaf = new KlafRenderer(layout);
  scrollRig = new TorahScrollRig(layout, klaf, assets.etz, assets.etzAO);
  scrollRig.group.position.set(0.0, 0.0, 0.03);
  tableTopRig.add(scrollRig.group);

  // ===== Silver Keter (Torah Crown) resting respectfully on upper-left Bimah corner =====
  const keterObj = assets.keter.scene;
  applyBakedAO(keterObj, assets.keterAO, 0.72);
  keterObj.position.set(-0.72, 0.0, -0.32);
  keterObj.rotation.y = 0.32;
  tableTopRig.add(keterObj);

  // ===== Silver Tass (Breastplate / Choshen) resting beside the scroll on left velvet =====
  const tassObj = assets.tass.scene;
  applyBakedAO(tassObj, assets.tassAO, 0.68);
  tassObj.position.set(-0.71, 0.002, 0.16);
  tassObj.rotation.y = 0.20;
  tableTopRig.add(tassObj);

  // ===== Royal Crimson Velvet Mantle (Me'il) folded gracefully on right Bimah side =====
  const mantleObj = assets.mantle.scene;
  applyBakedAO(mantleObj, assets.mantleAO, 0.60);
  mantleObj.position.set(0.72, 0.0, -0.02);
  mantleObj.rotation.y = -0.14;
  tableTopRig.add(mantleObj);

  // ===== Silver Yad Pointer hovering gracefully above the open parchment =====
  yadObj = assets.yad.scene;
  applyBakedAO(yadObj, assets.yadAO, 0.55);
  // In glTF (+Y_up), yad fingertip is at (0,0,0) and shaft extends along -Y.
  // Rotate around X by -(PI/2 + 0.24) so the shaft rises gracefully UPWARD (+Y) and toward the reader (+Z)
  // while the carved silver index fingertip hovers cleanly 1.3 cm above ANY Hebrew line with zero parchment clipping!
  yadObj.rotation.order = "YXZ";
  yadObj.rotation.set(-(Math.PI / 2 + 0.24), 0.34, 0.0);
  yadObj.position.copy(yadRestPos);
  scrollRig.group.add(yadObj);

  // ===== Input Handlers (Resize, Click-to-Column, Walk Mode) =====
  window.addEventListener("resize", onResize);
  renderer.domElement.addEventListener("pointerdown", onPointerDown);
  renderer.domElement.addEventListener("pointermove", onPointerMove);
  renderer.domElement.addEventListener("pointerup", onPointerUp);
  window.addEventListener("keydown", onKeyDown);
  window.addEventListener("keyup", onKeyUp);
}

function onResize() {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
}

// ===== Camera Mode & Presets =====
function setCameraMode(mode) {
  cameraMode = mode;
  els.btnModeOrbit.classList.toggle("active", mode === "orbit");
  els.btnModeWalk.classList.toggle("active", mode === "walk");
  els.walkHint.classList.toggle("hidden", mode !== "walk");
  controls.enabled = mode === "orbit";
  camLerp = null;

  if (mode === "walk") {
    // Sync walk yaw/pitch seamlessly from current camera orientation
    const dir = new THREE.Vector3();
    camera.getWorldDirection(dir);
    walkYaw = Math.atan2(-dir.x, -dir.z);
    walkPitch = Math.asin(THREE.MathUtils.clamp(dir.y, -0.95, 0.95));
  } else {
    // Re-aim OrbitControls target slightly ahead of camera
    const dir = new THREE.Vector3();
    camera.getWorldDirection(dir);
    controls.target.copy(camera.position).addScaledVector(dir, 1.15);
    controls.target.y = THREE.MathUtils.clamp(controls.target.y, 0.65, 1.35);
    controls.update();
  }
}

function moveCameraToPreset(name, instant = false) {
  const p = CAMERA_PRESETS[name];
  if (!p) return;
  if (cameraMode !== "orbit") setCameraMode("orbit");
  if (instant) {
    camera.position.set(...p.pos);
    controls.target.set(...p.target);
    controls.update();
    camLerp = null;
  } else {
    camLerp = {
      toPos: new THREE.Vector3(...p.pos),
      toTarget: new THREE.Vector3(...p.target),
    };
  }
}

function onPointerDown(e) {
  pointerDownPos = { x: e.clientX, y: e.clientY };
  camLerp = null;
  if (cameraMode === "walk" && e.button === 0) {
    isWalkDragging = true;
    lastPointer = { x: e.clientX, y: e.clientY };
  }
}

function onPointerMove(e) {
  if (cameraMode === "walk" && isWalkDragging) {
    const dx = e.clientX - lastPointer.x;
    const dy = e.clientY - lastPointer.y;
    lastPointer = { x: e.clientX, y: e.clientY };
    walkYaw -= dx * 0.0042;
    walkPitch = THREE.MathUtils.clamp(walkPitch - dy * 0.0038, -1.35, 1.15);
  }
}

function onPointerUp(e) {
  isWalkDragging = false;
  // Detect clean click (not an orbit/look drag) for clicking a visible Torah column!
  const moved = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y);
  if (moved < 6) {
    handleParchmentClick(e);
  }
}

function onKeyDown(e) {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
  const k = e.key.toLowerCase();
  walkKeys.add(k);

  if (k === "escape" && cameraMode === "walk") {
    setCameraMode("orbit");
  } else if (k === "n") {
    els.navDrawer.classList.toggle("collapsed");
    els.btnToggleNav.classList.toggle("active", !els.navDrawer.classList.contains("collapsed"));
  } else if (e.code === "Space") {
    e.preventDefault();
    voiceReader?.togglePlayPause();
  }
}

function onKeyUp(e) {
  walkKeys.delete(e.key.toLowerCase());
}

// ===== Click Any Visible Column on the 3D Parchment =====
function handleParchmentClick(e) {
  const rect = renderer.domElement.getBoundingClientRect();
  const ndc = new THREE.Vector2(
    ((e.clientX - rect.left) / rect.width) * 2 - 1,
    -((e.clientY - rect.top) / rect.height) * 2 + 1
  );
  raycaster.setFromCamera(ndc, camera);
  const hits = raycaster.intersectObject(scrollRig.bridgeMesh, false);
  if (!hits.length) return;

  const { colIdx, lineIdx } = scrollRig.uvToColumnAndLine(hits[0].uv);
  selectColumn(colIdx, lineIdx, true);
}

function selectColumn(colIdx, lineIdx = 0, showToast = true) {
  const col = layout.columns[colIdx];
  if (!col) return;
  selectedColIdx = colIdx;
  scrollRig.scrollToColumn(colIdx, false);

  // Pick first verse on clicked line (or first verse of column)
  let targetVerse = col.firstRef?.globalVerseIdx ?? 0;
  const clickedLine = col.lines[lineIdx];
  if (clickedLine) {
    const firstTok = clickedLine.tokens.find((t) => !t.isGap);
    if (firstTok) targetVerse = firstTok.globalVerseIdx;
  }

  selectedVerseIdx = targetVerse;
  const vr = layout.allVerses[targetVerse];
  klaf.setHighlight({ selectedCol: colIdx, activeGlobalVerseIdx: targetVerse, activeWordIdx: 0 });
  if (!voiceReader.isPlaying) {
    voiceReader.setPosition(targetVerse);
  }
  updateLocationDisplays(colIdx, vr);

  if (showToast && col.firstRef && col.lastRef) {
    const pNames = col.parshaIndices.map((pi) => layout.parshiyot[pi]?.name).filter(Boolean).join(" / ");
    const rangeStr = `${col.bookEn} ${col.firstRef.ch}:${col.firstRef.v} – ${col.lastRef.ch}:${col.lastRef.v}`;
    els.toastColTitle.textContent = `Column ${colIdx + 1} of ${layout.totalColumns} · ${col.bookHe}`;
    els.toastColMeta.textContent = `${rangeStr}${pNames ? ` · Parshat ${pNames}` : ""}`;
    els.columnToast.classList.remove("hidden");
  }
}

// ===== Navigation Panel UI (5 Books, 54 Parshiyot, Chapters & Verses, Scroll Scrubber) =====
function initNavigationUI() {
  els.columnSlider.max = String(layout.totalColumns - 1);
  els.scrollStatsText.textContent =
    `${layout.meta.books} Books · ${layout.meta.parshiyot} Parshiyot · ${layout.meta.letters.toLocaleString()} Letters · ${layout.totalColumns} Columns (42 lines)`;

  // Top controls
  els.btnToggleNav.addEventListener("click", () => {
    const collapsed = els.navDrawer.classList.toggle("collapsed");
    els.btnToggleNav.classList.toggle("active", !collapsed);
  });
  els.btnModeOrbit.addEventListener("click", () => setCameraMode("orbit"));
  els.btnModeWalk.addEventListener("click", () => setCameraMode("walk"));
  els.selectCamera.addEventListener("change", (e) => moveCameraToPreset(e.target.value));

  els.btnToastClose.addEventListener("click", () => els.columnToast.classList.add("hidden"));
  els.btnToastRead.addEventListener("click", () => {
    const col = layout.columns[selectedColIdx];
    if (col?.firstRef && col?.lastRef) {
      voiceReader.readSelection(col.firstRef.globalVerseIdx, col.lastRef.globalVerseIdx);
    }
  });

  // 5 Books tabs
  const shortNames = ["Gen", "Exod", "Lev", "Num", "Deut"];
  els.bookTabs.innerHTML = "";
  layout.books.forEach((b, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `book-tab${idx === 0 ? " active" : ""}`;
    btn.innerHTML = `<span class="bt-he" lang="he" dir="rtl">${b.he}</span><span class="bt-en">${shortNames[idx]}</span>`;
    btn.title = `${b.en} (${b.translit})`;
    btn.addEventListener("click", () => {
      setSelectedBook(idx);
      jumpToVerse(idx, 1, 1);
    });
    els.bookTabs.appendChild(btn);
  });

  // Chapter & Verse selectors
  els.selectChapter.addEventListener("change", () => populateVerseSelect(selectedBookIdx, Number(els.selectChapter.value)));
  els.btnJumpVerse.addEventListener("click", () => {
    jumpToVerse(selectedBookIdx, Number(els.selectChapter.value), Number(els.selectVerse.value));
  });

  setSelectedBook(0);

  // 54 Parshiyot list + live filter
  renderParshaList("");
  els.parshaSearch.addEventListener("input", (e) => renderParshaList(e.target.value));

  // Scroll scrubber & Roll Prev/Next buttons
  els.columnSlider.addEventListener("pointerdown", () => { isSliderDragging = true; });
  els.columnSlider.addEventListener("pointerup", () => { isSliderDragging = false; });
  els.columnSlider.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    scrollRig.scrollToColumn(val, false);
    const colIdx = Math.round(val);
    const col = layout.columns[colIdx];
    const vr = col?.firstRef ? layout.allVerses[col.firstRef.globalVerseIdx] : layout.allVerses[0];
    updateLocationDisplays(colIdx, vr);
  });

  els.btnRollPrev.addEventListener("click", () => {
    const next = Math.max(0, Math.round(scrollRig.targetCol) - 1);
    selectColumn(next, 0, false);
  });
  els.btnRollNext.addEventListener("click", () => {
    const next = Math.min(layout.totalColumns - 1, Math.round(scrollRig.targetCol) + 1);
    selectColumn(next, 0, false);
  });

  // Start highlighted cleanly on Genesis 1:1
  updateLocationDisplays(0, layout.allVerses[0]);
}

function setSelectedBook(bookIdx) {
  selectedBookIdx = bookIdx;
  Array.from(els.bookTabs.children).forEach((el, i) => el.classList.toggle("active", i === bookIdx));
  const book = layout.books[bookIdx];
  els.selectChapter.innerHTML = "";
  for (let c = 1; c <= book.chapters.length; c++) {
    const opt = document.createElement("option");
    opt.value = String(c);
    opt.textContent = `Ch ${c}`;
    els.selectChapter.appendChild(opt);
  }
  populateVerseSelect(bookIdx, 1);
}

function populateVerseSelect(bookIdx, chNum) {
  const verses = layout.books[bookIdx].chapters[chNum - 1] || [];
  els.selectVerse.innerHTML = "";
  for (let v = 1; v <= verses.length; v++) {
    const opt = document.createElement("option");
    opt.value = String(v);
    opt.textContent = `v. ${v}`;
    els.selectVerse.appendChild(opt);
  }
}

function renderParshaList(filterText) {
  const q = filterText.trim().toLowerCase();
  els.parshaList.innerHTML = "";
  for (const p of layout.parshiyot) {
    if (q && !p.name.toLowerCase().includes(q) && !p.he.includes(q) && !p.ref.toLowerCase().includes(q)) {
      continue;
    }
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "parsha-item";
    btn.dataset.parshaIdx = String(p.index);
    btn.innerHTML = `
      <span class="pi-left">
        <span class="pi-name">${p.index + 1}. ${p.name}</span>
        <span class="pi-ref">${p.ref} · Col ${p.startCol + 1}</span>
      </span>
      <span class="pi-he" lang="he" dir="rtl">${p.he}</span>
    `;
    btn.addEventListener("click", () => jumpToParsha(p.index, false));
    els.parshaList.appendChild(btn);
  }
}

function jumpToParsha(parshaIdx, instant = false) {
  const p = layout.parshiyot[parshaIdx];
  if (!p) return;
  setSelectedBook(p.book);
  els.selectChapter.value = String(p.start[0]);
  populateVerseSelect(p.book, p.start[0]);
  els.selectVerse.value = String(p.start[1]);
  jumpToVerse(p.book, p.start[0], p.start[1], instant);
}

function jumpToVerse(bookIdx, ch, v, instant = false) {
  const vr = layout.verseByKey.get(`${bookIdx}:${ch}:${v}`);
  if (!vr) return;
  selectedBookIdx = bookIdx;
  selectedVerseIdx = vr.globalVerseIdx;
  selectedColIdx = vr.colIdx;

  scrollRig.scrollToColumn(vr.colIdx, instant);
  klaf.setHighlight({ selectedCol: vr.colIdx, activeGlobalVerseIdx: vr.globalVerseIdx, activeWordIdx: 0 });
  if (voiceReader) {
    const wasPlaying = voiceReader.isPlaying && !voiceReader.isPaused;
    voiceReader.setPosition(vr.globalVerseIdx);
    if (wasPlaying) {
      voiceReader.readCurrentParsha(vr.globalVerseIdx);
    }
  }
  updateLocationDisplays(vr.colIdx, vr);
  updateYadForToken(vr.tokens[0]);
}

function updateLocationDisplays(colIdx, vr) {
  if (!vr) return;
  els.locBookHe.textContent = vr.bookHe;
  els.locSummary.textContent = `${vr.bookEn} · Parshat ${vr.parshaName} · ${vr.ch}:${vr.v} · Col ${colIdx + 1}/${layout.totalColumns}`;
  els.scrubberCurrent.textContent = `Column ${colIdx + 1} / ${layout.totalColumns}`;
  if (!isSliderDragging) {
    els.columnSlider.value = String(colIdx);
  }

  // Highlight active parsha item in sidebar and scroll it smoothly into view
  const items = els.parshaList.querySelectorAll(".parsha-item");
  for (const el of items) {
    const isMatch = Number(el.dataset.parshaIdx) === vr.parshaIdx;
    el.classList.toggle("active", isMatch);
    if (isMatch) {
      el.scrollIntoView({ block: "nearest" });
    }
  }
}

// ===== Hebrew Voice Reading & Synchronized Highlighting UI =====
function initVoiceUI() {
  voiceReader = new TorahVoiceReader(layout, {
    onWordHighlight: (vr, wordIdx) => {
      if (!vr) return;
      selectedVerseIdx = vr.globalVerseIdx;
      const tok = vr.tokens[wordIdx] || vr.tokens[0];
      const targetCol = tok ? tok.colIdx : vr.colIdx;

      // Auto-unroll scroll smoothly if spoken word moves into the next column!
      if (Math.abs(scrollRig.targetCol - targetCol) > 0.45) {
        scrollRig.scrollToColumn(targetCol, false);
      }

      klaf.setHighlight({
        selectedCol: targetCol,
        activeGlobalVerseIdx: vr.globalVerseIdx,
        activeWordIdx: wordIdx,
      });
      updateLocationDisplays(targetCol, vr);
      updateVerseTicker(vr, wordIdx);
      updateYadForToken(tok);
    },
    onStateChange: (st) => {
      els.btnPlayPause.textContent = st.isPlaying && !st.isPaused ? "❚❚ Pause" : "▶ Play";
      els.btnVoiceToggle.textContent = st.voiceEnabled ? "Voice: On" : "Voice: Off";
      els.btnVoiceToggle.classList.toggle("active", st.voiceEnabled);
      els.btnVoiceToggle.setAttribute("aria-pressed", String(st.voiceEnabled));
      els.speedVal.textContent = `${st.rate.toFixed(2)}×`;
    },
    onVoiceStatus: (hasHe, msg) => {
      if (hasHe) {
        els.voiceFallback.classList.add("hidden");
      } else {
        els.voiceFallback.textContent = msg;
        els.voiceFallback.classList.remove("hidden");
      }
    },
  });

  // Sync initial verse display (Genesis 1:1)
  voiceReader.setPosition(0);

  els.btnVoiceToggle.addEventListener("click", () => {
    voiceReader.setVoiceEnabled(!voiceReader.voiceEnabled);
  });
  els.btnPlayPause.addEventListener("click", () => {
    voiceReader.togglePlayPause();
  });
  els.btnReadParsha.addEventListener("click", () => {
    voiceReader.readCurrentParsha(selectedVerseIdx);
  });
  els.btnReadSelection.addEventListener("click", () => {
    voiceReader.readSelection(selectedVerseIdx, selectedVerseIdx);
  });
  els.speedSlider.addEventListener("input", (e) => {
    voiceReader.setRate(parseFloat(e.target.value));
  });
}

function updateVerseTicker(vr, activeWordIdx) {
  els.activeVerseRef.textContent = `${vr.bookEn} ${vr.ch}:${vr.v}`;
  const html = vr.words
    .map((w, i) => (i === activeWordIdx ? `<span class="w-active">${w}</span>` : w))
    .join(" ");
  els.activeVerseText.innerHTML = html;
}

function updateYadForToken(tok) {
  if (!scrollRig || !tok) return;
  const localPos = scrollRig.getWordLocalPosition(tok);
  if (localPos) {
    yadTargetPos.copy(localPos);
  }
}

// ===== Main Render Loop =====
function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  // 1. Animate dynamic unrolling/rolling scroll mesh & Atzei Chayim rollers
  const scrolled = scrollRig.update(dt);
  if (scrolled && voiceReader) {
    const vr = layout.allVerses[selectedVerseIdx];
    if (vr) {
      const tok = vr.tokens[voiceReader.currentWordIdx] || vr.tokens[0];
      updateYadForToken(tok);
    }
  }

  // 2. Smoothly glide silver Yad pointer toward active Hebrew word (hovering cleanly above parchment)
  if (yadObj) {
    const bob = Math.sin(clock.elapsedTime * 2.2) * 0.0018;
    const goal = yadTargetPos.clone();
    goal.y += bob;
    yadObj.position.lerp(goal, Math.min(1, dt * 8.0));
  }

  // 3. Camera updates (Orbit preset tween OR First-Person Walk mode)
  if (cameraMode === "orbit") {
    if (camLerp) {
      const k = Math.min(1, dt * 5.2);
      camera.position.lerp(camLerp.toPos, k);
      controls.target.lerp(camLerp.toTarget, k);
      if (camera.position.distanceTo(camLerp.toPos) < 0.005 && controls.target.distanceTo(camLerp.toTarget) < 0.005) {
        camera.position.copy(camLerp.toPos);
        controls.target.copy(camLerp.toTarget);
        camLerp = null;
      }
    }
    controls.update();
  } else {
    // First-person sanctuary walk mode
    const euler = new THREE.Euler(walkPitch, walkYaw, 0, "YXZ");
    camera.quaternion.setFromEuler(euler);

    const forward = new THREE.Vector3(0, 0, -1).applyEuler(new THREE.Euler(0, walkYaw, 0));
    const right = new THREE.Vector3(1, 0, 0).applyEuler(new THREE.Euler(0, walkYaw, 0));
    const speed = (walkKeys.has("shift") ? 2.4 : 1.35) * dt;

    if (walkKeys.has("w") || walkKeys.has("arrowup"))    camera.position.addScaledVector(forward, speed);
    if (walkKeys.has("s") || walkKeys.has("arrowdown"))  camera.position.addScaledVector(forward, -speed);
    if (walkKeys.has("d") || walkKeys.has("arrowright")) camera.position.addScaledVector(right, speed);
    if (walkKeys.has("a") || walkKeys.has("arrowleft"))  camera.position.addScaledVector(right, -speed);
    if (walkKeys.has("e")) camera.position.y += speed * 0.7;
    if (walkKeys.has("q")) camera.position.y -= speed * 0.7;

    // Keep walker respectfully within sanctuary bounds and above floor
    camera.position.y = THREE.MathUtils.clamp(camera.position.y, 0.85, 2.8);
    const distFromCenter = Math.hypot(camera.position.x, camera.position.z);
    if (distFromCenter > 6.4) {
      camera.position.x *= 6.4 / distFromCenter;
      camera.position.z *= 6.4 / distFromCenter;
    }
  }

  renderer.render(scene, camera);
}

// Kick off blocked asset loading immediately
startLoading();
