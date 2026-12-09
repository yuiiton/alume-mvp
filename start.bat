@echo off
echo Iniciando backend e frontend...

start "Backend" cmd /k "cd /d backend && .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --reload"
start "Frontend" cmd /k "cd /d frontend && python -m http.server 5500"

echo Ambos iniciados.
pause