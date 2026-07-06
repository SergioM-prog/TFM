# ─────────────────────────────────────────────────────────────
# Fase 1: build de los estáticos con Node
# ─────────────────────────────────────────────────────────────
FROM node:20-alpine AS build

WORKDIR /app

# Instala dependencias aprovechando la cache de Docker
COPY package*.json ./
RUN npm ci

# Copia el resto del código y construye. VITE_USE_MOCK=false hace que el bundle
# de producción use la API real (los servicios siguen cayendo a mock solo si no
# hay apiBaseUrl en runtime, p.ej. en `vite dev` local).
COPY . .
ENV VITE_USE_MOCK=false
RUN npm run build

# ─────────────────────────────────────────────────────────────
# Fase 2: servir los estáticos con Nginx
# ─────────────────────────────────────────────────────────────
FROM nginx:alpine AS runtime

# Config de Nginx con soporte SPA (try_files)
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copia el build de la fase anterior
COPY --from=build /app/dist /usr/share/nginx/html

# Entrypoint que regenera env-config.js (URL de la API) en el arranque a partir
# de la variable API_BASE_URL, sin reconstruir la imagen.
COPY docker-entrypoint.sh /docker-entrypoint-runtime.sh
# Strip any CR (Windows CRLF) so the shebang is "#!/bin/sh", not "#!/bin/sh\r",
# which would make the container fail to start. Then make it executable.
RUN sed -i 's/\r$//' /docker-entrypoint-runtime.sh \
 && chmod +x /docker-entrypoint-runtime.sh

EXPOSE 80

ENTRYPOINT ["/docker-entrypoint-runtime.sh"]
CMD ["nginx", "-g", "daemon off;"]
