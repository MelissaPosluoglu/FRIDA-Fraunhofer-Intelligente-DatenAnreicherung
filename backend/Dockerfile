# Includes Chromium + deps
FROM mcr.microsoft.com/playwright/python:v1.54.0-noble

WORKDIR /code

# install your deps as root, then switch to non-root for Chromium sandbox
USER root
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .


# spaCy model (you can also pin it in requirements.txt instead)
RUN python -m spacy download en_core_web_sm

# Symlink Playwright's Chromium to common Chrome/Chromium binary names for compatibility
RUN ln -sf /ms-playwright/chromium-*/chrome-linux/chrome /usr/bin/google-chrome \
	&& ln -sf /ms-playwright/chromium-*/chrome-linux/chrome /usr/bin/chromium-browser

RUN install -d -m 775 -o pwuser -g pwuser /code/logs
USER pwuser

# keep prod clean; use --reload only in compose
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
