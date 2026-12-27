import os
import sys
import time
import logging

from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTextEdit, QLabel, QLineEdit, QTabWidget, QProgressBar, QListWidget,
    QListWidgetItem, QSplitter
)
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QFont, QIcon

from config import BASE_DIR
sys.path.insert(0, str(BASE_DIR))

import storage
import textbook
from ollama_client import chat as ollama_chat, summarize as ollama_summarize, OllamaError, is_available
from screen import capture_screen
from logging_setup import setup_logging

logger = setup_logging()
storage.init_db()
textbook.ensure_textbook()

CHAPTERS = textbook.load_textbook()

SYSTEM_PROMPT = (
    "Ты личный репетитор по FL Studio для начинающего. "
    "Обучай по шагам: объясняй простым русским языком, используй точные названия кнопок. "
    "Не выдумывай элементы интерфейса, которых не видишь. "
    "Если информации мало — задай уточняющий вопрос. "
    "Помогай с ритмом, мелодией, гармонией, аранжировкой, эффектами, сведением и мастерингом. "
    "Отвечай на русском языке. "
    "Когда проверяешь скриншот — опиши, что видно, что сделано правильно и что исправить."
)


class ChatWorker(QThread):
    finished_text = Signal(str)
    error = Signal(str)

    def __init__(self, messages, parent=None):
        super().__init__(parent)
        self.messages = messages

    def run(self):
        try:
            answer = ollama_chat(self.messages, timeout=180, retries=2)
            self.finished_text.emit(answer)
        except Exception as e:
            self.error.emit(str(e))


class AssistantWindow(QWidget):
    hotkey_signal = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("FL Studio AI Репетитор")
        _icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.ico")
        if os.path.exists(_icon):
            self.setWindowIcon(QIcon(_icon))
        self.resize(900, 700)
        self.setMinimumSize(640, 480)

        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

        # Background image
        bg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "background.jpg")
        if os.path.exists(bg):
            self.setStyleSheet(
                "QWidget { background-image: url(%s); background-repeat: no-repeat; background-position: center; background-size: cover; }" % bg.replace(chr(92), '/')
            )

        self.worker = None
        self.hotkey_handle = None

        self.base_system = {"role": "system", "content": SYSTEM_PROMPT}
        self.messages = [dict(self.base_system)]

        summary = storage.get_latest_summary()
        if summary:
            self.messages.append({"role": "system", "content": "Резюме предыдущего диалога:\n" + summary})

        for m in storage.get_recent_messages(20):
            self.messages.append({"role": m["role"], "content": m["content"]})

        # current chapter
        saved_id = storage.get_meta("current_chapter_id", CHAPTERS[0]["id"] if CHAPTERS else None)
        self.current_index = 0
        for i, ch in enumerate(CHAPTERS):
            if ch["id"] == saved_id:
                self.current_index = i
                break

        self._build_ui()
        self.refresh_textbook()
        self.render_chat()

        try:
            import keyboard
            self.hotkey_handle = keyboard.add_hotkey("ctrl+alt+f8", self.hotkey_signal.emit, suppress=True)
        except Exception as e:
            logger.warning("hotkey register failed: %s", e)
            self.status.setText("Горячая клавиша не зарегистрирована: " + str(e))

        self.hotkey_signal.connect(self.analyze_screen)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel("FL Studio AI Репетитор")
        title.setStyleSheet("font-size: 22px; font-weight: bold; padding: 6px;")
        layout.addWidget(title)

        self.status = QLabel("Готов к работе. Ctrl+Alt+F8 — анализ экрана.")
        layout.addWidget(self.status)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, len(CHAPTERS))
        layout.addWidget(self.progress_bar)

        self.chapter_label = QLabel("")
        self.chapter_label.setStyleSheet("font-weight: bold; padding: 4px;")
        layout.addWidget(self.chapter_label)

        tabs = QTabWidget()
        layout.addWidget(tabs, stretch=1)

        # Chat tab
        chat_widget = QWidget()
        chat_layout = QVBoxLayout(chat_widget)
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Здесь появится история общения...")
        chat_layout.addWidget(self.output, stretch=1)

        input_layout = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Напиши вопрос репетитору...")
        self.send_button = QPushButton("Отправить")
        self.send_button.setMinimumHeight(36)
        self.send_button.clicked.connect(self.send_message)
        self.input.returnPressed.connect(self.send_message)
        input_layout.addWidget(self.input)
        input_layout.addWidget(self.send_button)
        chat_layout.addLayout(input_layout)

        btn_layout = QHBoxLayout()
        self.analyze_button = QPushButton("Анализировать экран (Ctrl+Alt+F8)")
        self.analyze_button.setMinimumHeight(36)
        self.analyze_button.clicked.connect(self.analyze_screen)
        self.homework_button = QPushButton("Проверить домашку по скриншоту")
        self.homework_button.setMinimumHeight(36)
        self.homework_button.clicked.connect(self.check_homework)
        btn_layout.addWidget(self.analyze_button)
        btn_layout.addWidget(self.homework_button)
        chat_layout.addLayout(btn_layout)

        tabs.addTab(chat_widget, "Чат")

        # Textbook tab
        tb_widget = QWidget()
        tb_layout = QVBoxLayout(tb_widget)

        self.tb_title = QLabel("")
        self.tb_title.setStyleSheet("font-size: 18px; font-weight: bold;")
        tb_layout.addWidget(self.tb_title)

        self.tb_theory = QTextEdit()
        self.tb_theory.setReadOnly(True)
        self.tb_theory.setPlaceholderText("Теория...")
        tb_layout.addWidget(self.tb_theory, stretch=1)

        self.tb_exercise = QTextEdit()
        self.tb_exercise.setReadOnly(True)
        self.tb_exercise.setPlaceholderText("Упражнение...")
        self.tb_exercise.setMaximumHeight(160)
        tb_layout.addWidget(self.tb_exercise)

        self.tb_check = QLabel("")
        self.tb_check.setWordWrap(True)
        self.tb_check.setStyleSheet("font-style: italic; padding: 4px;")
        tb_layout.addWidget(self.tb_check)

        next_layout = QHBoxLayout()
        self.next_button = QPushButton("Дальше (отметить главу пройденной)")
        self.next_button.setMinimumHeight(36)
        self.next_button.clicked.connect(self.next_chapter)
        next_layout.addWidget(self.next_button)
        tb_layout.addLayout(next_layout)

        self.progress_list = QListWidget()
        self.progress_list.setMaximumHeight(140)
        tb_layout.addWidget(self.progress_list)

        tabs.addTab(tb_widget, "Учебник")

    def render_chat(self):
        lines = []
        for message in self.messages:
            role = message.get("role")
            if role == "system":
                continue
            title = "Ты" if role == "user" else "Репетитор"
            content = message.get("content", "")
            lines.append(f"{title}:\n{content}\n")
        self.output.setPlainText("\n".join(lines))
        sb = self.output.verticalScrollBar()
        sb.setValue(sb.maximum())

    def start_request(self):
        if self.worker is not None:
            return
        self.analyze_button.setEnabled(False)
        self.send_button.setEnabled(False)
        self.homework_button.setEnabled(False)
        self.input.setEnabled(False)
        self.status.setText("Модель обрабатывает запрос...")

        messages_copy = [dict(m) for m in self.messages]
        self.worker = ChatWorker(messages_copy, self)
        self.worker.finished_text.connect(self.show_result)
        self.worker.error.connect(self.show_error)
        self.worker.finished.connect(self.worker_finished)
        self.worker.start()

    def analyze_screen(self):
        if self.worker is not None:
            return
        try:
            self.hide()
            time.sleep(0.25)
            encoded, path = capture_screen()
            prompt = (
                "Проанализируй текущий экран FL Studio. "
                "Опиши, что я вижу, и подскажи, с чего лучше начать или что делать дальше."
            )
            self.messages.append({"role": "user", "content": prompt, "images": [encoded]})
            storage.add_message("user", "[скриншот] " + prompt, image_path=path)
            self.showNormal()
            self.raise_()
            self.activateWindow()
            self.render_chat()
            self.start_request()
        except Exception as e:
            self.showNormal()
            self.raise_()
            self.activateWindow()
            self.messages.append({"role": "assistant", "content": "Ошибка захвата экрана: " + str(e)})
            storage.add_message("assistant", "Ошибка захвата экрана: " + str(e))
            self.render_chat()
            self.show_error(str(e))

    def check_homework(self):
        if self.worker is not None:
            return
        ch = self.current_chapter()
        try:
            self.hide()
            time.sleep(0.25)
            encoded, path = capture_screen()
            prompt = (
                "Проверь домашку по текущей главе: '" + ch["title"] + "'. "
                "Задание: " + ch["exercise"] + "\n"
                "Что сделано правильно, что исправить, следующий шаг."
            )
            self.messages.append({"role": "user", "content": prompt, "images": [encoded]})
            storage.add_message("user", "[скриншот домашки] " + prompt, image_path=path)
            storage.add_homework(ch["id"], path, None)
            self.showNormal()
            self.raise_()
            self.activateWindow()
            self.render_chat()
            self.start_request()
        except Exception as e:
            self.showNormal()
            self.raise_()
            self.activateWindow()
            self.messages.append({"role": "assistant", "content": "Ошибка захвата экрана: " + str(e)})
            storage.add_message("assistant", "Ошибка захвата экрана: " + str(e))
            self.render_chat()
            self.show_error(str(e))

    def send_message(self):
        if self.worker is not None:
            return
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.messages.append({"role": "user", "content": text})
        storage.add_message("user", text)
        self.render_chat()
        self.start_request()

    def show_result(self, answer):
        self.messages.append({"role": "assistant", "content": answer})
        storage.add_message("assistant", answer)
        self.render_chat()
        self.status.setText("Ответ получен. Можешь задать следующий вопрос.")
        self.bring_to_front()
        self.maybe_summarize()

    def show_error(self, error):
        self.status.setText("Ошибка запроса.")
        self.output.append("\nОшибка:\n" + error)
        if len(self.messages) > 1 and self.messages[-1].get("role") == "user":
            # remove failed user message from in-memory (keep db? remove last raw)
            self.messages.pop()
        self.bring_to_front()

    def worker_finished(self):
        worker = self.worker
        self.worker = None
        if worker is not None:
            worker.deleteLater()
        self.analyze_button.setEnabled(True)
        self.send_button.setEnabled(True)
        self.homework_button.setEnabled(True)
        self.input.setEnabled(True)

    def bring_to_front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def current_chapter(self):
        if not CHAPTERS:
            return {"id": "", "title": "", "theory": "", "exercise": "", "check": ""}
        idx = max(0, min(self.current_index, len(CHAPTERS) - 1))
        return CHAPTERS[idx]

    def refresh_textbook(self):
        ch = self.current_chapter()
        self.chapter_label.setText(f"Текущая глава: {ch['title']}")
        self.tb_title.setText(ch["title"])
        self.tb_theory.setPlainText(ch.get("theory", ""))
        self.tb_exercise.setPlainText(ch.get("exercise", ""))
        self.tb_check.setText("Проверка: " + ch.get("check", ""))

        # progress list
        self.progress_list.clear()
        allp = storage.get_all_progress()
        done_count = 0
        for ch2 in CHAPTERS:
            st = allp.get(ch2["id"], {}).get("status", "not_started")
            if st == "done":
                done_count += 1
                mark = "[x]"
            elif st == "in_progress":
                mark = "[~]"
            else:
                mark = "[ ]"
            item = QListWidgetItem(f"{mark} {ch2['title']}")
            self.progress_list.addItem(item)

        self.progress_bar.setValue(done_count)
        storage.set_meta("current_chapter_id", ch["id"])

    def next_chapter(self):
        ch = self.current_chapter()
        storage.set_progress(ch["id"], "done")
        if self.current_index < len(CHAPTERS) - 1:
            self.current_index += 1
            storage.set_meta("current_chapter_id", CHAPTERS[self.current_index]["id"])
        self.refresh_textbook()
        self.status.setText("Глава отмечена пройденной. Дальше.")

    def maybe_summarize(self):
        non_system = [m for m in self.messages if m["role"] != "system"]
        if len(non_system) <= 24:
            return
        # leading system messages
        lead = []
        i = 0
        while i < len(self.messages) and self.messages[i]["role"] == "system":
            lead.append(self.messages[i])
            i += 1
        tail_count = 12
        if len(self.messages) - i <= tail_count:
            return
        to_sum = self.messages[i:-(tail_count)]
        rest = self.messages[-(tail_count):]

        # base system prompt is first lead entry
        base_system = lead[0] if lead else dict(self.base_system)
        existing_summary = None
        for m in lead[1:]:
            if m.get("content", "").startswith("Резюме предыдущего диалога:"):
                existing_summary = m["content"].split(":", 1)[-1].strip() if ":" in m["content"] else m["content"]

        try:
            new_part = ollama_summarize(to_sum)
        except Exception as e:
            logger.warning("summarize failed: %s", e)
            # trim without summary
            self.messages = [base_system] + rest
            storage.clear_raw_messages()
            for m in rest:
                if m["role"] != "system":
                    storage.add_message(m["role"], m["content"])
            return

        if existing_summary:
            combined = existing_summary + "\n" + new_part
        else:
            combined = new_part
        storage.save_summary(combined)

        self.messages = [base_system, {"role": "system", "content": "Резюме предыдущего диалога:\n" + combined}] + rest

        storage.clear_raw_messages()
        for m in rest:
            if m["role"] != "system":
                storage.add_message(m["role"], m["content"])

    def closeEvent(self, event):
        try:
            if self.hotkey_handle is not None:
                import keyboard
                keyboard.remove_hotkey(self.hotkey_handle)
                self.hotkey_handle = None
        except Exception:
            pass
        if self.worker is not None and self.worker.isRunning():
            self.worker.wait()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("FL Studio AI Репетитор")
    window = AssistantWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
