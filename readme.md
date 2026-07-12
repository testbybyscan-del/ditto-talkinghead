# 🗣️ Ditto Talking Head — REST API

> **Сервис для синтеза видео с говорящей головой на основе модели Ditto от Ant Group.**  
> Превращает статичное изображение лица и аудиозапись в реалистичное видео с синхронизацией губ и мимикой.

<div align="center">
  <a href="https://raw.githubusercontent.com/testbybyscan-del/ditto-talkinghead/007ba32ece8c9533f234ff37e6faa48601b3a602/debross.mp4" download>
    📥 Скачать пример видео (debross.mp4)
  </a>
  <br>
  <em>📹 Пример работы сервиса — генерация видео из фото и аудио</em>
</div>

---

## 📋 Оглавление

- [Особенности](#-особенности)
- [Быстрый старт](#-быстрый-старт)
- [Установка и запуск](#-установка-и-запуск)
- [Использование API](#-использование-api)
- [Примеры запросов](#-примеры-запросов)
- [Режимы инференса](#-режимы-инференса-torch-vs-tensorrt)
- [Переменные окружения](#-переменные-окружения)
- [Структура проекта](#-структура-проекта)
- [Обработка ошибок](#-обработка-ошибок)
- [Лицензия](#-лицензия)
- [Благодарности](#-благодарности)

---

## ✨ Особенности

| № | Возможность | Описание |
|---|-------------|----------|
| 1 | **10+ аудиоформатов** | WAV, MP3, M4A, AAC, OGG, FLAC, WMA, AIFF, OPUS, MP4, M4B — автоматическая конвертация |
| 2 | **Два движка инференса** | PyTorch (универсальный) и TensorRT (ускоренный для Ampere+) |
| 3 | **Автоочистка файлов** | Временные файлы удаляются через заданное время (TTL) |
| 4 | **Интеллектуальные ошибки** | HTTP 400 (нет лица), 504 (таймаут), 500 (внутренняя ошибка) |
| 5 | **Swagger UI** | Интерактивная документация по адресу `/docs` |
| 6 | **Docker + GPU** | Готовый контейнер с поддержкой NVIDIA CUDA |
| 7 | **Масштабируемость** | Легко встраивается в микросервисную архитектуру |

---

## 🚀 Быстрый старт

**Запустите сервис одной командой:**

```bash
git clone git@github.com:testbybyscan-del/ditto-talkinghead.git
cd ditto-talkinghead
docker-compose up -d
```

**Сервис доступен по адресу:** `http://localhost:8000`

**Swagger документация:** `http://localhost:8000/docs`

---

## 📦 Установка и запуск

### Требования

| Компонент | Минимальная версия |
|-----------|-------------------|
| Docker | 20.10+ |
| NVIDIA Container Toolkit | — |
| GPU NVIDIA | CUDA 11.8+, VRAM 6+ ГБ |
| ОС | Linux (Ubuntu 20.04/22.04) или WSL2 |

### Вариант 1: Docker Compose (рекомендуемый)

```bash
# 1. Клонировать репозиторий
git clone git@github.com:testbybyscan-del/ditto-talkinghead.git
cd ditto-talkinghead

# 2. Настроить переменные окружения
cp .env.example .env

# 3. Запустить контейнер
docker-compose up -d

# 4. Проверить работу
curl http://localhost:8000/docs
```

### Вариант 2: Локальный запуск (без Docker)

```bash
# Установить зависимости
pip install -r requirements.txt

# Запустить сервер
uvicorn api:app --host 0.0.0.0 --port 8000
```

### Остановка сервиса

```bash
docker-compose down
```

---

## 🔧 Использование API

### Эндпоинт: `POST /generate`

**Параметры запроса (multipart/form-data):**

| Поле | Тип | Обязательное | Описание |
|------|-----|--------------|----------|
| `image` | File | ✅ Да | Изображение с лицом (JPG, PNG, BMP, WEBP) |
| `audio` | File | ✅ Да | Аудиофайл с речью (WAV, MP3, M4A, AAC, OGG, FLAC, WMA, AIFF, OPUS, MP4, M4B) |
| `face_id` | string | ❌ Нет | Идентификатор лица (по умолчанию — первое обнаруженное) |
| `output_fps` | integer | ❌ Нет | Частота кадров (по умолчанию — 25) |

**Успешный ответ (200 OK):**

```json
{
  "status": "success",
  "video_url": "/output/abc123.mp4",
  "duration_sec": 3.5
}
```

**Коды ошибок:**

| Код | Описание |
|-----|----------|
| 400 | Лицо не обнаружено или отсутствует файл |
| 504 | Превышен таймаут инференса |
| 500 | Внутренняя ошибка сервера |

---

## 📝 Примеры запросов

### cURL

```bash
curl -X POST "http://localhost:8000/generate" \
  -F "image=@portrait.jpg" \
  -F "audio=@speech.mp3" \
  -F "output_fps=30" \
  -o video.mp4
```

### Python

```python
import requests

url = "http://localhost:8000/generate"
files = {
    "image": open("portrait.jpg", "rb"),
    "audio": open("speech.mp3", "rb")
}
response = requests.post(url, files=files)

if response.status_code == 200:
    result = response.json()
    print(f"✅ Видео: http://localhost:8000{result['video_url']}")
else:
    print(f"❌ Ошибка: {response.status_code}")
```

### JavaScript (fetch)

```javascript
const formData = new FormData();
formData.append('image', fileInput.files[0]);
formData.append('audio', audioInput.files[0]);

fetch('http://localhost:8000/generate', {
  method: 'POST',
  body: formData
})
.then(res => res.json())
.then(data => console.log(data.video_url));
```

---

## ⚡ Режимы инференса: Torch vs TensorRT

| Критерий | PyTorch | TensorRT |
|----------|---------|----------|
| **Совместимость** | Любые GPU с CUDA 11.8+ | Ampere+ (RTX 30xx, 40xx, A100) |
| **Скорость** | Базовый уровень | **На 40–70% быстрее** |
| **Загрузка модели** | ~5–10 сек | ~15–20 сек |
| **VRAM** | ~6 ГБ | ~8 ГБ |
| **Рекомендация** | Тестирование | **Production** ⭐ |

---

## ⚙️ Переменные окружения

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `INFERENCE_MODE` | `torch` или `tensorrt` | `torch` |
| `CUDA_VISIBLE_DEVICES` | Индекс GPU | `0` |
| `API_PORT` | Порт сервиса | `8000` |
| `INFERENCE_TIMEOUT` | Таймаут инференса (сек) | `60` |
| `TEMP_FILE_TTL` | Время жизни временных файлов (мин) | `5` |
| `LOG_LEVEL` | Уровень логирования | `info` |

---

## 📁 Структура проекта

```
ditto-talkinghead/
├── Dockerfile                 # Многостадийная сборка
├── docker-compose.yml         # Оркестрация
├── api.py                     # FastAPI-сервер
├── ditto/                     # Исходный код модели (submodule)
├── requirements.txt           # Зависимости Python
├── .env.example               # Шаблон переменных окружения
├── .dockerignore              # Исключения для Docker
└── readme.md                  # Документация
```

---

## 🛡️ Обработка ошибок

| Ситуация | HTTP-код | Сообщение |
|----------|----------|-----------|
| Нет лица на изображении | 400 | `Face not detected in the image` |
| Превышен таймаут | 504 | `Inference timeout exceeded` |
| Ошибка CUDA/памяти | 500 | `Internal server error: {details}` |
| Неподдерживаемый формат аудио | 400 | `Unsupported audio format` |

---

## 📄 Лицензия

Проект является производным от модели **Ditto (Ant Group)** и распространяется под лицензией **Apache 2.0**.

---

## 🙏 Благодарности

- **Ant Group** — за создание модели Ditto
- **FastAPI** — за производительный веб-фреймворк
- **PyTorch & TensorRT** — за инструменты глубокого обучения
- **Всем контрибьюторам и тестировщикам**
- **Telegram-каналу [hackspace_it](https://t.me/hackspace_it)** — за полезные публикации и поддержку сообщества

---

## 👤 Автор

**@Bybyscan** — разработка REST API, Docker-упаковка, документация

[![GitHub](https://img.shields.io/badge/GitHub-@Bybyscan-181717?style=social&logo=github)](https://github.com/testbybyscan-del)
[![Telegram](https://img.shields.io/badge/Telegram-@bybyscan-26A5E4?style=social&logo=telegram)](https://t.me/bybyscan)

---

## ⭐ Поддержка проекта

Если этот проект был полезен для вас:

- Поставьте ⭐ **звезду** на GitHub
- Сделайте **fork** и доработайте под свои задачи
- Расскажите о проекте в соцсетях
- Создайте **Issue** или **Pull Request**

---

> **Последнее обновление:** июль 2026  
> **Версия:** 1.0.0
```
