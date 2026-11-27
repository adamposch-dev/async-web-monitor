FROM mcr.microsoft.com/playwright/python:v1.49.0-noble

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY tests ./tests
COPY cli.py targets.example.json ./

CMD ["python", "cli.py", "run", "--targets", "targets.example.json", "--watch"]
