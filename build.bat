@echo off
REM Gera dist\VideoCreator.exe no Windows (precisa do Python 3.10+ instalado)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if not exist models\depth_anything_v2_small.onnx (
  echo Baixando o modelo de profundidade...
  curl -L -o models\depth_anything_v2_small.onnx https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx
)
python -m PyInstaller --noconfirm --clean VideoCreator.spec
echo.
echo Pronto: dist\VideoCreator.exe
pause
