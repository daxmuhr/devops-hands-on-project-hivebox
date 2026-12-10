FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

# Create app user and group with specific IDs for consistency
ARG UID=10001
ARG GID=10001

# Set a working directory
WORKDIR /app

RUN groupadd -g $GID appuser && \
    useradd -l -u $UID -g appuser appuser

# Set up directory structure with proper permissions first
RUN chown -R $UID:$GID /app && chmod -R 755 /app

# Install pinned runtime dependencies before copying the code, so this layer
# stays cached when only the application code changes
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

COPY --chown=$UID:$GID hivebox.py .

# Switch to non-root user
USER $UID:$GID

ENTRYPOINT ["python", "hivebox.py"]

CMD ["--serve", "--host", "0.0.0.0"]
