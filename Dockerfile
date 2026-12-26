# The public demo (public_demo.py). The robot itself doesn't use this.
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-noto-core libfribidi0 libraqm0 && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 baxi
WORKDIR /app
COPY requirements-demo.txt .
RUN pip install --no-cache-dir -r requirements-demo.txt
COPY pi pi
COPY laptop/talk_app.py laptop/link.py laptop/
COPY laptop/ui laptop/ui
COPY public_demo.py .
USER baxi
ENV PYTHONUNBUFFERED=1 PORT=7860
EXPOSE 7860
CMD ["python", "public_demo.py"]
