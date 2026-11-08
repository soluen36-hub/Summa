"""Pesquisa na biblioteca (sem Qt, testável): ignora maiúsculas e acentos; todas as palavras digitadas precisam aparecer."""
from __future__ import annotations

import unicodedata
from pathlib import Path


def fold(text) -> str:
    """Texto sem acentos, em minúsculas e com espaços simples ('Ação  Direta' -> 'acao direta')."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(plain.casefold().split())


def terms(query) -> list[str]:
    """Palavras da pesquisa (lista vazia = sem pesquisa)."""
    return fold(query).split()


def matches(query, *texts) -> bool:
    """True se todas as palavras da pesquisa aparecem em algum dos textos. Pesquisa vazia combina com tudo."""
    words = terms(query)
    if not words:
        return True
    haystack = fold(" ".join(str(t or "") for t in texts))
    return all(word in haystack for word in words)


def filter_library(present: dict, query) -> dict:
    """Livros da biblioteca {caminho: dados} cujo título ou nome de arquivo combina com a pesquisa (ordem mantida)."""
    if not terms(query):
        return dict(present)
    return {path: entry for path, entry in present.items()
            if matches(query, (entry or {}).get("title", ""), Path(path).stem)}
