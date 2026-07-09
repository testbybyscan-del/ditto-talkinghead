# 13.05.2026


# Запуск в фоне
docker run --gpus all -p 8000:8000 -d --restart unless-stopped \
  -v ~/dev/ditto-talkinghead/ditto-api/checkpoints:/app/checkpoints \
  --name ditto-api ditto-api

# Проверка на хосте, если извне,то http://192.168.1.36
curl http://localhost:8000/health
# Должен вернуть {"status":"ok"}

# Тестовый запрос (подставьте свои файлы)
curl -X POST http://localhost:8000/generate \
  -F "audio=@/home/user/speech.wav" \
  -F "image=@/home/user/face.jpg" \
  --output result.mp4

# Просмотр логов
docker logs ditto-api -f

# Swagger
http://192.168.1.36:8000/docs
