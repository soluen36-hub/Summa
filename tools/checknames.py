"""Verificador simples de nomes indefinidos e imports sem uso (substitui o pyflakes offline)."""
import ast, builtins, sys
from pathlib import Path

bad = 0
for f in sorted(Path("leitor").glob("*.py")) + [Path("run.pyw")]:
    tree = ast.parse(f.read_text(encoding="utf-8"))
    defined, imported, used = set(dir(builtins)) | {"__file__", "__name__"}, {}, set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                nm = (a.asname or a.name).split(".")[0]
                defined.add(nm); imported[nm] = n.lineno
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            defined.add(n.name)
            if not isinstance(n, ast.ClassDef):
                a = n.args
                for x in a.args + a.kwonlyargs + a.posonlyargs + [a.vararg, a.kwarg]:
                    if x: defined.add(x.arg)
        elif isinstance(n, ast.Lambda):
            a = n.args
            for x in a.args + a.kwonlyargs + [a.vararg, a.kwarg]:
                if x: defined.add(x.arg)
        elif isinstance(n, ast.Name):
            (defined if isinstance(n.ctx, (ast.Store, ast.Del)) else used).add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            defined.add(n.name)
    for nm in sorted(used - defined):
        print(f"{f}: NOME INDEFINIDO: {nm}"); bad += 1
    if f.name != "__init__.py":
        for nm, ln in imported.items():
            if nm not in used and nm != "annotations":
                print(f"{f}:{ln}: import sem uso: {nm}"); bad += 1
print("sem problemas" if not bad else f"{bad} problema(s)")
