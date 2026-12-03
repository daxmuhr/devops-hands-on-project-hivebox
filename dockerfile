FROM python:3.12-slim
WORKDIR /app
COPY hivebox.py .
CMD ["python", "hivebox.py", "--serve", "--host", "0.0.0.0"]
