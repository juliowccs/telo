# Plano de Empacotamento e Instalador Windows (`.exe`)

Documento de referência para empacotar o **Telegram Promo Monitor** como instalador desktop local, sem depender de CI/CD.

## 1. Ajuste de diretórios antes de empacotar

Quando instalado em `C:\Program Files\PromoMonitor\`, o Windows bloqueia escrita para usuários comuns.

Criar um helper central (ex: `get_data_dir()`):
- **Dev (script Python):** mantém os arquivos na pasta do projeto (`Path(__file__).resolve().parent`).
- **Empacotado (`getattr(sys, "frozen", False)`):** usa `%APPDATA%\PromoMonitor` (criando a pasta se não existir).

Arquivos que devem ir para `data_dir`:
- `.env`
- `monitor_session.session`
- `promos.db`
- `monitor.log`

## 2. Build local (PyInstaller + Inno Setup)

### Pré-requisitos (instalar uma vez)
```powershell
pip install pyinstaller
winget install JRSoftware.InnoSetup
```

### Etapa A — Gerar pasta executável (`--onedir`)
Preferir `--onedir` em vez de `--onefile` ao usar instalador (abertura mais rápida e menos falso positivo em antivírus).
```powershell
pyinstaller --noconsole --onedir --name PromoMonitor --collect-all customtkinter app.py
```
Saída esperada: `dist/PromoMonitor/PromoMonitor.exe`.

### Etapa B — Gerar instalador (`Inno Setup`)
Criar `installer.iss` apontando para `dist\PromoMonitor\*`:
- Instala em `{autopf}\PromoMonitor`
- Cria atalho no Menu Iniciar e (opcional) Área de Trabalho
- Checkbox opcional para **iniciar com o Windows**
- Desinstalador automático

Compilar com:
```powershell
iscc installer.iss
```
Saída esperada: `output/PromoMonitor-Setup.exe`.

### Etapa C — Script único (`build.ps1`)
Automatizar as etapas A e B em um único comando `.\build.ps1`.

## 3. Publicação no GitHub Releases (grátis, sem Actions)
Upload manual pela página **Releases** do repositório ou via GitHub CLI:
```powershell
gh release create v1.0.0 output/PromoMonitor-Setup.exe --title "v1.0.0" --notes "Primeira release Windows"
```

*(Nota: em repositórios públicos, GitHub Actions tem minutos gratuitos ilimitados caso queira automatizar depois.)*

## 4. Checklist futuro (pós-refino da UI)
- [ ] Adicionar ícone `.ico` ao app e ao instalador (`--icon=assets/icon.ico`).
- [ ] Garantir fluxo de login inicial do Telegram dentro da UI (sem depender de terminal).
- [ ] Migrar caminhos de escrita para `%APPDATA%\PromoMonitor` quando `sys.frozen` for `True`.
- [ ] Adicionar `build/`, `dist/`, `output/` e `*.spec` ao `.gitignore`.
- [ ] Criar `installer.iss` e `build.ps1`.
