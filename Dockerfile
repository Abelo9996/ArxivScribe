FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY arxivscribe ./arxivscribe
RUN pip install --no-cache-dir .

WORKDIR /data
EXPOSE 8000
CMD ["arxivscribe", "serve", "--no-open", "--host", "0.0.0.0"]
