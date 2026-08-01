FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Defaults - we will override DEPLOY_COLOR and APP_VERSION per-deployment
# later, without rebuilding the image, using Azure App Service settings.
ENV APP_VERSION=1.0.0
ENV DEPLOY_COLOR=blue

EXPOSE 8080

CMD ["python", "app.py"]
