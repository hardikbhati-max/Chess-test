FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends stockfish \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY chess_engine.py server.py ./
COPY static ./static

ENV HOST=0.0.0.0
ENV PORT=10000
ENV STOCKFISH_PATH=/usr/games/stockfish

EXPOSE 10000

CMD ["python3", "server.py"]
