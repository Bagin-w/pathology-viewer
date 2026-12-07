# Backend-Image: Python + Abhängigkeiten + App-Code
FROM python:3.13-slim

WORKDIR /app

# Erst nur requirements.txt kopieren und installieren: Docker cached diese Schicht,
# solange sich die Abhängigkeiten nicht ändern. Code-Änderungen bauen dann in Sekunden.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
# 0.0.0.0 statt localhost, sonst wäre der Server nur innerhalb des Containers erreichbar
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
