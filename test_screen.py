import os
import base64
import io

import requests
import mss
from PIL import Image
from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("OLLAMA_MODEL", "qwen3-vl:8b-instruct")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
API_URL = OLLAMA_URL + "/api/generate"

# Захват экрана
with mss.mss() as sct:
    monitor = sct.monitors[1]
    screenshot = sct.grab(monitor)

    image = Image.frombytes(
        "RGB",
        screenshot.size,
        screenshot.rgb
    )

# Уменьшаем изображение для экономии видеопамяти и ускорения анализа
image.thumbnail((1600, 1600))

buffer = io.BytesIO()
image.save(buffer, format="JPEG", quality=85)

image_base64 = base64.b64encode(
    buffer.getvalue()
).decode("utf-8")

# Отправляем изображение модели
payload = {
    "model": MODEL,
    "prompt": (
        "Опиши текущий экран Windows. "
        "Перечисли видимые приложения и их содержимое. "
        "Используй только факты, которые действительно видны."
    ),
    "images": [image_base64],
    "stream": False,
    "options": {
        "temperature": 0,
        "num_predict": 300
    }
}

print("Анализирую экран, подожди...")

response = requests.post(
    API_URL,
    json=payload,
    timeout=180
)

response.raise_for_status()
result = response.json()

print("\nОтвет Qwen3-VL:\n")
print(result.get("response", "Модель не вернула текст."))
