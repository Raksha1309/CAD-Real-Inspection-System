# Multi-stage production Dockerfile for CADVISION AI React + Vite Frontend

# Stage 1: Build static bundle using Node.js and locked npm dependencies
FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# Stage 2: Serve production SPA and reverse-proxy /api to backend via Nginx template
FROM nginx:1.27-alpine AS production

ENV BACKEND_INTERNAL_URL=http://backend:8000 \
    NGINX_CLIENT_MAX_BODY_SIZE=64m \
    NGINX_PROXY_TIMEOUT=300s

COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -qO- http://127.0.0.1:80/ >/dev/null || exit 1

CMD ["nginx", "-g", "daemon off;"]
