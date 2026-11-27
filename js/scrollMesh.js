import * as THREE from "three";
import { WINDOW_COLS } from "./klafRenderer.js";
import { LINES_PER_COLUMN } from "./torahLayout.js";

/**
 * Dynamic 3D Sefer Torah Scroll Rig:
 * - Twin Blender-modeled Atzei Chayim rollers (left & right) that physically rotate during unrolling/rolling
 * - Dynamic wound parchment scroll rolls whose radii smoothly transfer as you move from Genesis 1 (right thin, left thick)
 *   to Deuteronomy 34 (right thick, left thin), complete with concentric spiral parchment layer edges
 * - Smoothly curved open klaf parchment bridge displaying ~3 crisp 42-line columns at once, with exact UV-to-column
 *   raycasting for click-to-jump and 3D world-space word coordinate mapping for the hovering silver Yad pointer.
 */

const ROLLER_X = 0.445;      // Half-distance between left and right Atzei Chayim spindles (total 0.89 m)
const ROLLER_Y = 0.099;      // Flange radius (rests flush on bimah velvet y = 0)
const KLAF_H = 0.50;         // Parchment height (50 cm)
const R_MIN = 0.029;         // Wound parchment radius on empty side
const R_MAX = 0.084;         // Wound parchment radius on full side
const VISIBLE_COLS = 3.05;   // Number of columns visible across the open span between rollers
const NX = 96;               // Horizontal mesh subdivisions across open parchment bridge
const NZ = 20;               // Vertical subdivisions for subtle natural parchment undulation

export class TorahScrollRig {
  constructor(layout, klafRenderer, etzGltf, etzAO) {
    this.layout = layout;
    this.klaf = klafRenderer;
    this.group = new THREE.Group();
    this.group.name = "SeferTorahScrollRig";

    this.currentCol = 0;      // Continuous float column index [0 .. totalColumns - 1]
    this.targetCol = 0;       // Target column for smooth roll animation
    this.lastScrollCol = 0;

    // 1. Twin Atzei Chayim wooden rollers
    const etzTemplate = etzGltf.scene;
    this._applyAO(etzTemplate, etzAO, 0.55);

    this.leftRollerGroup = new THREE.Group();
    this.leftRollerGroup.position.set(-ROLLER_X, ROLLER_Y, 0);
    this.rightRollerGroup = new THREE.Group();
    this.rightRollerGroup.position.set(ROLLER_X, ROLLER_Y, 0);

    const leftEtz = etzTemplate.clone(true);
    const rightEtz = etzTemplate.clone(true);
    // Align spindle along local Z axis (upper handle toward -Z back, lower handle toward +Z reader)
    leftEtz.rotation.x = -Math.PI / 2;
    rightEtz.rotation.x = -Math.PI / 2;
    this.leftRollerGroup.add(leftEtz);
    this.rightRollerGroup.add(rightEtz);

    // 2. Dynamic wound parchment cylinders on both rollers (with concentric layered top/bottom ends!)
    const rollSideMat = new THREE.MeshStandardMaterial({
      color: 0xe6d4ae,
      roughness: 0.78,
      metalness: 0.02,
      bumpMap: this.klaf.bumpTexture,
      bumpScale: 0.002,
    });
    const rollCapMat = new THREE.MeshStandardMaterial({
      map: this.klaf.rollEdgeTexture,
      roughness: 0.85,
      metalness: 0.0,
    });
    const cylGeo = new THREE.CylinderGeometry(1, 1, KLAF_H, 56, 1, false);
    cylGeo.rotateX(Math.PI / 2); // Align cylinder length along local Z axis!

    this.leftRollMesh = new THREE.Mesh(cylGeo, [rollSideMat, rollCapMat, rollCapMat]);
    this.leftRollMesh.castShadow = true;
    this.leftRollMesh.receiveShadow = true;
    this.leftRollerGroup.add(this.leftRollMesh);

    this.rightRollMesh = new THREE.Mesh(cylGeo, [rollSideMat, rollCapMat, rollCapMat]);
    this.rightRollMesh.castShadow = true;
    this.rightRollMesh.receiveShadow = true;
    this.rightRollerGroup.add(this.rightRollMesh);

    this.group.add(this.leftRollerGroup);
    this.group.add(this.rightRollerGroup);

    // 3. Curved open Klaf Parchment Bridge Mesh
    this.bridgeGeo = this._createBridgeGeometry();
    this.bridgeMat = new THREE.MeshStandardMaterial({
      map: this.klaf.texture,
      bumpMap: this.klaf.bumpTexture,
      bumpScale: 0.0014,
      roughness: 0.82,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });
    this.bridgeMesh = new THREE.Mesh(this.bridgeGeo, this.bridgeMat);
    this.bridgeMesh.name = "KlafParchmentBridge";
    this.bridgeMesh.castShadow = true;
    this.bridgeMesh.receiveShadow = true;
    this.group.add(this.bridgeMesh);

    // Initialize geometry & rolls at Column 0 (Genesis 1:1)
    this._updateVisuals(0);
  }

  _applyAO(root, aoTex, intensity) {
    root.traverse((child) => {
      if (child.isMesh) {
        child.castShadow = true;
        child.receiveShadow = true;
        if (aoTex && child.geometry.attributes.uv1) {
          const mats = Array.isArray(child.material) ? child.material : [child.material];
          for (const m of mats) {
            m.aoMap = aoTex;
            m.aoMapIntensity = intensity;
            m.needsUpdate = true;
          }
        }
      }
    });
  }

  _createBridgeGeometry() {
    const geo = new THREE.BufferGeometry();
    const count = (NX + 1) * (NZ + 1);
    const positions = new Float32Array(count * 3);
    const uvs = new Float32Array(count * 2);
    const indices = [];

    for (let j = 0; j < NZ; j++) {
      for (let i = 0; i < NX; i++) {
        const a = j * (NX + 1) + i;
        const b = a + 1;
        const c = a + (NX + 1);
        const d = c + 1;
        indices.push(a, c, b, b, c, d);
      }
    }

    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geo.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
    geo.setIndex(indices);
    return geo;
  }

  /** Compute dynamic wound parchment radii (right grows thicker as you advance from Genesis to Deuteronomy). */
  _getRollRadii(colFloat) {
    const total = Math.max(1, this.layout.totalColumns - 1);
    const prog = THREE.MathUtils.clamp(colFloat / total, 0, 1);
    // Conservation of parchment area: r^2 scales linearly with wound length!
    const rMin2 = R_MIN * R_MIN;
    const rMax2 = R_MAX * R_MAX;
    const rRight = Math.sqrt(rMin2 + (rMax2 - rMin2) * prog);
    const rLeft = Math.sqrt(rMin2 + (rMax2 - rMin2) * (1 - prog));
    return { rLeft, rRight, prog };
  }

  /** Evaluate curved parchment surface position (local x, y, z) for normalized bridge u in [0..1], v in [0..1]. */
  _evalSurface(u, v, rLeft, rRight) {
    // u = 0 wraps smoothly off top-inner shoulder of Left roll (-ROLLER_X),
    // u = 1 wraps smoothly onto top-inner shoulder of Right roll (+ROLLER_X)
    const xStart = -ROLLER_X + rLeft * 0.15;
    const xEnd = ROLLER_X - rRight * 0.15;
    const x = THREE.MathUtils.lerp(xStart, xEnd, u);
    const z = (v - 0.5) * KLAF_H; // v=0 top of column (-Z), v=1 bottom of column (+Z)

    const yL = ROLLER_Y + rLeft + 0.002;
    const yR = ROLLER_Y + rRight + 0.002;

    // Smooth catenary-like bridge resting gracefully between the two wound rolls
    const baseSlope = THREE.MathUtils.lerp(yL, yR, u);
    const edgeDrop = Math.sin(u * Math.PI);
    // Gentle dip in the open center so parchment sits comfortably across the bimah
    const dip = -0.026 * Math.pow(edgeDrop, 1.35);
    // Slight tangential wrap downward at extreme left/right ends onto the roll curve
    const wrapL = u < 0.08 ? -0.012 * Math.pow((0.08 - u) / 0.08, 2) : 0;
    const wrapR = u > 0.92 ? -0.012 * Math.pow((u - 0.92) / 0.08, 2) : 0;
    // Very subtle organic calfskin undulation
    const ripple = 0.0018 * Math.sin(u * Math.PI * 5.0 + 0.6) * Math.cos(v * Math.PI * 2.0) * edgeDrop;

    const y = baseSlope + dip + wrapL + wrapR + ripple;
    return { x, y, z };
  }

  _updateVisuals(colFloat) {
    const maxCol = Math.max(0, this.layout.totalColumns - 1);
    const clamped = THREE.MathUtils.clamp(colFloat, 0, maxCol);
    const { rLeft, rRight } = this._getRollRadii(clamped);

    // Update wound roll cylinder scales
    this.leftRollMesh.scale.set(rLeft, rLeft, 1);
    this.rightRollMesh.scale.set(rRight, rRight, 1);

    // Rotate rollers proportionally to parchment motion!
    // Advancing colFloat (+delta) moves parchment rightward (+X) -> rolls rotate clockwise around local Z (-Z rotation)
    const dCol = clamped - this.lastScrollCol;
    if (Math.abs(dCol) > 1e-6) {
      const colPhysicalWidth = (ROLLER_X * 1.85) / VISIBLE_COLS;
      const dist = dCol * colPhysicalWidth;
      this.leftRollerGroup.rotation.z -= dist / rLeft;
      this.rightRollerGroup.rotation.z -= dist / rRight;
      this.lastScrollCol = clamped;
    }

    // Re-render 5-column canvas window if integer center column changed
    const centerInt = Math.round(clamped);
    this.klaf.renderWindow(centerInt, false);

    // Fractional offset between continuous `clamped` and integer canvas center `centerInt`
    // Remember RTL canvas: increasing col moves to LEFT (smaller canvas U)!
    // Wait: slot 2 (canvas U = 0.5) is `centerInt`.
    // Col `clamped` is at canvas U = 0.5 - (clamped - centerInt) / WINDOW_COLS.
    const frac = clamped - centerInt;
    const uSpan = VISIBLE_COLS / WINDOW_COLS;
    const uCenterCanvas = 0.5 - frac / WINDOW_COLS;
    const uCanvasLeft = uCenterCanvas - uSpan * 0.5;

    const posAttr = this.bridgeGeo.attributes.position;
    const uvAttr = this.bridgeGeo.attributes.uv;

    let ptr = 0;
    for (let j = 0; j <= NZ; j++) {
      const v = j / NZ; // 0 = top of column (-Z), 1 = bottom of column (+Z)
      for (let i = 0; i <= NX; i++) {
        const u = i / NX; // 0 = left (-X), 1 = right (+X)
        const p = this._evalSurface(u, v, rLeft, rRight);
        posAttr.setXYZ(ptr, p.x, p.y, p.z);
        // Three.js CanvasTexture has flipY=true -> UV v=1 is top of canvas, v=0 is bottom of canvas
        const texU = THREE.MathUtils.clamp(uCanvasLeft + u * uSpan, 0.001, 0.999);
        const texV = 1.0 - v;
        uvAttr.setXY(ptr, texU, texV);
        ptr++;
      }
    }

    posAttr.needsUpdate = true;
    uvAttr.needsUpdate = true;
    this.bridgeGeo.computeVertexNormals();
  }

  /** Set target scroll column (animated smoothly in update()). */
  scrollToColumn(colFloat, instant = false) {
    const maxCol = Math.max(0, this.layout.totalColumns - 1);
    this.targetCol = THREE.MathUtils.clamp(colFloat, 0, maxCol);
    if (instant) {
      this.currentCol = this.targetCol;
      this._updateVisuals(this.currentCol);
    }
  }

  update(dt) {
    const diff = this.targetCol - this.currentCol;
    if (Math.abs(diff) > 0.0008) {
      // Smooth damped unrolling/rolling motion (fast across long jumps, gentle settle)
      const speed = Math.min(1, dt * (Math.abs(diff) > 8 ? 4.2 : 6.5));
      this.currentCol += diff * speed;
      this._updateVisuals(this.currentCol);
      return true;
    } else if (Math.abs(diff) > 0) {
      this.currentCol = this.targetCol;
      this._updateVisuals(this.currentCol);
      return true;
    }
    return false;
  }

  /**
   * Convert a raycast hit UV on the bridgeMesh into exact column index & line index!
   */
  uvToColumnAndLine(uv) {
    const frac = this.currentCol - this.klaf.windowCenterCol;
    const uSpan = VISIBLE_COLS / WINDOW_COLS;
    const uCenterCanvas = 0.5 - frac / WINDOW_COLS;
    // Note: uv.x is ALREADY canvas texU!
    const colFloat = this.klaf.windowCenterCol + (0.5 - uv.x) * WINDOW_COLS;
    const colIdx = THREE.MathUtils.clamp(Math.round(colFloat), 0, this.layout.totalColumns - 1);

    const vFromTop = 1.0 - uv.y;
    const topFrac = 148 / 1536;
    const botFrac = 178 / 1536;
    const lineNorm = (vFromTop - topFrac) / (1 - topFrac - botFrac);
    const lineIdx = THREE.MathUtils.clamp(Math.floor(lineNorm * LINES_PER_COLUMN), 0, LINES_PER_COLUMN - 1);
    return { colIdx, lineIdx };
  }

  /**
   * Compute local 3D point inside `this.group` right above a given token (word) on the open parchment,
   * so the silver Yad pointer hovers smoothly over the word being read aloud!
   */
  getWordLocalPosition(tok) {
    if (!tok || tok.colIdx < 0) return null;
    const { rLeft, rRight } = this._getRollRadii(this.currentCol);

    // Column offset relative to visible bridge center (currentCol):
    // In RTL: colIdx < currentCol is to the RIGHT (+u), colIdx > currentCol is to the LEFT (-u)
    const dCol = this.currentCol - tok.colIdx;
    // Within a single column, xRight..xLeft is [0..1] (0=left margin, 1=right margin)
    const xWordNorm = (tok.xLeft + tok.xRight) * 0.5;
    const padFrac = 52 / 614;
    const wordInCol = padFrac + xWordNorm * (1 - 2 * padFrac) - 0.5; // [-0.5 .. +0.5]

    const u = 0.5 + (dCol + wordInCol) / VISIBLE_COLS;
    if (u < 0.04 || u > 0.96) return null;

    const topFrac = 148 / 1536;
    const botFrac = 178 / 1536;
    const v = topFrac + ((tok.lineIdx + 0.72) / LINES_PER_COLUMN) * (1 - topFrac - botFrac);

    const p = this._evalSurface(u, v, rLeft, rRight);
    return new THREE.Vector3(p.x, p.y + 0.013, p.z); // Hover 1.3 cm cleanly above klaf (never touches ink!)
  }
}
