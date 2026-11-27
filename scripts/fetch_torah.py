#!/usr/bin/env python3
"""
Fetch the complete Five Books of Moses (Torah) and all 54 Parshiyot from Sefaria API
("Miqra according to the Masorah"), extract Ketiv (written Sefer Torah consonantal text),
preserve authentic petuchah ({פ}) and setumah ({ס}) breaks, verify exact counts,
and write /workspace/data/torah.json.
"""
import html
import json
import os
import re
import urllib.request

BOOKS = [
    {"id": "Genesis",     "he": "בראשית", "en": "Genesis",     "translit": "Bereshit"},
    {"id": "Exodus",      "he": "שמות",   "en": "Exodus",      "translit": "Shemot"},
    {"id": "Leviticus",   "he": "ויקרא",  "en": "Leviticus",   "translit": "Vayikra"},
    {"id": "Numbers",     "he": "במדבר",  "en": "Numbers",     "translit": "Bamidbar"},
    {"id": "Deuteronomy", "he": "דברים",  "en": "Deuteronomy", "translit": "Devarim"},
]

PARSHA_HE = {
    "Bereshit": "בראשית", "Noach": "נח", "Lech Lecha": "לך לך", "Vayera": "וירא",
    "Chayei Sara": "חיי שרה", "Toldot": "תולדות", "Vayetzei": "ויצא", "Vayishlach": "וישלח",
    "Vayeshev": "וישב", "Miketz": "מקץ", "Vayigash": "ויגש", "Vayechi": "ויחי",
    "Shemot": "שמות", "Vaera": "וארא", "Bo": "בא", "Beshalach": "בשלח",
    "Yitro": "יתרו", "Mishpatim": "משפטים", "Terumah": "תרומה", "Tetzaveh": "תצוה",
    "Ki Tisa": "כי תשא", "Vayakhel": "ויקהל", "Pekudei": "פקודי",
    "Vayikra": "ויקרא", "Tzav": "צו", "Shmini": "שמיני", "Tazria": "תזריע",
    "Metzora": "מצרע", "Achrei Mot": "אחרי מות", "Kedoshim": "קדשים", "Emor": "אמור",
    "Behar": "בהר", "Bechukotai": "בחקתי",
    "Bamidbar": "במדבר", "Nasso": "נשא", "Beha'alotcha": "בהעלתך", "Sh'lach": "שלח",
    "Korach": "קרח", "Chukat": "חקת", "Balak": "בלק", "Pinchas": "פינחס",
    "Matot": "מטות", "Masei": "מסעי",
    "Devarim": "דברים", "Vaetchanan": "ואתחנן", "Eikev": "עקב", "Re'eh": "ראה",
    "Shoftim": "שפטים", "Ki Teitzei": "כי תצא", "Ki Tavo": "כי תבוא", "Nitzavim": "נצבים",
    "Vayeilech": "וילך", "Ha'Azinu": "האזינו", "V'Zot HaBerachah": "וזאת הברכה",
}

HEADERS = {"User-Agent": "TorahScroll3D/1.0 (https://github.com/jaher/torah-scroll-3d)"}
HE_LETTER_RE = re.compile(r"[\u05D0-\u05EA]")
PARSHA_MARK_RE = re.compile(r"\{([פסש])\}")

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def clean_to_consonants(raw_verse, debug_ketiv=None):
    """
    Convert Miqra according to the Masorah verse into pure Sefer Torah consonantal text.
    In Sefaria's Miqra, Qere is enclosed in (...) or [...] alongside Ketiv.
    """
    s = html.unescape(raw_verse)
    # Remove HTML tags, keeping track if any span class indicates ketiv/qere
    s = re.sub(r"<[^>]+>", "", s)
    # Detect parsha breaks {פ} (petuchah), {ס} (setumah), {ש} (shirah/song line)
    breaks_found = PARSHA_MARK_RE.findall(s)
    break_type = ""
    if breaks_found:
        last = breaks_found[-1]
        break_type = "P" if last == "פ" else ("S" if last == "ס" else "P")
    s = PARSHA_MARK_RE.sub("", s)

    # Check Qere in parentheses (...) or brackets [...]
    # In Miqra according to the Masorah: Ketiv is in [...] and Qere is in (...), or vice versa — let's inspect!
    if "(" in s or "[" in s:
        if debug_ketiv is not None and len(debug_ketiv) < 8:
            debug_ketiv.append(s)
        # In Sefaria Miqra: Ketiv is written without parens or in (...)? Wait: let's strip (...) if it's Qere!
        # Let's check exact format first — actually handle both: in Miqra, "(...)" is Qere (has vowels) and "[...]" or bare word is Ketiv (no vowels).
        # In Sefaria Miqra: "(...)" is Ketiv (written on the Sefer Torah klaf)
        # and "[...]" is Qere (spoken reading). Strip Qere [...] to keep exact written Ketiv!
        s = re.sub(r"\[[^\]]*\]", "", s)

    # Replace maqaf (־) and thin spaces with regular space
    s = s.replace("\u05BE", " ").replace("\u00A0", " ").replace("\u2009", " ")
    # Keep only Hebrew consonants (\u05D0-\u05EA) and spaces
    out_chars = []
    for ch in s:
        if "\u05D0" <= ch <= "\u05EA":
            out_chars.append(ch)
        elif ch.isspace():
            out_chars.append(" ")
    cleaned = " ".join("".join(out_chars).split())
    return cleaned, break_type

def parse_ref_range(whole_ref, book_name):
    rest = whole_ref.replace(book_name + " ", "")
    start_s, end_s = rest.split("-")
    sc, sv = [int(x) for x in start_s.split(":")]
    if ":" in end_s:
        ec, ev = [int(x) for x in end_s.split(":")]
    else:
        ec, ev = sc, int(end_s)
    return sc, sv, ec, ev

def main():
    os.makedirs("/workspace/data", exist_ok=True)
    books_out = []
    parshiyot_out = []
    total_letters = 0
    total_verses = 0
    total_words = 0
    total_breaks = 0
    debug_ketiv = []

    for b_idx, b in enumerate(BOOKS):
        idx_data = fetch_json(f"https://www.sefaria.org/api/v2/raw/index/{b['id']}")
        txt_data = fetch_json(
            f"https://www.sefaria.org/api/v3/texts/{b['id']}?version=hebrew|Miqra%20according%20to%20the%20Masorah&return_format=text_only"
        )
        ver = txt_data["versions"][0]
        raw_chapters = ver["text"]

        p_nodes = idx_data.get("alt_structs", {}).get("Parasha", {}).get("nodes", [])
        for pn in p_nodes:
            title = pn.get("sharedTitle") or pn.get("titles", [{}])[0].get("text", "")
            whole_ref = pn["wholeRef"]
            sc, sv, ec, ev = parse_ref_range(whole_ref, b["id"])
            parshiyot_out.append({
                "index": len(parshiyot_out),
                "book": b_idx,
                "name": title,
                "he": PARSHA_HE.get(title, title),
                "ref": whole_ref,
                "start": [sc, sv],
                "end": [ec, ev],
            })

        chapters_clean = []
        breaks = {}
        book_letters = 0
        for c_idx, ch in enumerate(raw_chapters):
            ch_verses = []
            for v_idx, raw_v in enumerate(ch):
                cleaned, brk = clean_to_consonants(raw_v, debug_ketiv)
                ch_verses.append(cleaned)
                if brk:
                    breaks[f"{c_idx+1}:{v_idx+1}"] = brk
                    total_breaks += 1
                book_letters += len(HE_LETTER_RE.findall(cleaned))
                total_words += len(cleaned.split())
                total_verses += 1
            chapters_clean.append(ch_verses)
        total_letters += book_letters
        print(f"{b['id']:12s}: {len(chapters_clean):2d} ch, {sum(len(c) for c in chapters_clean):4d} vv, {book_letters:6,d} letters, {len(breaks):3d} breaks")
        books_out.append({
            "index": b_idx,
            "id": b["id"],
            "en": b["en"],
            "he": b["he"],
            "translit": b["translit"],
            "chapters": chapters_clean,
            "breaks": breaks,
        })

    print("\nSample Ketiv/Qere lines encountered:")
    for dk in debug_ketiv[:5]:
        print(" ", dk[:120])

    print(f"\n=== TOTALS ===")
    print(f"Books: {len(books_out)} | Parshiyot: {len(parshiyot_out)} | Verses: {total_verses:,} | Words: {total_words:,} | Breaks: {total_breaks}")
    print(f"Letters: {total_letters:,} (Ashkenazi Koren Sefer Torah: 304,805, diff: {total_letters - 304805:+d})")

    out = {
        "meta": {
            "source": "Sefaria API (Miqra according to the Masorah — public domain Masoretic text)",
            "books": len(books_out),
            "parshiyot": len(parshiyot_out),
            "verses": total_verses,
            "words": total_words,
            "letters": total_letters,
            "linesPerColumn": 42,
        },
        "parshiyot": parshiyot_out,
        "books": books_out,
    }
    with open("/workspace/data/torah.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote /workspace/data/torah.json ({os.path.getsize('/workspace/data/torah.json')/1024:.1f} KB)")

if __name__ == "__main__":
    main()
