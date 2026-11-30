@echo off
setlocal
pushd "%~dp0"
set "PYINSTALLER_CONFIG_DIR=%~dp0build\cache"

if not exist .venv\Scripts\python.exe (
    python -m venv .venv
    if errorlevel 1 goto falha
)

.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt PyInstaller==6.22.3
if errorlevel 1 goto falha

.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm --windowed --name ConversorArquivos ^
    --icon "%~dp0conversor.ico" --add-data "%~dp0conversor.ico;." --contents-directory _interno ^
    --collect-data tkinterdnd2 --collect-data imageio_ffmpeg --collect-all pypdfium2_raw ^
    --hidden-import markdown.extensions.tables --hidden-import markdown.extensions.fenced_code ^
    --specpath build --workpath build\pyinstaller app.py
if errorlevel 1 goto falha

popd
exit /b 0

:falha
popd
exit /b 1
