# ml-service — reconhecimento de cartas

API FastAPI que identifica a carta de Star Wars Unlimited clicada num frame de webcam, **pela arte**. Ela compara a carta com as imagens oficiais de todas as impressões (Standard, Hyperspace, Prestige, Showcase, foils, verso dos líderes). Roda em CPU e não precisa de nenhum modelo treinado para o projeto.

## Como funciona

| # | Etapa | Módulo |
|---|-------|--------|
| 1 | **Achar a carta sob o clique.** O FastSAM-s segmenta a região em volta do clique e fica com a máscara que contém o clique e tem formato de carta; máscaras dentro de outra carta (caixa da ilustração) são descartadas. Sem resultado, tenta contornos OpenCV. Nenhuma carta sob o clique = "não reconhecida". | `card_segmenter.py`, `detect_swu.py`, `recognition.py` |
| 2 | **Endireitar.** Os 4 cantos do contorno passam por correção de perspectiva (desfaz inclinação da câmera e rotação da carta). | `preprocess.py` |
| 3 | **Pré-selecionar (CLIP).** Embedding CLIP ViT-B-32 do recorte em 0/90/180/270°, comparado com o índice (~11.300 imagens). Impressões da mesma carta são agrupadas. | `classify_swu.py` |
| 4 | **Conferir (SIFT + homografia).** As 40 cartas mais parecidas (a impressão mais parecida e a padrão de cada uma) são conferidas ponto a ponto. A certa tem 100+ pontos casados, as erradas menos de 30, mesmo com imagem lavada. Um vencedor claro vai para o topo (`method: artwork_verified`, confiança mínima 90%). | `card_verifier.py` |
| 5 | **Responder.** Carta, lado escaneado (`detected_side`: `front`/`back`), top 5 e contorno (`quad`). | `api_swu.py` |

Tempo típico: ~1 s por clique em CPU; até ~3–4 s quando a conferência não acha vencedor claro (cartas de arte lisa ou foil).

Sem o FastSAM (arquivo ausente ou `SEGMENTER_ENABLED=false`), o serviço usa só contornos e, se não achar, janelas de vários tamanhos em volta do clique.

## Instalação

```bash
cd ml-service
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt # ou requirements.txt sem ferramentas de teste
```

**Modelo FastSAM** (~23 MB, fica fora do git):

```bash
python -c "from ultralytics import FastSAM; FastSAM('FastSAM-s.pt')"
# mova FastSAM-s.pt para ml-service/models/
```

**Índice de cartas** (imagens + embeddings, ~2,5 GB, fica fora do git):

```bash
python scripts/update_card_index.py
```

Baixa da [swuapi.com](https://www.swuapi.com) as imagens que faltam (inclusive os versos dos líderes), calcula os embeddings só das novas, atualiza `data/` (com cópia `.bak`) e o catálogo. Rode de novo quando sair uma coleção. Opções: `--dry-run`, `--skip-download`, `--rebuild` (obrigatório ao trocar `CLIP_MODEL_NAME`), `--catalog-only`, `--device cuda`. Reinicie o serviço depois.

## Executar

```bash
python api_swu.py          # http://localhost:5050
```

`GET /health` mostra os modelos carregados (`models.segmenter`, `models.verifier` devem ser `true`), o número de cartas e a configuração efetiva.

## Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/health` | Status, modelos e configuração |
| POST | `/classify` | Carta no ponto clicado (`file`, `x`, `y` em frações 0–1 do frame) |
| POST | `/detect` | Contornos de carta no frame (`file`) |
| POST | `/detect-and-classify-all` | Contornos e classificação de cada um |

## Configuração

Variáveis de ambiente (todas com padrão, ver `swu_config.py`):

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `API_PORT` | `5050` | Porta |
| `CORS_ORIGINS` | `http://localhost:4200` | Origens permitidas, separadas por vírgula |
| `DEVICE` | `cpu` | `cpu` ou `cuda` |
| `SEGMENTER_ENABLED` | `true` | FastSAM para achar a carta |
| `FASTSAM_WEIGHTS` / `FASTSAM_IMGSZ` | `models/FastSAM-s.pt` / `640` | Pesos e resolução do FastSAM |
| `VERIFY_ENABLED` / `VERIFY_CANDIDATES` | `true` / `40` | Conferência SIFT e quantas cartas conferir |
| `CLASSIFY_ROTATIONS` | `true` | Testa as 4 orientações |
| `CLIP_MODEL_NAME` / `CLIP_PRETRAINED` | `ViT-B-32` / `openai` | Modelo CLIP (trocar exige `--rebuild` do índice) |
| `CONFIDENCE_THRESHOLD` | `0.75` | Limiar de `meets_threshold` |
| `TOP_N_MATCHES` | `5` | Cartas no top |
| `CARD_ASPECT_RATIO_MIN/MAX` | `0.55` / `0.80` | Proporção aceita para contornos |
| `MIN_CARD_FRAME_AREA_RATIO` | `0.004` | Área mínima de um contorno (fração do frame) |
| `MULTI_SCALE_RATIOS` | `0.12,…,0.7` | Janelas em volta do clique (só sem FastSAM) |
| `USE_LOWRES_INDEX` | `false` | Índice de imagens degradadas (piorou com webcam real) |
| `ART_WEIGHT` | `0` | Peso do índice só da ilustração (`scripts/build_art_index.py`), experimental |
| `DEBUG_DUMP_DIR` | vazio | Salva frame, recortes e notas de cada clique (`debug_dump.py`) |
| `LOG_LEVEL` | `INFO` | Nível de log |

## Depurar uma leitura errada

```bash
DEBUG_DUMP_DIR=data/debug python api_swu.py      # PowerShell: $env:DEBUG_DUMP_DIR="data\debug"
```

Cada clique gera `data/debug/<data-hora>/` com `frame_annotated.jpg` (clique e contornos tentados, o escolhido em verde), `crop_*.jpg` e `result.json` (3 melhores cartas por recorte, com lado e se foi conferida).

## Medir a precisão

`python scripts/benchmark_table.py --scenes 40 [--hard] [--no-segmenter] [--save-examples 5]` monta cenas sintéticas de playmat (cartas pequenas, giradas, com perspectiva, borrão e JPEG), clica numa carta e mede acerto e ajuste do contorno. `--hard`: playmat estampado, clique em qualquer ponto, câmera inclinada.

Medido (CPU): fotos reais da webcam, 43 de 44 cliques certos; benchmark sintético, 70–80% top-1. O sintético subestima o real: suas cenas imitam a degradação do índice de baixa resolução, desligado por piorar as fotos reais.

## Testes

```bash
python -m pytest
```

## Docker

O Dockerfile não inclui `data/` nem `models/`: monte as pastas (veja `docker-compose.yml` na raiz).

## Licença

GPL-3.0 — veja [`LICENSE`](../LICENSE).
