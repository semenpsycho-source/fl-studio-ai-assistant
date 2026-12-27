import time
import subprocess
import logging
import requests

from config import OLLAMA_URL, OLLAMA_MODEL, API_CHAT, API_TAGS

logger = logging.getLogger("fl_tutor.ollama")


class OllamaError(Exception):
    pass


def is_available(timeout=3):
    try:
        r = requests.get(API_TAGS, timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False


def ensure_server():
    if is_available():
        return True
    try:
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        logger.warning("ollama executable not found")
        return False
    for _ in range(10):
        time.sleep(1)
        if is_available():
            return True
    return False


def chat(messages, timeout=180, retries=2):
    if not is_available(timeout=3):
        if not ensure_server():
            raise OllamaError(
                "Ollama не запущен. Установите Ollama и выполните 'ollama serve', "
                "затем скачайте модель: ollama pull " + OLLAMA_MODEL
            )
    payload = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0.3, "num_predict": 900},
    }
    last_err = None
    for attempt in range(retries + 1):
        try:
            r = requests.post(API_CHAT, json=payload, timeout=timeout)
            if r.status_code == 404:
                raise OllamaError(
                    "Модель '" + OLLAMA_MODEL + "' не найдена. Выполните: ollama pull " + OLLAMA_MODEL
                )
            r.raise_for_status()
            data = r.json()
            answer = data.get("message", {}).get("content", "")
            if not answer:
                answer = "Модель вернула пустой ответ."
            return answer
        except OllamaError:
            raise
        except Exception as e:
            last_err = e
            logger.warning("Ollama request failed (attempt %d): %s", attempt + 1, e)
            if attempt < retries:
                time.sleep(2)
                if not is_available():
                    ensure_server()
    raise OllamaError("Ошибка запроса к Ollama: " + str(last_err))


def summarize(messages, timeout=120):
    prompt = [
        {"role": "system", "content": "Сожми диалог в 5-8 предложений на русском. Сохрани: что пользователь уже сделал, что не получается, предпочтения, текущая цель."},
        {"role": "user", "content": "Диалог:\n" + "\n".join(m["role"] + ": " + m["content"] for m in messages)},
    ]
    return chat(prompt, timeout=timeout, retries=1)
