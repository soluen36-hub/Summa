"""Coleções: agrupam livros de uma saga ou os volumes de um arco (sem Qt, testável).

Uma coleção é {"id", "name", "books": [caminhos]}. Um livro pertence a, no máximo, uma coleção;
os livros agrupados saem da estante solta e aparecem dentro da coleção. Tudo que vem do disco
passa por `normalize`, e as funções de edição devolvem uma lista nova (não mexem na original).
"""
from __future__ import annotations

import json
import re
import uuid

from .i18n import tr, trn

MAX_NAME = 60
MAX_COLLECTIONS = 200


def clean_name(text) -> str:
    """Nome sem espaços sobrando e com no máximo MAX_NAME letras; '' se não sobrou nada."""
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text).strip()[:MAX_NAME].strip()


def natural_key(text: str):
    """Ordem humana: 'Vol 2' vem antes de 'Vol 10'."""
    return [int(p) if p.isdigit() else p.casefold() for p in re.split(r"(\d+)", text)]


def normalize(raw) -> list[dict]:
    """Lista válida a partir de qualquer coisa lida do disco (texto JSON, lista ou lixo)."""
    if isinstance(raw, (str, bytes)):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    if not isinstance(raw, list):
        return []
    out, used_ids, used_books = [], set(), set()
    for item in raw[:MAX_COLLECTIONS]:
        if not isinstance(item, dict):
            continue
        name = clean_name(item.get("name"))
        if not name:
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or not cid or cid in used_ids:
            cid = uuid.uuid4().hex[:12]
        books = []
        for path in item.get("books") if isinstance(item.get("books"), list) else []:
            if isinstance(path, str) and path and path not in used_books:
                used_books.add(path)
                books.append(path)
        used_ids.add(cid)
        out.append({"id": cid, "name": name, "books": books})
    return out


def dumps(cols: list[dict]) -> str:
    return json.dumps(cols, ensure_ascii=False)


def find(cols: list[dict], cid) -> dict | None:
    return next((c for c in cols if c["id"] == cid), None)


def collection_of(cols: list[dict], path: str) -> dict | None:
    return next((c for c in cols if path in c["books"]), None)


def unique_name(cols: list[dict], name: str, ignore_id=None) -> str:
    """Se já existe uma coleção com esse nome, acrescenta ' (2)', ' (3)'…"""
    taken = {c["name"].casefold() for c in cols if c["id"] != ignore_id}
    base, n, candidate = clean_name(name), 2, clean_name(name)
    while candidate.casefold() in taken:
        suffix = f" ({n})"
        candidate = base[:MAX_NAME - len(suffix)].rstrip() + suffix
        n += 1
    return candidate


def _without(cols: list[dict], paths) -> list[dict]:
    drop = set(paths)
    return [{**c, "books": [p for p in c["books"] if p not in drop]} for c in cols]


def create(cols: list[dict], name, paths=()) -> tuple[list[dict], str]:
    """Nova coleção com `paths` (que saem de qualquer outra). Nome vazio dá ValueError."""
    name = clean_name(name)
    if not name:
        raise ValueError("A coleção precisa de um nome.")
    if len(cols) >= MAX_COLLECTIONS:
        raise ValueError("Limite de coleções atingido.")
    cid = uuid.uuid4().hex[:12]
    paths = list(dict.fromkeys(paths))
    new = _without(cols, paths)
    new.append({"id": cid, "name": unique_name(cols, name), "books": paths})
    return new, cid


def update(cols: list[dict], cid, name=None, paths=None) -> list[dict]:
    """Renomeia e/ou troca a lista de livros de uma coleção existente."""
    target = find(cols, cid)
    if target is None:
        return cols
    new_paths = list(dict.fromkeys(paths)) if paths is not None else None
    new = _without(cols, new_paths) if new_paths is not None else [dict(c) for c in cols]
    for c in new:
        if c["id"] == cid:
            if name is not None:
                clean = clean_name(name)
                if not clean:
                    raise ValueError("A coleção precisa de um nome.")
                c["name"] = unique_name(cols, clean, ignore_id=cid)
            if new_paths is not None:
                c["books"] = new_paths
    return new


def add_book(cols: list[dict], cid, path: str) -> list[dict]:
    target = find(cols, cid)
    if target is None:
        return cols
    return update(cols, cid, paths=target["books"] + [path])


def remove_book(cols: list[dict], path: str) -> list[dict]:
    """Tira o livro da coleção (ele volta para a estante solta)."""
    return _without(cols, [path])


def delete(cols: list[dict], cid) -> list[dict]:
    """Apaga a coleção; os livros continuam na biblioteca."""
    return [c for c in cols if c["id"] != cid]


def members(col: dict, library: dict) -> list[str]:
    """Livros da coleção que ainda existem na biblioteca, em ordem natural de título."""
    paths = [p for p in col["books"] if p in library]
    return sorted(paths, key=lambda p: natural_key(str(library[p].get("title", p))))


def loose(paths, cols: list[dict]) -> list[str]:
    """Livros que não estão em nenhuma coleção, mantendo a ordem recebida."""
    grouped = {p for c in cols for p in c["books"]}
    return [p for p in paths if p not in grouped]


def progress(col: dict, library: dict) -> float:
    """Média do progresso dos livros da coleção (0 a 1)."""
    paths = members(col, library)
    if not paths:
        return 0.0
    return sum(min(1.0, max(0.0, float(library[p].get("progress", 0.0)))) for p in paths) / len(paths)


def read_text(fraction: float) -> str:
    """'Lido 100%' (o texto do cartão da coleção)."""
    return tr("lib.read", pct=round(max(0.0, min(1.0, fraction)) * 100))


def volumes_text(n: int) -> str:
    return tr("lib.volumes_empty") if n == 0 else trn("lib.volumes", n)
