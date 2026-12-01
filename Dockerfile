# Imagem de produção do app (Reflex, porta única). Mesmo padrão do demo_predicao_risco_mamario.
# Build: docker build -t abandono-unasus .   (na VM: deploy/docker-compose.yml)
#
# O frontend é compilado no build (Bun/Node só neste estágio). A imagem final tem só Python,
# o app, o modelo, as métricas agregadas e o frontend compilado; o Granian serve tudo na porta 8000.

FROM python:3.13-slim AS build
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl unzip \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Endereço do backend gravado no frontend. No navegador, "localhost" é trocado pelo domínio da
# página e, em HTTPS, a porta é descartada. A porta 3022 é a do teste por túnel SSH.
ARG REFLEX_API_URL=http://localhost:3022
ENV REFLEX_API_URL=${REFLEX_API_URL} REFLEX_TELEMETRY_ENABLED=false
RUN reflex export --frontend-only --no-zip --loglevel info \
    && test -f .web/build/client/index.html

FROM python:3.13-slim AS app
WORKDIR /app
# __REFLEX_*: variáveis internas do Reflex 0.11 (versão fixada em requirements.txt).
# Ao atualizar o Reflex, conferir se esses nomes continuam valendo (docs/deploy_vm.md).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    REFLEX_TELEMETRY_ENABLED=false \
    REFLEX_ENV_MODE=prod \
    __REFLEX_SKIP_COMPILE=true \
    __REFLEX_MOUNT_FRONTEND_COMPILED_APP=true \
    HOME=/home/app
RUN useradd --create-home --home-dir /home/app --uid 10001 app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY rxconfig.py ./
COPY nucleo ./nucleo
COPY abandono ./abandono
COPY modelos ./modelos
COPY assets ./assets
COPY --from=build /app/.web/build/client ./.web/build/client
RUN mkdir -p .states .web/backend && chown app:app .states .web/backend
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/ping', timeout=4).status == 200 else 1)"
# Um worker: sem Redis, o estado das sessões fica no processo.
CMD ["granian", "--interface", "asgi", "--factory", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--log-level", "warning", "reflex.utils.exec:_backend_app"]
