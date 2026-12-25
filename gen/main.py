"""Writes the tables and the test vectors from the Unicode character database.

Usage: main.py <directory with the files of the database>.

A property is a table of two stages: the first gives the block of 128 code
points, the second the value of each one. A mapping is a sorted list that is
searched by halves. Both are written with the 64 symbols of base64url.
"""

import os
import re
import sys
import unicodedata

UCD = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
SYMBOLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
LAST = 0x110000
PART = 24000

CATEGORIES = "Cn Lu Ll Lt Lm Lo Mn Mc Me Nd Nl No Pc Pd Ps Pe Pi Pf Po Sm Sc Sk So Zs Zl Zp Cc Cf Cs Co".split()
GRAPHEMES = "Other CR LF Control Extend ZWJ Regional_Indicator Prepend SpacingMark L V T LV LVT Pictographic Linker Consonant ExtendConjunct".split()
WORDS = "Other CR LF Newline Extend ZWJ Format Regional_Indicator Katakana Hebrew_Letter ALetter Single_Quote Double_Quote MidNumLet MidLetter MidNum Numeric ExtendNumLet WSegSpace Pictographic PictographicLetter".split()


def rows(name):
    with open(os.path.join(UCD, name), encoding="utf-8") as file:
        for line in file:
            line = line.split("#")[0].strip()
            if line and not line.startswith("@"):
                yield [cell.strip() for cell in line.split(";")]


def span(cell):
    ends = [int(part, 16) for part in cell.split("..")]
    return range(ends[0], ends[-1] + 1)


def codes(cell):
    return [int(part, 16) for part in cell.split()]


def number(value, width):
    out = ""
    for _ in range(width):
        out = SYMBOLS[value % 64] + out
        value //= 64
    assert value == 0
    return out


def write(path, body):
    with open(os.path.join(HERE, "..", path), "w", encoding="utf-8") as file:
        file.write(body)


def literal(value):
    lines = [value[at : at + 66] for at in range(0, len(value), 66)] or [""]
    return " +\n        ".join(f'"{line}"' for line in lines)


def table(name, value, purpose):
    """Returns functions that hold a long text and give one symbol of it."""
    parts = [value[at : at + PART] for at in range(0, len(value), PART)]
    body = ""
    for index, part in enumerate(parts):
        body += f"fn {name}Part{index}() String {{\n    {literal(part)}\n}}\n\n"
    body += f"// Returns a symbol of {purpose}.\nfn {name}(at u64) u64 {{\n"
    if len(parts) > 1:
        body += f"    const inside = at % {PART}\n"
        for index in range(len(parts) - 1):
            body += f"    if at < {(index + 1) * PART} return symbolAt({name}Part{index}(), inside)\n"
        body += f"    symbolAt({name}Part{len(parts) - 1}(), inside)\n}}\n"
    else:
        body += f"    symbolAt({name}Part0(), at)\n}}\n"
    return body


def staged(name, values, width, purpose):
    blocks, first, second = {}, "", ""
    for start in range(0, LAST, 128):
        block = "".join(number(value, width) for value in values[start : start + 128])
        if block not in blocks:
            blocks[block] = len(blocks)
            second += block
        first += number(blocks[block], 2)
    body = "package unicode\n\n"
    body += table(name + "Blocks", first, "the numbers of the blocks of " + purpose) + "\n"
    body += table(name + "Values", second, "the blocks of " + purpose)
    body += f"\n// Returns the number that stands for {purpose} of a code point.\n"
    body += f"fn {name}Of(code u64) u64 {{\n    if code >= {LAST} return 0\n    const place = code / 128 * 2\n"
    body += f"    const block = {name}Blocks(place) * 64 + {name}Blocks(place + 1)\n"
    if width == 1:
        body += f"    {name}Values(block * 128 + code % 128)\n}}\n"
    else:
        body += f"    const at = (block * 128 + code % 128) * 2\n    {name}Values(at) * 64 + {name}Values(at + 1)\n}}\n"
    write(f"src/{name}.fn", body)


def lists(name, value, purpose):
    write(f"src/{name}.fn", "package unicode\n\n" + table(name, value, purpose))


def properties():
    category = [0] * LAST
    combining = [0] * LAST
    simple = {"lower": {}, "upper": {}, "title": {}}
    decomposed, compatible = {}, set()
    start = None
    for row in rows("UnicodeData.txt"):
        code = int(row[0], 16)
        if row[1].endswith("First>"):
            start = code
            continue
        for at in range(start if start is not None else code, code + 1):
            category[at] = CATEGORIES.index(row[2])
            combining[at] = int(row[3])
        start = None
        if row[5]:
            if row[5].startswith("<"):
                compatible.add(code)
            decomposed[code] = codes(row[5].split("> ")[-1])
        for key, cell in (("upper", row[12]), ("lower", row[13]), ("title", row[14])):
            if cell:
                simple[key][code] = [int(cell, 16)]
    return category, combining, simple, decomposed, compatible


def boundaries():
    grapheme = [0] * LAST
    word = [0] * LAST
    for row in rows("GraphemeBreakProperty.txt"):
        for code in span(row[0]):
            grapheme[code] = GRAPHEMES.index(row[1])
    for row in rows("WordBreakProperty.txt"):
        for code in span(row[0]):
            word[code] = WORDS.index(row[1])
    for row in rows("emoji-data.txt"):
        if row[1] == "Extended_Pictographic":
            for code in span(row[0]):
                assert grapheme[code] == 0
                grapheme[code] = GRAPHEMES.index("Pictographic")
                assert word[code] in (0, WORDS.index("ALetter"))
                word[code] = WORDS.index("PictographicLetter" if word[code] else "Pictographic")
    for row in rows("DerivedCoreProperties.txt"):
        if row[1] != "InCB":
            continue
        for code in span(row[0]):
            if row[2] == "Consonant":
                assert grapheme[code] == 0
                grapheme[code] = GRAPHEMES.index("Consonant")
            elif row[2] == "Linker":
                assert grapheme[code] == GRAPHEMES.index("Extend")
                grapheme[code] = GRAPHEMES.index("Linker")
            elif grapheme[code] == GRAPHEMES.index("Extend"):
                grapheme[code] = GRAPHEMES.index("ExtendConjunct")
    return grapheme, word


def widths(category):
    width = [1] * LAST
    for row in rows("EastAsianWidth.txt"):
        for code in span(row[0]):
            width[code] = 2 if row[1] in ("W", "F") else 1
    for code in range(LAST):
        name = CATEGORIES[category[code]]
        if name in ("Mn", "Me", "Cc", "Cf", "Zl", "Zp") and code != 0xAD or 0x1160 <= code <= 0x11FF:
            width[code] = 0
    for row in rows("emoji-data.txt"):
        if row[1] == "Emoji":
            for code in span(row[0]):
                if width[code] == 1:
                    width[code] = 3
    return width


def casing():
    values = [0] * LAST
    for row in rows("DerivedCoreProperties.txt"):
        if row[1] in ("Cased", "Case_Ignorable"):
            for code in span(row[0]):
                values[code] += 1 if row[1] == "Cased" else 2
    return values


def scripts():
    names = {row[2]: row[1] for row in rows("PropertyValueAliases.txt") if row[0] == "sc"}
    script = [0] * LAST
    order = ["Unknown"]
    for row in rows("Scripts.txt"):
        if row[1] not in order:
            order.append(row[1])
        for code in span(row[0]):
            script[code] = order.index(row[1])
    body = "package unicode\n\nfn scriptNames() String {\n    " + literal("".join(f"{n:<24}" for n in order)) + "\n}\n\n"
    body += "fn scriptTags() String {\n    " + literal("".join(names.get(n, "Zzzz") for n in order)) + "\n}\n"
    body += f"\nfn scriptCount() u64 {{\n    {len(order)}\n}}\n"
    write("src/scripts.fn", body)
    return script


def cases(simple):
    full = {key: dict(value) for key, value in simple.items()}
    for row in rows("SpecialCasing.txt"):
        if len(row) > 4 and row[4]:
            continue
        code = int(row[0], 16)
        for key, cell in (("lower", row[1]), ("title", row[2]), ("upper", row[3])):
            if codes(cell) != [code]:
                full[key][code] = codes(cell)
            else:
                full[key].pop(code, None)
    fold, foldSimple = {}, {}
    for row in rows("CaseFolding.txt"):
        code = int(row[0], 16)
        if row[1] in "CF":
            fold[code] = codes(row[2])
        if row[1] in "CS":
            foldSimple[code] = codes(row[2])
    title = {c: v for c, v in full["title"].items() if v != full["upper"].get(c)}
    for code in full["upper"]:
        if code not in full["title"]:
            title[code] = [code]
    return {
        "lowerCases": full["lower"],
        "upperCases": full["upper"],
        "titleCases": title,
        "foldCases": fold,
        "foldSingles": foldSimple,
    }


def mapping(name, values, purpose):
    """Writes entries of a code point, where its text starts, and its length."""
    index, pool, places = "", "", {}
    for code in sorted(values):
        target = "".join(number(part, 4) for part in values[code])
        if target not in places:
            places[target] = len(pool)
            pool += target
        place = places[target]
        index += number(code, 4) + number(place // 4, 3) + number(len(values[code]), 1)
    body = "package unicode\n\n" + table(name + "Index", index, "the code points that " + purpose) + "\n"
    body += table(name + "Texts", pool, "what they become")
    body += f"\nfn {name}Count() u64 {{\n    {len(values)}\n}}\n"
    body += f"\nfn {name}(code u64, &into vec.Words) bool {{\n    expanded(code, {name}Count(), {name}Index, {name}Texts, &into)\n}}\n"
    call = f"expanded(code, {name}Count(), {name}Index, {name}Texts, &into)"
    if len(call) > 76:
        parts = call[9:-1].split(", ")
        body = body.replace(call, "expanded(\n        " + ",\n        ".join(parts) + "\n    )")
    body = body.replace("package unicode\n", "package unicode\n\nimport vec\n", 1)
    write(f"src/{name}.fn", body)


def normal(combining, decomposed, compatible):
    def expand(code, all_kinds):
        if code in decomposed and (all_kinds or code not in compatible):
            return [part for inner in decomposed[code] for part in expand(inner, all_kinds)]
        return [code]

    canonical = {c: expand(c, False) for c in decomposed if c not in compatible}
    other = {c: expand(c, True) for c in decomposed}
    other = {c: v for c, v in other.items() if v != canonical.get(c)}
    mapping("canonicalForms", canonical, "break up without a loss")
    mapping("compatibleForms", other, "break up into a plain form")
    excluded = set()
    for row in rows("DerivedNormalizationProps.txt"):
        if row[1] == "Full_Composition_Exclusion":
            excluded.update(span(row[0]))
    pairs = sorted((*decomposed[c], c) for c in canonical if c not in excluded and len(decomposed[c]) == 2)
    lists("compositions", "".join(number(v, 4) for pair in pairs for v in pair), "the pairs that join into one code point")
    order = sorted(set(combining))
    assert len(order) <= 64
    staged("combining", [order.index(value) for value in combining], 1, "the combining class")
    body = f"package unicode\n\nfn compositionCount() u64 {{\n    {len(pairs)}\n}}\n\n"
    body += "// Lists the combining classes in use, each with two symbols.\nfn classes() String {\n    "
    write("src/classes.fn", body + literal("".join(number(value, 2) for value in order)) + "\n}\n")


def marks(name, out):
    lines = []
    with open(os.path.join(UCD, name), encoding="utf-8") as file:
        for line in file:
            line = line.split("#")[0].strip()
            if line:
                lines.append(line.replace("÷", "|").replace("×", "+"))
    write("testdata/" + out, "\n".join(lines) + "\n")


def vectors():
    lines = [" ".join(";".join(row[:5]).split()) for row in rows("NormalizationTest.txt")]
    write("testdata/normal.txt", "\n".join(lines) + "\n")
    marks("GraphemeBreakTest.txt", "graphemes.txt")
    marks("WordBreakTest.txt", "words.txt")
    lines = []
    for code in range(LAST):
        if 0xD800 <= code < 0xE000 or unicodedata.category(chr(code)) == "Cn":
            continue
        one = chr(code)
        kinds = (("l", one.lower()), ("u", one.upper()), ("t", one.title()), ("f", one.casefold()))
        for kind, other in kinds:
            if other != one:
                lines.append(f"{kind} {code} " + " ".join(str(ord(part)) for part in other))
    write("testdata/cases.txt", "\n".join(lines) + "\n")
    # Unicode 17 made U+0295 a letter without case. Python still knows 16.
    lines, start = [], 0
    for code in range(1, LAST + 1):
        if code == LAST or unicodedata.category(chr(code)) != unicodedata.category(chr(start)) or 0x295 in (start, code):
            if unicodedata.category(chr(start)) != "Cn":
                lines.append(f"{start} {code} {'Lo' if start == 0x295 else unicodedata.category(chr(start))}")
            start = code
    write("testdata/categories.txt", "\n".join(lines) + "\n")


found = properties()
staged("category", found[0], 1, "the category")
breaks = boundaries()
staged("grapheme", breaks[0], 1, "the grapheme kind")
staged("word", breaks[1], 1, "the word kind")
staged("width", widths(found[0]), 1, "the width")
staged("casing", casing(), 1, "the casing")
staged("script", scripts(), 2, "the script")
PURPOSES = {
    "lowerCases": "have a lower case",
    "upperCases": "have an upper case",
    "titleCases": "start a word unlike in upper case",
    "foldCases": "match others in any case",
    "foldSingles": "match one other in any case",
}
for title, values in cases(found[2]).items():
    mapping(title, values, PURPOSES[title])
normal(found[1], found[3], found[4])
vectors()
