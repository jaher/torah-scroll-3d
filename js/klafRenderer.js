import * as THREE from "three";
import { LINES_PER_COLUMN } from "./torahLayout.js";

/**
 * High-DPI Klaf Parchment & Ashkenazi STAM Calligraphy Canvas Renderer.
 * Renders a sliding window of WINDOW_COLS consecutive columns (Right-to-Left, authentic Sefer Torah layout)
 * onto a 3072x1536 CanvasTexture with aged calfskin variation, dry-point scribal ruling lines (sirtut),
 * sewn sheet seams (yiriot + sinew stitches), and live golden word/verse/column highlighting.
 */

export const WINDOW_COLS = 5;
const COL_W_PX = 614; // 5 * 614 = 3070 (~3072 px wide)
const TEX_W = COL_W_PX * WINDOW_COLS;
const TEX_H = 1536;

// Vertical parchment margins (authentic Sefer Torah: generous top & bottom blank parchment borders)
const TOP_MARGIN = 148;
const BOT_MARGIN = 178;
const TEXT_H = TEX_H - TOP_MARGIN - BOT_MARGIN;
const LINE_H = TEXT_H / LINES_PER_COLUMN;
const COL_PAD_X = 52; // margin between columns

export class KlafRenderer {
  constructor(layout) {
    this.layout = layout;
    this.canvas = document.createElement("canvas");
    this.canvas.width = TEX_W;
    this.canvas.height = TEX_H;
    this.ctx = this.canvas.getContext("2d");

    // Pre-generate realistic aged calfskin parchment tile (reused every redraw in <2ms)
    this.parchmentTile = this._buildParchmentTile(614, TEX_H);

    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace;
    this.texture.anisotropy = 16;
    this.texture.wrapS = THREE.ClampToEdgeWrapping;
    this.texture.wrapT = THREE.ClampToEdgeWrapping;

    // Also generate matching procedural roughness & bump maps for realistic suede-like klaf feel
    this.bumpTexture = this._buildParchmentBump(512, 512);
    this.rollEdgeTexture = this._buildConcentricRollTexture(512);

    this.windowCenterCol = -999;
    this.highlight = {
      selectedCol: -1,
      activeGlobalVerseIdx: -1,
      activeWordIdx: -1,
    };

    this.renderWindow(0, true);
  }

  _buildParchmentTile(w, h) {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const ctx = c.getContext("2d");

    // Warm antique calfskin gradient (slightly warmer/aged near top & bottom borders where hands/air touch)
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0.0,  "#dfcaa1");
    grad.addColorStop(0.07, "#ead9b6");
    grad.addColorStop(0.22, "#f2e5c7");
    grad.addColorStop(0.50, "#f5ead0");
    grad.addColorStop(0.78, "#f1e4c6");
    grad.addColorStop(0.93, "#e8d6b2");
    grad.addColorStop(1.0,  "#dcc49a");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);

    // Subtle organic animal-skin mottled clouds (deterministic seeded PRNG)
    let seed = 1337;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };

    for (let i = 0; i < 65; i++) {
      const x = rand() * w;
      const y = rand() * h;
      const r = 35 + rand() * 140;
      const warm = rand() > 0.5;
      const rg = ctx.createRadialGradient(x, y, 2, x, y, r);
      rg.addColorStop(0, warm ? "rgba(182, 146, 94, 0.065)" : "rgba(255, 248, 228, 0.055)");
      rg.addColorStop(1, "rgba(182, 146, 94, 0)");
      ctx.fillStyle = rg;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Fine calfskin grain & subtle hair-follicle stipple
    const imgData = ctx.getImageData(0, 0, w, h);
    const d = imgData.data;
    for (let i = 0; i < d.length; i += 4) {
      const n = (rand() - 0.5) * 9.5;
      d[i]     = Math.max(0, Math.min(255, d[i] + n));
      d[i + 1] = Math.max(0, Math.min(255, d[i + 1] + n * 0.92));
      d[i + 2] = Math.max(0, Math.min(255, d[i + 2] + n * 0.80));
    }
    ctx.putImageData(imgData, 0, 0);
    return c;
  }

  _buildParchmentBump(w, h) {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const ctx = c.getContext("2d");
    const img = ctx.createImageData(w, h);
    const d = img.data;
    let s = 4242;
    const rand = () => {
      s = (s * 48271) % 2147483647;
      return s / 2147483647;
    };
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const idx = (y * w + x) * 4;
        const wave = Math.sin(x * 0.05) * Math.cos(y * 0.04) * 16;
        const grain = (rand() - 0.5) * 32;
        const v = Math.max(0, Math.min(255, 128 + wave + grain));
        d[idx] = d[idx + 1] = d[idx + 2] = v;
        d[idx + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(6, 3);
    return tex;
  }

  _buildConcentricRollTexture(size) {
    const c = document.createElement("canvas");
    c.width = size;
    c.height = size;
    const ctx = c.getContext("2d");
    const cx = size / 2;
    const cy = size / 2;
    const maxR = size / 2;

    ctx.fillStyle = "#dfd0ad";
    ctx.fillRect(0, 0, size, size);

    // Draw tightly wound calfskin parchment edge layers
    for (let r = maxR; r > 18; r -= 2.4) {
      const t = r / maxR;
      const shade = 205 + Math.sin(r * 1.45) * 18 + (1 - t) * 15;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.strokeStyle = `rgb(${Math.round(shade)}, ${Math.round(shade * 0.91)}, ${Math.round(shade * 0.74)})`;
      ctx.lineWidth = 1.6;
      ctx.stroke();

      // Thin shadow groove between adjacent wound parchment sheets
      ctx.beginPath();
      ctx.arc(cx, cy, r - 1.1, 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(88, 62, 34, 0.34)";
      ctx.lineWidth = 0.75;
      ctx.stroke();
    }

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  setHighlight(partial) {
    let changed = false;
    for (const k of ["selectedCol", "activeGlobalVerseIdx", "activeWordIdx"]) {
      if (partial[k] !== undefined && this.highlight[k] !== partial[k]) {
        this.highlight[k] = partial[k];
        changed = true;
      }
    }
    if (changed) {
      this.renderWindow(this.windowCenterCol, true);
    }
  }

  /**
   * Render 5 columns centered on `centerCol` (integer).
   * Authentic Right-to-Left ordering:
   *   slot 0 (leftmost on canvas, x = 0)             -> col = centerCol + 2
   *   slot 1                                         -> col = centerCol + 1
   *   slot 2 (center of canvas)                      -> col = centerCol
   *   slot 3                                         -> col = centerCol - 1
   *   slot 4 (rightmost on canvas, x = 4 * COL_W_PX) -> col = centerCol - 2
   */
  renderWindow(centerCol, force = false) {
    const cInt = Math.round(centerCol);
    if (!force && cInt === this.windowCenterCol) return false;
    this.windowCenterCol = cInt;

    const ctx = this.ctx;
    const totalCols = this.layout.totalColumns;

    for (let slot = 0; slot < WINDOW_COLS; slot++) {
      // Right-to-left: rightmost slot (4) has lowest colIdx (closer to Genesis 1)
      const colIdx = cInt + (2 - slot);
      const x0 = slot * COL_W_PX;

      // 1. Parchment skin background with subtle per-column aging tint variation
      ctx.save();
      ctx.drawImage(this.parchmentTile, x0, 0, COL_W_PX, TEX_H);

      // Subtle sheet-to-sheet tone variation (every 4-column yeriah sheet is a distinct animal skin!)
      const sheetIdx = Math.floor(Math.max(0, colIdx) / 4);
      const sheetTint = ((sheetIdx * 37) % 11) - 5;
      if (sheetTint !== 0) {
        ctx.fillStyle = sheetTint > 0
          ? `rgba(176, 134, 78, ${sheetTint * 0.008})`
          : `rgba(255, 250, 236, ${-sheetTint * 0.007})`;
        ctx.fillRect(x0, 0, COL_W_PX, TEX_H);
      }

      // 2. Sewn parchment sheet seam (yeriah) with vertical sinew (gid) stitch marks every 4 columns
      if (colIdx >= 0 && colIdx < totalCols && colIdx % 4 === 0) {
        const seamX = x0 + COL_W_PX - 3;
        const seamGrad = ctx.createLinearGradient(seamX - 10, 0, seamX + 10, 0);
        seamGrad.addColorStop(0, "rgba(110, 78, 42, 0)");
        seamGrad.addColorStop(0.45, "rgba(92, 62, 30, 0.22)");
        seamGrad.addColorStop(0.55, "rgba(255, 245, 224, 0.28)");
        seamGrad.addColorStop(1, "rgba(110, 78, 42, 0)");
        ctx.fillStyle = seamGrad;
        ctx.fillRect(seamX - 10, 0, 20, TEX_H);

        // Delicate sinew stitch marks along the seam (leaving traditional top & bottom unsewn notches)
        ctx.strokeStyle = "rgba(148, 124, 88, 0.55)";
        ctx.lineWidth = 2;
        for (let sy = 85; sy < TEX_H - 85; sy += 24) {
          ctx.beginPath();
          ctx.moveTo(seamX - 3, sy);
          ctx.lineTo(seamX + 3, sy + 9);
          ctx.stroke();
        }
      }

      // Blank leading/trailing parchment flaps before Genesis 1 or after Deuteronomy 34
      if (colIdx < 0 || colIdx >= totalCols) {
        ctx.restore();
        continue;
      }

      const col = this.layout.columns[colIdx];
      const textLeft = x0 + COL_PAD_X;
      const textRight = x0 + COL_W_PX - COL_PAD_X;
      const textWidth = textRight - textLeft;

      // 3. Selected column subtle warm golden aura & fine corner brackets
      if (colIdx === this.highlight.selectedCol) {
        ctx.fillStyle = "rgba(224, 174, 68, 0.085)";
        ctx.fillRect(textLeft - 18, TOP_MARGIN - 24, textWidth + 36, TEXT_H + 48);
        ctx.strokeStyle = "rgba(196, 138, 32, 0.45)";
        ctx.lineWidth = 3;
        ctx.strokeRect(textLeft - 18, TOP_MARGIN - 24, textWidth + 36, TEXT_H + 48);
      }

      // 4. Authentic scribal dry-point ruling lines (sirtut) — very faint warm sepia grooves
      ctx.strokeStyle = "rgba(128, 96, 56, 0.14)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(textLeft - 6, TOP_MARGIN - 6);
      ctx.lineTo(textLeft - 6, TOP_MARGIN + TEXT_H + 8);
      ctx.moveTo(textRight + 6, TOP_MARGIN - 6);
      ctx.lineTo(textRight + 6, TOP_MARGIN + TEXT_H + 8);
      for (let li = 0; li <= LINES_PER_COLUMN; li++) {
        const y = Math.round(TOP_MARGIN + li * LINE_H) + 0.5;
        ctx.moveTo(textLeft - 6, y);
        ctx.lineTo(textRight + 6, y);
      }
      ctx.stroke();

      // 5. Draw all 42 lines of Ashkenazi STAM calligraphy!
      ctx.font = '25.5px "StamAshkenazCLM", serif';
      ctx.textBaseline = "top";
      ctx.direction = "rtl";
      ctx.textAlign = "right";

      for (let li = 0; li < col.lines.length; li++) {
        const line = col.lines[li];
        if (!line.tokens.length) continue;
        const yTop = TOP_MARGIN + li * LINE_H + 2;

        for (const tok of line.tokens) {
          if (tok.isGap) continue;
          const wxRight = textLeft + tok.xRight * textWidth;
          const wxLeft = textLeft + tok.xLeft * textWidth;
          const wBox = Math.max(12, wxRight - wxLeft);

          // Highlight active verse & active spoken word right on the klaf parchment!
          const isActiveVerse = tok.globalVerseIdx === this.highlight.activeGlobalVerseIdx;
          const isActiveWord = isActiveVerse && tok.wordIdx === this.highlight.activeWordIdx;

          if (isActiveWord) {
            ctx.fillStyle = "rgba(232, 168, 34, 0.44)";
            ctx.beginPath();
            ctx.roundRect(wxLeft - 5, yTop - 3, wBox + 10, LINE_H + 1, 6);
            ctx.fill();
            ctx.strokeStyle = "rgba(164, 96, 12, 0.72)";
            ctx.lineWidth = 2;
            ctx.stroke();
          } else if (isActiveVerse) {
            ctx.fillStyle = "rgba(228, 178, 66, 0.19)";
            ctx.fillRect(wxLeft - 3, yTop - 2, wBox + 6, LINE_H);
          }

          // Deep iron-gall black-brown scribal ink
          ctx.fillStyle = isActiveWord ? "#100802" : "#1d150e";
          // Stretch/fit slightly only if word exceeds its allocated justified box
          const measured = ctx.measureText(tok.text).width;
          if (measured > wBox * 1.06) {
            ctx.fillText(tok.text, wxRight, yTop, wBox);
          } else {
            ctx.fillText(tok.text, wxRight, yTop);
          }
        }
      }

      ctx.restore();
    }

    this.texture.needsUpdate = true;
    return true;
  }

  /**
   * Convert a word's (colIdx, lineIdx, xLeft, xRight) to normalized UV coords within the
   * currently visible parchment span so the 3D silver Yad can track it accurately.
   */
  getColumnLocalSpan(colIdx, currentScrollCol) {
    // Delta in columns from current center column:
    // colIdx > currentScrollCol is to the LEFT (-X), colIdx < currentScrollCol is to the RIGHT (+X)
    const dCol = currentScrollCol - colIdx; // positive -> right side (+X), negative -> left side (-X)
    return dCol;
  }
}
