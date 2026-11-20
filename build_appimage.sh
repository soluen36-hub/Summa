#!/usr/bin/env bash
# =============================================================================
#  Summa - gerar o Summa-<arquitetura>.AppImage (Linux). Um arquivo so, portatil.
#
#  Como funciona: o PyInstaller empacota o Summa com o Python e o PySide6; depois o
#  appimagetool junta tudo num unico .AppImage, com o icone assets/"Summa logo.png".
#  (linuxdeployqt serve para apps Qt em C++ e exige um Linux muito antigo; para um app
#  Python o PyInstaller + appimagetool e o caminho mais simples e estavel.)
#
#  Antes (uma vez):  ./instalador_linux_mac.sh      -> cria a .venv com as dependencias
#  Depois:           chmod +x build_appimage.sh   e   ./build_appimage.sh
#  Resultado:        dist/Summa-x86_64.AppImage   (ou aarch64, conforme o computador)
#
#  Dicas: gere num Linux MAIS ANTIGO possivel (ex.: Ubuntu 22.04): o AppImage roda em
#  distribuicoes iguais ou mais novas que a usada para gerar. Precisa de internet na
#  primeira vez (PyInstaller e appimagetool). Se aparecer erro de "xcb", instale
#  libxcb-cursor0 (Ubuntu/Debian) no computador onde for gerar.
# =============================================================================
set -eu
umask 022   # arquivos criados aqui nascem legiveis por todos (o AppImage roda com outros usuarios)
cd "$(dirname "$0")"

say()  { printf '[Summa] %s\n' "$*"; }
fail() { printf '\n[Summa] ERRO: %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Linux" ] || fail "o AppImage so pode ser gerado no Linux."
VPY=".venv/bin/python"
[ -x "$VPY" ] || fail "nao achei a pasta .venv. Rode primeiro: ./instalador_linux_mac.sh"

ARCH="$(uname -m)"
case "$ARCH" in x86_64|aarch64) ;; *) fail "arquitetura nao suportada: $ARCH (use x86_64 ou aarch64)." ;; esac
VERSION="$(sed -n 's/^__version__ *= *"\(.*\)"/\1/p' leitor/__init__.py | head -n 1)"
ICON_SRC="assets/Summa logo.png"
[ -f "$ICON_SRC" ] || fail "icone nao encontrado: $ICON_SRC"

WORK="build/appimage"
APPDIR="$WORK/Summa.AppDir"
OUT="dist/Summa-${ARCH}.AppImage"
TOOL_DIR="$WORK/tools"
TOOL="${APPIMAGETOOL:-$(command -v appimagetool 2>/dev/null || true)}"

say "Summa ${VERSION:-?} - gerando $OUT"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$TOOL_DIR" dist

# 1) programa + Python + PySide6 (pasta unica)
say "Instalando o PyInstaller no ambiente do Summa..."
"$VPY" -m pip install --disable-pip-version-check --upgrade pyinstaller >/dev/null \
    || fail "nao foi possivel instalar o PyInstaller. Confira a internet."
say "Empacotando o programa (pode levar alguns minutos)..."
"$VPY" -m PyInstaller --noconfirm --clean --onedir --name Summa \
    --distpath "$WORK/pyi-dist" --workpath "$WORK/pyi-work" --specpath "$WORK" \
    --add-data "$PWD/assets:assets" \
    --add-data "$PWD/leitor/locales:leitor/locales" \
    run.pyw >"$WORK/pyinstaller.log" 2>&1 \
    || { tail -n 25 "$WORK/pyinstaller.log" >&2; fail "o PyInstaller falhou (log completo em $WORK/pyinstaller.log)."; }
[ -x "$WORK/pyi-dist/Summa/Summa" ] || fail "o PyInstaller nao gerou o executavel esperado."
cp -a "$WORK/pyi-dist/Summa/." "$APPDIR/usr/bin/"

# 2) estrutura do AppDir: AppRun, .desktop e icone
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/Summa" "$@"
RUN
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/summa.desktop" <<'DESK'
[Desktop Entry]
Type=Application
Name=Summa
GenericName=Leitor de livros e HQs
Comment=Leitor de livros e quadrinhos
Exec=Summa %F
Icon=summa
Terminal=false
Categories=Office;Viewer;Literature;
MimeType=application/pdf;application/epub+zip;application/vnd.comicbook+zip;application/vnd.comicbook-rar;
DESK

cp "$ICON_SRC" "$APPDIR/summa.png"
mkdir -p "$APPDIR/usr/share/icons/hicolor/512x512/apps" "$APPDIR/usr/share/applications"
cp "$ICON_SRC" "$APPDIR/usr/share/icons/hicolor/512x512/apps/summa.png"
cp "$APPDIR/summa.desktop" "$APPDIR/usr/share/applications/summa.desktop"
ln -sf summa.png "$APPDIR/.DirIcon"

# permissoes: o appimagetool recusa AppDir com arquivos que outros usuarios nao conseguem ler
# (ex.: icone com modo 0600 vindo de um zip ou de uma pasta de Downloads)
chmod -R a+rX "$APPDIR"
chmod +x "$APPDIR/AppRun"
[ -x "$APPDIR/usr/bin/Summa" ] || chmod +x "$APPDIR/usr/bin/Summa"

# 3) appimagetool (usa o do PATH/APPIMAGETOOL ou baixa o oficial)
if [ -z "$TOOL" ]; then
    TOOL="$TOOL_DIR/appimagetool-${ARCH}.AppImage"
    if [ ! -x "$TOOL" ]; then
        URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
        say "Baixando o appimagetool..."
        if command -v curl >/dev/null 2>&1; then curl -L --fail -o "$TOOL" "$URL"
        elif command -v wget >/dev/null 2>&1; then wget -O "$TOOL" "$URL"
        else fail "preciso de curl ou wget para baixar o appimagetool."; fi || fail "falha ao baixar $URL"
        chmod +x "$TOOL"
    fi
fi

# 4) o .AppImage (extract-and-run: funciona mesmo sem FUSE instalado)
say "Montando o AppImage..."
rm -f "$OUT"
ARCH="$ARCH" APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "$OUT" >"$WORK/appimagetool.log" 2>&1 \
    || { tail -n 25 "$WORK/appimagetool.log" >&2; fail "o appimagetool falhou (log em $WORK/appimagetool.log)."; }
[ -f "$OUT" ] || fail "o AppImage nao foi criado."
chmod +x "$OUT"

say "Pronto: $OUT ($(du -h "$OUT" | cut -f1))"
say "Para criar o atalho na Area de Trabalho: ./instalador_linux_mac.sh"
