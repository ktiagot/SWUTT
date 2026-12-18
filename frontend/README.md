# Cantina SWU - Frontend

Frontend Angular da **Cantina SWU**, plataforma para jogar Star Wars Unlimited online com detecção de cartas via webcam.

## 📋 Visão Geral

O `frontend` é a interface de usuário da Cantina SWU, construída com Angular 18. Permite que jogadores:
- Criem e entrem em salas de jogo SWU
- Detectem cartas físicas usando webcam (via `ml-service`)
- Visualizem informações detalhadas de cartas SWU
- Sincronizem estado de jogo em tempo real com outros jogadores (via `backend`)
- Gerenciem líderes e bases do jogo

## 🛠 Pré-requisitos

- **Node.js:** `v20.x LTS` (OBRIGATÓRIO - versões ímpares como v19 causam erros)
- **npm:** `v9.x` ou superior
- **Angular CLI:** `v18.x`

## 📦 Instalação

```bash
cd frontend
npm install

# Instale Angular CLI globalmente (se necessário)
npm install -g @angular/cli@18
```

## 🚀 Servidor de Desenvolvimento

```bash
npm start
# ou
ng serve

# Acesse http://localhost:4200/
```

A aplicação recarrega automaticamente quando você modifica arquivos fonte.

## 🔧 Configuração

### Variáveis de Ambiente

Configure as URLs dos serviços backend em `src/environments/`:

**environment.development.ts** (desenvolvimento):
```typescript
export const environment = {
  production: false,
  socketUrl: "http://localhost:3001",      // backend
  cardIdentifierUrl: "http://localhost:5000", // ml-service
  swuApiUrl: "https://api.swudb.com/v1",
  gameType: "StarWarsUnlimited"
};
```

**environment.ts** (produção):
```typescript
export const environment = {
  production: true,
  socketUrl: "https://seu-backend-url.com",
  cardIdentifierUrl: "https://seu-ml-service-url.com",
  swuApiUrl: "https://api.swudb.com/v1",
  gameType: "StarWarsUnlimited"
};
```

## 🏗️ Build

```bash
npm run build
# ou
ng build

# Arquivos gerados em dist/
```

Build otimizado com minificação, tree-shaking, AOT compilation e otimização de bundles.

## 🧪 Testes

```bash
# Testes unitários (Karma + Jasmine)
npm test

# Com coverage
ng test --code-coverage

# Property-based tests
npm run test:property
```

## 📁 Estrutura do Projeto

```
frontend/
├── src/
│   ├── app/
│   │   ├── components/          # Componentes Angular (swu-card, game-room, etc.)
│   │   ├── services/            # Serviços (swu-card, socket, card-identifier, etc.)
│   │   ├── interfaces/          # Interfaces TypeScript
│   │   └── constants/           # Constantes e configurações
│   ├── assets/                  # Assets estáticos (imagens, sons, i18n)
│   └── environments/            # Configurações de ambiente
└── angular.json                 # Configuração Angular
```

## 🎮 Funcionalidades SWU

### Componentes Principais

- **SWU Card Component**: Exibe cartas com informações específicas de SWU (aspectos, custo, poder, HP)
- **Game Room Component**: Gerencia sala de jogo com controles para líder e base
- **Card Detection**: Integração com o `ml-service` para detecção via webcam

### Serviços

- **SWUCardService**: Busca metadados de cartas da API SWU
- **SocketService**: Comunicação WebSocket com o `backend`
- **CardIdentifierService / FrameCaptureService**: Captura de frames da webcam e detecção/classificação via `ml-service`

## 🐛 Troubleshooting

### Erro de Versão do Node.js

Se você está usando Node.js v19 ou outra versão ímpar:

```bash
# Instale nvm e use Node.js v20
nvm install 20
nvm use 20
nvm alias default 20

# Reinstale dependências
rm -rf node_modules package-lock.json
npm install
```

### Erro de Conexão com Backend

Verifique se os serviços backend estão rodando:
- backend: http://localhost:3001
- ml-service: http://localhost:5000

### Problemas com Webcam

- Verifique permissões do navegador para acesso à câmera
- Use HTTPS em produção (WebRTC requer conexão segura)
- Teste em navegadores modernos (Chrome, Firefox, Edge)

## 📚 Documentação Adicional

- [Visão geral do projeto](../README.md)
- [Reconhecimento de cartas (ml-service)](../ml-service/README.md)

## 📄 Licença

GPL-3.0 — veja [`LICENSE`](../LICENSE).
