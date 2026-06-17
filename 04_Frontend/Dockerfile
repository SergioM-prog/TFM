# ─────────────────────────────────────────────────────────────
# Fase 1: build de los estáticos con Node
# ─────────────────────────────────────────────────────────────
FROM node:20-alpine AS build

WORKDIR /app

# Instala dependencias aprovechando la cache de Docker
COPY package*.json ./
RUN npm ci

# Copia el resto del código y construye
COPY . .
RUN npm run build

# ─────────────────────────────────────────────────────────────
# Fase 2: servir los estáticos con Nginx
# ─────────────────────────────────────────────────────────────
FROM nginx:alpine AS runtime

# Config de Nginx con soporte SPA (try_files)
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copia el build de la fase anterior
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
