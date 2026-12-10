@echo off
REM Gera dist\VideoCreator.exe no Windows (precisa do Python 3.10+ instalado)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean VideoCreator.spec
echo.
echo Pronto: dist\VideoCreator.exe
pause
