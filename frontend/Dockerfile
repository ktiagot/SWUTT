# Stage 1: Build
FROM node:20-alpine AS builder
ARG NG_CONFIGURATION=development
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build -- --configuration ${NG_CONFIGURATION}

# Stage 2: Production
FROM nginx:alpine
COPY --from=builder /app/dist/cantina-swu-ui/browser /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost/health || exit 1
CMD ["nginx", "-g", "daemon off;"]
