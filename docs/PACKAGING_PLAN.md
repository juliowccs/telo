# Plano de Empacotamento e CI/CD — Telo

Documento de referência para empacotar o **Telo** como instalador Windows (`.exe`) e imagem Docker com UI web integrada.

## 1. Estrutura atual (pronta)

| Componente | Arquivo | Função |
|---|---|---|
| Caminhos persistentes | `paths.py` | Prioriza `TELO_DATA_DIR` (Docker) → `%APPDATA%\Telo` (Windows empacotado) → raiz do projeto (dev) |
| Banco SQLite | `database.py` | Usa `paths.DB_PATH` (`promos.db`) |
| Backup / Restore | `backup.py` | `export_backup()` (hot backup SQLite + `.env` + `.session` em `.zip`) e `import_backup()` |
| Check de atualização | `updater.py` | Consulta `releases/latest` no GitHub Releases (`-Setup.exe`) |
| Servidor web + API | `server.py` | Stdlib `ThreadingHTTPServer` (~5–10 MB RAM) servindo `ui/dist` e `/api/*` |
| Docker | `Dockerfile`, `docker-compose.yml` | Multi-stage (`node:22-slim` → `python:3.12-slim`), porta `8000`, volume `./data:/data` |
| Build Windows | `build.ps1`, `installer.iss` | PyInstaller (`--onedir`) + Inno Setup → `output/Telo-Setup.exe` |
| CI/CD | `.github/workflows/release.yml` | Tag `v*` ou manual: gera `Telo-Setup.exe` (GitHub Release) + push Docker no GHCR |

### Arquivos persistentes em `DATA_DIR`
- `.env`
- `monitor_session.session`
- `promos.db`
- `monitor.log`

## 2. Build local

### Windows (`.exe` + instalador)
Pré-requisitos (uma vez):
```powershell
pip install pyinstaller
winget install JRSoftware.InnoSetup
```
Gerar instalador:
```powershell
.\build.ps1 -Version 0.1.0
```
Saída esperada: `output/Telo-Setup.exe`.

### Docker (UI web na porta `8000`)
```powershell
docker compose up -d --build
# Acessar http://localhost:8000
```

## 3. Releases e atualizações

- **CI/CD automático:** ao criar e dar push em uma tag `vX.Y.Z`:
  1. GitHub Actions builda `Telo-Setup.exe` e anexa na GitHub Release.
  2. GitHub Actions builda e publica a imagem Docker em `ghcr.io/<owner>/<repo>`.
- **Atualização no Windows:** o app consulta `updater.check_for_update()`. Ao executar o novo `Telo-Setup.exe` por cima, os binários são atualizados preservando `%APPDATA%\Telo`.

## 4. Checklist para gerar o executável com backend integrado

- [x] Renomear projeto para **Telo**.
- [x] Centralizar diretórios em `paths.py` (`TELO_DATA_DIR` / `%APPDATA%\Telo`).
- [x] Criar `backup.py` e `updater.py`.
- [x] Criar `server.py` (SPA `ui/dist` + API leve em stdlib).
- [x] Configurar `Dockerfile`, `docker-compose.yml`, `build.ps1`, `installer.iss` e `.github/workflows/release.yml`.
- [x] Acoplar start/stop do `monitor.py` em background dentro do `server.py` (+ endpoints `/api/monitor/start`, `/api/monitor/stop`).
- [x] Adicionar endpoint `POST /api/backup/import` no `server.py`.
- [ ] Conectar a UI Vite (`ui/`) aos endpoints `/api/*`.
- [x] Definir entrypoint do executável Windows: janela nativa **WebView2** (`desktop.py` com `pywebview` abrindo `http://127.0.0.1:<port>`).
- [x] Adicionar ícone `.ico` ao PyInstaller e ao `installer.iss`.
- [x] Garantir `build/`, `dist/`, `output/`, `*.spec` e `data/` no `.gitignore`.
