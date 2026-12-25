import io
import os
import threading
from datetime import datetime

import requests
from kivy.app import App
from kivy.clock import mainthread
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.utils import platform
from PIL import Image, ImageOps

# Замени на реальный адрес своего сервера!
BACKEND_URL = "https://photo2dock-dima86.mia0.amvera.dev"

IMAGE_FILTERS = [
    "*.jpg", "*.JPG",
    "*.jpeg", "*.JPEG",
    "*.png", "*.PNG",
    "*.webp", "*.WEBP",
]

Window.clearcolor = (0.07, 0.08, 0.1, 1)


def load_rgb_image(path: str, max_side: int) -> Image.Image:
    """Открывает изображение с учётом EXIF-поворота, белого фона вместо прозрачности и ресайза."""
    with Image.open(path) as raw:
        img = ImageOps.exif_transpose(raw)
        has_alpha = img.mode in ("RGBA", "LA") or (
            img.mode == "P" and "transparency" in img.info
        )
        if has_alpha:
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            img = bg
        else:
            img = img.convert("RGB")
        img.thumbnail((max_side, max_side))
        return img.copy()


def compress_image(path: str, max_side: int = 1400) -> bytes:
    img = load_rgb_image(path, max_side)
    try:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=82, optimize=True)
        return buf.getvalue()
    finally:
        img.close()


def get_initial_picker_dir() -> str:
    if platform == "android":
        for candidate in (
            "/storage/emulated/0/DCIM/Camera",
            "/storage/emulated/0/DCIM",
            "/storage/emulated/0/Pictures",
            "/storage/emulated/0",
        ):
            if os.path.isdir(candidate):
                return candidate
    home = os.path.expanduser("~")
    return home if os.path.isdir(home) else os.getcwd()


def get_output_candidates(fallback_dir: str) -> list[str]:
    candidates = []
    if platform == "android":
        candidates.append("/storage/emulated/0/Download")
    else:
        desktop_dl = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(desktop_dl):
            candidates.append(desktop_dl)
    if fallback_dir:
        candidates.append(fallback_dir)
    candidates.append(os.getcwd())

    # Убираем дубликаты с сохранением порядка
    unique = []
    for path in candidates:
        if path not in unique:
            unique.append(path)
    return unique


def save_output(filename: str, write_fn, fallback_dir: str) -> str:
    """Пробует сохранить файл в папку Загрузки, при ошибке прав — в запасную папку."""
    last_err = None
    for directory in get_output_candidates(fallback_dir):
        out_path = os.path.join(directory, filename)
        try:
            os.makedirs(directory, exist_ok=True)
            write_fn(out_path)
            return out_path
        except (PermissionError, OSError) as e:
            last_err = e
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
    raise last_err or OSError("Не удалось сохранить файл ни в одну папку")


def make_button(text: str, bg_color, size_hint_y=1.0) -> Button:
    btn = Button(
        text=text,
        size_hint_y=size_hint_y,
        background_color=bg_color,
        halign="center",
        valign="middle",
    )
    btn.bind(size=btn.setter("text_size"))
    return btn


class Photo2DocApp(App):
    def build(self):
        self.selected_files: list[str] = []
        self.action_buttons: list[Button] = []

        root = BoxLayout(orientation="vertical", padding=16, spacing=12)

        self.status = Label(
            text="Выбери фото (чек, накладная, документ)",
            size_hint_y=0.25,
            halign="center",
            valign="middle",
        )
        self.status.bind(size=self.status.setter("text_size"))
        root.add_widget(self.status)

        btn_pick = make_button(
            "Выбрать фото из галереи",
            bg_color=(0.2, 0.55, 0.95, 1),
            size_hint_y=0.18,
        )
        btn_pick.bind(on_press=self.open_picker)
        root.add_widget(btn_pick)

        fmt_row = BoxLayout(orientation="horizontal", spacing=10, size_hint_y=0.22)

        btn_pdf = make_button("PDF\n(офлайн)", (0.18, 0.65, 0.45, 1))
        btn_pdf.bind(on_press=lambda *_: self.make_pdf())

        btn_docx = make_button("Word\n(.docx)", (0.22, 0.42, 0.85, 1))
        btn_docx.bind(on_press=lambda *_: self.send_to_server("docx"))

        btn_xlsx = make_button("Excel\n(.xlsx)", (0.15, 0.58, 0.32, 1))
        btn_xlsx.bind(on_press=lambda *_: self.send_to_server("xlsx"))

        fmt_row.add_widget(btn_pdf)
        fmt_row.add_widget(btn_docx)
        fmt_row.add_widget(btn_xlsx)
        root.add_widget(fmt_row)

        self.action_buttons = [btn_pick, btn_pdf, btn_docx, btn_xlsx]
        return root

    @mainthread
    def set_status(self, text: str):
        self.status.text = text

    @mainthread
    def set_busy(self, busy: bool):
        for btn in self.action_buttons:
            btn.disabled = busy

    def open_picker(self, _):
        if platform == "android":
            self._ensure_android_permissions_then_pick()
        else:
            self.show_picker_popup()

    def _ensure_android_permissions_then_pick(self):
        try:
            from android import api_version
            from android.permissions import (
                Permission,
                check_permission,
                request_permissions,
            )

            perms = []
            if api_version >= 33 and hasattr(Permission, "READ_MEDIA_IMAGES"):
                perms.append(Permission.READ_MEDIA_IMAGES)
            else:
                perms.append(Permission.READ_EXTERNAL_STORAGE)
                if api_version <= 29:
                    perms.append(Permission.WRITE_EXTERNAL_STORAGE)

            missing = [p for p in perms if not check_permission(p)]
            if not missing:
                self.show_picker_popup()
                return

            def on_result(_permissions, grants):
                if all(grants):
                    self.show_picker_popup()
                else:
                    self.set_status("Нужно разрешение на доступ к фото")

            request_permissions(missing, on_result)
        except Exception as e:
            self.set_status(f"Ошибка разрешений: {e}")

    @mainthread
    def show_picker_popup(self):
        box = BoxLayout(orientation="vertical", spacing=8, padding=8)
        chooser = FileChooserIconView(
            path=get_initial_picker_dir(),
            filters=IMAGE_FILTERS,
            multiselect=True,
        )
        btn_row = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=0.14)
        btn_cancel = Button(text="Отмена")
        btn_ok = Button(text="Готово", background_color=(0.2, 0.55, 0.95, 1))
        btn_row.add_widget(btn_cancel)
        btn_row.add_widget(btn_ok)

        box.add_widget(chooser)
        box.add_widget(btn_row)

        popup = Popup(title="Выбор фото", content=box, size_hint=(0.95, 0.9))

        def confirm(_):
            self.selected_files = [p for p in chooser.selection if os.path.isfile(p)]
            count = len(self.selected_files)
            self.set_status(f"Выбрано фото: {count}" if count else "Фото не выбраны")
            popup.dismiss()

        btn_cancel.bind(on_press=lambda *_: popup.dismiss())
        btn_ok.bind(on_press=confirm)
        popup.open()

    def make_pdf(self):
        if not self.selected_files:
            self.set_status("Сначала выбери фото!")
            return

        files = list(self.selected_files)
        fallback_dir = self.user_data_dir
        self.set_busy(True)
        self.set_status("Собираю PDF...")

        def task():
            pil_images: list[Image.Image] = []
            try:
                pil_images = [load_rgb_image(p, max_side=2000) for p in files]
                out_name = f"scan_{datetime.now():%Y%m%d_%H%M%S}.pdf"

                def write_pdf(path: str):
                    pil_images[0].save(
                        path,
                        format="PDF",
                        save_all=True,
                        append_images=pil_images[1:],
                        resolution=150.0,
                    )

                out_path = save_output(out_name, write_pdf, fallback_dir)
                self.set_status(f"Готово:\n{out_path}")
            except Exception as e:
                self.set_status(f"Ошибка PDF: {e}")
            finally:
                for im in pil_images:
                    im.close()
                self.set_busy(False)

        threading.Thread(target=task, daemon=True).start()

    def send_to_server(self, fmt: str):
        if not self.selected_files:
            self.set_status("Сначала выбери фото!")
            return

        if "ВАШ-ПРОЕКТ" in BACKEND_URL or not BACKEND_URL.startswith(("http://", "https://")):
            self.set_status("Укажи реальный BACKEND_URL в main.py")
            return

        files = list(self.selected_files)
        fallback_dir = self.user_data_dir
        self.set_busy(True)
        self.set_status(f"Отправляю на разбор ({fmt.upper()})...")

        def task():
            try:
                files_payload = [
                    ("files", (f"page_{idx}.jpg", compress_image(path), "image/jpeg"))
                    for idx, path in enumerate(files)
                ]
                with requests.post(
                    BACKEND_URL,
                    data={"fmt": fmt},
                    files=files_payload,
                    timeout=(10, 120),
                ) as resp:
                    if resp.status_code != 200:
                        self.set_status(
                            f"Ошибка сервера ({resp.status_code}): {resp.text[:140]}"
                        )
                        return

                    content_type = resp.headers.get("Content-Type", "").lower()
                    content = resp.content
                    if not content or "text/html" in content_type:
                        self.set_status("Сервер вернул некорректный ответ")
                        return

                out_name = f"scan_{datetime.now():%Y%m%d_%H%M%S}.{fmt}"

                def write_bytes(path: str):
                    with open(path, "wb") as f:
                        f.write(content)

                out_path = save_output(out_name, write_bytes, fallback_dir)
                self.set_status(f"Сохранено:\n{out_path}")
            except requests.exceptions.Timeout:
                self.set_status("Таймаут: сервер не ответил вовремя")
            except requests.exceptions.ConnectionError:
                self.set_status("Нет связи с сервером")
            except Exception as e:
                self.set_status(f"Ошибка: {e}")
            finally:
                self.set_busy(False)

        threading.Thread(target=task, daemon=True).start()


if __name__ == "__main__":
    Photo2DocApp().run()
