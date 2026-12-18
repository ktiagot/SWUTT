# Table Stream Signaller - Star Wars Unlimited

Backend Node.js para **Table Stream**, gerenciando WebSocket, sincronização de estado de jogo e integração com API de cartas SWU.

## 📋 Visão Geral

O backend é o servidor backend que:

- Gerencia conexões WebSocket em tempo real
- Sincroniza estado de jogo entre múltiplos jogadores
- Integra com API de cartas Star Wars Unlimited
- Gerencia autenticação e sessões de usuários
- Armazena estado de salas no Redis

## 🛠 Pré-requisitos

- **Node.js:** `v20.x LTS` (OBRIGATÓRIO)
- **Redis:** `v6.0+` (OBRIGATÓRIO para gerenciamento de sessões)
- **MongoDB:** `v4.4+` (OPCIONAL para persistência de dados)

## 📦 Instalação

```bash
# Clone o repositório (se ainda não fez)
git clone <repository-url>
cd backend

# Instale as dependências
npm install

# Instale nodemon globalmente (opcional, para desenvolvimento)
npm install -g nodemon
```

## 🔧 Configuração

### Variáveis de Ambiente

Crie um arquivo `.env` na raiz do projeto:

```env
# JWT
JWT_SECRET=your-secret-key-here

# Redis (OBRIGATÓRIO)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=your-redis-password

# MongoDB (OPCIONAL)
MONGODB_URI=mongodb://localhost:27017/tablestream-swu
MONGODB_ENABLED=false

# Frontend URL
APP_URL=http://localhost:4200

# SWU API
SWU_API_URL=https://api.swudb.com/v1
SWU_API_CACHE_ENABLED=true
SWU_API_CACHE_TTL=3600

# Server
PORT=3001
NODE_ENV=development
```

### Configuração do Redis

```bash
# Instalar Redis (Ubuntu/Debian)
sudo apt-get install redis-server

# Instalar Redis (macOS)
brew install redis

# Iniciar Redis
redis-server

# Verificar se está rodando
redis-cli ping
# Deve retornar: PONG
```

### Configuração do MongoDB (Opcional)

```bash
# Instalar MongoDB (Ubuntu/Debian)
sudo apt-get install mongodb

# Instalar MongoDB (macOS)
brew install mongodb-community

# Iniciar MongoDB
mongod

# Verificar conexão
mongo --eval "db.version()"
```

## 🚀 Executar o Servidor

### Modo Desenvolvimento

```bash
# Com nodemon (hot reload)
npm run dev

# Ou com node
npm start
```

### Modo Produção

```bash
# Build TypeScript
npm run build

# Executar build
npm run start:prod
```

O servidor estará disponível em `http://localhost:3001`

## 🏗️ Estrutura do Projeto

```
backend/
├── src/
│   ├── domain/
│   │   ├── games/
│   │   │   └── swu-game.ts          # Classe de jogo SWU
│   │   └── interfaces/
│   │       ├── IGame.ts              # Interface base de jogo
│   │       └── ISWUCard.ts           # Interface de carta SWU
│   ├── services/
│   │   ├── swu-card-service.ts       # Serviço de API SWU
│   │   └── redis-service.ts          # Serviço Redis
│   ├── routes/
│   │   └── api.ts                    # Rotas HTTP
│   ├── socket/
│   │   └── handlers.ts               # Handlers WebSocket
│   ├── config.ts                     # Configurações
│   └── server.ts                     # Servidor principal
├── tests/                            # Testes
│   ├── unit/                         # Testes unitários
│   └── integration/                  # Testes de integração
├── .env.example                      # Exemplo de variáveis
└── package.json
```

## 🎮 Funcionalidades SWU

### Classes de Jogo

- **SWUGame**: Implementa lógica específica de Star Wars Unlimited
  - Gerenciamento de líderes e bases
  - Sistema de recursos
  - Controle de iniciativa
  - Sincronização de estado

### Serviços

- **SWUCardService**:
  - Busca cartas da API SWU
  - Cache em memória com TTL
  - Retry automático em falhas
  - Fallback para dados locais

- **RedisService**:
  - Armazenamento de sessões
  - Cache de estado de salas
  - Pub/Sub para eventos

### WebSocket Events

#### Cliente → Servidor

- `createRoom`: Criar sala de jogo
- `joinRoom`: Entrar em sala
- `leaveRoom`: Sair de sala
- `gameEvent`: Evento de jogo (jogar carta, modificar recursos, etc.)
- `setLeader`: Definir líder
- `setBase`: Definir base

#### Servidor → Cliente

- `roomCreated`: Sala criada
- `playerJoined`: Jogador entrou
- `playerLeft`: Jogador saiu
- `gameStateUpdate`: Atualização de estado
- `cardDetected`: Carta detectada
- `error`: Erro

## 🧪 Testes

### Testes Unitários

```bash
# Executar todos os testes
npm test

# Executar com coverage
npm run test:coverage

# Executar em modo watch
npm run test:watch
```

### Testes de Integração

```bash
# Executar testes de integração
npm run test:integration
```

### Testes de Propriedade

```bash
# Executar property-based tests
npm run test:property
```

## 📊 Monitoramento

### Logs

```bash
# Ver logs em tempo real
npm run logs

# Logs são salvos em logs/
├── error.log      # Erros
├── combined.log   # Todos os logs
└── access.log     # Requisições HTTP
```

### Health Check

```bash
# Verificar saúde do servidor
curl http://localhost:3001/health

# Resposta esperada:
{
  "status": "ok",
  "redis": "connected",
  "mongodb": "connected",
  "uptime": 12345
}
```

## 🐛 Troubleshooting

### Redis não conecta

```bash
# Verificar se Redis está rodando
redis-cli ping

# Iniciar Redis
redis-server

# Verificar porta
netstat -an | grep 6379
```

### Erro de Versão do Node.js

```bash
# Usar Node.js v20
nvm install 20
nvm use 20
nvm alias default 20

# Reinstalar dependências
rm -rf node_modules package-lock.json
npm install
```

### WebSocket não conecta

- Verifique se o servidor está rodando na porta correta
- Verifique configuração de CORS
- Em produção, use WSS (WebSocket Secure)
- Verifique firewall e proxy reverso

### Problemas com API SWU

```bash
# Testar API manualmente
curl https://api.swudb.com/v1/cards

# Verificar cache
redis-cli
> KEYS swu:*
> GET swu:card:123
```

## 📚 Documentação Adicional

- [Visão geral do projeto](../README.md)
- [Reconhecimento de cartas (ml-service)](../ml-service/README.md)

## 🔒 Segurança

- JWT para autenticação
- Rate limiting em endpoints
- Validação de entrada
- CORS configurado
- Sanitização de dados
- Secrets em variáveis de ambiente

## 🚀 Deploy

### Docker

```bash
# Build imagem
docker build -t tablestream-signaller .

# Executar container
docker run -p 3001:3001 \
  -e JWT_SECRET=your-secret \
  -e REDIS_HOST=redis \
  tablestream-signaller
```

### Docker Compose

```bash
# Iniciar todos os serviços
docker-compose up -d

# Ver logs
docker-compose logs -f signaller
```

## 🤝 Contribuindo

1. Crie uma branch para sua feature (`git checkout -b feature/MinhaFeature`)
2. Commit suas mudanças (`git commit -m 'Adiciona MinhaFeature'`)
3. Push para a branch (`git push origin feature/MinhaFeature`)
4. Abra um Pull Request

## 📄 Licença

GPL-3.0 — veja [`LICENSE`](../LICENSE).
