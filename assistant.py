import os
import sys
import base64
import io
import time

import requests
import mss
import keyboard

from dotenv import load_dotenv
from PIL import Image

from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTextEdit,
    QLabel,
    QLineEdit
)

from PySide6.QtCore import QThread, Signal, Qt

load_dotenv()

MODEL = os.getenv("OLLAMA_MODEL", "qwen3-vl:8b-instruct")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
API_URL = OLLAMA_URL + "/api/chat"

SYSTEM_PROMPT = """
Ты локальный музыкальный наставник по FL Studio.

Твоя задача — обучать пользователя созданию музыки,
а не делать музыку вместо него.

Объясняй действия новичку пошагово.
Используй точные названия кнопок и элементов интерфейса.
Не выдумывай элементы, которых не видишь.
Если информации недостаточно, задай уточняющий вопрос.

Помогай изучать ритм, мелодию, гармонию,
аранжировку, плагины и сведение.

Отвечай на русском языке.
"""


class ChatWorker(QThread):

    finished_text = Signal(str)
    error = Signal(str)

    def __init__(self, messages, parent=None):
        super().__init__(parent)
        self.messages = messages

    def run(self):

        try:
            payload = {
                "model": MODEL,
                "messages": self.messages,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 700
                }
            }

            response = requests.post(
                API_URL,
                json=payload,
                timeout=180
            )

            response.raise_for_status()

            result = response.json()

            answer = result.get(
                "message", {}
            ).get(
                "content", ""
            )

            if not answer:
                answer = "Модель вернула пустой ответ."

            self.finished_text.emit(answer)

        except Exception as e:
            self.error.emit(str(e))


class AssistantWindow(QWidget):

    hotkey_signal = Signal()

    def __init__(self):
        super().__init__()

        self.setWindowTitle("FL Studio AI Assistant")
        self.resize(760, 650)
        self.setMinimumSize(520, 400)

        self.setWindowFlag(
            Qt.WindowStaysOnTopHint,
            True
        )

        self.worker = None
        self.hotkey_handle = None

        self.messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            }
        ]

        layout = QVBoxLayout(self)

        title = QLabel("FL Studio AI Assistant")
        title.setStyleSheet(
            "font-size: 23px;"
            "font-weight: bold;"
            "padding: 8px;"
        )

        self.status = QLabel(
            "Готов к работе. Ctrl + Alt + F8 — анализ экрана."
        )

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(
            "Здесь появится история общения..."
        )

        input_layout = QHBoxLayout()

        self.input = QLineEdit()
        self.input.setPlaceholderText(
            "Напиши вопрос помощнику..."
        )

        self.send_button = QPushButton("Отправить")
        self.send_button.setMinimumHeight(40)

        self.send_button.clicked.connect(
            self.send_message
        )

        self.input.returnPressed.connect(
            self.send_message
        )

        input_layout.addWidget(self.input)
        input_layout.addWidget(self.send_button)

        self.button = QPushButton(
            "Анализировать экран (Ctrl + Alt + F8)"
        )

        self.button.setMinimumHeight(42)
        self.button.clicked.connect(self.analyze)

        layout.addWidget(title)
        layout.addWidget(self.status)
        layout.addWidget(self.output)
        layout.addLayout(input_layout)
        layout.addWidget(self.button)

        self.hotkey_signal.connect(self.analyze)

        self.hotkey_handle = keyboard.add_hotkey(
            "ctrl+alt+f8",
            self.hotkey_signal.emit,
            suppress=True
        )

    def render_chat(self):

        lines = []

        for message in self.messages:

            role = message.get("role")

            if role == "system":
                continue

            if role == "user":
                title = "Ты"
            else:
                title = "Помощник"

            content = message.get("content", "")

            lines.append(
                f"{title}:\n{content}\n"
            )

        self.output.setPlainText(
            "\n".join(lines)
        )

        scrollbar = self.output.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def start_request(self):

        if self.worker is not None:
            return

        self.button.setEnabled(False)
        self.send_button.setEnabled(False)
        self.input.setEnabled(False)

        self.status.setText(
            "Qwen3-VL обрабатывает запрос..."
        )

        # Создаём отдельную копию истории для потока
        messages_copy = [
            dict(message)
            for message in self.messages
        ]

        self.worker = ChatWorker(
            messages_copy,
            self
        )

        self.worker.finished_text.connect(
            self.show_result
        )

        self.worker.error.connect(
            self.show_error
        )

        self.worker.finished.connect(
            self.worker_finished
        )

        self.worker.start()

    def analyze(self):

        if self.worker is not None:
            return

        try:
            # Скрываем окно, чтобы оно не мешало скриншоту
            self.hide()

            time.sleep(0.25)

            with mss.mss() as sct:

                screenshot = sct.grab(
                    sct.monitors[1]
                )

                image = Image.frombytes(
                    "RGB",
                    screenshot.size,
                    screenshot.rgb
                )

            image.thumbnail((1600, 1600))

            buffer = io.BytesIO()

            image.save(
                buffer,
                format="JPEG",
                quality=85
            )

            encoded = base64.b64encode(
                buffer.getvalue()
            ).decode("utf-8")

            self.messages.append({
                "role": "user",
                "content": (
                    "Проанализируй текущий экран FL Studio. "
                    "Опиши, что я вижу, и подскажи, "
                    "с чего лучше начать или что делать дальше."
                ),
                "images": [encoded]
            })

            self.render_chat()
            self.start_request()

        except Exception as e:

            self.messages.append({
                "role": "assistant",
                "content": "Ошибка захвата экрана: " + str(e)
            })

            self.render_chat()
            self.show_error(str(e))

    def send_message(self):

        if self.worker is not None:
            return

        text = self.input.text().strip()

        if not text:
            return

        self.input.clear()

        self.messages.append({
            "role": "user",
            "content": text
        })
        self.render_chat()
        self.start_request()

    def bring_to_front(self):

        self.showNormal()
        self.raise_()
        self.activateWindow()

    def show_result(self, answer):

        self.messages.append({
            "role": "assistant",
            "content": answer
        })

        self.render_chat()

        self.status.setText(
            "Ответ получен. Можешь задать следующий вопрос."
        )

        self.bring_to_front()

    def show_error(self, error):

        self.status.setText(
            "Ошибка запроса."
        )

        self.output.append(
            "\nОшибка:\n" + error
        )

        # Удаляем неудавшийся запрос из истории
        if (
            len(self.messages) > 1
            and self.messages[-1].get("role") == "user"
        ):
            self.messages.pop()

        self.bring_to_front()

    def worker_finished(self):

        worker = self.worker
        self.worker = None

        if worker is not None:
            worker.deleteLater()

        self.button.setEnabled(True)
        self.send_button.setEnabled(True)
        self.input.setEnabled(True)

    def closeEvent(self, event):

        if self.hotkey_handle is not None:

            keyboard.remove_hotkey(
                self.hotkey_handle
            )

            self.hotkey_handle = None

        if self.worker is not None:

            if self.worker.isRunning():
                self.worker.wait()

        event.accept()


if __name__ == "__main__":

    app = QApplication(sys.argv)

    app.setApplicationName(
        "FL Studio AI Assistant"
    )

    window = AssistantWindow()
    window.show()

    sys.exit(app.exec())
