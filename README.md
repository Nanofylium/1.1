# Video Creator

Programa para Windows (`VideoCreator.exe`) com dois modos:

1. **Vídeo de um tema (estilo Manus):** você escreve um pedido, como "explique em 1 minuto como funciona a energia solar", e o programa faz tudo: roteiro com IA, vídeos de banco gratuitos, narração em português, legendas, música e montagem em MP4.
2. **Foto → vídeo:** uma imagem vira um vídeo de 15 segundos com efeito 3D.

## Modo tema (estilo Manus)

Fluxo inspirado no projeto open source [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) (MIT), refeito para caber em um único `.exe`:

| Etapa | Como é feito |
|-------|--------------|
| Roteiro | Claude (chave da Anthropic), OpenAI ou qualquer API compatível, incluindo **Ollama local e grátis**. Ou o seu próprio texto, sem IA. |
| Imagens | Vídeos gratuitos do [Pexels](https://www.pexels.com/api/) (chave grátis), ou suas fotos e vídeos de uma pasta (fotos ganham o efeito 3D). Sem nenhum dos dois, usa fundos animados. |
| Narração | [edge-tts](https://github.com/rany2/edge-tts): vozes neurais gratuitas em português (precisa de internet). Sem internet, usa a voz instalada no Windows. |
| Legendas | Estilo karaokê: a palavra falada fica amarela, sincronizada com a narração. |
| Montagem | ffmpeg: transições suaves, título na abertura, música de fundo opcional com volume baixo. |

Na tela, **Ver roteiro antes** mostra o roteiro da IA para você editar antes de criar o vídeo. Se o Pexels não tiver vídeo para uma cena, o programa usa uma foto do Pexels com efeito 3D.

Configure as chaves na aba **Configurações** (ficam em `%APPDATA%\VideoCreator\config.json`) ou pelas variáveis `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` e `PEXELS_API_KEY`.

Pela linha de comando:

```
VideoCreator.exe tema "curiosidades sobre o oceano" -d 60
VideoCreator.exe tema "dicas de produtividade" -r vertical --musica fundo.mp3
VideoCreator.exe tema --texto narracao.txt --pasta C:\MinhasFotos
```

No `--texto`, cada parágrafo vira uma cena. Para escolher o vídeo de banco de uma cena, termine o parágrafo com palavras-chave em inglês entre colchetes: `O mar é imenso. [ocean, waves]`.

## Modo foto → vídeo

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

Com música de fundo (ex.: capa de um single com a faixa, começando no refrão aos 45 s):

```
VideoCreator.exe capa.jpg -r quadrado -m faixa.mp3 --inicio-musica 45
VideoCreator.exe capa.jpg -r quadrado -m faixa.mp3 --inicio-musica refrao
```

Com `refrao`, o programa analisa a música e começa no refrão sozinho: procura o trecho que mais se repete ao longo da faixa e que tem mais energia (mesma ideia do pychorus).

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
