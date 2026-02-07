FROM mcr.microsoft.com/playwright/python:v1.40.0-jammy

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Browsers are already installed in this image, but we might need to sync versions
# if the playwright library in requirements.txt is different.
RUN playwright install chromium

COPY . .

EXPOSE 8005

# Set environment variables for headless mode in Docker
ENV PYTHONUNBUFFERED=1
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

CMD ["python", "-m", "app.main"]
