"""Documentos e páginas: DOCX, DOC, PPTX, PPT, HTML e CHM (sem Qt).

- DOCX e PPTX: python-docx e python-pptx (títulos, listas, tabelas, negrito/itálico e as imagens).
- DOC e PPT (formatos antigos): convertidos para DOCX/PPTX pelo LibreOffice, se estiver instalado
  (DOC também tenta antiword ou catdoc).
- HTML: limpo para leitura (sem scripts, estilos nem imagens da internet; imagens locais continuam).
- CHM (ajuda do Windows): aberto por 7-Zip ou extract_chmLib, na ordem do sumário do próprio arquivo.
As imagens vão para uma pasta temporária (`LoadResult.tmpdir`), apagada ao fechar o livro.
"""
from __future__ import annotations

import html as htmllib
import io
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import toolrun
from .i18n import tr
from .loadbase import _INLINE_ATTRS, _TAG, LoadResult, _decode_text, _natural_key, _text_to_html

MAX_IMAGES = 150           # por documento
MAX_IMAGE_WIDTH = 560      # largura mostrada (px)
MAX_STORED_SIDE = 1600     # imagens maiores são reduzidas ao guardar
MAX_CHM_PAGES = 3000
CONVERT_TIMEOUT = 240


def _visible(markup: str) -> bool:
    return bool(re.sub(r"<[^>]+>|&\w+;|&#\d+;|\s", "", markup))


_JUNK_TITLE = re.compile(
    r"^(?:word document|document\d*|documento\d*|untitled\d*|presentation\d*|powerpoint presentation|"
    r"apresenta[cç][aã]o\d*|microsoft (?:word|powerpoint)\b.*|sem t[ií]tulo\d*)$", re.I)


def useful_title(title: str | None, fallback: str) -> str:
    """Título gravado no arquivo, a menos que seja um nome genérico do programa ("Word Document"...)."""
    title = " ".join((title or "").split())
    return fallback if not title or _JUNK_TITLE.match(title) else title


def _text_or_image(markup: str) -> bool:
    return _visible(markup) or "<img" in markup


def _img_tag(path: Path, width: int) -> str:
    return f'<p align="center"><img src="{path.as_uri()}" width="{min(width, MAX_IMAGE_WIDTH)}"></p>'


class _Images:
    """Guarda as imagens de um documento numa pasta temporária (criada só se houver imagem)."""

    def __init__(self) -> None:
        self.dir: Path | None = None
        self.count = 0

    def add(self, blob: bytes) -> str:
        if self.count >= MAX_IMAGES or not blob:
            return ""
        try:
            from PIL import Image
            with Image.open(io.BytesIO(blob)) as im:
                im.load()
                im.thumbnail((MAX_STORED_SIDE, MAX_STORED_SIDE))
                width = im.size[0]
                alpha = im.mode in ("RGBA", "LA", "P") and ("A" in im.getbands() or "transparency" in im.info)
                if self.dir is None:
                    self.dir = Path(tempfile.mkdtemp(prefix="leitor_"))
                dest = self.dir / f"img{self.count:04d}.{'png' if alpha else 'jpg'}"
                if alpha:
                    im.convert("RGBA").save(dest, "PNG")
                else:
                    im.convert("RGB").save(dest, "JPEG", quality=85)
        except Exception:  # noqa: BLE001  (imagem que o Pillow não lê: EMF, WMF... é ignorada)
            return ""
        self.count += 1
        return _img_tag(dest, width)

    @property
    def tmpdir(self) -> str:
        return str(self.dir) if self.dir else ""

    def discard(self) -> None:
        if self.dir:
            shutil.rmtree(self.dir, ignore_errors=True)


# --------------------------------------------------------------------------
# DOCX
# --------------------------------------------------------------------------
def _run_html(run, doc, images: _Images) -> str:
    xml = run._r
    out = []
    if xml.xpath('.//w:br[@w:type="page"]'):
        out.append("<hr>")
    text = htmllib.escape(run.text.replace("\r", "")).replace("\n", "<br>").replace("\t", "&nbsp;" * 4)
    if text:
        if run.font.superscript:
            text = f"<sup>{text}</sup>"
        elif run.font.subscript:
            text = f"<sub>{text}</sub>"
        if run.font.strike:
            text = f"<s>{text}</s>"
        if run.underline:
            text = f"<u>{text}</u>"
        if run.italic:
            text = f"<i>{text}</i>"
        if run.bold:
            text = f"<b>{text}</b>"
        out.append(text)
    for rid in xml.xpath(".//a:blip/@r:embed"):
        try:
            out.append(images.add(doc.part.related_parts[rid].blob))
        except KeyError:
            pass
    return "".join(out)


def _inner_runs(paragraph):
    try:
        for item in paragraph.iter_inner_content():
            runs = getattr(item, "runs", None)
            yield from (runs if runs is not None else [item])
    except AttributeError:                       # python-docx antigo
        yield from paragraph.runs


def _style_name(paragraph) -> str:
    try:
        return paragraph.style.name or ""
    except Exception:  # noqa: BLE001
        return ""


def _is_centered(paragraph) -> bool:
    try:
        return paragraph.alignment is not None and int(paragraph.alignment) == 1      # 1 = centralizado
    except ValueError:      # valores novos do Word/LibreOffice ("start", "end") que o python-docx não conhece
        jc = paragraph._p.xpath("./w:pPr/w:jc/@w:val")
        return bool(jc) and jc[0] == "center"


def _docx_table(table) -> str:
    rows = []
    for row in table.rows:
        cells, seen = [], set()
        for cell in row.cells:
            if id(cell._tc) in seen:             # célula mesclada aparece várias vezes
                continue
            seen.add(id(cell._tc))
            text = "<br>".join(htmllib.escape(p.text) for p in cell.paragraphs if p.text.strip())
            cells.append(f"<td>{text}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")
    return f'<table border="1" cellspacing="0" cellpadding="4">{"".join(rows)}</table>'


def load_docx(path: Path, should_stop=lambda: False) -> LoadResult:
    try:
        import docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError as exc:
        raise ValueError(tr("err.docx_missing_lib")) from exc
    try:
        document = docx.Document(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(tr("err.docx_invalid")) from exc

    images = _Images()
    out: list[str] = []
    open_list = ""                                # "ul", "ol" ou "" (nenhuma lista aberta)
    try:
        for child in document.element.body.iterchildren():
            if should_stop():
                raise InterruptedError
            kind = child.tag.rsplit("}", 1)[-1]
            if kind == "tbl":
                if open_list:
                    out.append(f"</{open_list}>")
                    open_list = ""
                out.append(_docx_table(Table(child, document)))
                continue
            if kind != "p":
                continue
            para = Paragraph(child, document)
            inner = "".join(_run_html(r, document, images) for r in _inner_runs(para))
            if not _text_or_image(inner):
                continue
            style = _style_name(para)
            pr = child.pPr
            in_list = (pr is not None and pr.numPr is not None) or style.startswith("List")
            if in_list and not style.startswith(("Heading", "Title")):
                want = "ol" if "Number" in style else "ul"
                if open_list != want:
                    if open_list:
                        out.append(f"</{open_list}>")
                    out.append(f"<{want}>")
                    open_list = want
                level = pr.numPr.ilvl.val if pr is not None and pr.numPr is not None and pr.numPr.ilvl is not None else 0
                out.append(f"<li>{'&nbsp;' * 4 * int(level or 0)}{inner}</li>")
                continue
            if open_list:
                out.append(f"</{open_list}>")
                open_list = ""
            heading = re.match(r"Heading\s*(\d)", style)
            if style == "Title":
                out.append(f"<h1>{inner}</h1>")
            elif heading:
                out.append(f"<h{min(int(heading.group(1)) + 1, 6)}>{inner}</h{min(int(heading.group(1)) + 1, 6)}>")
            elif style == "Subtitle":
                out.append(f'<p align="center"><i>{inner}</i></p>')
            elif _is_centered(para):
                out.append(f'<p align="center">{inner}</p>')
            else:
                out.append(f"<p>{inner}</p>")
        if open_list:
            out.append(f"</{open_list}>")
        markup = "".join(out)
        if not _text_or_image(markup):
            raise ValueError(tr("err.docx_empty"))
        title = useful_title(document.core_properties.title, path.stem)
    except BaseException:
        images.discard()
        raise
    return LoadResult("text", title, html=markup, tmpdir=images.tmpdir)


# --------------------------------------------------------------------------
# PPTX
# --------------------------------------------------------------------------
def _pptx_shapes(shapes):
    """Formas na ordem de leitura; grupos são abertos."""
    for shape in shapes:
        if getattr(shape, "shape_type", None) == 6 and hasattr(shape, "shapes"):    # 6 = grupo
            yield from _pptx_shapes(shape.shapes)
        else:
            yield shape


def _pptx_slide(slide, images: _Images) -> str:
    from pptx.enum.shapes import PP_PLACEHOLDER

    titles, body = [], []
    ordered = list(_pptx_shapes(slide.shapes))
    ordered.sort(key=lambda s: 0 if s.is_placeholder and s.placeholder_format.type in
                 (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE) else 1)     # estável: título primeiro
    for shape in ordered:
        if shape.has_text_frame:
            kind = shape.placeholder_format.type if shape.is_placeholder else None
            paragraphs = [(p.level, htmllib.escape("".join(r.text for r in p.runs) or p.text).strip())
                          for p in shape.text_frame.paragraphs]
            paragraphs = [(lv, t) for lv, t in paragraphs if t]
            if not paragraphs:
                continue
            if kind in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                titles.append("<br>".join(t for _lv, t in paragraphs))
            elif kind in (PP_PLACEHOLDER.BODY, PP_PLACEHOLDER.OBJECT):
                items = "".join(f"<li>{'&nbsp;' * 4 * lv}{t}</li>" for lv, t in paragraphs)
                body.append(f"<ul>{items}</ul>")
            elif kind == PP_PLACEHOLDER.SUBTITLE:
                body.append("".join(f"<p><i>{t}</i></p>" for _lv, t in paragraphs))
            else:
                body.append("".join(f"<p>{t}</p>" for _lv, t in paragraphs))
        elif getattr(shape, "has_table", False) and shape.has_table:
            rows = []
            for row in shape.table.rows:
                cells = "".join(f"<td>{htmllib.escape(c.text)}</td>" for c in row.cells)
                rows.append(f"<tr>{cells}</tr>")
            body.append(f'<table border="1" cellspacing="0" cellpadding="4">{"".join(rows)}</table>')
        elif hasattr(shape, "image"):
            try:
                body.append(images.add(shape.image.blob))
            except Exception:  # noqa: BLE001
                pass
    parts = [f"<h2>{t}</h2>" for t in titles] + body
    notes = ""
    if slide.has_notes_slide:
        text = (slide.notes_slide.notes_text_frame.text or "").strip() if slide.notes_slide.notes_text_frame else ""
        if text:
            notes = (f"<blockquote><i>{htmllib.escape(tr('slide.notes'))}: "
                     f"{htmllib.escape(text).replace(chr(10), '<br>')}</i></blockquote>")
    return "".join(parts) + notes


def load_pptx(path: Path, should_stop=lambda: False) -> LoadResult:
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise ValueError(tr("err.pptx_missing_lib")) from exc
    try:
        prs = Presentation(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(tr("err.pptx_invalid")) from exc

    images = _Images()
    word = htmllib.escape(tr("slide.marker"))
    parts, total, anything = [], 0, False
    try:
        for i, slide in enumerate(prs.slides, start=1):
            if should_stop():
                raise InterruptedError
            total = i
            content = _pptx_slide(slide, images)
            anything = anything or _text_or_image(content)
            parts.append(f'<p align="center"><small>— {word} {i} —</small></p>{content}')
        if not anything:
            raise ValueError(tr("err.pptx_empty"))
        title = useful_title(prs.core_properties.title, path.stem)
    except BaseException:
        images.discard()
        raise
    return LoadResult("text", title, html="<hr>".join(parts), pdf_pages=total, tmpdir=images.tmpdir)


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------
_CHARSET = re.compile(rb"""(?:charset|encoding)\s*=\s*["']?\s*([A-Za-z0-9_\-:.]+)""", re.I)
_DROP_BLOCKS = re.compile(
    r"<(script|style|svg|iframe|object|embed|form|noscript|template|head|title|canvas|video|audio|select|button)\b.*?</\1\s*>",
    re.S | re.I)
_DROP_VOID = re.compile(r"<(?:link|meta|base|input|source|track|param)\b[^>]*>", re.I)
_EVENT_ATTRS = re.compile(r"""\s(?:on\w+|target|rel|align|valign|border|cellspacing|cellpadding)\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", re.I)
_IMG = re.compile(r"<img\b([^>]*)>", re.I)
_SRC = re.compile(r"""\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)


def decode_web_bytes(raw: bytes) -> str:
    """Texto de um HTML: BOM, depois `charset=`/`encoding=` declarado, depois UTF-8 e Windows-1252."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", "replace")
    m = _CHARSET.search(raw[:4096])
    if m:
        try:
            return raw.decode(m.group(1).decode("ascii", "ignore"), "replace")
        except LookupError:
            pass
    return _decode_text(raw)


def _local_image(src: str, base_dir: Path | None, root: Path | None) -> Path | None:
    """Arquivo de imagem local indicado por `src`, só se estiver dentro de `root`; senão None (sem rede)."""
    if base_dir is None or root is None or not src or src.startswith(("data:", "//")):
        return None
    parsed = urlparse(src)
    if parsed.scheme not in ("", "file"):
        return None
    rel = unquote(parsed.path)
    try:
        cand = (base_dir / rel.lstrip("/") if parsed.scheme == "" else Path(rel)).resolve()
        root_r = root.resolve()
        if cand.is_file() and (cand == root_r or root_r in cand.parents):
            return cand
    except (OSError, ValueError):
        pass
    return None


def _web_image(match, base_dir, root) -> str:
    m = _SRC.search(match.group(1))
    src = htmllib.unescape(next((g for g in m.groups() if g), "")) if m else ""
    path = _local_image(src, base_dir, root)
    if path is None:
        return ""
    try:
        from PIL import Image
        with Image.open(path) as im:
            width = im.size[0]
    except Exception:  # noqa: BLE001
        return ""
    return f'<img src="{path.as_uri()}" width="{min(width, MAX_IMAGE_WIDTH)}">'


def clean_web_html(content: str, base_dir: Path | None = None, root: Path | None = None) -> str:
    """HTML de página (ou de capítulo) pronto para o leitor."""
    content = re.sub(r"<!--.*?-->|<\?.*?\?>|<!DOCTYPE[^>]*>", "", content, flags=re.S | re.I)
    m = re.search(r"<body[^>]*>(.*)</body\s*>", content, re.S | re.I) or re.search(r"<body[^>]*>(.*)", content, re.S | re.I)
    body = m.group(1) if m else content
    body = re.sub(r"</?(?:html|body)\b[^>]*>", "", body, flags=re.I)
    body = _DROP_BLOCKS.sub("", body)
    body = _DROP_VOID.sub("", body)
    body = _IMG.sub(lambda mm: _web_image(mm, base_dir, root), body)

    def tidy(tag: re.Match) -> str:
        text = tag.group(0)
        if text.lower().startswith("<img"):
            return text
        text = _INLINE_ATTRS.sub("", text)
        text = _EVENT_ATTRS.sub("", text)
        return re.sub(r"""\shref\s*=\s*(?:"\s*javascript:[^"]*"|'\s*javascript:[^']*')""", "", text, flags=re.I)
    return _TAG.sub(tidy, body)


def _web_title(content: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title\s*>", content, re.S | re.I)
    return " ".join(htmllib.unescape(m.group(1)).split()) if m else ""


def load_html(path: Path, should_stop=lambda: False) -> LoadResult:
    content = decode_web_bytes(path.read_bytes())
    markup = clean_web_html(content, path.parent, path.parent)
    if not _text_or_image(markup):
        raise ValueError(tr("err.html_empty"))
    return LoadResult("text", _web_title(content) or path.stem, html=markup)


# --------------------------------------------------------------------------
# CHM
# --------------------------------------------------------------------------
_HTML_SUFFIXES = {".htm", ".html", ".xhtml"}
_TOC_LOCAL = re.compile(r"""<param\s+name\s*=\s*["']Local["']\s+value\s*=\s*["']([^"']+)["']""", re.I)


def extract_chm(path: Path, dest: Path, should_stop=lambda: False, runner=toolrun.run, finder=toolrun.find_tool) -> None:
    """Extrai o CHM para `dest` com o primeiro programa disponível; ValueError se não houver nenhum."""
    dest.mkdir(parents=True, exist_ok=True)
    attempts = []
    exe = finder("7z")
    if exe:
        attempts.append([exe, "x", "-y", f"-o{dest}", str(path)])
    exe = finder("extract_chmLib")
    if exe:
        attempts.append([exe, str(path), str(dest)])
    if not attempts:
        raise ValueError(tr("err.chm_no_tool"))
    for cmd in attempts:
        try:
            runner(cmd, timeout=CONVERT_TIMEOUT, should_stop=should_stop)
        except TimeoutError as exc:
            raise ValueError(tr("err.tool_timeout")) from exc
        if any(p.suffix.lower() in _HTML_SUFFIXES for p in dest.rglob("*")):
            return


def chm_order(root: Path, files: list[Path]) -> list[Path]:
    """Páginas na ordem do sumário (.hhc); as que não estão nele vêm depois, em ordem natural."""
    by_key = {p.relative_to(root).as_posix().lower(): p for p in files}
    ordered: list[Path] = []
    seen: set[Path] = set()
    for toc in sorted(root.rglob("*.hhc")):
        for local in _TOC_LOCAL.findall(decode_web_bytes(toc.read_bytes())):
            key = unquote(local.split("#")[0]).replace("\\", "/").lstrip("/").lower()
            page = by_key.get(key)
            if page is not None and page not in seen:
                seen.add(page)
                ordered.append(page)
    rest = sorted((p for p in files if p not in seen), key=lambda p: _natural_key(p.relative_to(root).as_posix()))
    return ordered + rest


def load_chm(path: Path, should_stop=lambda: False, extractor=extract_chm) -> LoadResult:
    tmp = Path(tempfile.mkdtemp(prefix="leitor_"))
    try:
        root = tmp / "chm"
        extractor(path, root, should_stop)
        files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in _HTML_SUFFIXES
                 and not any(part.startswith(("#", "$")) for part in p.relative_to(root).parts)]
        parts: list[str] = []
        title = ""
        for page in chm_order(root, files)[:MAX_CHM_PAGES]:
            if should_stop():
                raise InterruptedError
            content = decode_web_bytes(page.read_bytes())
            markup = clean_web_html(content, page.parent, root)
            if _text_or_image(markup):
                parts.append(markup)
                title = title or _web_title(content)
        if not parts:
            raise ValueError(tr("err.chm_empty"))
        for hhp in root.rglob("*.hhp"):
            m = re.search(r"^Title\s*=\s*(.+)$", decode_web_bytes(hhp.read_bytes()), re.M | re.I)
            if m:
                title = m.group(1).strip()
                break
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return LoadResult("text", title or path.stem, html="<hr>".join(parts), tmpdir=str(tmp))


# --------------------------------------------------------------------------
# DOC e PPT (formatos antigos)
# --------------------------------------------------------------------------
def convert_with_office(path: Path, target: str, outdir: Path, should_stop=lambda: False,
                        runner=toolrun.run, finder=toolrun.find_tool) -> Path:
    """Converte com o LibreOffice (sem janela) e devolve o arquivo novo."""
    exe = finder("soffice")
    if not exe:
        raise ValueError(tr("err.legacy_no_tool", ext=path.suffix.lower()))
    profile = outdir / "profile"        # perfil próprio: não conflita com um LibreOffice já aberto
    cmd = [exe, f"-env:UserInstallation={profile.as_uri()}", "--headless", "--norestore",
           "--convert-to", target, "--outdir", str(outdir), str(path)]
    try:
        proc = runner(cmd, timeout=CONVERT_TIMEOUT, should_stop=should_stop)
    except TimeoutError as exc:
        raise ValueError(tr("err.tool_timeout")) from exc
    out = outdir / f"{path.stem}.{target}"
    if not out.is_file():
        detail = (getattr(proc, "stderr", b"") or b"").decode("utf-8", "replace").strip().splitlines()
        raise ValueError(tr("err.convert_failed", err=detail[-1] if detail else path.name))
    return out


def _load_via_office(path: Path, target: str, loader, should_stop, runner, finder) -> LoadResult:
    tmp = Path(tempfile.mkdtemp(prefix="leitor_"))
    try:
        converted = convert_with_office(path, target, tmp, should_stop, runner, finder)
        result = loader(converted, should_stop)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return result


def load_doc(path: Path, should_stop=lambda: False, runner=toolrun.run, finder=toolrun.find_tool) -> LoadResult:
    if finder("soffice"):
        return _load_via_office(path, "docx", load_docx, should_stop, runner, finder)
    for tool, args in (("antiword", ["-m", "UTF-8.txt"]), ("catdoc", ["-d", "utf-8"])):
        exe = finder(tool)
        if exe:
            proc = runner([exe, *args, str(path)], timeout=60, should_stop=should_stop)
            text = proc.stdout.decode("utf-8", "replace")
            if proc.returncode == 0 and text.strip():
                return LoadResult("text", path.stem, html=_text_to_html(text))
    raise ValueError(tr("err.legacy_no_tool", ext=path.suffix.lower()))


def load_ppt(path: Path, should_stop=lambda: False, runner=toolrun.run, finder=toolrun.find_tool) -> LoadResult:
    return _load_via_office(path, "pptx", load_pptx, should_stop, runner, finder)
