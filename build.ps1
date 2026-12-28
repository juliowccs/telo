param(
    [string]$Version = "0.1.0"
)

$ErrorActionPreference = "Stop"

Write-Host "==> Build frontend Vite (ui/dist)..." -ForegroundColor Cyan
Push-Location ui
try {
    npm ci
    npm run build
} finally {
    Pop-Location
}

Write-Host "==> Sincronizando APP_VERSION=$Version em paths.py..." -ForegroundColor Cyan
$pathsContent = Get-Content -Raw -Encoding UTF8 paths.py
$pathsContent = [regex]::Replace(
    $pathsContent,
    'os\.getenv\("TELO_VERSION",\s*"[^"]+"\)',
    "os.getenv(`"TELO_VERSION`", `"$Version`")"
)
[System.IO.File]::WriteAllText((Resolve-Path paths.py), $pathsContent, [System.Text.UTF8Encoding]::new($false))

Write-Host "==> Build PyInstaller (Telo.exe)..." -ForegroundColor Cyan
pyinstaller --noconfirm --noconsole --onedir --name Telo --icon=assets\telo.ico --add-data "ui\dist;ui\dist" --add-data "assets\telo.ico;assets" desktop.py

Write-Host "==> Build Inno Setup (output/Telo-Setup.exe)..." -ForegroundColor Cyan
if (-not (Get-Command iscc -ErrorAction SilentlyContinue)) {
    throw "Inno Setup (iscc) nao encontrado. Instale com: winget install JRSoftware.InnoSetup"
}
iscc "/DMyAppVersion=$Version" installer.iss

Write-Host "==> Concluido: output/Telo-Setup.exe" -ForegroundColor Green
