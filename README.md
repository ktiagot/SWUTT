# Cantina SWU

Mesa online para jogar Star Wars Unlimited com cartas físicas: cada jogador mostra a mesa pela webcam, clica numa carta do vídeo e o sistema identifica a carta pela arte.

## Módulos

| Módulo | Tecnologia | Porta local | Função |
|--------|-----------|-------------|--------|
| [`frontend/`](frontend/README.md) | Angular 18, TailwindCSS | 4200 | Salas, vídeo WebRTC, histórico e compartilhamento de cartas |
| [`backend/`](backend/README.md) | Node.js, Express, Socket.IO | 3001 | Salas, sinalização WebRTC, eventos de jogo, proxy da swuapi.com |
| [`ml-service/`](ml-service/README.md) | Python, FastAPI, FastSAM, CLIP, OpenCV | 5050 | Identifica a carta clicada no frame da webcam |
| Redis | — | 6379 | Estado das salas |

```
navegador ──WebSocket──► backend ──► Redis
    │                       └──► swuapi.com (dados das cartas)
    └──HTTP /classify──► ml-service
```

## Rodar localmente

Pré-requisitos: Node 20, Python 3.10+, Docker (para o Redis).

```bash
docker compose up -d redis

cd backend && npm install && npm run dev            # :3001
cd frontend && npm install && npm start             # :4200

cd ml-service
python -m venv venv && venv/Scripts/activate        # Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
python scripts/update_card_index.py                 # primeira vez: baixa cartas e gera o índice
python api_swu.py                                   # :5050
```

O ml-service também precisa do modelo `models/FastSAM-s.pt` (veja [`ml-service/README.md`](ml-service/README.md)).

Configuração por variáveis de ambiente: copie `.env.example` para `.env`.

## Testes e qualidade

```bash
cd backend    && npm run lint && npm run format:check && npm test          # Redis no ar
cd frontend   && npm run lint && npm run format:check && npm test -- --watch=false
cd ml-service && ruff check . && ruff format --check . && python -m pytest

# integração: com backend (e opcionalmente ml-service) rodando
pip install -r tests/requirements.txt && python -m pytest tests -o asyncio_mode=auto
```

O CI (`.github/workflows/ci.yml`) roda tudo isso a cada push/PR, mais o build das imagens Docker. O número de avisos de `any` no TypeScript é travado (`--max-warnings`) e só pode diminuir.

## Licença

[GPL-3.0](LICENSE). Projeto derivado do [Table Stream](https://github.com/LouieBloo), também GPL-3.0.

## Créditos

- [FastSAM](https://github.com/CASIA-IVA-Lab/FastSAM) / [Ultralytics](https://github.com/ultralytics/ultralytics) — segmentação
- [OpenCLIP](https://github.com/mlfoundations/open_clip) — embeddings de imagem
- [swuapi.com](https://www.swuapi.com) — dados e imagens das cartas
- Star Wars Unlimited é marca da Fantasy Flight Games / Lucasfilm. Projeto de fãs, sem afiliação.
