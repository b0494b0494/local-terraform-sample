FROM python:3.11-slim

WORKDIR /app

# curl?????????????????
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

# ?root?????????????????
RUN useradd -m -u 1000 appuser

# ????????????root????????
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools \
    && pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY app.py wsgi.py ./
COPY --chmod=755 docker-entrypoint.sh /usr/local/bin/
COPY app_asgi.py .
COPY llm_app.py .
COPY migration.py .
COPY app/ ./app/
COPY routes/ ./routes/
COPY auth_pkg/ ./auth_pkg/

# Change ownership to non-root user
RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

# Use Gunicorn for production (WSGI server)
# For development, use: python app.py
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-", "wsgi:app"]
