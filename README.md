<img width="512" height="512" alt="Summa logo" src="https://github.com/user-attachments/assets/4a9eddd8-161b-49ee-889f-65ddda375998" />

# Summa

**Leitor portátil de HQs e mangás em PySide6.**
Abra seus quadrinhos, livros e documentos em uma biblioteca organizada, com leitura fluida, sem terminal e sem instalação complicada.

![Versão](https://img.shields.io/badge/vers%C3%A3o-0.19.9-blue)
![Python](https://img.shields.io/badge/python-3.14-informational)
![Plataformas](https://img.shields.io/badge/plataformas-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

---

## Sobre

O Summa é um leitor desktop feito para quem lê quadrinhos e mangás, mas que também abre livros e documentos. Ele cuida da sua biblioteca, lembra onde você parou e abre direto, sem tela de carregamento. Funciona em Windows, Linux e macOS e roda de forma portátil: um clique no instalador e ele está pronto.

## Principais recursos

### Leitura fluida
- **Quadrinhos e mangás:** CBZ e CBR, com modos de ajuste (página inteira, largura, zoom livre), rotação e arrastar para mover.
- **Virada de página em 3D:** animação opcional, que pode ser desligada em Configurações.
- **PDFs digitalizados:** abertos como páginas de imagem, no mesmo leitor dos quadrinhos.
- **Atalhos de teclado** no estilo de leitores clássicos; a lista completa fica em **F1**.
- Memória de leitura: o Summa lembra a página e o progresso de cada livro.

### Organização da biblioteca
- **Estante e galeria 3D** com as capas dos seus livros.
- **Coleções:** agrupe volumes de uma série e acompanhe o percentual lido.
- **Pesquisa instantânea** na barra lateral (Ctrl+F): ignora maiúsculas e acentos e olha título e nome do arquivo.
- Biblioteca ordenada pelos livros abertos mais recentemente.

### Muitos formatos
PDF, EPUB, MOBI, AZW3, FB2, TXT, MD, RTF, HTML, CHM, DOC, DOCX, PPT, PPTX, DJVU, CAJ, CBZ e CBR.
Alguns formatos dependem de ferramentas externas instaladas no computador (por exemplo, o LibreOffice para arquivos do Office antigos).

### Multiplataforma e portátil
- Windows, Linux e macOS com o mesmo código.
- Roda sem terminal; erros ficam registrados em `erro_log.txt`.
- Instaladores prontos, além de opções de empacotamento: `Summa.exe` (Windows) e `.AppImage` (Linux).

### Acessibilidade e conforto
- 4 temas: claro, escuro, sépia e verde.
- Modos para daltonismo, cor personalizada com transparência e foto de fundo.
- Recursos para leitura neurodivergente: fonte OpenDyslexic, régua de foco e camada sensorial.
- Opção de reduzir movimento.
- Interface em 9 idiomas: português, inglês, japonês, alemão, espanhol, francês, italiano, coreano e chinês.

## Pré-requisitos

- **Python 3.14** (os instaladores procuram e, se faltar, ajudam a instalar).
- **Conexão com a internet** na primeira execução, para baixar as dependências.
- **Linux:** em algumas distribuições é preciso a biblioteca `libxcb-cursor0` (Ubuntu/Debian: `sudo apt install libxcb-cursor0`).
- Dependências (instaladas automaticamente): PySide6, PyMuPDF, EbookLib, unrar2-cffi, markdown, striprtf, Pillow, python-docx e python-pptx. A lista está em `requirements.txt`.

## Solução de problemas

- **O programa fecha logo ao abrir:** veja o arquivo `erro_log.txt` (na pasta do programa; no AppImage, em `~/.local/state/leitor/`).
- **Erro de "xcb" ou "Qt platform plugin" no Linux:** instale `libxcb-cursor0`.
- **O ícone antigo continua no atalho (Windows):** apague o `Summa.lnk` e abra o Summa de novo para recriá-lo.
- **Para depurar com terminal:** rode o programa com a opção `--console`.

## Estrutura do projeto

| Item | Função |
|---|---|
| `leitor/` | Código do aplicativo (interface, leitores de formato, idiomas) |
| `assets/` | Ícones e fontes |
| `tests/` e `tools/` | Testes automatizados e verificações |
| `requirements.txt` | Dependências |
| `CHANGELOG.md` | Histórico de versões |
| `ARCHITECTURE.md` | Visão geral da arquitetura |

## 🤖 Engenharia e Co-Autoria por IA

Este ecossistema foi construído de forma independente com o suporte estratégico do **Anthropic Claude (AI Co-Pilot)** modelo usando Sonnet 5.5 e Esforço médio e modo de permissão Manual e tbm foi usando somente o plano gratuido do claude nesse projeito. A inteligência artificial atuou ativamente como parceira de desenvolvimento em:
- **Arquitetura de Software:** Estruturação de classes e organização multiplataforma do PySide6.
- **Automação de Ambientes:** Escrita e refinamento dos scripts automatizados `.sh` (Linux/macOS) e `.bat` (Windows).
- **Resolução de Problemas:** Diagnóstico rápido de bugs de bibliotecas de baixo nível (como erros de compilação e permissões de ícones do sistema de arquivos).
- **Documentação:** Auxílio na formatação e polimento técnico dos arquivos de governança do projeto.

  ## ☕ Apoie o Projeto
Este projeto é gratuito e de código aberto (licença MIT). Se ele te ajudou ou você quiser apoiar o desenvolvimento das próximas atualizações, qualquer contribuição via **Pix** é muito bem-vinda:

**Chave Pix (Aleatória - PicPay):**
```
b74f0a0e-e401-41e8-a38d-0d8cad690b1b
```

## Histórico de versões

Veja o [CHANGELOG.md](CHANGELOG.md).

## Licença

Distribuído sob a **Licença MIT**. Consulte o arquivo [LICENSE](LICENSE).

Copyright (c) 2026 soluen36-hub contributors
