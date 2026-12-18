# Frontend: Angular SPA served by nginx

# ---- Build ----
FROM node:20-alpine AS builder
ARG NG_CONFIGURATION=production
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build -- --configuration ${NG_CONFIGURATION}

# ---- Runtime ----
FROM nginx:alpine
COPY --from=builder /app/dist/cantina-swu-ui/browser /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
# Writes assets/env.js from SOCKET_URL / CARD_IDENTIFIER_URL / CONTACT_EMAIL at start-up
COPY docker/40-runtime-env.sh /docker-entrypoint.d/40-runtime-env.sh
RUN chmod +x /docker-entrypoint.d/40-runtime-env.sh
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost/health || exit 1
CMD ["nginx", "-g", "daemon off;"]
