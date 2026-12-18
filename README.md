# Table Stream — Star Wars Unlimited

Plataforma para jogar Star Wars Unlimited online com detecção automática de cartas físicas via webcam.
O sistema sincroniza o estado do jogo em tempo real entre jogadores usando WebSocket.

## Componentes

| Serviço | Tecnologia | Porta |
|---------|-----------|-------|
| **frontend** | Angular 18, TailwindCSS | 4200 |
| **backend** | Node.js, Express, Socket.io | 3001 |
| **ml-service** | Python, YOLOv5, EfficientNet | 5000 |
| **Redis** | Cache e sessões | 6379 |

## Arquitetura

```
┌─────────────────┐
│    frontend     │  Angular 18
│   :4200         │
└────────┬────────┘
         │
    ┌────┴────┐
    │         │
    ▼         ▼
┌────────┐  ┌───────────┐
│backend │  │ ml-service │
│ :3001  │  │  :5000    │
└───┬────┘  └───────────┘
    │
    ▼
┌────────┐
│ Redis  │
│ :6379  │
└────────┘
```

## Comandos de Desenvolvimento

```bash
# Frontend
cd frontend && npm install && npm start

# Backend
cd backend && npm install && npm run dev

# ML Service
cd ml-service && pip install -r requirements.txt && uvicorn api_swu:app --port 5000
```

## Docker (Quick Start)

```bash
docker-compose up -d redis
docker-compose --profile full-stack up -d
docker-compose --profile full-stack --profile with-mongodb up -d
```

## Testes

```bash
cd frontend && npm test
cd backend && npm test
cd ml-service && python -m pytest
```

## Documentação

- **[backend/README.md](backend/README.md)**: servidor de salas e sinalização
- **[frontend/README.md](frontend/README.md)**: app Angular
- **[ml-service/README.md](ml-service/README.md)**: reconhecimento de cartas (pipeline, configuração, índice)

## Licença

MIT — veja `backend/LICENSE`.

## Créditos

- [Ultralytics YOLOv5](https://github.com/ultralytics/yolov5)
- [Angular](https://angular.dev)
- [Socket.io](https://socket.io)
- Comunidade Star Wars Unlimited
