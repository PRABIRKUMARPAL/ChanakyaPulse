FROM python:3.11-slim

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# install mlflow
RUN pip install --no-cache-dir mlflow==2.9.2

EXPOSE 5000

CMD ["mlflow", "server", "--backend-store-uri", "sqlite:///mlruns.db", "--default-artifact-root", "/mlruns", "--host", "0.0.0.0", "--port", "5000"]
