"""Build assets/theme-read.css: the ivory "reading page" colours for methodology, about, terms and privacy.

Those pages copy the homepage's dark styles, which hard-code light text (#fff, #c8d4e8 ...) and dark panels.
This script reads every <style> block on them and writes overrides, scoped to html[data-sec="read"] main,
that map each light colour to a dark one of the same family and each dark panel to ivory. Nav and footer
stay navy. Re-run after changing those pages' styles:  python3 scripts/theme_read.py   (needs tinycss2)
"""
import colorsys
import re
from pathlib import Path

import tinycss2

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["methodology.html", "about.html", "terms.html", "privacy.html"]
SCOPE = 'html[data-sec="read"] main'
SKIP = re.compile(r"(^|[\s>+~,(])(nav|footer|body|html|:root)\b|\.ddm|\.burger|#menu|\.nsign|\.ncta")
INK, INK2, MUTE = "#0e1a2e", "#3c4658", "#5a6475"
PANEL = "#fffdf8"
HUES = {"blue": "#1f5f99", "green": "#1d6b52", "amber": "#8a5a12", "red": "#a8462c", "purple": "#4f3f94"}
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)")


def rgba(tok):
    if tok.startswith("#"):
        h = tok[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a
    n = [float(x) for x in re.findall(r"[\d.]+", tok)]
    return int(n[0]), int(n[1]), int(n[2]), (n[3] if len(n) > 3 else 1.0)


def lum(r, g, b):
    c = [x / 255 for x in (r, g, b)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def family(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if s < .35 or max(r, g, b) - min(r, g, b) < 40:
        return None
    d = h * 360
    if d < 20 or d >= 330:
        return "red"
    if d < 60:
        return "amber"
    if d < 170:
        return "green"
    if d < 250:
        return "blue"
    return "purple"


def text_colour(tok):
    r, g, b, a = rgba(tok)
    if lum(r, g, b) < .25:
        return None  # already dark: fine on ivory
    fam = family(r, g, b)
    if fam:
        return HUES[fam]
    L = lum(r, g, b)
    return INK if L > .6 else INK2 if L > .4 else MUTE


def swap(value, kind):
    def one(m):
        tok = m.group(0)
        r, g, b, a = rgba(tok)
        L = lum(r, g, b)
        if kind == "text":
            return text_colour(tok) or tok
        if r > 240 and g > 240 and b > 240:  # white wash or line on navy -> ink wash on ivory
            if a < 1:
                return f"rgba(14,26,46,{min(round(a * 1.6, 3), .2)})"
            return tok
        if L < .06:  # navy panel or line -> ivory panel / stone line
            return PANEL if kind == "bg" else "#e2d9c6"
        fam = family(r, g, b)
        if fam and L > .25 and kind == "border":
            return HUES[fam]
        return tok
    return COLOR.sub(one, value)


def overrides(css):
    out = []
    for rule in tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True):
        if rule.type == "at-rule" and rule.lower_at_keyword in ("media", "supports") and rule.content:
            inner = overrides(tinycss2.serialize(rule.content))
            if inner:
                out.append(f"@{rule.at_keyword} {tinycss2.serialize(rule.prelude).strip()}{{{''.join(inner)}}}")
            continue
        if rule.type != "qualified-rule":
            continue
        sel = tinycss2.serialize(rule.prelude).strip()
        parts = [p.strip() for p in sel.split(",") if p.strip() and not SKIP.search(p.strip())]
        if not parts:
            continue
        decls = []
        for d in tinycss2.parse_declaration_list(rule.content, skip_comments=True, skip_whitespace=True):
            if d.type != "declaration":
                continue
            name, val = d.lower_name, tinycss2.serialize(d.value).strip()
            if not COLOR.search(val):
                continue
            kind = ("text" if name in ("color", "fill", "caret-color", "-webkit-text-fill-color", "text-decoration-color")
                    else "bg" if name.startswith("background") else "border" if "border" in name or name == "outline" or name == "box-shadow" and "inset" in val else None)
            if not kind:
                continue
            new = swap(val, kind)
            if new != val:
                decls.append(f"{name}:{new}{' !important' if d.important else ''}")
        if decls:
            scoped = ",".join(f"{SCOPE} {p}" if not p.startswith("main") else f'html[data-sec="read"] {p}' for p in parts)
            out.append(f"{scoped}{{{';'.join(decls)}}}")
    return out


def inline_overrides(html):
    seen, out = set(), []
    for m in re.finditer(r'style="([^"]*)"', html):
        for d in m.group(1).split(";"):
            if ":" not in d:
                continue
            name, val = [x.strip() for x in d.split(":", 1)]
            if name == "color" and COLOR.fullmatch(val) and (val, name) not in seen:
                new = text_colour(val)
                if new:
                    seen.add((val, name))
                    out.append(f'{SCOPE} [style*="color:{val}"]{{color:{new}!important}}')
    return out


def main():
    rules, seen = [], set()
    for page in PAGES:
        html = (ROOT / page).read_text()
        for css in re.findall(r"<style[^>]*>(.*?)</style>", html, re.S):
            for r in overrides(css) + inline_overrides(html):
                if r not in seen:
                    seen.add(r)
                    rules.append(r)
        for r in inline_overrides(html):
            if r not in seen:
                seen.add(r)
                rules.append(r)
    head = "/* Generated by scripts/theme_read.py from " + ", ".join(PAGES) + ". Do not edit by hand. */\n"
    (ROOT / "assets/theme-read.css").write_text(head + "\n".join(rules) + "\n")
    print(f"{len(rules)} rules")


if __name__ == "__main__":
    main()
