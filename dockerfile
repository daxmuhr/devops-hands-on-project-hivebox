FROM python:3.12-slim@sha256:77346265aa7a0a79d3928ca7caaeeb36a3c94ddb0b4126b68d2583c9b62a90b0

# Create app user and group with specific IDs for consistency
ARG UID=10001
ARG GID=10001

# Set a working directory
WORKDIR /app

RUN groupadd -g $GID appuser && \
    useradd -l -u $UID -g appuser appuser

# Set up directory structure with proper permissions first
RUN chown -R $UID:$GID /app && chmod -R 755 /app

COPY --chown=$UID:$GID hivebox.py .

# Switch to non-root user
USER $UID:$GID

ENTRYPOINT ["python", "hivebox.py"]

CMD ["--serve", "--host", "0.0.0.0"]
