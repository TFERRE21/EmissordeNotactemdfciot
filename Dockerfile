FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m app
COPY . .
USER app
EXPOSE 8000
CMD ["sh", "-c", "flask --app app init-db && exec gunicorn -b 0.0.0.0:8000 -w 2 --timeout 90 app:app"]
