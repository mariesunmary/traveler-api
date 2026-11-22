FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY db ./db
EXPOSE 4567
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "4567", "--workers", "4"]
