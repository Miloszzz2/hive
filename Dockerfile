# Hugging Face Docker Spaces run as uid 1000 and expect the app on port 7860.
# https://huggingface.co/docs/hub/spaces-sdks-docker

FROM node:22-bookworm-slim AS web
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm

RUN useradd --create-home --uid 1000 user

ENV HOME=/home/user \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HIVE_STATIC_DIR=/home/user/app/web/dist \
    PORT=7860

WORKDIR /home/user/app

COPY pyproject.toml README.md ./
COPY game ./game
COPY mcts ./mcts
COPY server ./server

# Install as root so the build can write egg-info, then hand the tree to uid 1000.
# The server process does not run as root.
RUN pip install --no-cache-dir . \
    && chown -R user:user /home/user

COPY --chown=user:user --from=web /src/web/dist ./web/dist

USER user
EXPOSE 7860
CMD ["sh", "-c", "exec python -m uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-7860}"]
