/**
 * Sefer Torah 42-line-per-column (Amud) layout engine.
 * Converts the complete 5-book Masoretic consonantal Torah (54 parshiyot, 5,846 verses, 304,801 letters)
 * into authentic 42-line justified parchment columns with petuchah/setumah paragraph breaks
 * and 4-blank-line dividers between books.
 */

export const LINES_PER_COLUMN = 42;
const TARGET_LINE_CHARS = 41; // Standard Ashkenazi Sefer Torah (~245 columns x 42 lines = 304,801 letters)
const SETUMAH_GAP_CHARS = 9;

export function buildTorahLayout(torahData) {
  const { books, parshiyot, meta } = torahData;

  // Build quick parsha lookup by (book, ch, v)
  const parshaByBook = [[], [], [], [], []];
  for (const p of parshiyot) {
    parshaByBook[p.book].push(p);
  }

  function findParshaIdx(bookIdx, ch, v) {
    const list = parshaByBook[bookIdx];
    for (const p of list) {
      const [sc, sv] = p.start;
      const [ec, ev] = p.end;
      const afterStart = ch > sc || (ch === sc && v >= sv);
      const beforeEnd = ch < ec || (ch === ec && v <= ev);
      if (afterStart && beforeEnd) return p.index;
    }
    return list.length ? list[list.length - 1].index : 0;
  }

  const columns = [];
  const allVerses = [];
  const verseByKey = new Map();

  let curLines = [];
  let curLineTokens = [];
  let curLineChars = 0;

  function pushLine(isParagraphEnd = false, isBlank = false) {
    curLines.push({
      tokens: curLineTokens,
      isParagraphEnd,
      isBlank,
    });
    curLineTokens = [];
    curLineChars = 0;

    if (curLines.length >= LINES_PER_COLUMN) {
      finalizeColumn();
    }
  }

  function finalizeColumn() {
    if (curLines.length === 0) return;
    const colIdx = columns.length;

    // Pad last column to 42 lines if needed
    while (curLines.length < LINES_PER_COLUMN) {
      curLines.push({ tokens: [], isParagraphEnd: true, isBlank: true });
    }

    let firstVerse = null;
    let lastVerse = null;
    const parshaSet = new Set();

    // Compute normalized RTL horizontal span [xStart..xEnd] in [0..1] (0 = left edge, 1 = right edge)
    // for every word token on every line so both canvas rendering and Yad pointer / highlighting match 1:1!
    for (let li = 0; li < curLines.length; li++) {
      const line = curLines[li];
      const tokens = line.tokens;
      if (!tokens.length) continue;

      let totalUnits = 0;
      let spaceSlots = 0;
      for (let ti = 0; ti < tokens.length; ti++) {
        const tok = tokens[ti];
        if (tok.isGap) {
          totalUnits += SETUMAH_GAP_CHARS;
        } else {
          totalUnits += Math.max(1.2, tok.text.length);
          if (ti < tokens.length - 1 && !tokens[ti + 1].isGap) {
            spaceSlots += 1;
          }
          if (!firstVerse) firstVerse = tok;
          lastVerse = tok;
          parshaSet.add(tok.parshaIdx);
        }
      }

      // Justify full lines across [0..1]; partial paragraph-end lines keep natural spacing from right margin
      const baseSpace = 1.05;
      const naturalWidth = totalUnits + spaceSlots * baseSpace;
      const shouldJustify = !line.isParagraphEnd && spaceSlots > 0 && naturalWidth > TARGET_LINE_CHARS * 0.58;
      const scale = shouldJustify ? 1.0 / Math.max(naturalWidth, TARGET_LINE_CHARS * 0.85) : 1.0 / Math.max(TARGET_LINE_CHARS + 3, naturalWidth);

      const usedByWordsAndGaps = totalUnits * scale;
      const gapSpace = shouldJustify && spaceSlots > 0
        ? Math.max(0.012, (1.0 - usedByWordsAndGaps) / spaceSlots)
        : baseSpace * scale;

      let cursorRight = 1.0; // Start at right margin (1.0) moving leftward toward 0.0
      for (let ti = 0; ti < tokens.length; ti++) {
        const tok = tokens[ti];
        if (tok.isGap) {
          cursorRight -= SETUMAH_GAP_CHARS * scale;
          tok.xRight = cursorRight;
          tok.xLeft = cursorRight;
        } else {
          const wSpan = Math.max(1.2, tok.text.length) * scale;
          tok.xRight = cursorRight;
          tok.xLeft = Math.max(0.0, cursorRight - wSpan);
          tok.colIdx = colIdx;
          tok.lineIdx = li;
          cursorRight = tok.xLeft;
          if (ti < tokens.length - 1 && !tokens[ti + 1].isGap) {
            cursorRight -= gapSpace;
          }
        }
      }
    }

    const bookIdx = firstVerse ? firstVerse.book : 0;
    const bookObj = books[bookIdx];

    columns.push({
      index: colIdx,
      bookIdx,
      bookEn: bookObj.en,
      bookHe: bookObj.he,
      parshaIndices: Array.from(parshaSet),
      firstRef: firstVerse ? { book: firstVerse.book, ch: firstVerse.ch, v: firstVerse.v, globalVerseIdx: firstVerse.globalVerseIdx } : null,
      lastRef: lastVerse ? { book: lastVerse.book, ch: lastVerse.ch, v: lastVerse.v, globalVerseIdx: lastVerse.globalVerseIdx } : null,
      lines: curLines,
    });

    curLines = [];
  }

  // Stream every single verse across all 5 books into 42-line columns
  for (let bIdx = 0; bIdx < books.length; bIdx++) {
    const book = books[bIdx];

    // Traditional 4 blank lines separating the Five Books of Moses
    if (bIdx > 0) {
      if (curLineTokens.length > 0) pushLine(true, false);
      // If fewer than 7 lines remain on current column, start new book cleanly at top of next column
      if (curLines.length > LINES_PER_COLUMN - 7) {
        finalizeColumn();
      } else {
        for (let k = 0; k < 4; k++) {
          pushLine(true, true);
        }
      }
    }

    for (let cIdx = 0; cIdx < book.chapters.length; cIdx++) {
      const chNum = cIdx + 1;
      const chapter = book.chapters[cIdx];

      for (let vIdx = 0; vIdx < chapter.length; vIdx++) {
        const vNum = vIdx + 1;
        const verseText = chapter[vIdx];
        const words = verseText.split(" ").filter(Boolean);
        const parshaIdx = findParshaIdx(bIdx, chNum, vNum);
        const globalVerseIdx = allVerses.length;

        const verseRecord = {
          globalVerseIdx,
          book: bIdx,
          bookEn: book.en,
          bookHe: book.he,
          ch: chNum,
          v: vNum,
          parshaIdx,
          parshaName: parshiyot[parshaIdx]?.name || "",
          parshaHe: parshiyot[parshaIdx]?.he || "",
          text: verseText,
          words,
          tokens: [],
          colIdx: 0,
          lineIdx: 0,
        };
        allVerses.push(verseRecord);
        verseByKey.set(`${bIdx}:${chNum}:${vNum}`, verseRecord);

        for (let wi = 0; wi < words.length; wi++) {
          const w = words[wi];
          const wLen = w.length;
          const addCost = curLineTokens.length > 0 ? wLen + 1.05 : wLen;

          if (curLineTokens.length > 0 && curLineChars + addCost > TARGET_LINE_CHARS) {
            pushLine(false, false);
          }

          const tok = {
            text: w,
            book: bIdx,
            ch: chNum,
            v: vNum,
            wordIdx: wi,
            globalVerseIdx,
            parshaIdx,
            colIdx: -1,
            lineIdx: -1,
            xLeft: 0,
            xRight: 1,
          };
          curLineTokens.push(tok);
          curLineChars += curLineTokens.length === 1 ? wLen : wLen + 1.05;
          verseRecord.tokens.push(tok);
        }

        // Honor Petuchah (open paragraph) and Setumah (closed paragraph) breaks from Masoretic text
        const brk = book.breaks[`${chNum}:${vNum}`];
        if (brk === "P") {
          pushLine(true, false);
        } else if (brk === "S") {
          if (curLineChars + SETUMAH_GAP_CHARS + 5 > TARGET_LINE_CHARS) {
            pushLine(true, false);
          } else {
            curLineTokens.push({ isGap: true });
            curLineChars += SETUMAH_GAP_CHARS;
          }
        }
      }
    }
  }

  if (curLineTokens.length > 0) {
    pushLine(true, false);
  }
  if (curLines.length > 0) {
    finalizeColumn();
  }

  // Back-populate each verse's starting column & line index
  for (const vr of allVerses) {
    if (vr.tokens.length > 0) {
      vr.colIdx = vr.tokens[0].colIdx;
      vr.lineIdx = vr.tokens[0].lineIdx;
    }
  }

  // Enrich parshiyot with start column & verse index range
  const enrichedParshiyot = parshiyot.map((p) => {
    const startV = verseByKey.get(`${p.book}:${p.start[0]}:${p.start[1]}`);
    const endV = verseByKey.get(`${p.book}:${p.end[0]}:${p.end[1]}`);
    return {
      ...p,
      startCol: startV ? startV.colIdx : 0,
      endCol: endV ? endV.colIdx : columns.length - 1,
      startGlobalVerseIdx: startV ? startV.globalVerseIdx : 0,
      endGlobalVerseIdx: endV ? endV.globalVerseIdx : allVerses.length - 1,
    };
  });

  return {
    meta,
    books,
    parshiyot: enrichedParshiyot,
    columns,
    allVerses,
    verseByKey,
    totalColumns: columns.length,
  };
}
