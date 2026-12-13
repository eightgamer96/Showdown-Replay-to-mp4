@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
py --version >nul 2>nul && set "PY=py"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY (
  echo No encuentro Python. Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH".
  pause
  exit /b 1
)
echo Instalando dependencias...
%PY% -m pip install --upgrade -r requirements.txt pyinstaller || goto error
echo Creando el ejecutable...
%PY% -m PyInstaller --noconfirm --onefile --windowed --name ShowdownReplayToMP4 --icon assets\icon.ico --add-data "assets;assets" --collect-data sv_ttk --collect-binaries imageio_ffmpeg app.py || goto error
echo.
echo Listo: dist\ShowdownReplayToMP4.exe
explorer dist
pause
exit /b 0
:error
echo.
echo Ha habido un error. Revisa los mensajes de arriba.
pause
exit /b 1
