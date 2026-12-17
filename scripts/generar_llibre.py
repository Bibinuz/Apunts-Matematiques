#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = [
#     "markdown-it-py>=3.0",
#     "mdit-py-plugins>=0.4",
# ]
# ///
"""
generar_llibre.py — Compila els apunts en un llibre complet, per curs, semestre o assignatura (HTML / PDF).

Execució recomanada (uv instal·la automàticament les dependències declarades a dalt):
  uv run scripts/generar_llibre.py                  # Tot el grau (Llibre_Matematiques.html)
  uv run scripts/generar_llibre.py --curs 1         # Només 1r Curs (Llibre_1r-curs.html)
  uv run scripts/generar_llibre.py --curs 2         # Només 2n Curs (Llibre_2n-curs.html)
  uv run scripts/generar_llibre.py -a "Algebra 1"   # Només una assignatura
  uv run scripts/generar_llibre.py -s 2             # Només el semestre 2 del grau (1r curs, 2n sem.)
  uv run scripts/generar_llibre.py --check          # Revisa enllaços i fórmules sense generar res
  uv run scripts/generar_llibre.py -s 1 -e compacte # Amb un estil alternatiu (scripts/estils/*.css)
Sense uv: pip install markdown-it-py mdit-py-plugins  i després  python3 scripts/generar_llibre.py ...

Semestres: el grau es divideix en 8 semestres absoluts (semestre = 2·(curs-1) + semestre del curs).
L'assignació de cada assignatura es llegeix de les capçaleres '## 1r Semestre' / '## 2n Semestre'
de l'índex de cada curs (Apunts/<Curs>/Índex - <Curs>.md).

Característiques clau:
- Suport per a l'estructura modular d'arbres per Curs (Apunts/<Curs>/<Assignatura>/).
- Descoberta 100% dinàmica d'assignatures i capítols (sense diccionaris rígidament 'hardcoded').
- Parser CommonMark (markdown-it-py), el mateix estàndard que Obsidian: llistes niades amb
  qualsevol sagnat, callouts a qualsevol nivell i Markdown dins dels títols.
- Fórmules $...$ i $$...$$ reconegudes pel parser (dollarmath) i renderitzades amb KaTeX en generar
  el llibre si hi ha Node.js (llibre autònom, sense connexió; errors amb fitxer i línia), o al
  navegador si no n'hi ha (--formules auto|node|navegador).
- Resolució de Wikilinks d'Obsidian a ancoratges interns clicables, incloent [[Nota#Secció]] i
  prioritzant la mateixa assignatura/curs quan hi ha notes amb el mateix nom.
- Estilisme pur de llibre acadèmic amb regles CSS per a impressió en PDF.
"""

import os
import re
import sys
import json
import base64
import shutil
import hashlib
import tempfile
import argparse
import subprocess
import unicodedata
from collections import defaultdict
from pathlib import Path
from datetime import datetime
try:
    from markdown_it import MarkdownIt
    from markdown_it.common.utils import escapeHtml
    from mdit_py_plugins.dollarmath import dollarmath_plugin
except ImportError:
    raise SystemExit(
        "Falten dependències (markdown-it-py, mdit-py-plugins).\n"
        "Executa l'script amb uv, que les instal·la automàticament:\n"
        "    uv run scripts/generar_llibre.py\n"
        "o instal·la-les manualment amb: pip install markdown-it-py mdit-py-plugins"
    )

BASE_DIR = Path(__file__).resolve().parent.parent
APUNTS_DIR = BASE_DIR / "Apunts"
INDEX_MASTER = BASE_DIR / "Índex.md"
DEFAULT_OUTPUT_FILE = BASE_DIR / "Llibre_Matematiques.html"
CSS_FILE = Path(__file__).resolve().parent / "estils_llibre.css"
ESTILS_DIR = Path(__file__).resolve().parent / "estils"     # estils alternatius (capes sobre CSS_FILE)

# KaTeX: versió fixada (la mateixa per al mode servidor i el mode navegador)
KATEX_VERSION = "0.16.9"
KATEX_CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "apunts-matematiques" / f"katex-{KATEX_VERSION}"
KATEX_CDN = f"https://cdn.jsdelivr.net/npm/katex@{KATEX_VERSION}/dist"
# Diagrames TikZ compilats a SVG amb latex + dvisvgm (es reutilitzen mentre el codi no canviï)
TIKZ_CACHE = KATEX_CACHE.parent / "tikz"

MESOS = [
    "Gener", "Febrer", "Març", "Abril", "Maig", "Juny",
    "Juliol", "Agost", "Setembre", "Octubre", "Novembre", "Desembre"
]

CALLOUT_DEFAULTS = {
    "IMPORTANT": ("callout-important", "TEOREMA / DEFINICIÓ"),
    "NOTE": ("callout-note", "PROPOSICIÓ / LEMA"),
    "WARNING": ("callout-warning", "ATENCIÓ"),
    "TIP": ("callout-tip", "INTUÏCIÓ"),
    "CAUTION": ("callout-warning", "ALERTA"),
    "EXAMPLE": ("callout-tip", "EXEMPLE")
}


def normalitzar_text(s: str) -> str:
    """Elimina accents, espais i caràcters especials per a comparacions robustes."""
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-zA-Z0-9]', '', s.lower())


def slugify(text: str) -> str:
    """Genera un slug URL/HTML net i segur a partir d'un text."""
    s = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    s = re.sub(r'[^\w\s-]', '', s.lower()).strip()
    return re.sub(r'[-\s]+', '-', s)


def to_roman(n: int) -> str:
    """Converteix qualsevol enter positiu a xifres romanes."""
    val = [1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1]
    syb = ["M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"]
    res = []
    for v, s in zip(val, syb):
        while n >= v:
            res.append(s)
            n -= v
    return "".join(res) if res else "I"


def natural_sort_key(path: Path):
    """Clau d'ordenació numèrica natural per a fitxers tipus '01. Nom', '02. Nom'."""
    m = re.match(r"^(\d+)", path.stem)
    if m:
        return (int(m.group(1)), path.stem)
    return (999, path.stem)


def netejar_contingut(text: str) -> str:
    """
    Elimina enllaços de navegació de final de nota.
    Els wikilinks es preserven perquè seran resolts a ancoratges interns.
    """
    # 1. Elimina enllaços de navegació / relacionats de final de nota (admet qualsevol posició dels dos punts i asteriscs)
    pattern_enllacos = r"(?is)(?:\n\s*---\s*)*\n*\s*(?:#{1,4}\s*)?\*+Enllaços(?:\s+de\s+navegaci[oó]|\s+relacionats)[^\n]*\*+:?.*$"
    text = re.sub(pattern_enllacos, "", text).strip()

    # 2. Elimina separadors horitzontals orfes (---) al final del document
    text = re.sub(r"(?:\n\s*---\s*)+$", "", text).strip()

    return text


# ==========================================================================
#  MOTOR MARKDOWN (markdown-it-py, compatible CommonMark com Obsidian)
#  Les fórmules, els wikilinks i els callouts formen part de l'arbre de sintaxi:
#  no cal protegir-los amb tokens temporals ni expressions regulars fràgils.
# ==========================================================================

RE_CALLOUT = re.compile(r"^\[!([A-Za-z_-]+)\][+-]?[ \t]*(.*)$")
RE_ITEM_LLISTA = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+")
RE_PREFIX_CITA = re.compile(r"^((?:[ \t]*>)+[ \t]?)")
RE_WIKILINK = re.compile(r"\[\[([^\[\]\|\n]+?)(?:\|([^\[\]\n]+?))?\]\]")


def _escapar_tex(tex: str) -> str:
    """Escapa &, < i > perquè KaTeX rebi la fórmula com a TextNode pur."""
    return tex.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _plugin_wikilinks(md: MarkdownIt):
    """Regla inline per a [[Nota]], [[Nota|Etiqueta]] i [[Nota#Secció|Etiqueta]]."""
    patro = RE_WIKILINK

    def regla(state, silent):
        if not state.src.startswith("[[", state.pos):
            return False
        m = patro.match(state.src, state.pos)
        if not m:
            return False
        if not silent:
            tok = state.push("wikilink", "", 0)
            tok.meta = {"target": m.group(1).strip(), "label": (m.group(2) or m.group(1)).strip()}
        state.pos = m.end()
        return True

    md.inline.ruler.before("link", "wikilink", regla)

    def render(self, tokens, idx, options, env):
        meta = tokens[idx].meta
        etiqueta = escapeHtml(meta["label"])
        registre = env.get("registre")
        if registre is None:
            return etiqueta
        nota = env.get("nota")
        href, problema = registre.resoldre(meta["target"], nota)
        if problema and nota is not None and "problemes" in env:
            env["problemes"].add((problema[0], localitzar(nota.path, "[[" + meta["target"]), problema[1]))
        if href:
            return f'<a href="#{href}" class="internal-link">{etiqueta}</a>'
        return etiqueta

    md.add_render_rule("wikilink", render)


def _tancament_blockquote(tokens, i):
    """Índex del blockquote_close que tanca el blockquote_open de la posició i."""
    prof = 0
    for j in range(i, len(tokens)):
        if tokens[j].type == "blockquote_open":
            prof += 1
        elif tokens[j].type == "blockquote_close":
            prof -= 1
            if prof == 0:
                return j
    return len(tokens) - 1


def _plugin_callouts(md: MarkdownIt):
    """
    Converteix les cites que comencen per [!TIPUS] Títol en callouts d'Obsidian,
    a qualsevol nivell (també dins de llistes). Les notes d'esmena s'eliminen.
    """
    def regla(state):
        tokens = state.tokens
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if (tok.type == "blockquote_open" and i + 2 < len(tokens)
                    and tokens[i + 1].type == "paragraph_open" and tokens[i + 2].type == "inline"):
                inline = tokens[i + 2]
                primera, _, resta = inline.content.partition("\n")
                m = RE_CALLOUT.match(primera.strip())
                if m:
                    ctype, ctitle = m.group(1).upper(), m.group(2).strip()
                    if "esmena" in ctitle.lower() or "ESMENA" in ctype:
                        del tokens[i:_tancament_blockquote(tokens, i) + 1]
                        continue
                    tok.meta = {"callout": (ctype, ctitle)}
                    tokens[_tancament_blockquote(tokens, i)].meta = {"callout": True}
                    inline.content = resta
                    if not resta.strip():
                        # El paràgraf només contenia la capçalera: l'eliminem
                        del tokens[i + 1:i + 4]
            i += 1

    md.core.ruler.after("block", "obsidian_callouts", regla)

    def obrir(self, tokens, idx, options, env):
        meta = tokens[idx].meta or {}
        if "callout" not in meta:
            return self.renderToken(tokens, idx, options, env)
        ctype, ctitle = meta["callout"]
        cls_name, badge = get_callout_badge_and_class(ctype, ctitle)
        t_html = f"<span class='callout-title'>{md.renderInline(ctitle, env)}</span>" if ctitle else ""
        return (f"<div class='callout {cls_name}'>\n"
                f"  <div class='callout-header'><span class='callout-badge'>{badge}</span> {t_html}</div>\n"
                f"  <div class='callout-body'>\n")

    def tancar(self, tokens, idx, options, env):
        if (tokens[idx].meta or {}).get("callout"):
            return "  </div>\n</div>\n"
        return self.renderToken(tokens, idx, options, env)

    md.add_render_rule("blockquote_open", obrir)
    md.add_render_rule("blockquote_close", tancar)


def _plugin_capcaleres(md: MarkdownIt):
    """
    Desplaça els nivells de capçalera dins del llibre (## -> h3, ### -> h4, #### -> h5, més -> h6)
    i hi posa l'identificador assignat a preparar_nota (TOC i enllaços [[Nota#Secció]]).
    """
    classes = {2: ("h3", "section-title"), 3: ("h4", "subsection-title"), 4: ("h5", "subsubsection-title")}

    def obrir(self, tokens, idx, options, env):
        tok = tokens[idx]
        nivell = int(tok.tag[1])
        tag, cls = classes.get(nivell, ("h6", "subsubsection-title"))
        sid = (tok.meta or {}).get("section_id")
        id_attr = f' id="{sid}"' if sid else ""
        return f'<{tag}{id_attr} class="{cls}">'

    def tancar(self, tokens, idx, options, env):
        nivell = int(tokens[idx].tag[1])
        return f"</{classes.get(nivell, ('h6',))[0]}>\n"

    md.add_render_rule("heading_open", obrir)
    md.add_render_rule("heading_close", tancar)


def _regla_formula(display: bool, bloc: bool = False):
    def regla(self, tokens, idx, options, env):
        tex = tokens[idx].content
        formules = env.get("formules")
        if formules is not None:
            nota = env.get("nota")
            cos = formules.afegir(tex, display, nota.path if nota else None)
        else:
            cos = f"$${_escapar_tex(tex)}$$" if display else f"${_escapar_tex(tex)}$"
        return f"<p>{cos}</p>\n" if bloc else cos
    return regla


def compilar_tikz(codi: str):
    """
    Compila un bloc ```tikz amb latex + dvisvgm i retorna (svg, None) o (None, error).
    Les lletres es converteixen en traços (--no-fonts): el diagrama és idèntic al de LaTeX i no depèn
    de cap font. (TikZJax des de tikzjax.com tradueix alguns glifs a Unicode, p. ex. la fletxa de
    \\vec a U+20D7, que les seves fonts no tenen: el navegador els treu d'una altra font i queden
    desplaçats.) Els resultats es guarden a TIKZ_CACHE.
    """
    if "\\begin{document}" in codi:
        preambul, _, cos = codi.partition("\\begin{document}")
        cos = cos.split("\\end{document}")[0]
    else:
        preambul, cos = "", codi
    font = ("\\documentclass[border=1pt]{standalone}\n"
            "\\usepackage{tikz,amsmath,amssymb}\n" + preambul.strip() + "\n\\begin{document}\n"
            + cos.strip() + "\n\\end{document}\n")
    clau = hashlib.sha256(font.encode("utf-8")).hexdigest()[:16]
    desat = TIKZ_CACHE / f"{clau}.svg"
    if desat.exists():
        svg = desat.read_text(encoding="utf-8")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "d.tex").write_text(font, encoding="utf-8")
            r = subprocess.run(["latex", "-interaction=nonstopmode", "-halt-on-error", "d.tex"],
                               cwd=tmp, capture_output=True, text=True, errors="replace")
            if r.returncode != 0:
                err = next((l[2:] for l in r.stdout.splitlines() if l.startswith("! ")), "error de LaTeX")
                return None, err.strip()
            r = subprocess.run(["dvisvgm", "--no-fonts", "--exact-bbox", "-o", "d.svg", "d.dvi"],
                               cwd=tmp, capture_output=True, text=True, errors="replace")
            if r.returncode != 0 or not (Path(tmp) / "d.svg").exists():
                return None, "dvisvgm: " + (r.stderr.strip().splitlines() or ["error"])[-1]
            svg = (Path(tmp) / "d.svg").read_text(encoding="utf-8")
        svg = svg[svg.find("<svg"):]
        # Identificadors únics per diagrama: tots els SVG comparteixen el mateix document HTML
        svg = re.sub(r"id='([^']+)'", lambda m: f"id='tz{clau}-{m.group(1)}'", svg)
        svg = re.sub(r"#([A-Za-z][\w.-]*)", lambda m: f"#tz{clau}-{m.group(1)}"
                     if f"id='tz{clau}-{m.group(1)}'" in svg else m.group(0), svg)
        TIKZ_CACHE.mkdir(parents=True, exist_ok=True)
        desat.write_text(svg, encoding="utf-8")
    return svg, None


def _plugin_tikz(md: MarkdownIt):
    """Converteix blocs ```tikz en SVG (latex + dvisvgm) o, si no es pot, en scripts de TikZJax."""
    fence_original = md.renderer.rules.get("fence")

    def render_fence(self, tokens, idx, options, env):
        tok = tokens[idx]
        if tok.info.strip().lower() == "tikz":
            if env.get("tikz_latex"):
                svg, err = compilar_tikz(tok.content)
                if svg:
                    return f'<div class="tikz-diagram">{svg}</div>\n'
                nota = env.get("nota")
                if nota is not None and "problemes" in env:
                    primera = next((l for l in tok.content.splitlines()
                                    if l.strip() and "document" not in l), tok.content)
                    env["problemes"].add(("error", localitzar(nota.path, primera),
                                          f"diagrama TikZ incorrecte: {err}"))
            return f'<div class="tikz-diagram"><script type="text/tikz">\n{tok.content}\n</script></div>\n'
        if fence_original:
            return fence_original(tokens, idx, options, env)
        return self.renderToken(tokens, idx, options, env)

    md.add_render_rule("fence", render_fence)

def _crear_motor_markdown() -> MarkdownIt:
    md = (MarkdownIt("commonmark", {"html": True})
          .enable(["table", "strikethrough"])
          .use(dollarmath_plugin, double_inline=True, allow_labels=False))
    # Cada fórmula es registra al col·lector i es deixa una marca; al final es substitueix
    # per l'HTML de KaTeX (mode servidor) o pels delimitadors $ / $$ (mode navegador).
    md.add_render_rule("math_inline", _regla_formula(display=False))
    md.add_render_rule("math_inline_double", _regla_formula(display=True))
    md.add_render_rule("math_block", _regla_formula(display=True, bloc=True))
    _plugin_wikilinks(md)
    _plugin_callouts(md)
    _plugin_capcaleres(md)
    _plugin_tikz(md)
    return md


def _separar_prefix_cita(linia: str):
    m = RE_PREFIX_CITA.match(linia)
    return (m.group(1), linia[m.end():]) if m else ("", linia)


def normalitzar_llistes(text: str) -> str:
    """
    Obsidian permet que una llista numerada que no comença per 1 interrompi un paràgraf
    (ex: "...a més:\\n3. Tots els pivots"); CommonMark no. Afegim una línia en blanc
    abans d'un element de llista quan la línia anterior és text que NO és una continuació
    sagnada d'un element (també dins de callouts). No es toca res dins de codi ni de $$.
    """
    out = []
    dins_codi = dins_math = False
    for linia in text.split("\n"):
        prefix, cos = _separar_prefix_cita(linia)

        if cos.lstrip().startswith("```"):
            dins_codi = not dins_codi
        elif not dins_codi and cos.count("$$") % 2 == 1:
            dins_math = not dins_math
            out.append(linia)
            continue

        m = RE_ITEM_LLISTA.match(cos)
        if m and out and not dins_codi and not dins_math:
            ant_prefix, ant_cos = _separar_prefix_cita(out[-1])
            mateix_bloc = ant_prefix.replace(" ", "") == prefix.replace(" ", "")
            sagnat_ant = len(ant_cos) - len(ant_cos.lstrip())
            if (mateix_bloc and ant_cos.strip() and not RE_ITEM_LLISTA.match(ant_cos)
                    and not ant_cos.lstrip().startswith(("#", "|"))
                    and sagnat_ant <= len(m.group(1))):
                out.append(prefix.rstrip())
        out.append(linia)
    return "\n".join(out)


def protegir_i_convertir_markdown(text: str, env: dict = None) -> str:
    """Converteix un fragment de Markdown d'Obsidian a HTML (fórmules, wikilinks i callouts inclosos)."""
    return MD.render(normalitzar_llistes(text), dict(env or {}))


def get_callout_badge_and_class(ctype: str, ctitle: str):
    """Determina la insígnia semàntica i la classe d'estil exacta per a un callout."""
    lower_t = ctitle.lower()

    if lower_t.startswith("teorema"):
        return "callout-important", "TEOREMA"
    if lower_t.startswith("definició") or lower_t.startswith("definicio"):
        return "callout-important", "DEFINICIÓ"
    if lower_t.startswith("proposició") or lower_t.startswith("proposicio"):
        return "callout-note", "PROPOSICIÓ"
    if lower_t.startswith("lema"):
        return "callout-note", "LEMA"
    if lower_t.startswith("corol·lari") or lower_t.startswith("corollari"):
        return "callout-note", "COROL·LARI"
    if lower_t.startswith("observació") or lower_t.startswith("observacio"):
        return "callout-note", "OBSERVACIÓ"
    if lower_t.startswith("exemple"):
        return "callout-tip", "EXEMPLE"
    if lower_t.startswith("atenció") or lower_t.startswith("atencio"):
        return "callout-warning", "ATENCIÓ"
    if lower_t.startswith("intuïció") or lower_t.startswith("intuicio"):
        return "callout-tip", "INTUÏCIÓ"

    return CALLOUT_DEFAULTS.get(ctype, ("callout-note", ctype))


# ==========================================================================
#  NOTES I REGISTRE D'ENLLAÇOS
# ==========================================================================

class Nota:
    """Un tema (fitxer .md): es parseja una vegada i es pot renderitzar després."""

    def __init__(self, path: Path, cid: str, assignatura: tuple):
        self.path = path
        self.stem = path.stem
        self.cid = cid
        self.assignatura = assignatura          # (curs_code, dir_name)
        self.tokens = None
        self.titol_children = None
        self.seccions = []                      # [(id, children)] de les capçaleres ## de primer nivell
        self.ancoratges = {}                    # títol normalitzat de qualsevol capçalera -> id

    def preparar(self):
        text = netejar_contingut(self.path.read_text(encoding="utf-8"))
        tokens = MD.parse(normalitzar_llistes(text), {})

        # Títol del capítol: primera capçalera de nivell 1 (s'extreu del cos)
        for i, tok in enumerate(tokens):
            if tok.type == "heading_open" and tok.tag == "h1":
                self.titol_children = tokens[i + 1].children
                del tokens[i:i + 3]
                break

        # Identificadors per a totes les capçaleres (## de primer nivell -> seccions de la TOC)
        n_sec = n_cap = 0
        for i, tok in enumerate(tokens):
            if tok.type != "heading_open":
                continue
            if tok.tag == "h2" and tok.level == 0:
                n_sec += 1
                sid = f"{self.cid}-sec-{n_sec}"
                self.seccions.append((sid, tokens[i + 1].children))
            else:
                n_cap += 1
                sid = f"{self.cid}-h-{n_cap}"
            tok.meta = {"section_id": sid}
            self.ancoratges.setdefault(normalitzar_text(tokens[i + 1].content), sid)
        self.tokens = tokens

    def renderitzar(self, env: dict) -> dict:
        env = dict(env, nota=self)
        rend = lambda children: MD.renderer.render(children, MD.options, env)
        return {
            "id": self.cid,
            "title": rend(self.titol_children) if self.titol_children else escapeHtml(self.stem),
            "sections": [{"id": sid, "title": rend(ch)} for sid, ch in self.seccions],
            "html": rend(self.tokens),
        }


class RegistreEnllacos:
    """
    Resol wikilinks d'Obsidian a ancoratges del llibre.
    - Coneix TOTES les notes del repositori (encara que el llibre en filtri algunes).
    - Si hi ha notes amb el mateix nom a assignatures diferents, prioritza la de la mateixa
      assignatura que la nota que enllaça, després la del mateix curs.
    - [[Nota#Secció]] porta a la secció concreta (o al capítol, si la secció no existeix).
    """

    def __init__(self, notes: list, incloses: set, tots_els_md: list):
        self.notes = notes
        self.incloses = incloses                # cids inclosos al llibre actual
        self.per_nom = defaultdict(list)
        for n in notes:
            self.per_nom[normalitzar_text(n.stem)].append(n)
            net = re.sub(r"^\d+\.\s*", "", n.stem)
            if net != n.stem:
                self.per_nom[normalitzar_text(net)].append(n)
        self.existents = {normalitzar_text(p.stem) for p in tots_els_md}

    def buscar(self, base: str, actual):
        candidats = self.per_nom.get(normalitzar_text(base), [])
        if len(candidats) <= 1 or actual is None:
            return (candidats[0] if candidats else None), len(candidats) > 1
        for criteri in (lambda n: n.assignatura == actual.assignatura,
                        lambda n: n.assignatura[0] == actual.assignatura[0]):
            propers = [n for n in candidats if criteri(n)]
            if len(propers) == 1:
                return propers[0], False
        return candidats[0], True

    def resoldre(self, target: str, actual=None):
        """Retorna (href | None, problema | None). problema = (gravetat, missatge)."""
        base, _, seccio = target.partition("#")
        base = base.strip()
        seccio = seccio.split("#")[-1].strip()      # [[Nota#H1#H2]] -> H2 (com Obsidian)

        if not base:
            nota, ambigua = actual, False
        else:
            nota, ambigua = self.buscar(base, actual)
        if nota is None:
            if normalitzar_text(base) in self.existents:
                return None, None                   # existeix (p. ex. un índex) però no és un capítol
            if base.startswith("Índex"):
                return None, ("avis", f"índex inexistent (pendent de crear?): [[{target}]]")
            return None, ("error", f"enllaç a una nota inexistent: [[{target}]]")

        problema = None
        if ambigua:
            problema = ("avis", f"[[{target}]] és ambigu (hi ha diverses notes amb aquest nom)")
        if nota.cid not in self.incloses:
            return None, problema                   # la nota no forma part d'aquest llibre
        if seccio:
            sid = nota.ancoratges.get(normalitzar_text(seccio))
            if sid:
                return sid, problema
            return nota.cid, problema or ("avis", f"secció inexistent a «{nota.stem}»: [[{target}]]")
        return nota.cid, problema


# ==========================================================================
#  FÓRMULES: RENDERITZACIÓ AMB KATEX EN GENERAR EL LLIBRE (Node.js)
# ==========================================================================

NODE_KATEX = r"""
const katex = require(process.argv[1]);
let dades = '';
process.stdin.on('data', c => dades += c).on('end', () => {
  const opts = d => ({displayMode: d, throwOnError: true, strict: 'ignore', output: 'html'});
  const res = JSON.parse(dades).map(([tex, d]) => {
    try { return {h: katex.renderToString(tex, opts(d))}; }
    catch (e) { return {e: e.message, h: katex.renderToString(tex, {...opts(d), throwOnError: false})}; }
  });
  process.stdout.write(JSON.stringify(res));
});
"""


class Formules:
    """Recull totes les fórmules del llibre (sense duplicats) i en recorda l'origen."""

    def __init__(self):
        self.index = {}
        self.llista = []                        # [(tex, display)]
        self.origens = defaultdict(list)        # idx -> [path]

    def afegir(self, tex: str, display: bool, path) -> str:
        clau = (tex, display)
        if clau not in self.index:
            self.index[clau] = len(self.llista)
            self.llista.append(clau)
        idx = self.index[clau]
        if path and path not in self.origens[idx]:
            self.origens[idx].append(path)
        return f"\uE000{idx}\uE001"


def preparar_katex(instal_lar: bool = True):
    """Retorna (node, carpeta_katex) o None si no es pot renderitzar amb Node.js."""
    node = shutil.which("node")
    if not node:
        return None
    modul = KATEX_CACHE / "node_modules" / "katex"
    if not (modul / "package.json").exists():
        npm = shutil.which("npm")
        if not (instal_lar and npm):
            return None
        print(f"Descarregant KaTeX {KATEX_VERSION} a {KATEX_CACHE} (només la primera vegada)...")
        KATEX_CACHE.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([npm, "install", "--prefix", str(KATEX_CACHE), "--no-audit", "--no-fund",
                            "--silent", f"katex@{KATEX_VERSION}"], capture_output=True, text=True)
        if r.returncode != 0 or not (modul / "package.json").exists():
            print(f"Avís: no s'ha pogut instal·lar KaTeX amb npm:\n{r.stderr.strip()[:500]}")
            return None
    return node, modul


def renderitzar_formules(formules: Formules, katex) -> tuple:
    """Renderitza totes les fórmules amb KaTeX. Retorna (llista_html, errors {idx: missatge})."""
    node, modul = katex
    r = subprocess.run([node, "-e", NODE_KATEX, "--", str(modul)],
                       input=json.dumps(formules.llista), capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:1000])
    res = json.loads(r.stdout)
    return [x["h"] for x in res], {i: x["e"] for i, x in enumerate(res) if "e" in x}


def css_katex_inline(modul: Path) -> str:
    """CSS de KaTeX amb les tipografies incrustades (woff2 en base64): el llibre funciona sense connexió."""
    css = (modul / "dist" / "katex.min.css").read_text(encoding="utf-8")

    def font(m):
        dades = (modul / "dist" / "fonts" / m.group(1)).read_bytes()
        return f'src:url(data:font/woff2;base64,{base64.b64encode(dades).decode()}) format("woff2")'

    return re.sub(r'src:url\(fonts/([^)]+?\.woff2)\) format\("woff2"\)[^;}]*', font, css)


def localitzar(path: Path, fragment: str) -> str:
    """'ruta/relativa.md:línia' de la primera aparició del fragment (o només la ruta)."""
    rel = path.relative_to(BASE_DIR)
    try:
        text = path.read_text(encoding="utf-8")
        primera = next((l.strip() for l in fragment.splitlines() if l.strip()), fragment)
        pos = text.find(primera)
        if pos >= 0:
            return f"{rel}:{text[:pos].count(chr(10)) + 1}"
    except OSError:
        pass
    return str(rel)


MD = _crear_motor_markdown()


def ordinal_ca(n: int) -> str:
    """Ordinal abreujat en català (1r, 2n, 3r, 4t, 5è...)."""
    return {1: "1r", 2: "2n", 3: "3r", 4: "4t"}.get(n, f"{n}è")


def numero_curs(nom_dir: str):
    """Extreu el número de curs del nom de la carpeta ('1r Curs' -> 1)."""
    m = re.match(r"^\s*(\d+)", nom_dir)
    return int(m.group(1)) if m else None


def llegir_semestres_curs(curs_idx: Path) -> dict:
    """
    Llegeix l'índex d'un curs i retorna {nom_normalitzat: semestre_dins_del_curs (1 o 2)}.
    Els semestres es delimiten amb capçaleres de l'estil '## 1r Semestre' / '## 2n Semestre';
    tots els wikilinks que apareixen sota una capçalera pertanyen a aquell semestre.
    """
    semestres = {}
    if not curs_idx or not curs_idx.exists():
        return semestres
    actual = None
    for linia in curs_idx.read_text(encoding="utf-8").splitlines():
        m_sem = re.match(r"^#{1,6}\s*(\d+)\s*(?:r|n|t|è|er|on)?\.?\s+semestre\b", linia.strip(), re.IGNORECASE)
        if m_sem:
            actual = int(m_sem.group(1))
            continue
        if actual is None:
            continue
        for target in re.findall(r"\[\[([^\|\]#]+)", linia):
            nom = re.sub(r"^Índex\s*-\s*", "", target.strip())
            semestres[normalitzar_text(nom)] = actual
    return semestres


def descobrir_estructura_apunts(filtre_curs=None, filtre_assignatura=None, filtre_semestre=None):
    """
    Descobreix automàticament tots els cursos, assignatures i notes d'Apunts/.
    Suporta la jerarquia modular:
      Apunts/<Curs>/<Assignatura>/
    on cada assignatura conté les seves notes i el seu Índex - <Assignatura>.md.
    El semestre de cada assignatura es llegeix de l'índex del curs i es converteix en
    semestre absolut del grau (1-8): semestre = 2·(curs - 1) + semestre_dins_del_curs.
    """
    master_order = []
    if INDEX_MASTER.exists():
        try:
            content = INDEX_MASTER.read_text(encoding="utf-8")
            matches = re.findall(r"\[\[(?:Índex\s*-\s*)?([^\|\]]+)(?:\|([^\]]+))?\]\]", content)
            for m in matches:
                target = m[0].strip()
                master_order.append(normalitzar_text(target))
        except Exception:
            pass

    # Detectar subdirectoris de cursos dins d'Apunts/
    course_dirs = [d for d in APUNTS_DIR.iterdir() if d.is_dir() and not d.name.startswith(".")]
    course_dirs.sort(key=natural_sort_key)

    subjects_data = []

    for cdir in course_dirs:
        c_norm = normalitzar_text(cdir.name)

        # Aplicar filtre de curs si s'ha especificat
        if filtre_curs:
            f_norm = normalitzar_text(str(filtre_curs))
            # Comprova si coincideix amb el número o etiqueta ("1", "1r", etc.)
            if f_norm not in c_norm and (f_norm + "r") not in c_norm and (f_norm + "n") not in c_norm:
                continue

        # Llegir metadades de l'índex del curs si existeix
        curs_title = cdir.name
        curs_idx = cdir / f"Índex - {cdir.name}.md"
        if not curs_idx.exists():
            for f in cdir.glob("Índex - *.md"):
                curs_idx = f
                break
        n_curs = numero_curs(cdir.name)
        if filtre_semestre and n_curs != (filtre_semestre + 1) // 2:
            continue
        semestres_curs = llegir_semestres_curs(curs_idx)

        if curs_idx.exists():
            try:
                m_t = re.search(r"^#\s+(?:Índex\s*[—–-]\s*)?(.+)$", curs_idx.read_text(encoding="utf-8"), re.MULTILINE)
                if m_t:
                    curs_title = m_t.group(1).strip()
            except Exception:
                pass

        # Buscar assignatures dins del curs
        subdirs = [d for d in cdir.iterdir() if d.is_dir() and not d.name.startswith(".")]

        # Si no hi ha subdirectoris de curs, suportar mode pla de compatibilitat
        if not subdirs:
            notes = [f for f in cdir.glob("*.md") if not f.name.startswith(".") and not f.name.startswith("Índex")]
            if notes:
                subdirs = [cdir]
                curs_title = "General"

        def get_order_key(d: Path):
            d_norm = normalitzar_text(d.name)
            if d_norm in master_order:
                return (0, master_order.index(d_norm))
            return (1, d.name)

        subdirs.sort(key=get_order_key)

        for d in subdirs:
            d_norm = normalitzar_text(d.name)

            # Aplicar filtre d'assignatura si s'ha especificat
            if filtre_assignatura:
                fa_norm = normalitzar_text(str(filtre_assignatura))
                if fa_norm not in d_norm:
                    continue

            # Buscar l'índex de l'assignatura DINS de la carpeta de l'assignatura
            matched_idx = None
            for idx_file in d.glob("Índex - *.md"):
                matched_idx = idx_file
                break

            # Semestre: per l'enllaç a l'índex de l'assignatura o, si no, pel nom de la carpeta
            sem_local = None
            claus = [d_norm]
            if matched_idx:
                claus.insert(0, normalitzar_text(re.sub(r"^Índex\s*-\s*", "", matched_idx.stem)))
            for clau in claus:
                if clau in semestres_curs:
                    sem_local = semestres_curs[clau]
                    break
            semestre = 2 * (n_curs - 1) + sem_local if (n_curs and sem_local) else None

            if filtre_semestre:
                if semestre is None:
                    print(f"Avís: '{cdir.name}/{d.name}' no apareix sota cap capçalera de semestre "
                          f"a l'índex del curs; s'omet.")
                    continue
                if semestre != filtre_semestre:
                    continue

            subject_title = d.name
            subject_desc = ""

            if matched_idx and matched_idx.exists():
                try:
                    idx_content = matched_idx.read_text(encoding="utf-8")
                    m_title = re.search(r"^#\s+(?:Índex\s*[—–-]\s*)?(.+)$", idx_content, re.MULTILINE)
                    if m_title:
                        subject_title = m_title.group(1).strip()

                    lines = idx_content.strip().splitlines()
                    desc_lines = []
                    in_desc = False
                    for l in lines:
                        sl = l.strip()
                        if sl.startswith("# ") and not in_desc:
                            in_desc = True
                            continue
                        if in_desc:
                            if re.match(r"^(?:---|___|\*\*\*|##)", sl):
                                break
                            desc_lines.append(l)
                    subject_desc = "\n".join(desc_lines).strip()
                except Exception:
                    pass

            notes = [f for f in d.glob("*.md") if not f.name.startswith(".") and not f.name.startswith("Índex")]
            notes.sort(key=natural_sort_key)

            if notes:
                subjects_data.append({
                    "curs_code": cdir.name,
                    "curs_title": curs_title,
                    "semestre": semestre,
                    "dir_name": d.name,
                    "title": subject_title,
                    "desc": subject_desc,
                    "notes": notes
                })

    # Dins de cada curs, les assignatures del 1r semestre van abans que les del 2n
    # (l'ordenació és estable: es manté l'ordre de l'Índex.md dins d'un mateix semestre)
    subjects_data.sort(key=lambda s: (numero_curs(s["curs_code"]) or 999, s["semestre"] or 999))

    return subjects_data


def estils_disponibles() -> list:
    """Noms dels estils alternatius de scripts/estils/ (sense l'extensió .css)."""
    return sorted(p.stem for p in ESTILS_DIR.glob("*.css")) if ESTILS_DIR.is_dir() else []


def resoldre_estil(estil: str):
    """
    Retorna la ruta del CSS de l'estil (None per a l'estil per defecte).
    Accepta el nom d'un estil de scripts/estils/ o la ruta a un fitxer .css propi.
    """
    if not estil or estil == "defecte":
        return None
    candidat = ESTILS_DIR / f"{estil}.css"
    if candidat.exists():
        return candidat
    propi = Path(estil).expanduser()
    if propi.suffix == ".css" and propi.exists():
        return propi.resolve()
    raise SystemExit(f"Error: estil desconegut '{estil}'. Disponibles: "
                     f"{', '.join(['defecte'] + estils_disponibles())} (o la ruta a un fitxer .css).")


def carregar_css(estil_css: Path = None) -> str:
    """
    CSS del llibre: sempre l'estil base (estils_llibre.css) i, a sobre, l'estil alternatiu
    si se n'ha triat un. Els estils alternatius només sobreescriuen el que canvien.
    """
    if CSS_FILE.exists():
        css = CSS_FILE.read_text(encoding="utf-8")
    else:
        print(f"Avís: No s'ha trobat el fitxer d'estils CSS a {CSS_FILE}")
        css = "/* Fitxer estils_llibre.css no trobat */"
    if estil_css:
        css += f"\n\n/* ===== Estil alternatiu: {estil_css.name} ===== */\n" + estil_css.read_text(encoding="utf-8")
    return css


def generar_html(parts: list, titol_llibre: str = "Compendi General de Matemàtiques",
                 subtitol: str = "Apunts Teòrics, Teoremes i Demostracions", env: dict = None,
                 katex_css: str = None, estil_css: Path = None) -> str:
    """Genera el document HTML complet amb portada, índex estilitzat i estil de llibre impecable."""
    now = datetime.now()
    data_str = f"{MESOS[now.month - 1]} de {now.year}"
    css_contingut = carregar_css(estil_css)

    # 1. Taula de continguts global (TOC)
    toc = ['<div class="toc-container" id="taula-de-continguts">']
    toc.append('  <div class="toc-title">Taula de Continguts</div>')

    # Detectar si hi ha múltiples cursos i/o semestres
    distints_cursos = len(set(p.get("curs_title") for p in parts)) > 1
    distints_semestres = len(set(p.get("semestre") for p in parts)) > 1
    current_curs = None
    current_sem = None

    for idx, part in enumerate(parts):
        curs = part.get("curs_title")
        sem = part.get("semestre")
        if distints_cursos and curs and curs != current_curs:
            current_curs = curs
            current_sem = None
            toc.append(f'  <div class="toc-course-heading">{curs}</div>')
        if distints_semestres and sem and sem != current_sem:
            current_sem = sem
            sem_local = 2 - sem % 2
            toc.append(f'  <div class="toc-semester-heading">{ordinal_ca(sem_local)} Semestre '
                       f'<span class="toc-semester-abs">(semestre {sem} del grau)</span></div>')

        roman = to_roman(idx + 1)
        part_id = f"part-{idx + 1}"
        toc.append(f'  <div class="toc-part"><a href="#{part_id}">Part {roman} — {part["title"]}</a></div>')
        for ch in part["chapters"]:
            toc.append(f'  <div class="toc-chapter"><a href="#{ch["id"]}">{ch["title"]}</a></div>')
            if ch["sections"]:
                sec_links = [f'<a href="#{s["id"]}">{s["title"]}</a>' for s in ch["sections"]]
                toc.append(f'  <div class="toc-sections">{" · ".join(sec_links)}</div>')
    toc.append('</div>')

    # 2. Contingut de les parts i capítols
    body = []
    for idx, part in enumerate(parts):
        roman = to_roman(idx + 1)
        part_id = f"part-{idx + 1}"

        # Mini-índex de l'assignatura
        part_toc_cards = []
        for ch in part["chapters"]:
            sec_items = []
            for s in ch["sections"]:
                sec_items.append(f'<li><a href="#{s["id"]}"><strong>{s["title"]}</strong></a></li>')
            sec_html = f'<ul class="part-toc-sections">{"".join(sec_items)}</ul>' if sec_items else ""
            part_toc_cards.append(f'''
            <div class="part-toc-chapter">
              <div class="part-toc-chapter-title"><a href="#{ch["id"]}">{ch["title"]}</a></div>
              {sec_html}
            </div>
            ''')

        desc_html = protegir_i_convertir_markdown(part["desc"], env) if part["desc"] else ""

        body.append(f'''
        <div class="part-page" id="{part_id}">
          <div class="part-header">
            <div class="part-number">Part {roman}</div>
            <h1 class="part-title">{part["title"]}</h1>
            <div class="part-rule"></div>
            {f'<div class="part-intro">{desc_html}</div>' if desc_html else ''}
          </div>

          <div class="part-toc">
            <div class="part-toc-title">Índex de la Matèria</div>
            <div class="part-toc-grid">
              {"".join(part_toc_cards)}
            </div>
          </div>
        </div>
        ''')

        for ch in part["chapters"]:
            body.append(f'''
            <section class="chapter" id="{ch["id"]}">
              <h2 class="chapter-title">{ch["title"]}</h2>
              <div class="chapter-body">
                {ch["html"]}
              </div>
            </section>
            ''')

    if katex_css is not None:
        # Fórmules ja renderitzades: només cal el CSS (amb les tipografies incrustades)
        capcalera_katex = f"  <!-- KaTeX {KATEX_VERSION} (renderitzat en generar el llibre) -->\n  <style>\n{katex_css}\n  </style>"
    else:
        capcalera_katex = f"""  <!-- KaTeX {KATEX_VERSION} (renderitzat al navegador: cal connexió a internet) -->
  <link rel="stylesheet" href="{KATEX_CDN}/katex.min.css">
  <script defer src="{KATEX_CDN}/katex.min.js"></script>
  <script defer src="{KATEX_CDN}/contrib/auto-render.min.js"
          onload="renderMathInElement(document.body, {{
            delimiters: [
              {{left: '$$', right: '$$', display: true}},
              {{left: '$', right: '$', display: false}}
            ],
            throwOnError: false
          }}); window.ajustarFormules && window.ajustarFormules();"></script>"""
    cos_html = "".join(body)
    capcalera_tikz = ""
    if 'type="text/tikz"' in cos_html:
        capcalera_tikz = """  <!-- TikZJax -->
  <link rel="stylesheet" type="text/css" href="https://tikzjax.com/v1/fonts.css">
  <script src="https://tikzjax.com/v1/tikzjax.js"></script>"""
    return f"""<!DOCTYPE html>
<html lang="ca">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Grau de Matemàtiques — Compendi Teòric</title>

  <!-- Tipografia i estil de llibre (carregat des de scripts/estils_llibre.css) -->
  <style>
{css_contingut}
  </style>

{capcalera_tikz}
{capcalera_katex}
</head>
<body>

  <div class="screen-toolbar">
    <div class="toolbar-hint">Recorda desmarcar <strong>"Capçaleres i peus de pàgina"</strong> al diàleg d'impressió</div>
    <button onclick="window.print()" class="btn-print">Desar en PDF</button>
  </div>

  <div class="book-container">
    <!-- Portada -->
    <div class="cover">
      <div class="cover-institution">
        <div>Universitat Autònoma de Barcelona</div>
        <div class="cover-faculty">Facultat de Ciències</div>
        <div class="cover-degree">Grau de Matemàtiques</div>
      </div>
      <div class="cover-main">
        <h1 class="cover-title">{titol_llibre}</h1>
        <div class="cover-divider"></div>
        <div class="cover-subtitle">{subtitol}</div>
      </div>
      <div class="cover-footer">
        <div>Facultat de Ciències · Universitat Autònoma de Barcelona</div>
        <div>{data_str}</div>
      </div>
    </div>

    <!-- Índex General -->
    {"".join(toc)}

    <!-- Parts i Capítols -->
    {cos_html}
  </div>

  <script>
  /* Fórmules massa amples: es redueixen fins a un 15 % i, si encara no hi caben, fins al 70 %.
     Mai no es tallen. S'executa en carregar, en imprimir i quan canvia la mida de la finestra. */
  (function () {{
    const MIN_REDUCCIO = 0.85, MIN_ABSOLUT = 0.7;
    function ajustar() {{
      for (const d of document.querySelectorAll('.katex-display')) {{
        const k = d.querySelector('.katex');
        if (!k) continue;
        k.style.fontSize = '';
        const cab = () => k.scrollWidth <= d.clientWidth + 1;
        if (cab()) continue;
        let f = Math.max(MIN_REDUCCIO, (d.clientWidth - 2) / k.scrollWidth);
        k.style.fontSize = (f * 100).toFixed(1) + '%';
        if (cab()) continue;
        f = Math.max(MIN_ABSOLUT, (d.clientWidth - 2) / k.scrollWidth * (parseFloat(k.style.fontSize) || 100) / 100);
        k.style.fontSize = (f * 100).toFixed(1) + '%';
      }}
    }}
    window.ajustarFormules = ajustar;
    if (document.readyState === 'complete') ajustar(); else window.addEventListener('load', ajustar);
    window.addEventListener('beforeprint', ajustar);
    window.addEventListener('afterprint', ajustar);
    let t; window.addEventListener('resize', () => {{ clearTimeout(t); t = setTimeout(ajustar, 150); }});
  }})();
  </script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(
        description="Compila els apunts de Matemàtiques UAB en un llibre HTML/PDF."
    )
    parser.add_argument(
        "-c", "--curs",
        help="Filtra per curs (ex: 1, 2, '1r', '2n')."
    )
    parser.add_argument(
        "-a", "--assignatura",
        help="Filtra per nom d'assignatura (ex: 'Algebra 1', 'Funcions', 'Mecanica', 'Analisi')."
    )
    parser.add_argument(
        "-s", "--semestre",
        type=int,
        choices=range(1, 9),
        metavar="{1-8}",
        help="Filtra per semestre absolut del grau (1-8): 1 = 1r curs 1r sem., 2 = 1r curs 2n sem., "
             "3 = 2n curs 1r sem., ... Es llegeix de les capçaleres '## Nr Semestre' de l'índex de cada curs."
    )
    parser.add_argument(
        "-o", "--output",
        help="Ruta o nom del fitxer HTML de sortida."
    )
    parser.add_argument(
        "--tots",
        action="store_true",
        help="Compila totes les assignatures de tots els cursos (comportament per defecte)."
    )
    parser.add_argument(
        "-e", "--estil", "--style",
        dest="estil",
        default="defecte",
        metavar="NOM",
        help="Estil visual del llibre: 'defecte' o un dels fitxers de scripts/estils/ "
             f"({', '.join(estils_disponibles()) or 'cap'}), o la ruta a un .css propi. "
             "Amb un estil no per defecte, el nom del fitxer de sortida porta el sufix _<estil>."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="No genera cap llibre: revisa enllaços trencats o ambigus, seccions inexistents, "
             "fórmules incorrectes i assignatures sense semestre. Respecta els filtres -c/-s/-a."
    )
    parser.add_argument(
        "--formules",
        choices=["auto", "node", "navegador"],
        default="auto",
        help="Com es renderitzen les fórmules. 'node': amb KaTeX en generar el llibre (funciona sense "
             "connexió i detecta errors; cal Node.js). 'navegador': KaTeX des d'internet en obrir l'HTML. "
             "'auto' (per defecte): 'node' si està disponible, si no 'navegador'."
    )
    parser.add_argument(
        "--diagrames",
        choices=["auto", "latex", "navegador"],
        default="auto",
        help="Com es renderitzen els blocs ```tikz. 'latex': es compilen a SVG amb latex + dvisvgm "
             "(idèntics a LaTeX, també al PDF, sense connexió; detecta errors). 'navegador': TikZJax des "
             "d'internet en obrir l'HTML (alguns símbols, com la fletxa de \\vec, surten desplaçats). "
             "'auto' (per defecte): 'latex' si està instal·lat, si no 'navegador'."
    )

    args = parser.parse_args()

    if not APUNTS_DIR.exists():
        print(f"Error: No s'ha trobat el directori d'apunts a: {APUNTS_DIR}")
        return 1

    estil_css = resoldre_estil(args.estil)

    # 1. Descoberta dinàmica d'assignatures i temes segons filtres
    subjects_data = descobrir_estructura_apunts(filtre_curs=args.curs, filtre_assignatura=args.assignatura,
                                                filtre_semestre=args.semestre)
    if not subjects_data:
        msg = "Error: No s'han trobat assignatures amb fitxers .md per als filtres indicats."
        if args.curs:
            msg += f" [Curs: '{args.curs}']"
        if args.semestre:
            msg += f" [Semestre: {args.semestre}]"
        if args.assignatura:
            msg += f" [Assignatura: '{args.assignatura}']"
        print(msg)
        return 1

    # 2. Registre de TOTES les notes del repositori (els enllaços es resolen encara que el llibre
    #    sigui parcial) i preparació (parseig) de les que formen part d'aquest llibre
    tots = descobrir_estructura_apunts()
    notes, per_path = [], {}
    for s in tots:
        subj_slug = slugify(s["dir_name"])
        for k, n in enumerate(s["notes"], 1):
            m_num = re.match(r"^(\d+)", n.stem)
            cid = f"cap-{subj_slug}-{int(m_num.group(1)) if m_num else k:02d}"
            nota = Nota(n, cid, (s["curs_code"], s["dir_name"]))
            notes.append(nota)
            per_path[n] = nota

    seleccio = [(s, [per_path[n] for n in s["notes"]]) for s in subjects_data]
    for _, ns in seleccio:
        for nota in ns:
            nota.preparar()
    incloses = {n.cid for _, ns in seleccio for n in ns}
    registre = RegistreEnllacos(notes, incloses, list(BASE_DIR.rglob("*.md")))
    for nota in notes:                          # ancoratges de les notes no incloses (per a --check)
        if nota.tokens is None and args.check:
            nota.preparar()

    # 3. Motor de fórmules
    katex = None
    if args.formules in ("auto", "node") or args.check:
        katex = preparar_katex()
        if katex is None and args.formules == "node":
            print("Error: --formules node requereix Node.js (https://nodejs.org) i npm.")
            return 1
    formules = Formules() if katex else None
    tikz_latex = args.diagrames != "navegador" and bool(shutil.which("latex") and shutil.which("dvisvgm"))
    if args.diagrames == "latex" and not tikz_latex:
        print("Error: --diagrames latex requereix 'latex' i 'dvisvgm' (TeX Live amb el paquet pgf/TikZ).")
        return 1
    problemes = set()
    env = {"registre": registre, "formules": formules, "problemes": problemes, "tikz_latex": tikz_latex}

    # 4. Renderització dels temes
    parts, total_temes = [], 0
    for s, ns in seleccio:
        chapters = [nota.renderitzar(env) for nota in ns]
        total_temes += len(chapters)
        parts.append({
            "curs_code": s.get("curs_code", ""),
            "curs_title": s.get("curs_title", ""),
            "semestre": s.get("semestre"),
            "title": s["title"],
            "dir_name": s["dir_name"],
            "desc": s["desc"],
            "chapters": chapters
        })

    # 5. Fórmules amb KaTeX (en bloc: una sola crida a Node per a tot el llibre)
    html_formules, errors_formules = None, {}
    if formules is not None and formules.llista:
        try:
            html_formules, errors_formules = renderitzar_formules(formules, katex)
        except (RuntimeError, OSError, ValueError) as e:
            print(f"Avís: KaTeX ha fallat ({e}); es renderitzarà al navegador.")
            katex = formules = html_formules = None
    for idx, msg in errors_formules.items():
        tex = formules.llista[idx][0]
        for path in formules.origens[idx]:
            problemes.add(("error", localitzar(path, tex), f"fórmula incorrecta: {msg}"))

    # 6. Altres comprovacions per a --check
    if args.check:
        for s in tots:
            if s["semestre"] is None and any(per_path[n].cid in incloses for n in s["notes"]):
                problemes.add(("avis", f"Apunts/{s['curs_code']}", f"l'assignatura '{s['dir_name']}' no "
                               f"apareix sota cap capçalera '## Nr Semestre' de l'índex del curs"))
        for idx_file in sorted(APUNTS_DIR.rglob("Índex*.md")) + [INDEX_MASTER]:
            if not idx_file.exists():
                continue
            for m in RE_WIKILINK.finditer(idx_file.read_text(encoding="utf-8")):
                _, problema = registre.resoldre(m.group(1).strip())
                if problema:
                    problemes.add((problema[0], localitzar(idx_file, m.group(0)), problema[1]))
        if katex is None:
            problemes.add(("avis", "-", "no s'han comprovat les fórmules: cal Node.js i npm"))
        return informe_check(problemes, total_temes)

    # 7. Generació de l'HTML complet
    if args.output:
        out_path = Path(args.output).resolve()
    elif args.assignatura and len(subjects_data) == 1:
        out_path = BASE_DIR / f"Llibre_{slugify(subjects_data[0]['dir_name'])}.html"
    elif args.semestre:
        out_path = BASE_DIR / f"Llibre_semestre-{args.semestre}.html"
    elif args.curs:
        out_path = BASE_DIR / f"Llibre_{slugify(subjects_data[0]['curs_code'])}.html"
    else:
        out_path = DEFAULT_OUTPUT_FILE
    if estil_css and not args.output:
        out_path = out_path.with_name(f"{out_path.stem}_{slugify(estil_css.stem)}{out_path.suffix}")

    if args.assignatura and len(subjects_data) == 1:
        titol = f"{subjects_data[0]['title']}"
        subtitol = f"Apunts Teòrics i Demostracions · {subjects_data[0]['curs_title']}"
    elif args.semestre:
        sem_local = 2 - args.semestre % 2
        titol = f"Compendi del {ordinal_ca(sem_local)} Semestre de {subjects_data[0]['curs_title']}"
        mat_names = " · ".join([s["title"] for s in subjects_data])
        subtitol = mat_names if len(mat_names) < 120 else f"Semestre {args.semestre} del Grau"
    elif args.curs:
        titol = f"Compendi de {subjects_data[0]['curs_title']}"
        mat_names = " · ".join([s["title"] for s in subjects_data])
        subtitol = mat_names if len(mat_names) < 120 else "Apunts Teòrics, Teoremes i Demostracions"
    else:
        titol = "Compendi General de Matemàtiques"
        subtitol = "Apunts Teòrics, Teoremes i Demostracions"

    print(f"Compilant llibre: '{titol}'...")
    html = generar_html(parts, titol_llibre=titol, subtitol=subtitol, env=env,
                        katex_css=css_katex_inline(katex[1]) if html_formules is not None else None,
                        estil_css=estil_css)
    if html_formules is not None:
        html = re.sub("\uE000(\\d+)\uE001", lambda m: html_formules[int(m.group(1))], html)
    elif formules is not None:              # KaTeX no disponible a última hora: tornar als delimitadors
        html = re.sub("\uE000(\\d+)\uE001", lambda m: (lambda t, d: f"$${_escapar_tex(t)}$$" if d
                      else f"${_escapar_tex(t)}$")(*formules.llista[int(m.group(1))]), html)

    out_path.write_text(html, encoding="utf-8")

    mode = "renderitzades amb KaTeX (funciona sense connexió)" if html_formules is not None else \
           "es renderitzaran al navegador (cal connexió a internet)"
    print(f"Llibre generat correctament ({total_temes} temes de {len(parts)} assignatures inclosos) a:")
    print(f"   {out_path.resolve()}")
    print(f"   Fórmules: {mode}.")
    print(f"   Estil: {estil_css.stem if estil_css else 'defecte'}.")
    errors = [p for p in problemes if p[0] == "error"]
    if errors:
        print(f"\nAtenció: {len(errors)} problema(es) detectat(s). Executa amb --check per veure'ls tots:")
        for _, loc, msg in sorted(errors)[:5]:
            print(f"   {loc}: {msg}")
    print("\nPer obtenir el PDF:")
    print("   Obre el fitxer al navegador i prem el botó 'Desar en PDF' (o Ctrl + P).")
    return 0


def informe_check(problemes: set, total_temes: int) -> int:
    """Mostra l'informe de --check. Retorna 1 si hi ha errors (útil per a CI), 0 altrament."""
    errors = sorted(p for p in problemes if p[0] == "error")
    avisos = sorted(p for p in problemes if p[0] == "avis")
    print(f"Revisió de {total_temes} temes:\n")
    for titol, llista in (("ERRORS", errors), ("AVISOS", avisos)):
        if llista:
            print(f"{titol} ({len(llista)}):")
            for _, loc, msg in llista:
                print(f"   {loc}: {msg}")
            print()
    if not problemes:
        print("Tot correcte: cap problema detectat.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
