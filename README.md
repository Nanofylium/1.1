# Video Creator

Programa para Windows (`VideoCreator.exe`) que pega **uma imagem** e cria um **vídeo MP4 de 15 segundos** com um movimento suave de câmera (zoom / pan). O ffmpeg já vem dentro do `.exe`, então não é preciso instalar nada.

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
| Efeito   | `zoom-in`, `zoom-out`, `pan`, `nenhum`    | zoom-in      |

**Pela linha de comando:**

```
VideoCreator.exe foto.jpg
VideoCreator.exe foto.jpg -r vertical -e zoom-out -o reels.mp4
VideoCreator.exe foto.jpg -d 30
```

Sem `-o`, o vídeo é salvo ao lado da imagem como `foto_video.mp4`.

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
pip install -r requirements.txt pillow pytest
python -m pytest -q
```
