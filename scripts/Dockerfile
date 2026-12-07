# Einmal-Container, der die Testdaten nach S3 hochlädt
FROM python:3.13-slim
WORKDIR /work
COPY requirements.txt scripts/requirements.txt
RUN pip install --no-cache-dir -r scripts/requirements.txt
COPY upload_testdata.py scripts/upload_testdata.py
CMD ["python", "scripts/upload_testdata.py"]
