FROM python:3.13.18-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY radar radar
COPY migrations migrations
COPY alembic.ini .
ARG RADAR_REVISION=unknown
ENV RADAR_REVISION=$RADAR_REVISION PYTHONUNBUFFERED=1
CMD ["uvicorn", "radar.api:app", "--host", "0.0.0.0", "--port", "8000"]
