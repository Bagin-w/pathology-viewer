# Stufe 1: Frontend mit Node bauen (TypeScript -> fertiges HTML/JS/CSS in dist/)
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Stufe 2: Nur das Ergebnis mit nginx ausliefern. Node landet nicht im fertigen Image.
FROM nginx:stable-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
