
@echo off

cd /d "%~dp0"

echo Starting GCC Backend...

start "GCC Backend" /D "%~dp0backend" cmd /k "set PYTHONPATH=%~dp0backend\chroma_patch_test;%%PYTHONPATH%% && python -m uvicorn main:app --reload --port 8000"

timeout /t 5 /nobreak >nul

echo Starting GCC Frontend...

start "GCC Frontend" /D "%~dp0frontend" cmd /k "npm run dev"

echo.
echo Backend: http://127.0.0.1:8000
echo Frontend: http://localhost:5173

pause
