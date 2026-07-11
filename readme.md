# Ditto Talking Head — REST API

Сервис для синтеза видео с говорящей головой на основе модели [Ditto](https://github.com/antgroup/ditto-talkinghead).  
Оригинальный репозиторий предоставляет инструменты для инференса, но не содержит готового HTTP‑API.  
**Данный проект** расширяет функциональность, добавляя полноценный REST‑сервис, упакованный в Docker‑контейнер с поддержкой GPU.

---

## О проекте

- **Автор расширения:** @bybyscan  
- **Базовая модель:** [antgroup/ditto-talkinghead](https://github.com/antgroup/ditto-talkinghead) (лицензия Apache‑2.0)  
- **Цель:** Обеспечить удобный микросервисный доступ к синтезу говорящей головы через REST API с обработкой ошибок, поддержкой множества аудиоформатов и автоматической очисткой временных файлов.

---

## Возможности

- Поддержка аудиоформатов: **WAV, MP3, M4A, AAC, OGG, FLAC, WMA, AIFF, OPUS, MP4, M4B**.
- Два режима инференса:
  - **PyTorch** (универсальный, работает на любой GPU с CUDA)
  - **TensorRT** (ускоренный, для GPU архитектуры Ampere и новее)
- Автоматическая очистка временных файлов после каждого запроса.
- Обработка ошибок:
  - отсутствие лица на изображении → HTTP 400 с понятным сообщением;
  - таймаут инференса → HTTP 504;
  - внутренние ошибки → HTTP 500 с деталями.
- Встроенная Swagger‑документация по адресу `/docs`.
- Возможность круглосуточной работы с автоматическим перезапуском (через `docker-compose`).

---

## Структура проекта

```
.
├── api.py                     # REST API (FastAPI) – добавлен в этом проекте
├── core/                      # Основные модули модели (атомарные компоненты, вспомогательные модели, утилиты)
├── scripts/                   # Вспомогательные скрипты (например, конвертация ONNX → TensorRT)
├── example/                   # Примеры входных файлов (audio.wav, image.png)
├── output/                    # Директория для сохранения результатов (монтируется при ручном запуске)
├── inference.py               # Основной скрипт инференса (используется API)
├── stream_pipeline_offline.py # Офлайн‑пайплайн (не используется в API)
├── stream_pipeline_online.py  # Онлайн‑пайплайн (не используется в API)
├── Dockerfile.pytorch         # Dockerfile для сборки образа с PyTorch и зависимостями
├── environment.yaml           # Conda‑окружение (опционально)
├── .dockerignore              # Исключения для Docker‑контекста
├── .gitignore
├── LICENSE                    # Apache‑2.0
├── README_origin.md
└── readme.md                  # Этот файл
```

---

## Требования

- **Docker** (с поддержкой GPU и NVIDIA Container Toolkit)
- **NVIDIA драйвер** (поддерживающий CUDA 12.x)
- Предварительно скачанные модели из [HuggingFace](https://huggingface.co/digital-avatar/ditto-talkinghead)

---

## Установка и запуск

### 1. Клонирование репозитория

```bash
git clone https://github.com/antgroup/ditto-talkinghead
cd ditto-talkinghead
```

> **Примечание:** Если вы используете данный форк, добавьте файл `api.py` в корень проекта.

### 2. Скачивание моделей

Модели занимают около 5 ГБ. Их можно получить через `git lfs`:

```bash
git lfs install
git clone https://huggingface.co/digital-avatar/ditto-talkinghead checkpoints
```

Либо скачайте вручную и разместите в папке `checkpoints/`.

### 3. Сборка Docker‑образа

```bash
docker build -f Dockerfile.pytorch -t ditto-pytorch:latest .
```

Сборка занимает ~3 минуты (без учёта загрузки базового образа CUDA). Размер образа ~8 ГБ.

### 4. Запуск API‑сервера

**Простой запуск (для тестирования):**

```bash
docker run --gpus all -d --name ditto-api -p 8001:8000 \
  -v $(pwd)/checkpoints:/app/checkpoints \
  ditto-pytorch:latest
```

Сервер будет доступен по адресу `http://localhost:8001`.

**Запуск с автоматическим перезапуском (рекомендуется для production):**

Создайте файл `docker-compose.yml`:

```yaml
version: '3.8'

services:
  ditto-api:
    image: ditto-pytorch:latest
    restart: unless-stopped
    ports:
      - "8001:8000"
    volumes:
      - ./checkpoints:/app/checkpoints
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

Запустите:

```bash
docker compose up -d
```

Контейнер будет автоматически перезапускаться при сбоях и после перезагрузки хоста (если Docker запущен автоматически).

### 5. Проверка работоспособности

```bash
curl http://localhost:8001/health
```

Ожидаемый ответ:

```json
{"status":"ok","mode":"pytorch"}
```

---

## Использование API

### Генерация видео

**Эндпоинт:** `POST /generate`  
**Параметры (multipart/form-data):**

- `audio` – аудиофайл (поддерживаемые форматы: WAV, MP3, M4A, AAC, OGG, FLAC, WMA, AIFF, OPUS, MP4, M4B)
- `image` – изображение с лицом (PNG или JPG)
- `mode` – `pytorch` или `tensorrt` (необязательно, по умолчанию `pytorch`)

**Пример запроса через `curl`:**

```bash
curl -X POST http://localhost:8001/generate \
  -F "audio=@./example/audio.wav" \
  -F "image=@./example/image.png" \
  -F "mode=pytorch" \
  --output result.mp4
```

**Ответ:** MP4‑файл с синтезированным видео (заголовок `Content-Type: video/mp4`).

### Доступные режимы

**Эндпоинт:** `GET /modes`

```bash
curl http://localhost:8001/modes
```

Ответ:

```json
{"modes":["pytorch","tensorrt"]}
```

### Swagger‑документация

Откройте в браузере: `http://<IP_сервера>:8001/docs`

---

## Переменные окружения

При запуске контейнера можно переопределить пути к моделям с помощью переменных:

| Переменная         | Описание                                      | Значение по умолчанию                                                |
|---------------------|-----------------------------------------------|---------------------------------------------------------------------|
| `DATA_ROOT`         | Путь к PyTorch‑моделям                        | `/app/checkpoints/ditto_pytorch`                                    |
| `CFG_PKL`           | Путь к конфигу PyTorch                        | `/app/checkpoints/ditto_cfg/v0.4_hubert_cfg_pytorch.pkl`            |
| `DATA_ROOT_TRT`     | Путь к TensorRT‑моделям                       | `/app/checkpoints/ditto_trt_Ampere_Plus`                            |
| `CFG_PKL_TRT`       | Путь к конфигу TensorRT                       | `/app/checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl`                |

Пример изменения режима по умолчанию:

```bash
docker run --gpus all -d -p 8001:8000 \
  -v $(pwd)/checkpoints:/app/checkpoints \
  -e DATA_ROOT=/app/checkpoints/ditto_trt_Ampere_Plus \
  -e CFG_PKL=/app/checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl \
  ditto-pytorch:latest
```

---

## Примечания

- **TensorRT** работает только на GPU архитектуры **Ampere** (RTX 30xx) или новее. На других картах используйте режим `pytorch`.
- Внутри контейнера сервер слушает порт **8000**. В примерах выше он пробрасывается на внешний порт **8001** – при необходимости измените маппинг.
- Все временные файлы (загруженные аудио/изображения и сгенерированное видео) автоматически удаляются после отправки ответа. Очистка выполняется в фоновой задаче, чтобы избежать ошибок доступа.
- При возникновении ошибки детекции лица (модель не находит лица на изображении) API возвращает HTTP 400 с текстом `"No face detected in the source image. Please use a clear frontal face photo."`.

---

## Лицензия

Исходный код модели распространяется под лицензией **Apache‑2.0**.  
См. файл [LICENSE](LICENSE) в корне репозитория.

---

## Контакты

По вопросам и предложениям, связанным с данным REST‑расширением, обращайтесь к разработчику: **@bybyscan**.  
Для общих вопросов по модели Ditto – обратитесь к оригинальному репозиторию [antgroup/ditto-talkinghead](https://github.com/antgroup/ditto-talkinghead).
```
