FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY gamegenesis ./gamegenesis
RUN pip install --no-cache-dir . && useradd --uid 10001 --create-home genesis && mkdir output && chown genesis:genesis output
USER genesis
EXPOSE 8000
CMD ["uvicorn","gamegenesis.api:app","--host","0.0.0.0","--port","8000"]
