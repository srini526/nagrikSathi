FROM node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts ./
COPY public/ ./public/
COPY src/ ./src/
ARG VITE_FINALE_VOICE_LOOP=false
ARG VITE_FINALE_VOICE_UI=false
ARG VITE_FINALE_REPORT=false
ENV VITE_FINALE_REPORT=$VITE_FINALE_REPORT VITE_API_URL=/ VITE_FINALE_VOICE_LOOP=$VITE_FINALE_VOICE_LOOP VITE_FINALE_VOICE_UI=$VITE_FINALE_VOICE_UI
RUN npm run build

FROM nginx:stable-alpine@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
