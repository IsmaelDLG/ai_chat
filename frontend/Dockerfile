# --- Etapa base: dependencias de Node (compartidas por dev y build) ---
FROM node:22-alpine AS deps

WORKDIR /app

COPY package*.json ./
RUN npm ci


# --- Etapa dev: servidor de Vite con recarga en caliente (compose.yaml) ---
FROM deps AS dev

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]


# --- Etapa build: genera los estáticos en /app/dist ---
FROM deps AS build

# URL base de la API que se incrusta en el bundle. Por defecto "/api"
# (mismo dominio, nginx hace de proxy). Para dominios separados, pasar la
# URL completa de la API con --build-arg.
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

COPY . .
RUN npm run build


# --- Etapa production: nginx sin root sirviendo los estáticos ---
# Es la última etapa para que un "docker build" sin --target (como el de la CI)
# produzca la imagen de producción.
FROM nginxinc/nginx-unprivileged:stable-alpine AS production

# Destino del proxy /api. La imagen de nginx sustituye las variables de
# entorno en /etc/nginx/templates/*.template al arrancar.
ENV API_UPSTREAM=http://backend:8000
# Red del proxy/ingress de confianza que va delante de nginx. Por defecto,
# ninguno: se usa la IP de la conexión para los límites.
ENV TRUSTED_PROXY_CIDR=127.0.0.1/32

COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
