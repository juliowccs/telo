$ErrorActionPreference = "Stop"

$py = if (Test-Path "venv\Scripts\python.exe") { "venv\Scripts\python.exe" } else { "python" }

Write-Host "==> 1/4 py_compile..." -ForegroundColor Cyan
& $py -m py_compile paths.py database.py monitor.py backup.py updater.py server.py desktop.py

Write-Host "==> 2/4 pytest..." -ForegroundColor Cyan
& $py -m pytest -v

Write-Host "==> 3/4 Vite UI build..." -ForegroundColor Cyan
Push-Location ui
try {
    npm run build
} finally {
    Pop-Location
}

Write-Host "==> 4/4 Server smoke test..." -ForegroundColor Cyan
& $py -c "import json, threading, urllib.request, server; srv = server.create_server('127.0.0.1', 0); t = threading.Thread(target=srv.serve_forever, daemon=True); t.start(); port = srv.server_port; data = json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/api/status', timeout=5).read().decode()); assert data['app'] == 'Telo', data; print('SMOKE OK:', data); srv.shutdown(); srv.server_close()"

Write-Host "==> Todos os checks passaram!" -ForegroundColor Green
