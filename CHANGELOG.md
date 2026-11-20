# Histórico de versões

Formato: uma seção por versão, da mais nova para a mais antiga (`MAJOR.MINOR.PATCH`).

## 0.19.9 — AppImage para Linux
- Novo `build_appimage.sh`: usa a `.venv`, empacota o Summa com PyInstaller e monta `dist/Summa-<arquitetura>.AppImage`
  (um arquivo só, portátil) com o appimagetool, usando o ícone `assets/Summa logo.png`. Gerar num Linux mais antigo
  (ex.: Ubuntu 22.04) dá mais compatibilidade.
- `instalador_linux_mac.sh`: se houver um `Summa*.AppImage` (na pasta ou em `dist/`), dá `chmod +x`, cria o atalho `.desktop`
  na Área de Trabalho e no menu de aplicativos (marcado como confiável no GNOME) e abre o Summa, sem precisar de Python.
  Sem AppImage, faz a `.venv` como antes e também cria o atalho `.desktop`.
- `build_appimage.sh` ajusta as permissões do AppDir (`chmod -R a+rX`, `chmod +x AppRun`, `umask 022`) antes do appimagetool, que
  recusa arquivos com modo 0600.
- Novo `assets/Summa logo.png` (512 px), a logo oficial. Código do Summa inalterado. No AppImage o `erro_log.txt` vai
  para `~/.local/state/leitor/` (a pasta do AppImage é somente leitura).

## 0.19.8 — Estrutura do projeto portátil
- Instaladores renomeados: `instalador_windows.bat` (antes `instalar_e_rodar.bat`) e `instalador_linux_mac.sh`
  (antes `instalar_e_rodar.sh`). Fazem o mesmo de antes: Python 3.14, `.venv`, dependências e abrir o Summa.
- Novo `LICENSE` (MIT, "Copyright (c) 2026 Summa contributors").
- `requirements.txt` reorganizado por grupo, com comentários. Mesmas dependências de antes.
- Código do Summa inalterado. As entradas antigas abaixo citam os nomes antigos dos instaladores.

## 0.19.7 — Summa.exe em um arquivo só
- `build_exe.bat` agora gera **um único arquivo**, `dist\Summa.exe`, com tudo dentro (programa, idiomas e ícone). Para a
  versão em pasta (abre mais rápido), use `build_exe.bat pasta`.
- Em um arquivo só, o Windows descompacta o programa numa pasta temporária a cada abertura: a primeira tela demora um pouco
  mais e alguns antivírus desconfiam de .exe desse tipo. O `erro_log.txt` e as fontes extras (`assets\fonts`) ficam ao lado
  do `Summa.exe`.

## 0.19.6 — Gerar o Summa.exe
- Novo `build_exe.bat`: usa a `.venv` do `instalar_e_rodar.bat`, instala o PyInstaller e gera `dist\Summa\Summa.exe`
  (sem terminal, com o ícone de `assets/summa.ico`, levando `assets` e os idiomas). Copie a pasta `dist\Summa` inteira.
- No .exe o programa não cria o atalho `Summa.lnk` (o próprio .exe já tem o ícone) e o log fica ao lado do `Summa.exe`.

## 0.19.5 — Virada de página em 3D
- **Virada de página em 3D** nos quadrinhos (CBZ/CBR) e nos PDFs abertos como imagens: ao avançar ou voltar uma página, ela
  vira em perspectiva presa pela lombada (borda esquerda), escurece ao se levantar e lança sombra na página de baixo.
  Dura 0,4 s. Voltar faz o movimento ao contrário.

<img width="1080" height="480" alt="virada de pagina 3d leitor" src="https://github.com/user-attachments/assets/08197ad3-71af-4662-9dc0-f2df42ca4713" />

  
- **Opção para desativar:** Configurações > Geral > "Virada de página em 3D" (vem ligada). Também fica desligada
  enquanto "Reduzir movimento" estiver ligado, sem mudar a opção.
- Só anima a troca para a página vizinha: saltos ("Ir para a página"), abrir um livro, tecla segurada e cliques muito
  rápidos trocam direto. Mudar o tamanho da janela interrompe a animação. Se algo falhar na animação, ela se desliga sozinha
  e a página já está trocada.
- Livros de texto (ePub, TXT, DOCX...) rolam em vez de paginar, então não têm a virada.
- Contas em `flipmath.py` (sem Qt, com testes); desenho em `flipview.py`, carregado só na primeira virada.

## 0.19.4 — Pesquisa na barra lateral
- **Barra de pesquisa no lugar de "Recentes":** a lista da barra lateral saiu. No topo fica um campo de pesquisa
  que filtra a biblioteca enquanto você digita (com uma pequena pausa de 150 ms): livros soltos, coleções cujo nome
  combina (aparecem inteiras) e coleções que têm algum livro que combina (aparecem só com esses livros). Dentro de
  uma coleção, filtra os volumes dela.
- Ignora maiúsculas e acentos ("acao" acha "Ação"), olha o título e o nome do arquivo, e todas as palavras digitadas
  precisam aparecer. Sem resultado, a estante mostra "Nada encontrado" com o que foi digitado.
- Digitar durante a leitura volta para a biblioteca para mostrar os resultados. O botão de limpar (x) do campo traz tudo de
  volta. **Ctrl+F** (também na lista de atalhos do F1) abre a barra lateral e põe o cursor na pesquisa.
- Textos novos nos 9 idiomas; lógica da pesquisa em `busca.py` (sem Qt, com testes).

## 0.19.3 — Nova logo
- `assets/summa.ico` agora é a logo nova (colagem de capas), em 16, 24, 32, 48, 64, 128 e 256 px. Ela aparece no
  atalho `Summa.lnk` (pasta e Área de Trabalho), na barra de título e na barra de tarefas. O Windows guarda ícones
  de atalho em cache: se o antigo continuar aparecendo, apague o `Summa.lnk` da pasta e da Área de Trabalho e abra o
  Summa de novo para refazê-los.

  <img width="1600" height="900" alt="Captura de Tela (240)" src="https://github.com/user-attachments/assets/613e2121-b739-4fa1-9170-1159652ab02a" />


## 0.19.2 — Ícone do Summa na janela e atalho na Área de Trabalho
- **Ícone na janela e na barra de tarefas:** `assets/summa.ico` vira o ícone da barra de título e o do botão do
  programa na barra de tarefas enquanto ele está aberto (`paths.find_icon`). Sem o arquivo, fica o ícone padrão.
- **Atalho na Área de Trabalho:** o `Summa.lnk` que já era criado na pasta do programa agora também é criado na Área de
  Trabalho (a pasta real dela, mesmo com OneDrive). Quem já tinha o atalho ganha o da Área de Trabalho na próxima
  abertura. Se apagar o da Área de Trabalho, ele só volta se a pasta do programa ou o Python mudarem.

## 0.19.1 — Abertura direta
- **Sem tela de abertura:** o programa abre a janela principal na hora, sem splash e sem espera de ~3 s. Saíram
  `splash.py`, `splashlogic.py`, `splash.png` e os testes dela; a busca de pastas do programa (usada para achar as
  fontes em `assets/fonts`) foi para `paths.py`.
- A arte do splash não é mais usada como ícone das janelas (o Qt usa o ícone padrão do sistema). O atalho `Summa.lnk`
  continua com o ícone de `assets/summa.ico`.
- O aviso de "a última execução fechou de repente" e a criação do atalho continuam, agora logo depois de a janela abrir.

## 0.19.0 — Estante de livros e galeria 3D
- **Coleções como prateleira** (Configurações > Geral > Biblioteca): cada volume vira um livro em pé, com lombada
  colorida (a cor vem da capa) e o título na vertical. Passe o mouse e o livro é puxado, gira em perspectiva e mostra a
  capa; os vizinhos abrem espaço. Clicar no livro abre o volume; clicar no resto da prateleira abre a coleção.

<img width="900" height="260" alt="shelf_dark" src="https://github.com/user-attachments/assets/2e58df98-a090-41ad-bf1e-8ccda368d664" />

- **Biblioteca em galeria 3D:** os livros soltos viram um "coverflow" numa estante escura, com reflexo no chão, sombra e
  penumbra nas capas laterais. Arraste com o mouse (com inércia), use a roda ou as setas; Enter ou clique na capa do centro
  abre o livro; botão direito abre o menu do livro.

<img width="1100" height="600" alt="gallery_dark" src="https://github.com/user-attachments/assets/6620b53b-50b0-47a3-bfa1-daca5780e119" />

- **Reduzir movimento:** troca todas as animações por mudanças instantâneas.
- Tudo é desenhado com QPainter e perspectiva calculada em módulos puros (`projection.py`, `gallery.py`, `shelf.py`),
  sem Qt3D nem OpenGL: funciona igual no Windows, Linux e Mac. O código só é carregado quando o modo é ligado, só há
  animação enquanto algo se move e só as capas perto do foco são pintadas.
- Temas, cor personalizada e filtros de daltonismo valem na galeria e na prateleira (as cores saem do tema resolvido).
  A galeria tem foco visível no teclado e descrição para leitores de tela.

## 0.18.0 — Mais formatos (etapa 2)
- **E-books:** MOBI, AZW, AZW3 e PRC (leitor próprio, sem biblioteca extra: texto e formatação, sem imagens; arquivos
  mistos MOBI+KF8 usam a parte nova; livros com DRM e a compressão HUFF/CDIC avisam e sugerem converter para EPUB) e FB2
  (títulos, poemas, citações, notas de rodapé no fim).
- **Documentos:** DOCX (títulos, negrito/itálico, listas, tabelas e imagens), DOC (via LibreOffice; antiword/catdoc como
  reserva), HTML/HTM/XHTML (sem scripts, estilos nem imagens da internet), CHM (via 7-Zip, na ordem do sumário).
  RTF e Markdown já existiam (agora também `.mdown` e `.mkd`).
- **Apresentações:** PPTX (títulos, tópicos, tabelas, imagens e notas do apresentador; cada slide vira uma "página" na
  barra de progresso) e PPT (via LibreOffice).
- **Técnicos e acadêmicos:** DJVU (convertido para PDF pelo `ddjvu` do DjVuLibre) e CAJ (abre se for um PDF por dentro
  ou se o `caj2pdf` estiver instalado; senão explica como converter).
- **"Abrir arquivo" ganhou grupos:** E-books, Texto, Documentos, Web e ajuda, Técnicos e acadêmicos, Apresentações e
  Quadrinhos, em todos os idiomas. Textos de boas-vindas e mensagens de erro novos foram traduzidos.
- Novas dependências: `python-docx` e `python-pptx` (já no `requirements.txt`). Programas opcionais: LibreOffice (DOC,
  PPT), 7-Zip (CHM), DjVuLibre (DJVU). Sem eles o Summa mostra qual instalar.
- Correção: no Windows o PDF aberto é fechado antes de apagar a pasta temporária.

## 0.17.0 — Idiomas
- **Aba "Idioma" nas Configurações:** Português, English, 日本語, Deutsch, Español, Français, Italiano, 한국어 e 简体中文.
  A troca é na hora: biblioteca, barra lateral, configurações, atalhos, avisos de erro e textos de boas-vindas se refazem
  sem reabrir o programa.
- **Salvo nas preferências** (`language`). Sem escolha salva, o Summa usa o idioma do sistema (inglês se não houver).
- **Um arquivo por idioma** em `leitor/locales/<código>.json`, todos com as mesmas 248 chaves. Se faltar uma chave, aparece
  o inglês e depois o português, nunca uma tela quebrada. Mensagens de erro de PDF e de formato não suportado também
  são traduzidas.
- Para criar outro idioma: copie `en.json`, traduza os valores (mantendo chaves e `{marcadores}`) e preencha `_name` e
  `_english`. Ele aparece sozinho na aba; os testes conferem chaves e marcadores.

## 0.16.0 — Neurodivergência (dislexia e TDAH)
- **Fonte OpenDyslexic:** opção nas Configurações > Acessibilidade para textos (EPUB/TXT etc.). A fonte não vem junto:
  coloque `OpenDyslexic-Regular.otf` (e opcionalmente `-Bold`) em `assets/fonts` (botão "Abrir a pasta assets/fonts") ou
  instale no sistema. Sem a fonte, o texto segue como estava e a barra de status avisa.
- **Régua de foco:** faixa cinza translúcida (estilo "faixa" ou "foco", que escurece o resto) que segue o mouse ou as
  setas ↑/↓. Liga/desliga com Ctrl+R ou pelo botão da barra lateral. Opacidade 10–80% e altura 24–200 px.
- **Redução de sobrecarga sensorial:** camada colorida (azul bebê, verde menta, rosa claro, creme, lavanda) sobre a
  página, de 5 a 30% (padrão 12%). Aparece só durante a leitura.
- Todas as preferências são validadas e salvas (QSettings) e restauradas ao abrir.

## 0.15.0 — Acessibilidade e personalização
- **Acessibilidade (novo link na tela inicial e aba nas Configurações):** filtros para **protanopia**, **deuteranopia** e
  **tritanopia**. O filtro *corrige* as cores (daltonização: simula a visão dicromata com a matriz de Machado et al. 2009
  e devolve a diferença perdida para os canais que a pessoa enxerga) e vale para as páginas de quadrinhos e de PDF em
  imagem. Controle de intensidade de 0 a 100%. As cores da interface também passam pelo filtro.
- **Cor personalizada:** botão "Criar cor personalizada…" logo abaixo do Tema, com o seletor de cores do Qt e canal de
  **transparência** para fundo, texto e destaque. Entra na lista de temas como "Personalizado".
- **Plano de fundo:** "Escolher foto de fundo…" (png, jpg, webp, bmp) fica atrás dos painéis, com controles de
  *escurecer a foto* e *opacidade dos painéis*. Na leitura os painéis ficam opacos. Se a foto for movida ou apagada,
  ela é esquecida com um aviso.
- Tudo é gravado (QSettings) e validado ao abrir: cores inválidas, valores fora do limite ou foto ausente voltam ao padrão.
- O botão de tema saiu da barra lateral (troca pelas Configurações ou por **Ctrl+D**).
- Novo requisito: **Pillow** (aplica a matriz de cores na página inteira de uma vez).
- Novos módulos sem Qt, com testes: `colors.py`, `colorblind.py`; com Qt: `backdrop.py`, `customcolor_dialog.py`.

## 0.14.2 — Inicialização com um clique
- **`instalar_e_rodar.bat` (Windows):** procura o Python 3.14 (lançador `py`, PATH e pastas padrão). Se faltar, baixa o
  instalador oficial do Python 3.14.8 com `curl`, avisa para marcar "Add python.exe to PATH" e abre o instalador.
  Com o Python certo: cria `.venv`, instala o `requirements.txt` e abre o Summa com `pythonw` (sem terminal).
- **`instalar_e_rodar.sh` (Linux e macOS):** mesma lógica. No macOS baixa e abre o instalador oficial; no Linux mostra
  (e, se você aceitar, executa) o comando do seu gerenciador de pacotes. Abre o Summa em segundo plano e, se ele fechar
  logo ao abrir, mostra o motivo.
- Os dois usam um ambiente próprio (`.venv`): não mexem no Python do sistema. Ambiente quebrado é recriado sozinho.
- Aceitam qualquer 3.14.x já instalado; o 3.14.8 é a versão baixada quando nada é encontrado.
- Novos `.gitattributes` (`.bat` com CRLF, `.sh` com LF) e `.gitignore` (`.venv`, `Summa.lnk`, logs).

## 0.14.1 — Um só inicializador, com o ícone do Summa
- Removido o `run.py` (o que abria o terminal). Sobra só o **`run.pyw`**: sem terminal.
- Arquivos `.py/.pyw` e `.bat` não aceitam ícone próprio, mas atalhos (`.lnk`) aceitam. Na primeira execução o Summa
  cria **`Summa.lnk`** ao lado do `run.pyw`: abre `pythonw.exe run.pyw`, sem terminal, com o ícone `assets/summa.ico`
  (a arte do splash, redonda, em 16 a 256 px). Dá para fixá-lo na barra de tarefas ou copiá-lo para a área de trabalho.
- O atalho é refeito sozinho se a pasta for movida ou o Python mudar (estado em `atalho.json`, na pasta de dados do
  usuário). Se não for possível criá-lo, o programa abre normalmente e o motivo vai para o `erro_log.txt`.
- A barra de tarefas passa a mostrar o ícone do Summa (e não o do Python), via identificador próprio do aplicativo.
- Para depurar com terminal: `python -m leitor --console`. Ao compilar: `pyinstaller --noconsole --icon assets/summa.ico`.

## 0.14.0 — Summa: nome oficial e tela de abertura
- O programa agora se chama **Summa**: título da janela ("Summa" na biblioteca, "Livro — Summa" na leitura), nome na
  barra lateral e nas caixas de erro. As preferências e o cache continuam nos mesmos lugares (nada se perde).
- **Splash:** ao executar, aparece no centro da tela a arte `splash.png` (da pasta do programa), sem borda nem barra de
  título e com fundo transparente. Fica ~3 s (contados desde que aparece, enquanto a biblioteca é montada) e então abre
  a janela principal. Arte quadrada sem transparência é recortada em círculo. Cliques não fecham o splash.
- A mesma arte vira o ícone das janelas. Sem `splash.png` (ou com erro), o programa abre normal, sem splash.
- Se algo falhar durante a abertura, o splash é fechado antes do aviso de erro. Lógica em `leitor/splashlogic.py`.

  <img width="1600" height="900" alt="Captura de Tela (234)" src="https://github.com/user-attachments/assets/f20d21ba-5a3f-4ea6-b51b-6ef81e0c6187" />


## 0.13.0 — Coleções
- Novo link **⊞ Criar coleção** na tela inicial, ao lado de Configurações. Escolha um nome e marque os livros:
  serve para juntar os volumes de uma saga ou de um arco.
- A coleção aparece como uma caixa larga abaixo dos livros soltos: capas empilhadas, nome, quantidade de volumes e
  **Lido N%** (média do progresso dos volumes). Livros agrupados saem da estante solta.
- Clicar na caixa abre a coleção (volumes em ordem natural: Vol 2 antes de Vol 10). Lá dentro: ← Todos os livros,
  ✎ Editar coleção (renomear e trocar os livros) e ✕ Excluir coleção (os livros continuam na biblioteca).
- Botão direito num livro: Adicionar à coleção ▸ (lista + Nova coleção…) e Tirar da coleção. Botão direito na caixa:
  Abrir, Editar, Excluir.
- Um livro pertence a uma coleção só. Arquivos que sumiram do disco não contam. Dados em `collections` (QSettings, JSON).
- Lógica em `leitor/colecoes.py` (sem Qt, com testes); janela em `leitor/collection_dialog.py`.

## 0.12.1 — Barra lateral mais limpa
- Saíram da barra lateral o botão ⚙ e o botão "Abrir arquivo…". Abrir: Ctrl+O ou o link da tela inicial; configurações: Ctrl+, ou o link da tela inicial.

  <img width="1600" height="900" alt="Captura de Tela (95)" src="https://github.com/user-attachments/assets/1b4ae505-cce5-4bdb-a419-af6cc75fa03c" />


## 0.12.0 — Quatro temas e símbolos de texto
- **Temas:** Claro (cinza), Escuro, Sépia e Verde clássico. As paletas ficam em `leitor/palettes.py` (um dicionário
  `THEMES`); um tema novo é só mais uma entrada ali. O botão da barra lateral e **Ctrl+D** passam para o próximo tema;
  a escolha direta fica em Configurações. Quem tinha a preferência antiga `dark` é convertido sozinho (claro/escuro).
- **Mudança visual:** o "Claro" deixou de ser bege e virou cinza claro; o bege agora é o tema Sépia.
- **Símbolos:** nenhum emoji colorido. Todos os botões usam símbolos Unicode lineares, definidos em `leitor/icons.py`
  (⇨ ← → ↺ ↻ − + ▢ ↔ ☼ ☽ ¶ ›_ ⚙ ⌨). ⚙ e ⌨ levam o seletor U+FE0E para o Windows não pintá-los coloridos.
- **Tela inicial:** ao lado do título, ações em texto limpo: ⇨ Abrir arquivo…, ⌨ Atalhos, ⚙ Configurações.
- Testes de contraste (WCAG) para as quatro paletas e de "sem emoji" para os símbolos e o código.

## 0.11.2 — Log de erros com `logging` e aviso na tela
- Erros e exceções agora são registrados com o módulo `logging` do Python em **`erro_log.txt`, na mesma pasta de
  `run.py`** (se a pasta não aceitar gravação, na pasta de dados do usuário). Rotação em ~200 KB (`erro_log.txt.1`).
- Registra exceções não tratadas (com pilha completa, versão do Leitor e do Python), `logging.warning/error`,
  `warnings.warn`, texto de stderr quando não há terminal e mensagens críticas do Qt. Exceções em threads também.
- Pop-up discreto com ícone de aviso, uma linha com o erro e o botão **Abrir log** (no máx. 3 por sessão, nunca dois
  ao mesmo tempo; o resto vai só para o arquivo).
- Travamentos nativos (Qt/MuPDF) deixam a pilha em `erro_fatal.txt` (via `faulthandler`); na abertura seguinte o conteúdo
  vai para o log e o app avisa uma vez. Saída normal não deixa arquivo.
- `--console` mostra o log também no terminal. Antes o arquivo se chamava `erros.log` e usava a pasta do usuário.
- Pronto para `.pyw` e para `pyinstaller --noconsole` (a pasta do log passa a ser a do `.exe`).
- Testes novos, inclusive um travamento nativo de verdade em subprocesso; `tools/smoke_app.py` atualizado.

## 0.11.1 — Sem janela de terminal
- Novo `run.pyw`: duplo clique abre o Leitor sem terminal (a extensão `.pyw` usa `pythonw`).
- Mesmo iniciando por `run.py` / `python.exe`, no Windows o terminal aberto só para o programa é fechado sozinho
  (se o programa foi iniciado de dentro de um PowerShell/cmd/VS Code, nada é fechado). `--console` mantém o terminal.
- Sem terminal, erros não ficam invisíveis: aparecem numa caixa de mensagem e são gravados em `erros.log`
  (Windows: `%LOCALAPPDATA%\LeitorDeLivros\erros.log`; Mac: `~/Library/Logs/LeitorDeLivros`; Linux: `~/.local/state/leitor`).
  O arquivo é limitado a ~200 KB e, no máximo, 3 caixas de erro aparecem por sessão.
- Falhas ao iniciar (ex.: PySide6 não instalado) também avisam e gravam no log.
- Novos módulos: `crashlog.py` e `winconsole.py` (testados); `tools/smoke_app.py`.

## 0.11.0 — Atalhos de leitura no estilo SumatraPDF
Valem para quadrinhos (CBZ/CBR) e PDFs abertos como páginas.
- **Zoom:** `Ctrl+0` ajustar na página, `Ctrl+2` ajustar à largura, `Ctrl+1` tamanho real, `Ctrl++` / `Ctrl+-` ou
  `Ctrl` + roda do mouse (degraus de 10% a 800%), `Z` alterna página inteira ↔ largura. O ajuste escolhido é lembrado.
- **Aviso rápido** no canto da tela ("Zoom: Ajustar na Página", "Zoom: 125%", "Rotação: 90°"), como no Sumatra.
- **Girar:** `R` (direita) e `Shift+R` (esquerda).
- **Espaço / Page Down** rolam uma tela e, no fim da página, avançam (antes pulavam direto para a próxima página e
  escondiam o resto de páginas altas); `Shift+Espaço` / Page Up fazem o inverso. `N` / `P` = próxima / anterior.
- **Arrastar** a página com o mouse (cursor de mão); a posição na página é mantida ao dar zoom ou redimensionar.
- `Ctrl+G` ir para a página (também em PDFs com texto). `F11` tela cheia (Esc sai). `Ctrl+B` mostra/oculta a barra
  lateral. `Ctrl+0` em texto volta à fonte padrão. `F1` lista todos os atalhos.
- Barra lateral: botões "Página inteira", "Largura", girar e zoom −/+ quando o livro é em páginas.
- "Ajustar à largura" agora ocupa toda a largura da janela (antes era limitada a 1100 px).
- Páginas muito ampliadas são limitadas a ~40 milhões de pixels para não estourar a memória.
- Novos módulos: `viewmath.py` (contas de zoom/rolagem, testadas) e `shortcuts.py` (lista de atalhos da ajuda).
- Ferramentas de desenvolvimento em `tools/`: Qt de mentira para testar a lógica sem abrir a janela.

## 0.10.0 — PDFs digitalizados
- PDFs sem texto selecionável (digitalizados, só imagens) agora abrem como **páginas em imagem**, em vez de dar erro.
- As páginas são desenhadas só quando aparecem (abrir um PDF de centenas de páginas é instantâneo) e usam a mesma
  navegação dos quadrinhos: ← →, Espaço / Shift+Espaço, Home / End, rolagem e botões Anterior / Próxima.
- PDFs com camada de texto quase vazia (menos de ~25 caracteres por página) também são tratados como digitalizados.
- Configurações → PDFs: "Automático" ou "Sempre como páginas (imagem)" (útil para PDFs com figuras e diagramação).
- PDFs protegidos por senha agora mostram uma mensagem clara.
- Novo módulo `pdfpages.py`.

## 0.9.0 — Configurações (botão ⚙)
- Novo botão ⚙ na barra lateral (atalho `Ctrl+,`, `Cmd+,` no Mac) abre a janela de configurações.
- Ajustes aplicados ao vivo e salvos: tema, fonte, tamanho da fonte, espaço entre linhas (120–220%),
  largura da coluna de texto (520–1100 px) e texto justificado.
- Biblioteca: botões "Limpar cache de capas" e "Abrir pasta do cache"; "Restaurar padrões".
- Novo módulo `prefs.py`: valores padrão e validação das preferências (valores inválidos viram o padrão).
- Novo módulo `settings_dialog.py`.

## 0.8.0 — Reorganização em módulos
- O arquivo único `leitor_v3.py` virou o pacote `leitor/` (comportamento idêntico ao v0.7).
- Barra de rolagem horizontal de "Recentes" removida; títulos longos agora terminam em "…".
- Atalhos seguem a convenção do sistema (Abrir, Aumentar/Diminuir zoom); no Mac, Ctrl vira Cmd.
- Quadrinhos: `Shift+Espaço` volta uma página.
- Remover da biblioteca agora pede confirmação.
- Cache de capas é limpo na inicialização (capas de livros removidos ou alterados).
- Testes automatizados dos loaders e das capas (`python -m unittest discover -s tests -t .`).

## 0.7
O início do Summa
- Tela "Minha Biblioteca" com capas geradas em segundo plano.

  <img width="1456" height="819" alt="captura 1" src="https://github.com/user-attachments/assets/2dcd7e51-43f9-420f-adf2-facd8196da5b" />

  <img width="1456" height="819" alt="captura 2" src="https://github.com/user-attachments/assets/1a85230e-3df6-4287-a2d6-858c6c7fdb60" />


