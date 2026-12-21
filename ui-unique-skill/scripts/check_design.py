#!/usr/bin/env python3
"""
check_design.py — Auditeur du skill « design-ui-unique ».

Analyse un projet web (HTML, CSS/SCSS, JS/TS, Vue, Svelte, Astro) et signale :
  - A11Y   : accessibilité (focus, reduced-motion, contraste, lang, alt, zoom…)
  - PERF   : performance des animations (propriétés de layout, transition: all,
             pixel ratio Three.js, listeners scroll non passifs…)
  - 3D     : bonnes pratiques WebGL / tilt / canvas (fallback, pointeur fin…)
  - UNIQUE : signes d'un site « générique » (polices par défaut, palette
             Tailwind brute, dégradé violet cliché, pas de direction artistique)

Aucune dépendance : Python 3.9+ uniquement.

Exemples :
  python check_design.py .
  python check_design.py src --format json --output rapport.json
  python check_design.py . --fail-on high          # pour la CI
  python check_design.py . --only A11Y,3D
  python check_design.py --list-rules

Ignorer :
  - une ligne : ajouter le commentaire  design-ignore
  - un fichier : mettre  design-ignore-file  dans les 5 premières lignes
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, asdict, field
from typing import Callable, Dict, Iterable, List, Optional, Tuple

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

SEVERITIES = ["info", "low", "medium", "high"]
SEV_RANK = {s: i for i, s in enumerate(SEVERITIES)}
SEV_WEIGHT = {"info": 0, "low": 2, "medium": 5, "high": 10}
SEV_ICON = {"info": "💡", "low": "🟡", "medium": "🟠", "high": "🔴"}

CSS_EXT = {".css", ".scss", ".sass", ".less", ".pcss"}
HTML_EXT = {".html", ".htm"}
JS_EXT = {".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx"}
COMPONENT_EXT = {".vue", ".svelte", ".astro"}  # contiennent HTML + CSS + JS
ALL_EXT = CSS_EXT | HTML_EXT | JS_EXT | COMPONENT_EXT

IGNORED_DIRS = {
    "node_modules", ".git", "dist", "build", ".next", ".nuxt", ".svelte-kit",
    ".astro", "out", "coverage", "vendor", ".cache", ".turbo", ".vercel",
}
MAX_FILE_SIZE = 1_500_000  # on saute les bundles minifiés énormes

LAYOUT_PROPS = (
    "width", "height", "top", "left", "right", "bottom",
    "margin", "padding", "min-width", "max-width", "min-height", "max-height",
    "font-size", "border-width",
)
GENERIC_FONTS = (
    "inter", "roboto", "arial", "helvetica", "open sans", "lato",
    "montserrat", "poppins", "system-ui", "-apple-system", "segoe ui",
)
TAILWIND_CLICHES = re.compile(
    r"\b(?:bg|text|from|to|via|border|ring)-(?:blue|indigo|violet|purple)-(?:500|600)\b"
)
HEX_CLICHES = {"#3b82f6", "#6366f1", "#8b5cf6", "#667eea", "#764ba2", "#4f46e5"}


# --------------------------------------------------------------------------- #
# Modèle
# --------------------------------------------------------------------------- #

@dataclass
class Finding:
    rule: str
    severity: str
    category: str
    file: str
    line: int
    message: str
    fix: str
    snippet: str = ""


@dataclass
class Rule:
    id: str
    category: str
    severity: str
    title: str
    fix: str


RULES: Dict[str, Rule] = {}


def rule(id_: str, category: str, severity: str, title: str, fix: str) -> None:
    RULES[id_] = Rule(id_, category, severity, title, fix)


# --- Accessibilité ---------------------------------------------------------- #
rule("A11Y-001", "A11Y", "high",
     "outline supprimé sans style :focus-visible de remplacement",
     "Ajouter un style visible : `:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }`")
rule("A11Y-002", "A11Y", "high",
     "Animations CSS sans aucune media query prefers-reduced-motion",
     "Ajouter `@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation-duration: .01ms !important; transition-duration: .01ms !important; scroll-behavior: auto !important; } }`")
rule("A11Y-003", "A11Y", "high",
     "Animations JS (GSAP, Three.js, rAF, WAAPI) sans test de prefers-reduced-motion",
     "`const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;` puis désactiver ou figer les animations si `reduce`.")
rule("A11Y-004", "A11Y", "medium",
     "Balise <html> sans attribut lang",
     "Utiliser `<html lang=\"fr\">` (ou la langue réelle du contenu).")
rule("A11Y-005", "A11Y", "medium",
     "Image <img> sans attribut alt",
     "Ajouter `alt=\"description\"`, ou `alt=\"\"` si l'image est purement décorative.")
rule("A11Y-006", "A11Y", "low",
     "Page avec navigation mais sans lien d'évitement",
     "Ajouter en début de <body> : `<a class=\"skip-link\" href=\"#main\">Aller au contenu</a>`.")
rule("A11Y-007", "A11Y", "medium",
     "Contraste texte/fond insuffisant (< 4.5:1, WCAG AA)",
     "Assombrir le texte ou éclaircir le fond. Viser 4.5:1 (texte normal) ou 3:1 (texte ≥ 24px).")
rule("A11Y-008", "A11Y", "high",
     "Zoom bloqué dans la balise viewport",
     "Retirer `user-scalable=no` et `maximum-scale=1` : `<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">`.")
rule("A11Y-009", "A11Y", "low",
     "<canvas> décoratif sans aria-hidden ni role/aria-label",
     "Décoratif : `aria-hidden=\"true\"`. Porteur de sens : `role=\"img\" aria-label=\"…\"`.")
rule("A11Y-010", "A11Y", "medium",
     "Défilement automatique / animation infinie sans contrôle pause",
     "Proposer un bouton pause (WCAG 2.2.2) ou limiter l'animation à moins de 5 secondes.")

# --- Performance ------------------------------------------------------------ #
rule("PERF-001", "PERF", "medium",
     "Animation/transition sur une propriété de layout (reflow à chaque frame)",
     "Animer `transform` et `opacity` à la place (ex. `scale`, `translate`).")
rule("PERF-002", "PERF", "low",
     "`transition: all` (anime des propriétés imprévues et coûteuses)",
     "Lister les propriétés : `transition: transform .3s, opacity .3s;`.")
rule("PERF-003", "PERF", "low",
     "will-change utilisé à l'excès ou sur un sélecteur global",
     "Réserver `will-change` à quelques éléments réellement animés, idéalement ajouté juste avant l'animation.")
rule("PERF-004", "PERF", "medium",
     "setPixelRatio(devicePixelRatio) sans plafond (GPU saturé sur écrans 3x)",
     "`renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));`")
rule("PERF-005", "PERF", "low",
     "Boucle requestAnimationFrame jamais mise en pause",
     "Stopper la boucle quand l'onglet est caché (`visibilitychange`) ou le canvas hors écran (`IntersectionObserver`).")
rule("PERF-006", "PERF", "low",
     "Listener scroll/touch/wheel sans { passive: true }",
     "`addEventListener('scroll', handler, { passive: true })` et throttler via requestAnimationFrame.")
rule("PERF-007", "PERF", "low",
     "Trop de familles de polices (> 3)",
     "Limiter à 2 familles (titres + texte) et éventuellement une mono.")

# --- 3D --------------------------------------------------------------------- #
rule("3D-001", "3D", "high",
     "WebGLRenderer créé sans détection WebGL ni fallback",
     "Tester `canvas.getContext('webgl2') || canvas.getContext('webgl')` dans un try/catch et afficher une image fixe sinon.")
rule("3D-002", "3D", "medium",
     "Effet tilt/magnétique sur mousemove sans test de pointeur fin",
     "Activer seulement si `matchMedia('(hover: hover) and (pointer: fine)').matches`.")
rule("3D-003", "3D", "low",
     "Scène Three.js sans gestion du redimensionnement",
     "Écouter `resize` (ou ResizeObserver) et mettre à jour `camera.aspect`, `updateProjectionMatrix()` et `renderer.setSize()`.")
rule("3D-004", "3D", "low",
     "perspective absente alors que rotateX/rotateY/translateZ sont utilisés",
     "Ajouter `perspective: 1000px` sur le parent (ou `transform: perspective(1000px) …`).")

# --- Identité / unicité ----------------------------------------------------- #
rule("UNI-001", "UNIQUE", "info",
     "Police générique en première position (site « template »)",
     "Choisir une police avec du caractère, alignée sur la direction artistique (ex. Fraunces, Syne, Instrument Serif, Space Grotesk…).")
rule("UNI-002", "UNIQUE", "info",
     "Aucune direction artistique documentée dans le projet",
     "Ajouter un commentaire `/* DIRECTION ARTISTIQUE : … */` en tête du CSS principal (ambiance, palette, typo, mouvement, niveau 3D).")
rule("UNI-003", "UNIQUE", "info",
     "Pas de design tokens (variables CSS --*)",
     "Centraliser couleurs, espacements et easings dans `:root { --color-…; --ease-…; }`.")
rule("UNI-004", "UNIQUE", "info",
     "Palette par défaut type Tailwind bleu/indigo/violet",
     "Définir une palette propre à la DA (couleurs nommées, contrastes testés).")
rule("UNI-005", "UNIQUE", "info",
     "Dégradé violet « cliché » (#667eea → #764ba2 ou équivalent)",
     "Remplacer par une texture, un grain, un aplat ou un dégradé tiré de la palette de la DA.")
rule("UNI-006", "UNIQUE", "info",
     "Easing par défaut uniquement (ease / linear / ease-in-out)",
     "Définir des easings signature : `--ease-out-expo: cubic-bezier(.16,1,.3,1);`.")


# --------------------------------------------------------------------------- #
# Utilitaires
# --------------------------------------------------------------------------- #

def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def get_line(lines: List[str], n: int) -> str:
    if 1 <= n <= len(lines):
        return lines[n - 1].strip()[:160]
    return ""


def strip_css_comments(text: str) -> str:
    # remplace les commentaires par des espaces en gardant les retours à la ligne
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def hex_to_rgb(h: str) -> Optional[Tuple[float, float, float]]:
    h = h.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h[:3])
    elif len(h) in (6, 8):
        h = h[:6]
    else:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore
    except ValueError:
        return None


def luminance(rgb: Tuple[float, float, float]) -> float:
    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> Optional[float]:
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    if not ra or not rb:
        return None
    la, lb = luminance(ra), luminance(rb)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def iter_files(root: str) -> Iterable[str]:
    if os.path.isfile(root):
        yield root
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".")]
        for name in filenames:
            ext = os.path.splitext(name)[1].lower()
            if ext not in ALL_EXT or name.endswith(".min.js") or name.endswith(".min.css"):
                continue
            path = os.path.join(dirpath, name)
            try:
                if os.path.getsize(path) <= MAX_FILE_SIZE:
                    yield path
            except OSError:
                continue


def extract_blocks(text: str, tag: str) -> List[Tuple[int, str]]:
    """Retourne (offset, contenu) des blocs <style> ou <script> d'un fichier HTML/composant."""
    out = []
    for m in re.finditer(rf"<{tag}\b[^>]*>(.*?)</{tag}>", text, flags=re.S | re.I):
        out.append((m.start(1), m.group(1)))
    return out


def find_braced(text: str, start: int) -> int:
    """Index de l'accolade fermante correspondant à celle trouvée à partir de start."""
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(text) - 1


# --------------------------------------------------------------------------- #
# Contexte d'analyse
# --------------------------------------------------------------------------- #

@dataclass
class FileCtx:
    path: str
    rel: str
    text: str
    lines: List[str]
    css: List[Tuple[int, str]] = field(default_factory=list)   # (offset, code)
    js: List[Tuple[int, str]] = field(default_factory=list)
    html: bool = False


class Auditor:
    def __init__(self, root: str, only: Optional[set] = None):
        self.root = root
        self.only = only
        self.findings: List[Finding] = []
        self.files: List[FileCtx] = []
        # état global du projet
        self.has_reduced_motion_css = False
        self.has_reduced_motion_js = False
        self.has_css_animation: Optional[Tuple[str, int]] = None
        self.has_js_animation: Optional[Tuple[str, int]] = None
        self.has_da_comment = False
        self.has_tokens = False
        self.has_custom_easing = False
        self.default_easing_hit: Optional[Tuple[str, int]] = None
        self.font_families: Dict[str, Tuple[str, int]] = {}
        self.will_change_count = 0
        self.will_change_first: Optional[Tuple[str, int]] = None
        self.has_focus_visible = False
        self.outline_hits: List[Tuple[FileCtx, int]] = []

    # ------------------------------------------------------------------ #
    def add(self, rid: str, ctx: FileCtx, line: int, message: str = "") -> None:
        r = RULES[rid]
        if self.only and r.category not in self.only:
            return
        if 1 <= line <= len(ctx.lines) and "design-ignore" in ctx.lines[line - 1]:
            return
        self.findings.append(Finding(
            rule=rid, severity=r.severity, category=r.category, file=ctx.rel,
            line=line, message=message or r.title, fix=r.fix,
            snippet=get_line(ctx.lines, line),
        ))

    def add_project(self, rid: str, where: Optional[Tuple[str, int]], message: str = "") -> None:
        r = RULES[rid]
        if self.only and r.category not in self.only:
            return
        file, line = where if where else ("(projet)", 0)
        self.findings.append(Finding(
            rule=rid, severity=r.severity, category=r.category, file=file,
            line=line, message=message or r.title, fix=r.fix,
        ))

    # ------------------------------------------------------------------ #
    def load(self) -> None:
        base = self.root if os.path.isdir(self.root) else os.path.dirname(self.root) or "."
        for path in iter_files(self.root):
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except OSError:
                continue
            head = "\n".join(text.splitlines()[:5])
            if "design-ignore-file" in head:
                continue
            ext = os.path.splitext(path)[1].lower()
            ctx = FileCtx(path=path, rel=os.path.relpath(path, base), text=text, lines=text.splitlines())
            if ext in CSS_EXT:
                ctx.css = [(0, text)]
            elif ext in JS_EXT:
                ctx.js = [(0, text)]
                # CSS-in-JS / styled-components : on scanne aussi comme CSS
                if re.search(r"styled\.|css`|keyframes`", text):
                    ctx.css = [(0, text)]
            else:  # HTML et composants
                ctx.html = True
                ctx.css = extract_blocks(text, "style")
                ctx.js = extract_blocks(text, "script")
                if ext in COMPONENT_EXT:
                    # Svelte/Vue/Astro : classes et attributs utiles aussi hors balises
                    pass
            self.files.append(ctx)

    # ------------------------------------------------------------------ #
    def run(self) -> List[Finding]:
        self.load()
        for ctx in self.files:
            for off, code in ctx.css:
                self.check_css(ctx, off, code)
            for off, code in ctx.js:
                self.check_js(ctx, off, code)
            if ctx.html:
                self.check_html(ctx)
            self.check_any(ctx)
        self.check_project()
        self.findings.sort(key=lambda f: (-SEV_RANK[f.severity], f.file, f.line))
        return self.findings

    # ------------------------------------------------------------------ #
    # CSS
    # ------------------------------------------------------------------ #
    def check_css(self, ctx: FileCtx, off: int, raw: str) -> None:
        code = strip_css_comments(raw)
        L = lambda pos: line_of(ctx.text, off + pos)  # noqa: E731

        if re.search(r"direction\s+artistique|\bDA\s*:", raw, re.I):
            self.has_da_comment = True
        if re.search(r"prefers-reduced-motion", code):
            self.has_reduced_motion_css = True
        if re.search(r":focus-visible", code):
            self.has_focus_visible = True
        if re.search(r"--[\w-]+\s*:", code):
            self.has_tokens = True
        if re.search(r"cubic-bezier\(|steps\(|linear\(", code):
            self.has_custom_easing = True

        m = re.search(r"@keyframes|\banimation(?:-name)?\s*:|\btransition\s*:", code)
        if m and not self.has_css_animation:
            self.has_css_animation = (ctx.rel, L(m.start()))

        # A11Y-001 outline supprimé
        for m in re.finditer(r"outline\s*:\s*(?:none|0)\b", code):
            self.outline_hits.append((ctx, L(m.start())))

        # PERF-001 transition sur propriété de layout
        for m in re.finditer(r"\btransition(?:-property)?\s*:\s*([^;}]+)", code):
            val = m.group(1).lower()
            props = re.findall(r"(?:^|,)\s*([a-z-]+)", val)
            bad = [p for p in props if p in LAYOUT_PROPS]
            if bad:
                self.add("PERF-001", ctx, L(m.start()),
                         f"Transition sur propriété de layout : {', '.join(sorted(set(bad)))}")
            # PERF-002 transition: all
            if re.match(r"\s*all\b", val):
                self.add("PERF-002", ctx, L(m.start()))
            # easing par défaut
            if re.search(r"\b(ease|ease-in-out|linear)\b", val) and not self.default_easing_hit:
                self.default_easing_hit = (ctx.rel, L(m.start()))

        # PERF-001 keyframes sur propriété de layout
        for m in re.finditer(r"@keyframes\s+([\w-]+)\s*\{", code):
            end = find_braced(code, m.end() - 1)
            body = code[m.end():end]
            bad = set()
            for pm in re.finditer(r"(?<![\w-])([a-z-]+)\s*:", body):
                if pm.group(1) in LAYOUT_PROPS:
                    bad.add(pm.group(1))
            if bad:
                self.add("PERF-001", ctx, L(m.start()),
                         f"@keyframes {m.group(1)} anime : {', '.join(sorted(bad))}")

        # PERF-003 will-change
        for m in re.finditer(r"will-change\s*:", code):
            self.will_change_count += 1
            if not self.will_change_first:
                self.will_change_first = (ctx.rel, L(m.start()))
        for m in re.finditer(r"(?:^|\})\s*(\*|html|body)\s*\{[^}]*will-change", code):
            self.add("PERF-003", ctx, L(m.start(1)), "will-change sur un sélecteur global")

        # PERF-007 / UNI-001 polices
        for m in re.finditer(r"font-family\s*:\s*([^;}]+)", code):
            first = m.group(1).split(",")[0].strip().strip("'\"").lower()
            if first.startswith("var("):
                continue
            if first and first not in self.font_families and first not in (
                "inherit", "initial", "monospace", "serif", "sans-serif", "cursive"
            ):
                self.font_families[first] = (ctx.rel, L(m.start()))
            if first in GENERIC_FONTS:
                self.add("UNI-001", ctx, L(m.start()), f"Police générique en tête : « {first} »")

        # A11Y-007 contraste dans un même bloc
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", code):
            body = m.group(2)
            fg = re.search(r"(?<![\w-])color\s*:\s*(#[0-9a-fA-F]{3,8})\b", body)
            bg = re.search(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,8})\b", body)
            if fg and bg:
                ratio = contrast(fg.group(1), bg.group(1))
                if ratio is not None and ratio < 4.5:
                    self.add("A11Y-007", ctx, L(m.start(2) + fg.start()),
                             f"Contraste {ratio:.2f}:1 entre {fg.group(1)} et {bg.group(1)} "
                             f"(sélecteur `{m.group(1).strip()[:60]}`)")

        # A11Y-010 animation infinie (marquee, défilement)
        for m in re.finditer(r"animation[^;{}]*\binfinite\b", code):
            snippet = code[max(0, m.start() - 200):m.end()].lower()
            if re.search(r"marquee|scroll|slide|ticker|carousel|defil", snippet):
                if "animation-play-state" not in code:
                    self.add("A11Y-010", ctx, L(m.start()))

        # 3D-004 rotate 3D sans perspective
        if re.search(r"rotate[XY]\(|translateZ\(|rotate3d\(", code) and "perspective" not in code:
            m = re.search(r"rotate[XY]\(|translateZ\(|rotate3d\(", code)
            if m and ctx.path.lower().endswith(tuple(CSS_EXT)):
                self.add("3D-004", ctx, L(m.start()))

        # UNI-004/005 palette cliché
        for hx in re.finditer(r"#[0-9a-fA-F]{6}\b", code):
            if hx.group(0).lower() in HEX_CLICHES:
                self.add("UNI-004", ctx, L(hx.start()), f"Couleur cliché {hx.group(0)}")
                break
        for m in re.finditer(r"linear-gradient\([^)]*#667eea[^)]*#764ba2", code, re.I):
            self.add("UNI-005", ctx, L(m.start()))

    # ------------------------------------------------------------------ #
    # JS
    # ------------------------------------------------------------------ #
    def check_js(self, ctx: FileCtx, off: int, code: str) -> None:
        L = lambda pos: line_of(ctx.text, off + pos)  # noqa: E731

        if "prefers-reduced-motion" in code:
            self.has_reduced_motion_js = True

        m = re.search(
            r"\bgsap\.|ScrollTrigger|requestAnimationFrame\(|new\s+THREE\.|"
            r"WebGLRenderer|\.animate\(\s*\[|Lenis|anime\(|motion\.",
            code)
        if m and not self.has_js_animation:
            self.has_js_animation = (ctx.rel, L(m.start()))

        # 3D-001 WebGL sans fallback
        m = re.search(r"new\s+(?:THREE\.)?WebGLRenderer\s*\(", code)
        if m:
            has_check = re.search(
                r"getContext\(\s*['\"](?:webgl2?|experimental-webgl)|WebGL\.isWebGL|"
                r"isWebGLAvailable|WEBGL\.|catch\s*\(", code)
            if not has_check:
                self.add("3D-001", ctx, L(m.start()))
            # 3D-003 resize
            if not re.search(r"['\"]resize['\"]|ResizeObserver", code):
                self.add("3D-003", ctx, L(m.start()))

        # PERF-004 pixel ratio
        for m in re.finditer(r"setPixelRatio\(\s*([^)]*)\)", code):
            arg = m.group(1)
            if "devicePixelRatio" in arg and "Math.min" not in arg:
                self.add("PERF-004", ctx, L(m.start()))

        # PERF-005 rAF jamais en pause
        m = re.search(r"requestAnimationFrame\(", code)
        if m and not re.search(
            r"visibilitychange|IntersectionObserver|cancelAnimationFrame|setAnimationLoop\(\s*null|"
            r"document\.hidden", code):
            self.add("PERF-005", ctx, L(m.start()))

        # PERF-006 listeners non passifs
        for m in re.finditer(
                r"addEventListener\(\s*['\"](scroll|touchstart|touchmove|wheel)['\"]\s*,([^;]*)", code):
            tail = m.group(2)
            # on regarde aussi la suite immédiate si la fonction est inline
            window = code[m.start():m.start() + 600]
            if "passive" not in tail and "passive" not in window:
                self.add("PERF-006", ctx, L(m.start()), f"Listener « {m.group(1)} » sans {{ passive: true }}")

        # 3D-002 tilt / magnétique sans test de pointeur
        if re.search(r"['\"](mousemove|pointermove)['\"]", code) and \
                re.search(r"rotate[XY]|rotationX|rotationY|translate|tilt|magnet", code, re.I):
            if not re.search(r"pointer:\s*fine|hover:\s*hover|pointerType", code):
                m = re.search(r"['\"](mousemove|pointermove)['\"]", code)
                if m:
                    self.add("3D-002", ctx, L(m.start()))

    # ------------------------------------------------------------------ #
    # HTML / composants
    # ------------------------------------------------------------------ #
    def check_html(self, ctx: FileCtx) -> None:
        t = ctx.text
        L = lambda pos: line_of(t, pos)  # noqa: E731

        if re.search(r"direction\s+artistique", t, re.I):
            self.has_da_comment = True

        # A11Y-004 lang
        m = re.search(r"<html\b([^>]*)>", t, re.I)
        if m and not re.search(r"\blang\s*=", m.group(1), re.I):
            self.add("A11Y-004", ctx, L(m.start()))

        # A11Y-005 alt
        for m in re.finditer(r"<img\b([^>]*)>", t, re.I | re.S):
            if not re.search(r"\balt\s*=|:alt\s*=|\{alt\}|\balt\b", m.group(1), re.I):
                self.add("A11Y-005", ctx, L(m.start()))

        # A11Y-006 skip link
        if re.search(r"<nav\b", t, re.I) and re.search(r"<body\b", t, re.I):
            if not re.search(r"skip|href=['\"]#(main|contenu|content)['\"]|evitement|évitement", t, re.I):
                m = re.search(r"<body\b", t, re.I)
                self.add("A11Y-006", ctx, L(m.start()) if m else 1)

        # A11Y-008 zoom bloqué
        m = re.search(r"<meta[^>]+name=['\"]viewport['\"][^>]*>", t, re.I)
        if m and re.search(r"user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0)?\b", m.group(0), re.I):
            self.add("A11Y-008", ctx, L(m.start()))

        # A11Y-009 canvas
        for m in re.finditer(r"<canvas\b([^>]*)>", t, re.I):
            attrs = m.group(1)
            if not re.search(r"aria-hidden|aria-label|role\s*=", attrs, re.I):
                self.add("A11Y-009", ctx, L(m.start()))

        # UNI-004 classes Tailwind cliché
        m = TAILWIND_CLICHES.search(t)
        if m:
            self.add("UNI-004", ctx, L(m.start()), f"Classe Tailwind par défaut : {m.group(0)}")

        # focus-visible dans des classes Tailwind
        if "focus-visible:" in t:
            self.has_focus_visible = True

    # ------------------------------------------------------------------ #
    def check_any(self, ctx: FileCtx) -> None:
        # Tailwind cliché dans JSX/TSX
        if ctx.path.lower().endswith((".jsx", ".tsx")):
            m = TAILWIND_CLICHES.search(ctx.text)
            if m:
                self.add("UNI-004", ctx, line_of(ctx.text, m.start()),
                         f"Classe Tailwind par défaut : {m.group(0)}")
            if "focus-visible:" in ctx.text:
                self.has_focus_visible = True
            for m in re.finditer(r"<canvas\b([^>]*)>", ctx.text):
                if not re.search(r"aria-hidden|aria-label|role\s*=", m.group(1)):
                    self.add("A11Y-009", ctx, line_of(ctx.text, m.start()))
        if re.search(r"direction\s+artistique", ctx.text, re.I):
            self.has_da_comment = True

    # ------------------------------------------------------------------ #
    # Règles globales
    # ------------------------------------------------------------------ #
    def check_project(self) -> None:
        if not self.has_focus_visible:
            for ctx, line in self.outline_hits:
                self.add("A11Y-001", ctx, line)

        if self.has_css_animation and not self.has_reduced_motion_css:
            self.add_project("A11Y-002", self.has_css_animation)

        if self.has_js_animation and not self.has_reduced_motion_js:
            self.add_project("A11Y-003", self.has_js_animation)

        if self.will_change_count > 8:
            self.add_project("PERF-003", self.will_change_first,
                             f"will-change utilisé {self.will_change_count} fois")

        if len(self.font_families) > 3:
            first = next(iter(self.font_families.values()))
            self.add_project("PERF-007", first,
                             f"{len(self.font_families)} familles : {', '.join(self.font_families)}")

        has_css = any(ctx.css for ctx in self.files)
        if has_css and not self.has_da_comment:
            self.add_project("UNI-002", None)
        if has_css and not self.has_tokens:
            self.add_project("UNI-003", None)
        if self.default_easing_hit and not self.has_custom_easing:
            self.add_project("UNI-006", self.default_easing_hit)


# --------------------------------------------------------------------------- #
# Rapports
# --------------------------------------------------------------------------- #

def score(findings: List[Finding]) -> int:
    return max(0, 100 - sum(SEV_WEIGHT[f.severity] for f in findings))


def report_md(findings: List[Finding], root: str, nfiles: int) -> str:
    out = [f"# Audit design-ui-unique — `{root}`", ""]
    counts = {s: sum(1 for f in findings if f.severity == s) for s in reversed(SEVERITIES)}
    out.append(f"**Fichiers analysés :** {nfiles}  ")
    out.append(f"**Score :** {score(findings)}/100  ")
    out.append("**Résultats :** " + " · ".join(f"{SEV_ICON[s]} {s} : {n}" for s, n in counts.items()))
    out.append("")
    if not findings:
        out.append("✅ Aucun problème détecté. Pense quand même à tester au clavier, "
                   "avec le mouvement réduit activé et sur mobile.")
        return "\n".join(out)

    for cat in ("A11Y", "PERF", "3D", "UNIQUE"):
        items = [f for f in findings if f.category == cat]
        if not items:
            continue
        title = {"A11Y": "Accessibilité", "PERF": "Performance",
                 "3D": "3D & interactions", "UNIQUE": "Identité / unicité"}[cat]
        out.append(f"## {title} ({len(items)})")
        out.append("")
        for f in items:
            loc = f"{f.file}:{f.line}" if f.line else f.file
            out.append(f"- {SEV_ICON[f.severity]} **{f.rule}** `{loc}` — {f.message}")
            if f.snippet:
                out.append(f"  - Code : `{f.snippet.replace('`', '´')}`")
            out.append(f"  - Correction : {f.fix}")
        out.append("")
    out.append("---")
    out.append("_Ignorer une ligne : commentaire `design-ignore`. "
               "Ignorer un fichier : `design-ignore-file` dans les 5 premières lignes._")
    return "\n".join(out)


def report_json(findings: List[Finding], root: str, nfiles: int) -> str:
    return json.dumps({
        "root": root,
        "files_scanned": nfiles,
        "score": score(findings),
        "summary": {s: sum(1 for f in findings if f.severity == s) for s in SEVERITIES},
        "findings": [asdict(f) for f in findings],
    }, ensure_ascii=False, indent=2)


def list_rules() -> str:
    lines = ["ID        SÉVÉRITÉ  CATÉGORIE  TITRE"]
    for r in RULES.values():
        lines.append(f"{r.id:<9} {r.severity:<9} {r.category:<10} {r.title}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        description="Audit accessibilité, performance, 3D et unicité d'un site web (skill design-ui-unique).")
    p.add_argument("path", nargs="?", default=".", help="Dossier ou fichier à analyser")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p.add_argument("--output", "-o", help="Écrire le rapport dans un fichier")
    p.add_argument("--fail-on", choices=SEVERITIES,
                   help="Code de sortie 1 si un problème de cette sévérité (ou plus) est trouvé")
    p.add_argument("--only", help="Catégories à garder, ex. A11Y,PERF,3D,UNIQUE")
    p.add_argument("--min-severity", choices=SEVERITIES, default="info",
                   help="Masquer les résultats en dessous de cette sévérité")
    p.add_argument("--list-rules", action="store_true", help="Afficher toutes les règles")
    args = p.parse_args(argv)

    if args.list_rules:
        print(list_rules())
        return 0

    if not os.path.exists(args.path):
        print(f"Chemin introuvable : {args.path}", file=sys.stderr)
        return 2

    only = {c.strip().upper() for c in args.only.split(",")} if args.only else None
    auditor = Auditor(args.path, only)
    findings = auditor.run()
    findings = [f for f in findings if SEV_RANK[f.severity] >= SEV_RANK[args.min_severity]]

    render: Callable[[List[Finding], str, int], str] = report_json if args.format == "json" else report_md
    text = render(findings, args.path, len(auditor.files))

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"Rapport écrit dans {args.output} ({len(findings)} résultat(s), "
              f"score {score(findings)}/100)")
    else:
        print(text)

    if args.fail_on and any(SEV_RANK[f.severity] >= SEV_RANK[args.fail_on] for f in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())