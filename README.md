<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="ui/public/brand/telo-logo-light.svg" />
  <source media="(prefers-color-scheme: light)" srcset="ui/public/brand/telo-logo-dark.svg" />
  <img alt="Telo" src="ui/public/brand/telo-logo-light.svg" width="220" />
</picture>

**Monitor de promoções no Telegram em tempo real com alertas push via ntfy.sh**

Acompanhe canais, grupos e pastas do Telegram automaticamente, identifique ofertas por palavras-chave, agrupe produtos semelhantes e receba notificações instantâneas no celular ou pelo painel web/desktop.

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Telethon](https://img.shields.io/badge/Telegram-Telethon-26A5E4?logo=telegram&logoColor=white)](https://docs.telethon.dev/)
[![ntfy](https://img.shields.io/badge/Push-ntfy.sh-338888)](https://ntfy.sh/)

</div>

---

## ✨ Funcionalidades

- **Monitoramento em tempo real:** escuta mensagens dos seus chats, grupos e canais do Telegram via **Telethon**.
- **Alertas push urgentes:** envia notificações instantâneas para o seu celular através do **ntfy.sh**.
- **Filtros flexíveis:** selecione palavras-chave, uma pasta específica do Telegram (`TELEGRAM_FOLDER`) ou uma lista de chats/canais (`ALLOWED_CHATS`).
- **Similaridade de produtos:** agrupa ofertas parecidas automaticamente usando **RapidFuzz**, facilitando comparar preços ao longo do tempo.
- **Histórico local:** armazena promoções, preços e produtos em SQLite (`promos.db`) e registra logs em `monitor.log`.
- **Múltiplos modos de uso:** rode como app **Desktop (WebView2)**, **servidor Web**, container **Docker** ou direto no **terminal**.
- **Instalador Windows:** script pronto (`build.ps1`) para empacotar o app com PyInstaller e Inno Setup.

---

## 📋 Pré-requisitos

### 1. Obter `TELEGRAM_API_ID` e `TELEGRAM_API_HASH`
1. Acesse [my.telegram.org](https://my.telegram.org) e entre com seu número de telefone.
2. Abra **API development tools** e crie um novo aplicativo (nome e plataforma livres).
3. Copie o **App api_id** e o **App api_hash**.

### 2. Configurar o ntfy no celular
1. Instale o aplicativo **ntfy** ([Android](https://play.google.com/store/apps/details?id=io.heckel.ntfy) / [iOS](https://apps.apple.com/app/ntfy/id1625396347)).
2. Toque em **+** para se inscrever em um tópico.
3. Escolha um nome único e difícil de adivinhar (ex.: `promo-monitores-seu-nome-9821`).
4. Use esse mesmo nome na variável `NTFY_TOPIC`.

---

## 🚀 Como usar (Usuário final)

Você **não** precisa instalar Python, Node.js nem clonar o repositório para usar o Telo.

### Opção 1: Instalador Windows (`.exe`)
1. Baixe o `Telo-Setup.exe` mais recente em **[Releases](https://github.com/juliowccs/telo/releases)**.
2. Execute o instalador e abra o **Telo**.
3. Pela própria interface, preencha seu `TELEGRAM_API_ID`, `TELEGRAM_API_HASH` e `NTFY_TOPIC` e faça o login na sua conta do Telegram (código + senha 2FA, se houver).
4. Seus dados (`.env`, `promos.db`, `rules.json`, sessão e logs) ficam salvos automaticamente em `%APPDATA%\Telo`.

### Opção 2: Docker (self-hosted)
```bash
git clone https://github.com/juliowccs/telo.git
cd telo
docker compose up -d --build
```
O painel sobe na porta `8000` e persiste os dados em `./data` (mapeado para `/data` via `TELO_DATA_DIR`).

---

## 🛠️ Desenvolvimento (Código-fonte)

Siga os passos abaixo apenas se quiser rodar pelo código, contribuir ou gerar o executável.

### 1. Instalar dependências
```bash
git clone https://github.com/juliowccs/telo.git
cd telo

python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

pip install -r requirements.txt
```

### 2. Configurar o `.env`
```bash
copy .env.example .env  # Windows
# cp .env.example .env  # Linux/macOS
```

> **Primeiro login:** pela interface do **Telo** (`desktop.py` / `server.py`), é possível autenticar sua conta do Telegram diretamente pela UI (envio de código + senha 2FA). Se preferir usar o **terminal**, faça o login inicial antes:
> ```bash
> python monitor.py --test
> ```
> Depois disso, a sessão fica salva em `monitor_session.session`.

### 3. Executar em modo dev

**App Desktop (WebView2):**
```bash
cd ui && npm ci && npm run build && cd ..
python desktop.py
```

**Servidor Web (local):**
```bash
cd ui && npm ci && npm run build && cd ..
python server.py
```
Por padrão, o servidor sobe na porta `8000` (configurável via `TELO_PORT`).

**Terminal (CLI):**
```bash
python monitor.py
```

---

## ⚙️ Referência de variáveis de ambiente

No app `.exe` essas configurações são feitas pela interface. Em modo dev, Docker ou CLI, use o `.env`:

| Variável | Obrigatória | Padrão | Descrição |
| :--- | :---: | :--- | :--- |
| `TELEGRAM_API_ID` | Sim | — | ID numérico do seu app em [my.telegram.org](https://my.telegram.org). |
| `TELEGRAM_API_HASH` | Sim | — | Hash secreto do seu app no Telegram. |
| `NTFY_TOPIC` | Sim | — | Nome do tópico secreto configurado no app **ntfy**. |
| `NTFY_SERVER` | Não | `https://ntfy.sh` | URL do servidor ntfy (útil para instâncias *self-hosted*). |
| `KEYWORDS` | Não | — | Palavras-chave separadas por vírgula (*case-insensitive*). Também sincronizada a partir de `rules.json` quando você edita regras pela interface. |
| `TELEGRAM_FOLDER` | Não | — | Nome exato da pasta do Telegram a monitorar (ex.: `Promo`). |
| `ALLOWED_CHATS` | Não | — | IDs, nomes ou usernames separados por vírgula. Vazio = monitora todos os chats. |
| `TELO_HOST` | Não | `0.0.0.0` | Endereço de bind do servidor web (`server.py`). |
| `TELO_PORT` | Não | `8000` | Porta HTTP do servidor web (`server.py`). |
| `TELO_DATA_DIR` | Não | *(auto)* | Diretório dos dados (`.env`, `promos.db`, `rules.json`, sessão e logs). No app empacotado usa `%APPDATA%\Telo`; em dev usa a raiz do projeto. |

---

## 📦 Build do instalador (Windows)

Com **Node.js**, **PyInstaller** e **Inno Setup** (`iscc`) instalados:

```powershell
.\build.ps1 -Version "0.1.0"
```

O instalador final é gerado em `output/Telo-Setup.exe`.

---

## 🗂️ Estrutura do projeto

```text
telo/
├── ui/                  # Interface React + TypeScript + Vite + Tailwind CSS
├── docs/                # Documentação e planos técnicos
├── server.py            # Servidor HTTP local e API do painel
├── desktop.py           # Wrapper desktop com PyWebView (Edge Chromium)
├── monitor.py           # Listener do Telegram (Telethon) e envio via ntfy.sh
├── database.py          # Camada SQLite (promoções, preços e produtos)
├── similarity.py        # Agrupamento por similaridade com RapidFuzz
├── backup.py            # Rotinas de backup de dados
├── updater.py           # Verificação/rotinas de atualização
├── paths.py             # Resolução de caminhos de dados
├── Dockerfile           # Build multi-stage (UI + Python)
├── docker-compose.yml   # Configuração pronta para self-hosting
├── build.ps1            # Build da UI, PyInstaller e Inno Setup
└── installer.iss        # Script do instalador Windows (Inno Setup)
```

---

## 🔒 Segurança e privacidade

- Nunca compartilhe nem faça commit do arquivo `.env` (contém seu `API_ID`, `API_HASH` e tópico do `ntfy`).
- Nunca compartilhe o arquivo `monitor_session.session`, pois ele concede acesso autenticado à sua conta do Telegram.
- Prefira um `NTFY_TOPIC` longo e aleatório, já que tópicos públicos no `ntfy.sh` podem ser lidos por quem souber o nome exato.

---

## 🙏 Créditos e tecnologias

Desenvolvido por **[juliowccs](https://github.com/juliowccs)**.

Este projeto utiliza e agradece às seguintes ferramentas e bibliotecas de código aberto:

- **[Telethon](https://github.com/LonamiWebs/Telethon)** — cliente MTProto em Python para a API do Telegram.
- **[ntfy.sh](https://ntfy.sh/)** — serviço simples de notificações push via HTTP.
- **[RapidFuzz](https://github.com/rapidfuzz/RapidFuzz)** — correspondência aproximada de texto de alta performance.
- **[React](https://react.dev/)**, **[Vite](https://vite.dev/)**, **[Tailwind CSS](https://tailwindcss.com/)** e **[Lucide Icons](https://lucide.dev/)** — interface web moderna.
- **[pywebview](https://pywebview.flowrl.com/)** — janela desktop nativa com Edge Chromium (WebView2).
- **[python-dotenv](https://github.com/theskumar/python-dotenv)** e **[Requests](https://requests.readthedocs.io/)** — configuração e requisições HTTP.
- **[PyInstaller](https://pyinstaller.org/)** e **[Inno Setup](https://jrsoftware.org/isinfo.php)** — empacotamento e instalador para Windows.

---

<div align="center">
  Feito para não perder aquela promoção relâmpago.
</div>
