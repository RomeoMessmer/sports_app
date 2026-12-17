# 1. Frontend bauen
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npx ng build --output-path /out

# 2. Nur die fertigen Dateien ausliefern. Caddy holt sich das HTTPS-Zertifikat selbst
FROM caddy:2-alpine
COPY --from=build /out/browser /srv
