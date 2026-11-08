"""Idiomas da interface (sem Qt: testável e seguro para usar em qualquer thread).

Cada idioma é um arquivo JSON em `leitor/locales/<código>.json` com o mesmo conjunto de chaves
(`"settings.title": "Configurações"`). O português (`pt.json`) é a referência: se uma chave faltar em
outro idioma, aparece o texto em inglês e, por último, o português, nunca uma tela quebrada.

Para acrescentar um idioma: copie `en.json` para `<código>.json`, traduza os valores (mantendo as
chaves e os `{marcadores}`) e preencha `_name` (nome do idioma escrito nele mesmo) e `_english`.
Ele aparece sozinho na aba Idioma; os testes conferem se nenhuma chave ou marcador foi perdido.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

log = logging.getLogger(__name__)

LOCALES_DIR = Path(__file__).with_name("locales")
SOURCE = "pt"          # idioma em que o programa foi escrito: última rede de segurança
FALLBACK = "en"        # se faltar uma chave no idioma escolhido
ORDER = ("pt", "en", "ja", "de", "es", "fr", "it", "ko", "zh")   # ordem na aba Idioma; outros vêm depois

_PLACEHOLDER = re.compile(r"\{(\w*)\}")
_tables: dict[str, dict[str, str]] = {}
_current = SOURCE


def _read(code: str) -> dict[str, str]:
    path = LOCALES_DIR / f"{code}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.warning("Não foi possível ler o idioma %s: %s", code, exc)
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def table(code: str) -> dict[str, str]:
    """Dicionário de textos de um idioma (carregado uma vez)."""
    if code not in _tables:
        _tables[code] = _read(code)
    return _tables[code]


def codes() -> list[str]:
    """Códigos dos idiomas disponíveis (arquivos em locales/), na ordem de ORDER."""
    try:
        found = sorted(p.stem for p in LOCALES_DIR.glob("*.json"))
    except OSError:
        found = []
    known = [c for c in ORDER if c in found]
    return known + [c for c in found if c not in ORDER]


def languages() -> list[tuple[str, str, str]]:
    """[(código, nome nativo, nome em inglês)] para a aba Idioma."""
    out = []
    for code in codes():
        t = table(code)
        out.append((code, t.get("_name", code), t.get("_english", code)))
    return out


def normalize(code) -> str:
    """Código válido ('' se não houver um idioma com esse código)."""
    code = str(code or "").strip()
    return code if code in codes() else ""


def detect(locale_name: str) -> str:
    """Idioma do sistema ('pt_BR', 'ja-JP', 'zh_CN'...) entre os disponíveis; inglês se não houver."""
    base = re.split(r"[_\-.@]", str(locale_name or "").strip().lower())[0]
    if base in ("nb", "nn"):
        base = "no"
    return base if base in codes() else FALLBACK


def set_language(code: str) -> str:
    """Troca o idioma ativo. Código desconhecido mantém o português. Devolve o código em uso."""
    global _current
    _current = normalize(code) or SOURCE
    return _current


def current() -> str:
    return _current


def plural_form(code: str, n: int) -> str:
    """'one' ou 'other' (basta para o que o Summa mostra)."""
    if code in ("ja", "ko", "zh"):
        return "other"
    if code in ("pt", "fr"):
        return "one" if n in (0, 1) else "other"
    return "one" if n == 1 else "other"


def _lookup(key: str) -> str:
    for code in (_current, FALLBACK, SOURCE):
        text = table(code).get(key)
        if text is not None:
            return text
    return key


def _fill(text: str, values: dict) -> str:
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError):
        return text   # marcador errado numa tradução não pode derrubar a tela


def tr(key: str, **values) -> str:
    """Texto da interface no idioma ativo. `values` preenchem os {marcadores}."""
    return _fill(_lookup(key), values)


def trn(key: str, n: int, **values) -> str:
    """Texto com singular/plural: usa `key.one` ou `key.other` conforme o idioma e o número."""
    form = plural_form(_current, int(n))
    text = _lookup(f"{key}.{form}")
    if text == f"{key}.{form}":
        text = _lookup(f"{key}.other")
    return _fill(text, dict(values, n=n))


def placeholders(text: str) -> set[str]:
    return set(_PLACEHOLDER.findall(text))
