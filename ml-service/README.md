# Card Identifier — Cantina SWU

Serviço Python de reconhecimento de cartas Star Wars Unlimited. Expõe uma API FastAPI que identifica a carta clicada num frame de webcam **pela arte**, comparando-a com um índice de todas as impressões (Standard, Hyperspace, Prestige, Showcase, foils...).

Pensado para a câmera olhando o playmat de cima: as cartas aparecem pequenas, em qualquer orientação, e o título nem sempre é legível. Por isso o caminho padrão não depende de OCR.

## Visão Geral do Pipeline

1. **Achar a carta no clique** (`card_segmenter.py`, `detect_swu.py`, `api_swu._candidate_crops`):
   - FastSAM-s segmenta a região em volta do clique (clique em qualquer ponto da carta) e fica com a máscara que contém o clique e tem formato de carta. O contorno vira um quadrilátero de 4 cantos, que segue rotação e inclinação da câmera. Cerca de 0,45 s em CPU. Quando acha, as etapas abaixo são puladas. Com o FastSAM carregado, se nenhuma carta (FastSAM ou contorno) contém o clique, a resposta é "não reconhecida" (`detected_card_id: null`) em ~1 s, sem as janelas às cegas, que pegavam a carta vizinha;
   - contorno da carta em volta do clique (`find_card_at`, retângulo girado em qualquer ângulo, retrato ou paisagem);
   - caixas do YOLOv5s (pesos COCO) e contornos gerais do frame, como apoio;
   - se nenhum contorno aparecer, janelas de vários tamanhos centradas no clique, em retrato e paisagem.
2. **Normalizar** (`preprocess.py`): corrige a perspectiva do contorno para uma carta plana.
3. **Identificar pela arte** (`classify_swu.py`): embedding CLIP do recorte em 0°, 90°, 180° e 270°, comparado com dois índices (imagens oficiais e as mesmas imagens degradadas como uma webcam as veria). Vence a maior similaridade. Impressões da mesma carta são agrupadas, então o top-5 traz 5 cartas diferentes.
   As 40 cartas mais parecidas são então conferidas ponto a ponto (`card_verifier.py`: SIFT + homografia, com a impressão mais parecida e a impressão padrão de cada carta). A carta certa costuma ter 100+ pontos casados e as erradas menos de 30, mesmo com a imagem lavada ou fora de cor. Um vencedor claro vai para o topo, com confiança mínima de 90%. Os versos dos líderes (lado unidade) também estão no índice (`<id>_back`) e retornam o id da carta.
4. **OCR do título** (opcional, `OCR_ENABLED=true`): leitura do título via EasyOCR, útil só para escanear cartas bem de perto.

Entry point: `api_swu.py` (`uvicorn api_swu:app`). Porta local padrão 5050 (`API_PORT`); no Docker é 5000.

## Pré-requisitos

- Python 3.10+
- Dependências em `requirements.txt` (FastAPI, uvicorn, torch/torchvision, `open_clip_torch`, `easyocr`, `opencv-python`, `ultralytics`)

## Instalação

```bash
cd ml-service
python -m venv venv
# Linux/Mac:
source venv/bin/activate
# Windows:
venv\Scripts\activate

pip install -r requirements.txt
```

## Executar

```bash
python api_swu.py
# ou
uvicorn api_swu:app --host 0.0.0.0 --port 5050
```

Disponível em `http://localhost:5050`. O YOLOv5s é baixado automaticamente via `torch.hub` no primeiro start.

O FastSAM precisa do arquivo `models/FastSAM-s.pt` (cerca de 23 MB). Para baixar:

```bash
python -c "from ultralytics import FastSAM; FastSAM('FastSAM-s.pt')"
# depois mova FastSAM-s.pt para ml-service/models/
```

Sem o arquivo o serviço sobe normalmente, sem o segmentador (`/health` → `models.segmenter: false`) e usando só a busca por contorno.

## Configuração

Todos os parâmetros ficam em `swu_config.py` e podem ser sobrescritos por variáveis de ambiente. Os principais:

| Variável | Default | Descrição |
|----------|---------|-----------|
| `DEVICE` | `cpu` | `cpu` ou `cuda` |
| `EMBEDDINGS_PATH` | `data/embeddings.npy` | Índice de embeddings pré-computados |
| `CARD_INDEX_PATH` | `data/card_index.json` | IDs das cartas (alinhados ao índice) |
| `CLIP_MODEL_NAME` | `ViT-B-32` | Modelo CLIP (ex.: `ViT-L-14` para mais precisão) |
| `CLIP_PRETRAINED` | `openai` | Pesos CLIP |
| `CONFIDENCE_THRESHOLD` | `0.75` | Limiar de `meets_threshold` na classificação |
| `YOLO_CONFIDENCE` | `0.25` | Confiança mínima do YOLO |
| `CARD_ASPECT_RATIO_MIN/MAX` | `0.55` / `0.80` | Proporção de carta aceita (lado menor/maior, qualquer orientação) |
| `CLASSIFY_ROTATIONS` | `true` | Compara o recorte nas 4 orientações |
| `USE_LOWRES_INDEX` | `false` | Usa também o índice de referência degradado (piorou nos testes com webcam real) |
| `VERIFY_ENABLED` | `true` | Confere os candidatos com SIFT + homografia |
| `VERIFY_CANDIDATES` | `40` | Quantas cartas conferir |
| `ART_WEIGHT` | `0` | Peso do índice só da ilustração (`scripts/build_art_index.py`); experimental |
| `DEBUG_DUMP_DIR` | vazio | Salva frame, recortes e notas de cada clique nesta pasta |
| `MULTI_SCALE_RATIOS` | `0.12,0.18,0.25,0.35` | Tamanhos (fração da altura do frame) das janelas em volta do clique |
| `MIN_CARD_FRAME_AREA_RATIO` | `0.004` | Área mínima de um contorno para contar como carta |
| `SEGMENTER_ENABLED` | `true` | Usa o FastSAM para achar o formato da carta no clique |
| `FASTSAM_WEIGHTS` | `models/FastSAM-s.pt` | Pesos do FastSAM |
| `FASTSAM_IMGSZ` | `640` | Resolução de entrada do FastSAM (maior = mais lento) |
| `OCR_ENABLED` | `false` | Liga o caminho de OCR do título (cartas bem de perto) |
| `OCR_TITLE_REGION_RATIO` | `0.20` | Fração superior do recorte usada no OCR |
| `OCR_MIN_CONFIDENCE` | `0.30` | Confiança mínima para aceitar texto do OCR |
| `OCR_GPU` | `false` | GPU para o EasyOCR |
| `SWUAPI_SEARCH_URL` | `https://www.swuapi.com/cards` | Busca de cartas por nome (parâmetro `name`) |

`GET /health` retorna a config efetiva e o modo operacional (`full_hybrid` / `embedding_only` / `degraded`).

## Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/health` | Status, modelos carregados e config |
| POST | `/detect` | Detecta regiões de carta (`file`) |
| POST | `/classify` | Identifica a carta no ponto clicado (`file`, `x`, `y` normalizados 0-1) |
| POST | `/detect-and-classify-all` | Detecta e classifica todas as cartas do frame |

## Índice de Referência (embeddings)

Arquivos em `data/`, todos alinhados pela mesma ordem de cartas:

- `embeddings.npy`: embeddings CLIP das imagens oficiais (uma linha por impressão)
- `embeddings_lowres.npy`: os mesmos, a partir das imagens reduzidas, borradas e comprimidas como uma webcam sobre a mesa
- `card_index.json`: IDs das cartas
- `card_catalog.json`: nome, subtítulo, set, número, variante e carta base de cada impressão

Quando sai uma coleção nova:

```bash
cd ml-service
python scripts/update_card_index.py --dry-run   # mostra quantas cartas faltam no índice
python scripts/update_card_index.py             # baixa as imagens novas e adiciona aos índices
```

O script baixa só o que falta, calcula os embeddings apenas das cartas novas, anexa aos dois índices, atualiza o catálogo e guarda cópia `.bak` dos arquivos anteriores. Depois **reinicie o ml-service** (os índices são carregados no startup). Opções: `--skip-download` (usa as imagens já em disco), `--rebuild` (recalcula tudo, necessário ao trocar `CLIP_MODEL_NAME`), `--catalog-only` (só o catálogo), `--device cuda`.

Para regerar só o índice de webcam: `python scripts/build_lowres_index.py`.

## Medir a precisão

`python scripts/benchmark_table.py --scenes 60 --compare` monta cenas sintéticas de playmat vistas de cima (cartas pequenas, giradas, com perspectiva, borrão, luz irregular e JPEG), clica numa carta e mede o acerto. `--save-examples 5` grava as cenas em `data/benchmark/` (caixa em verde, contorno em magenta). `--hard` usa playmat estampado com linhas, clique em qualquer ponto da carta e câmera inclinada; `--no-segmenter` desliga o FastSAM para comparar. Resultado medido com `--hard`: 90–100% de acerto top-1 com FastSAM (contorno com IoU médio 0,90), contra 48% sem ele, em ~0,8 s por clique.

## Testes

```bash
pytest -q
```

## Deploy (Docker)

```bash
docker build -t cantina-swu-ml .
docker run -p 5000:5000 cantina-swu-ml           # CPU
docker run --gpus all -p 5000:5000 cantina-swu-ml # GPU
```

## Notas sobre precisão

O maior fator de qualidade é a detecção: o YOLOv5s é genérico (COCO), então cartas mal enquadradas podem não ser detectadas e caem no fallback por contorno/multi-escala. Para melhorar: boa iluminação e enquadramento, usar GPU (`DEVICE=cuda`, `OCR_GPU=true`), e, para discriminação mais forte, trocar para `ViT-L-14` (regenerando os embeddings). Um YOLO treinado especificamente em cartas seria o próximo salto de qualidade.

## Licença

Código do projeto sob MIT. Inclui YOLOv5 (Ultralytics, AGPL-3.0) via `torch.hub` e arquivos utilitários vendorizados (`models/`, `utils/`, `segment/`, `hubconf.py`, `val.py`).
