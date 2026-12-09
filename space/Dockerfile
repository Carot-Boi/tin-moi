FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user/app
COPY --chown=user requirements-tts.txt .
RUN pip install --no-cache-dir --user -r requirements-tts.txt fastapi "uvicorn[standard]" httpx
COPY --chown=user pipeline/voice.py voice.py
# tải sẵn mô hình vào ảnh để khởi động nhanh
RUN python -c "import voice; voice.engine()"
COPY --chown=user space/app.py app.py
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
