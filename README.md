# Video Creator

Programa para Windows (`VideoCreator.exe`) que pega **uma imagem** e cria um **vídeo MP4 de 15 segundos** com **efeito 3D**: o programa calcula a profundidade da foto com IA (roda no próprio PC, sem internet) e move a câmera, então o que está perto se desloca mais que o fundo e a imagem parece ganhar vida. O ffmpeg e o modelo de IA já vêm dentro do `.exe`, então não é preciso instalar nada.

A imagem aparece inteira, centralizada, sobre um fundo desfocado da própria imagem, então funciona com fotos de qualquer proporção.

## Como baixar o .exe

1. Abra a aba **Actions** do repositório e clique na execução mais recente do workflow **Build**.
2. Em **Artifacts**, baixe `VideoCreator-windows` e extraia o `VideoCreator.exe`.

Quando uma tag `v*` (ex.: `v1.0.0`) é enviada, o `.exe` também é publicado na aba **Releases**.

## Como usar

**Com janela:** dê dois cliques no `VideoCreator.exe`, escolha a imagem, ajuste se quiser e clique em **Gerar vídeo**.

| Opção    | Valores                                   | Padrão       |
|----------|-------------------------------------------|--------------|
| Duração  | segundos                                  | 15           |
| Formato  | `horizontal` (1920x1080), `vertical` (1080x1920), `quadrado` (1080x1080) | horizontal |
| Efeito   | `3d`, `zoom-in`, `zoom-out`, `pan`, `nenhum` | 3d        |

**Pela linha de comando:**

```
VideoCreator.exe foto.jpg
VideoCreator.exe foto.jpg -r vertical -e zoom-out -o reels.mp4
VideoCreator.exe foto.jpg -d 30
```

Sem `-o`, o vídeo é salvo ao lado da imagem como `foto_video.mp4`.

O efeito 3D leva mais ou menos 2 vezes a duração do vídeo para ficar pronto em um PC comum (cerca de 30 s para 15 s em 1080p). Os outros efeitos são mais rápidos.

## Rodar a partir do código

```
pip install -r requirements.txt
python run.py            # abre a janela
python run.py foto.jpg   # linha de comando
```

## Gerar o .exe no seu PC

No Windows, com Python 3.10+ instalado, execute `build.bat`. O arquivo sai em `dist\VideoCreator.exe`.

## Testes

```
pip install -r requirements.txt pytest
python -m pytest -q
```

## Créditos

Profundidade: [Depth Anything V2 Small](https://github.com/DepthAnything/Depth-Anything-V2) (Apache-2.0), versão ONNX de `onnx-community/depth-anything-v2-small`.
