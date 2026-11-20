#!/usr/bin/env bash
# =============================================================================
#  Summa - instalar (se precisar) e rodar, com um clique. Linux e macOS.
#
#  Se existir um Summa*.AppImage (gerado por build_appimage.sh, ou baixado e colocado nesta pasta
#  ou em dist/): da permissao de execucao (chmod +x), cria o atalho .desktop na Area de Trabalho e no
#  menu de aplicativos e abre o Summa, sem precisar de Python. Senao, faz o passo a passo abaixo.
#
#  1) Procura o Python 3.14. Se nao achar, baixa/instala (macOS) ou mostra o comando (Linux).
#  2) Cria a pasta .venv (ambiente so do Summa) e instala o requirements.txt.
#  3) Cria o atalho .desktop (Linux) e abre o Summa em segundo plano (o terminal pode ser fechado).
#
#  Primeira vez:  chmod +x instalador_linux_mac.sh   e depois   ./instalador_linux_mac.sh
#  Para mudar a versao: troque PY_VERSION e PY_MINOR.
# =============================================================================
set -u
cd "$(dirname "$0")" || exit 1

PY_VERSION="3.14.8"
PY_MINOR="3.14"
VENV=".venv"
LOG_SAIDA="$VENV/summa_saida.txt"

say()  { printf '[Summa] %s\n' "$*"; }
fail() { printf '\n[Summa] ERRO: %s\n' "$*" >&2; exit 1; }

HERE="$PWD"
ICON_SRC="$HERE/assets/Summa logo.png"

# ---- Linux: atalho nativo (.desktop) --------------------------------------------------
# cria o atalho na Area de Trabalho e no menu de aplicativos. $1 = comando (sem aspas), $2 = nome do arquivo
desktop_dir() {
    local d=""
    command -v xdg-user-dir >/dev/null 2>&1 && d="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    if [ -z "$d" ] || [ "$d" = "$HOME" ] || [ ! -d "$d" ]; then
        for d in "$HOME/Desktop" "$HOME/Area de Trabalho" "$HOME/Área de Trabalho"; do [ -d "$d" ] && break; d=""; done
    fi
    printf '%s' "$d"
}

make_shortcuts() {
    [ "$(uname -s)" = "Linux" ] || return 0
    local exec_cmd="$1" icon_dir="$HOME/.local/share/icons/hicolor/512x512/apps"
    local apps_dir="$HOME/.local/share/applications" icon="summa"
    mkdir -p "$apps_dir" "$icon_dir"
    if [ -f "$ICON_SRC" ]; then cp -f "$ICON_SRC" "$icon_dir/summa.png"; chmod 644 "$icon_dir/summa.png"; else icon="text-x-generic"; fi
    local entry
    entry="[Desktop Entry]
Type=Application
Name=Summa
GenericName=Leitor de livros e HQs
Comment=Leitor de livros e quadrinhos
Exec=$exec_cmd %F
Path=$HERE
Icon=$icon
Terminal=false
Categories=Office;Viewer;Literature;
MimeType=application/pdf;application/epub+zip;application/vnd.comicbook+zip;application/vnd.comicbook-rar;
StartupWMClass=Summa"
    printf '%s\n' "$entry" > "$apps_dir/summa.desktop" && chmod +x "$apps_dir/summa.desktop"
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$apps_dir" >/dev/null 2>&1 || true
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
    local desk; desk="$(desktop_dir)"
    if [ -n "$desk" ]; then
        printf '%s\n' "$entry" > "$desk/Summa.desktop" && chmod +x "$desk/Summa.desktop"
        # GNOME/Nautilus pedem para "permitir execucao" do atalho; isto ja marca como confiavel
        command -v gio >/dev/null 2>&1 && gio set "$desk/Summa.desktop" metadata::trusted true >/dev/null 2>&1 || true
        say "Atalho criado na Area de Trabalho: $desk/Summa.desktop"
    else
        say "Nao achei a Area de Trabalho; o atalho ficou so no menu de aplicativos."
    fi
    say "Atalho criado no menu de aplicativos."
}

# ---- Linux: AppImage pronto ------------------------------------------------------------
find_appimage() {
    local f
    for f in "$HERE"/dist/Summa*.AppImage "$HERE"/Summa*.AppImage; do
        [ -f "$f" ] && { printf '%s' "$f"; return 0; }
    done
    return 1
}

if [ "$(uname -s)" = "Linux" ] && APPIMAGE="$(find_appimage)"; then
    say "AppImage encontrado: $APPIMAGE"
    chmod +x "$APPIMAGE" || fail "nao foi possivel dar permissao de execucao em $APPIMAGE"
    make_shortcuts "\"$APPIMAGE\""
    say "Abrindo o Summa..."
    nohup "$APPIMAGE" >/dev/null 2>&1 &
    disown "$!" 2>/dev/null || true
    exit 0
fi

# 0 se o programa $1 e o Python PY_MINOR (ex.: 3.14)
is_py() {
    "$1" -c "import sys; sys.exit(0 if '%d.%d' % sys.version_info[:2] == '$PY_MINOR' else 1)" >/dev/null 2>&1
}

find_python() {
    local c path
    for c in "python${PY_MINOR}" python3 python; do
        path="$(command -v "$c" 2>/dev/null)" || continue
        if is_py "$path"; then printf '%s\n' "$path"; return 0; fi
    done
    for path in \
        "/Library/Frameworks/Python.framework/Versions/${PY_MINOR}/bin/python3" \
        "/opt/homebrew/bin/python${PY_MINOR}" \
        "/usr/local/bin/python${PY_MINOR}"; do
        if [ -x "$path" ] && is_py "$path"; then printf '%s\n' "$path"; return 0; fi
    done
    return 1
}

# pergunta s/N (so quando ha um terminal para responder)
ask() {
    [ -t 0 ] || return 1
    local answer
    read -r -p "$1 [s/N] " answer
    case "$answer" in s|S|sim|SIM|y|Y) return 0 ;; *) return 1 ;; esac
}

install_python() {
    say "Python ${PY_MINOR} nao encontrado neste computador."
    case "$(uname -s)" in
        Darwin)
            local url="https://www.python.org/ftp/python/${PY_VERSION}/python-${PY_VERSION}-macos11.pkg"
            local pkg="${TMPDIR:-/tmp}/python-${PY_VERSION}-macos11.pkg"
            command -v curl >/dev/null 2>&1 || fail "curl nao encontrado. Baixe o Python em https://www.python.org/downloads/release/python-3148/"
            say "Baixando o instalador oficial do Python ${PY_VERSION}..."
            curl -L --fail --progress-bar -o "$pkg" "$url" || fail "falha no download. Baixe manualmente: $url"
            say "Abrindo o instalador. Conclua a instalacao e rode este arquivo de novo."
            open "$pkg"
            exit 0
            ;;
        Linux)
            local cmd="" id=""
            [ -r /etc/os-release ] && id="$(. /etc/os-release && printf '%s' "${ID:-}")"
            if command -v apt-get >/dev/null 2>&1 && [ "$id" = "ubuntu" ]; then
                cmd="sudo add-apt-repository -y ppa:deadsnakes/ppa && sudo apt-get update && sudo apt-get install -y python${PY_MINOR} python${PY_MINOR}-venv"
            elif command -v dnf >/dev/null 2>&1; then
                cmd="sudo dnf install -y python${PY_MINOR}"
            elif command -v zypper >/dev/null 2>&1; then
                cmd="sudo zypper install -y python${PY_MINOR//./}"
            elif command -v pacman >/dev/null 2>&1; then
                cmd="sudo pacman -S --needed python"
            fi
            if [ -n "$cmd" ]; then
                say "Comando para instalar:"
                printf '    %s\n' "$cmd"
                if ask "Executar agora?"; then
                    bash -c "$cmd" || fail "a instalacao do Python falhou."
                    return 0
                fi
                fail "instale o Python ${PY_MINOR} com o comando acima e rode este arquivo de novo."
            fi
            fail "nao reconheci o gerenciador de pacotes. Instale o Python ${PY_MINOR} (ex.: pyenv install ${PY_VERSION} ou https://www.python.org/downloads/release/python-3148/) e rode de novo."
            ;;
        *)
            fail "sistema nao suportado por este script. Use o instalador_windows.bat no Windows."
            ;;
    esac
}

PY="$(find_python)" || {
    install_python
    PY="$(find_python)" || fail "o Python ${PY_MINOR} ainda nao foi encontrado. Abra um novo terminal e rode de novo."
}
say "Python ${PY_MINOR} encontrado: $PY"

VPY="$VENV/bin/python"
if { [ -e "$VPY" ] || [ -L "$VPY" ]; } && ! is_py "$VPY"; then
    say "Ambiente antigo ou quebrado. Recriando..."
    rm -rf "$VENV"
fi

first=0
if [ ! -x "$VPY" ]; then
    say "Criando o ambiente do programa na pasta $VENV ..."
    "$PY" -m venv "$VENV" || fail "nao foi possivel criar o ambiente. No Ubuntu/Debian instale: sudo apt install python${PY_MINOR}-venv"
    first=1
fi

if [ "$first" -eq 1 ]; then
    say "Instalando as dependencias. Na primeira vez pode levar alguns minutos..."
    if ! "$VPY" -m pip install --disable-pip-version-check -r requirements.txt; then
        rm -rf "$VENV"   # recomeca limpo na proxima vez
        fail "nao foi possivel instalar o requirements.txt. Confira a internet e rode de novo."
    fi
else
    say "Verificando as dependencias..."
    "$VPY" -m pip install --disable-pip-version-check -q -r requirements.txt \
        || fail "nao foi possivel instalar o requirements.txt. Confira a internet e rode de novo."
fi

make_shortcuts "\"$HERE/$VENV/bin/python\" \"$HERE/run.pyw\""

say "Abrindo o Summa..."
nohup "$VPY" run.pyw >"$LOG_SAIDA" 2>&1 &
pid=$!
disown "$pid" 2>/dev/null || true

# se o programa morrer logo ao abrir, mostra o motivo
sleep 4
if ! kill -0 "$pid" 2>/dev/null; then
    printf '\n[Summa] O programa fechou logo apos abrir. Ultimas mensagens:\n' >&2
    [ -f erro_log.txt ] && tail -n 8 erro_log.txt >&2
    [ -s "$LOG_SAIDA" ] && tail -n 8 "$LOG_SAIDA" >&2
    if [ "$(uname -s)" = "Linux" ]; then
        printf '\nDica (Linux): se aparecer "xcb" ou "Qt platform plugin", instale a biblioteca que falta:\n' >&2
        printf '  Ubuntu/Debian: sudo apt install libxcb-cursor0\n' >&2
    fi
    exit 1
fi
exit 0
