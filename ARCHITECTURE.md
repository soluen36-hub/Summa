# Arquitetura do Summa

Como rodar: dê duplo clique em `instalador_windows.bat` (Windows) ou rode `./instalador_linux_mac.sh` (Linux/macOS): eles instalam o Python 3.14 se faltar, criam `.venv` e abrem o Summa. À mão: `pip install -r requirements.txt` e `run.pyw` (sem terminal) ou `python run.pyw`
(`python -m leitor --console` mostra o terminal para depurar). Erros ficam em `erro_log.txt`, na pasta do programa (ver `crashlog.log_path`).
Testes: `python -m unittest discover -s tests -t .` (testes que dependem de PyMuPDF/striprtf são pulados se faltarem).

## Mapa dos módulos (`leitor/`)

| Arquivo | Responsabilidade | Usa Qt? |
|---|---|---|
| `constants.py` | formatos aceitos, limites, tamanhos | não |
| `loaders.py` | `load_*` de PDF, ePub, TXT, MD, RTF, quadrinhos + `LOADERS` (extensão → função) | **não** |
| `loadbase.py` | `LoadResult` e limpeza de HTML compartilhadas por todos os leitores | **não** |
| `loaders_ebook.py` | FB2 (XML) e MOBI/AZW/AZW3/PRC (PalmDB + PalmDOC, KF8) | **não** |
| `loaders_office.py` | DOCX, PPTX, HTML, CHM e DOC/PPT (via LibreOffice); figuras em pasta temporária | **não** |
| `loaders_special.py` | DJVU (via `ddjvu`) e CAJ (PDF embutido ou `caj2pdf`) | **não** |
| `formats.py` | extensões por grupo: alimenta o filtro de "Abrir arquivo" e os testes | **não** |
| `toolrun.py` | acha e roda programas externos (LibreOffice, 7-Zip, DjVuLibre) sem janela, com limite de tempo | **não** |
| `crashlog.py` | `logging` → `erro_log.txt` (rotativo), gancho de exceções, print sem terminal, travamentos nativos (faulthandler), falha ao iniciar | **não** |
| `winconsole.py` | Windows: fecha o terminal aberto só para o programa | **não** |
| `viewmath.py` | zoom (ajustar página/largura/real/custom), rotação, degraus, rolagem do Espaço | **não** |
| `shortcuts.py` | lista de atalhos mostrada no F1 (fonte única) | **não** |
| `pdfpages.py` | `PdfPageSource`: desenha uma página do PDF sob demanda (pixels crus) | **não** |
| `covers.py` | `cover_key`, extração de capa por formato, `prune_cover_cache` | **não** |
| `prefs.py` | preferências: padrões, limites, `normalize_pref` (toda preferência passa por aqui) | **não** |
| `palettes.py` | `THEMES` (claro, escuro, sépia, verde), `next_theme`, migração do `dark` antigo, `contrast` | **não** |
| `busca.py` | pesquisa da biblioteca: ignora maiúsculas e acentos, todas as palavras precisam aparecer (título ou nome do arquivo) | **não** |
| `colecoes.py` | coleções: criar/editar/excluir, ordem natural, progresso médio, validação do que vem do disco | **não** |
| `collection_dialog.py` | janela de criar/editar coleção (nome + livros marcados) | diálogo |
| `atalho.py` | cria `Summa.lnk` (ícone `assets/summa.ico`, sem terminal) ao lado do `run.pyw` e na Área de Trabalho; refeito se a pasta mudar | **não** |
| `paths.py` | pastas do programa onde procurar arquivos de apoio (`candidate_dirs`: pasta do run.pyw/.exe e, no PyInstaller, a dos dados) e `find_icon` (assets/summa.ico) | **não** |
| `colors.py` | contas com cores `#rrggbb`/`#aarrggbb`: transparência, mistura, formato do QSS | **não** |
| `colorblind.py` | filtros de daltonismo (matrizes 3×3), aplicação com Pillow | **não** |
| `backdrop.py` | widget raiz: cor de fundo + foto escolhida atrás dos painéis | Qt |
| `neuro.py` | fonte OpenDyslexic (busca em `assets/fonts`), cores da camada sensorial, `RulerState` da régua | **não** |
| `i18n.py` + `locales/*.json` | `tr(chave, **valores)`, `trn` (plural), idioma ativo, detecção do sistema, fallback en → pt | **não** |
| `projection.py` | perspectiva: projeta capas e livros (caixas) em quadriláteros, matriz do `QTransform` | **não** |
| `gallery.py` | poses das capas do coverflow, física do arraste (mola, inércia), cores da galeria a partir do tema | **não** |
| `shelf.py` | lombadas: largura, encaixe na prateleira, livro "puxado", cores | **não** |
| `flipmath.py` | virada de página 3D: tempo, ângulo, quadrilátero em perspectiva, sombras, quando animar | **não** |
| `flipview.py` | `FlipOverlay`: tela da animação por cima da leitura (QPainter), criada na primeira virada | Qt |
| `coverface.py` / `galleryview.py` / `shelfview.py` | capa pré-desenhada; a galeria 3D e a prateleira de coleções (QPainter) | Qt |
| `reading_overlay.py` | camada sobre a leitura: tom colorido e régua de foco | Qt |
| `customcolor_dialog.py` | janela das cores personalizadas (fundo, texto, destaque, com transparência) | Qt |
| `icons.py` | `ICON`: símbolos Unicode dos botões (sem emoji), `with_icon` | **não** |
| `theme.py` | `THEME` (tema ativo), `build_qss`, `reader_css` | cores |
| `widgets.py` | `AnimatedButton` | sim |
| `workers.py` | `LoaderThread`, `CoverThread`, `make_thumbnail` | sim |
| `settings_dialog.py` | janela ⚙: emite `changed(chave, valor)` ao vivo (com pausa de 220 ms) | sim |
| `library.py` | `BookCard`, `LibraryView` (estante em grade) | sim |
| `reading.py` | `Reader` (texto), `ComicView` (quadrinhos) | sim |
| `window.py` | `MainWindow`: estado, telas, progresso, persistência | sim |
| `app.py` | `main()` | sim |

## Tipos de livro (`LoadResult.kind`)
- `text`: HTML mostrado no `Reader` (PDF com texto, ePub, TXT, MD, RTF).
- `comic`: lista de imagens extraídas em pasta temporária (CBZ/CBR).
- `pdfpages` também vale para DJVU/CAJ: o PDF convertido fica na pasta temporária até o livro ser fechado. Textos com figuras (DOCX/PPTX/CHM) usam `LoadResult.tmpdir` do mesmo jeito.
- `pdfpages`: PDF digitalizado ou forçado como páginas; o arquivo é aberto na thread da interface (`PdfPageSource`) e o `ComicView` desenha cada página sob demanda.
Na interface, `comic` e `pdfpages` são tratados igual (`MainWindow._kind == "comic"`).

## Regras que mantêm o projeto fácil de mexer
1. **`loaders.py` e `covers.py` nunca importam Qt.** Assim são testáveis sem interface e seguros em qualquer thread.
2. Cada `load_*` recebe `(path, should_stop)` e devolve `LoadResult`; erros do usuário são `ValueError` com mensagem em português.
3. **Novo formato:** criar `load_xxx` (em `loaders*.py`), registrar em `LOADERS`, incluir a extensão em `formats.GROUPS` (o filtro do diálogo sai dali) e, se tiver capa, em `COVER_EXTS` + `extract_cover_bytes`. Um teste confere que `formats` e `LOADERS` têm as mesmas extensões. Textos de erro vão para `locales/*.json`.
4. Widgets desenhados à mão leem as cores de `THEME["c"]`; o restante é estilizado por QSS em `build_qss`.
5. **Novo atalho:** tratar a tecla em `ComicView.keyPressEvent` (teclas simples) ou como `QShortcut` em `MainWindow.__init__` (combinações com Ctrl), e acrescentar a linha em `shortcuts.py`.
6. **Nova preferência:** adicionar em `DEFAULT_PREFS` (+ limites em `prefs.py`), um controle em `settings_dialog.py` e o tratamento em `MainWindow._on_pref_changed`. Adicionar teste em `tests/test_prefs.py`.
7. Mudou comportamento? Atualize o `CHANGELOG.md` e rode os testes.

## Dados salvos (QSettings "LeitorDeLivros/Leitor")
- `theme` (light/dark/sepia/green; antes `dark`), `font_size`, `font_family`, `line_spacing`, `text_width`, `justify`: preferências (ver `prefs.py`).
- `positions`: JSON `{caminho: {kind, pos}}` — posição por caractere (texto) ou índice da página (quadrinhos), até 50.
- `library`: JSON `{caminho: {title, opened, progress}}`, até 60 livros.
- Capas: `<CacheLocation>/covers/<chave>.jpg` (ou `.none` se o livro não tem capa). A chave muda quando o arquivo muda.

## Log de erros (`crashlog.py` + `app.py`)
- `erro_log.txt` fica na pasta do programa (a de `run.pyw`; a do `.exe` se compilado). Se a pasta não aceitar gravação
  (ex.: Program Files), vai para `%LOCALAPPDATA%\LeitorDeLivros` (Mac: `~/Library/Logs/LeitorDeLivros`,
  Linux: `~/.local/state/leitor`). Rotação em ~200 KB; o trecho antigo fica em `erro_log.txt.1`.
- Registra nível WARNING ou acima: exceções não tratadas (com pilha), `logging.warning/error`, `warnings.warn`,
  texto de stderr sem terminal e mensagens críticas do Qt. Em `--console` tudo também aparece no terminal.
- Pop-up discreto (`app._show_error_box`): uma linha com o erro, o caminho do log e o botão "Abrir log"; no máximo 3 por
  sessão e nunca dois ao mesmo tempo. Depois disso o erro só vai para o arquivo.
- Travamento nativo (Qt/MuPDF): o `faulthandler` escreve a pilha em `erro_fatal.txt`; na próxima abertura o texto é copiado
  para o log, o arquivo é apagado e o app avisa uma vez. Saída normal não deixa arquivo.
- Para registrar algo no código: `logging.getLogger("leitor.<modulo>").warning("...")` / `.exception("...")`.

## Testes
- `python -m unittest discover -s tests -t .` — lógica pura (loaders, capas, preferências, contas de zoom, atalhos).
- `python tools/checknames.py` — nomes indefinidos e imports sem uso (substitui o pyflakes sem rede).
- `python tools/smoke_comicview.py`, `python tools/smoke_window.py` e `python tools/smoke_app.py` — rodam `ComicView` e `MainWindow` com um Qt de
  mentira (`tools/qtstub.py`): conferem ligações, atalhos, zoom, rolagem, tela cheia e preferências. **Não substituem
  abrir o app de verdade** (não desenham nada); servem para pegar erros de código antes.

## Pontos conhecidos para evoluir (em ordem sugerida)
1. Quadrinhos: abrir sem extrair tudo (leitura sob demanda + pré-carregamento + cache LRU).
2. Migrar `positions`/`library` para SQLite e identificar o livro pelo conteúdo, não pelo caminho.
3. Sumário, busca (Ctrl+F) e marcadores.
4. Arrastar e soltar; importar pasta.
5. PDF em "modo página" (imagem) e PDF digitalizado.
6. Empacotamento (PyInstaller/Nuitka) para Windows, Linux e Mac.

Empacotamento: `build_exe.bat` gera o `Summa.exe` (Windows); `build_appimage.sh` gera o `.AppImage` (Linux); `instalador_linux_mac.sh` também cria o atalho `.desktop`.
