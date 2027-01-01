import io
import json
import os
import subprocess
import threading
import time
import traceback
import uuid
import webbrowser
from datetime import datetime

import requests
from kivy.app import App
from kivy.clock import mainthread
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform
from PIL import Image as PILImage
from PIL import ImageChops, ImageFilter, ImageOps

API_BASE_URL = "https://photo2dock-dima86.mia0.amvera.tech"
TG_BOT_USERNAME = "phototodoc_bot"

REQ_PICK_IMAGES = 1001
REQ_CAPTURE_CAMERA = 1002
MAX_HISTORY_ITEMS = 10
MAX_SERVER_PHOTOS_SIMPLE = 10
MAX_SERVER_PHOTOS_EXACT = 5

MIME_MAP = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

FORMAT_META = {
    "pdf": {
        "title": "PDF",
        "subtitle": "Бесплатно",
        "button": "Создать PDF",
        "accent": (0.14, 0.72, 0.50, 1),
    },
    "docx": {
        "title": "Word",
        "subtitle": ".docx",
        "button": "Создать Word (.docx)",
        "accent": (0.28, 0.54, 0.98, 1),
    },
    "xlsx": {
        "title": "Excel",
        "subtitle": ".xlsx",
        "button": "Создать Excel (.xlsx)",
        "accent": (0.18, 0.68, 0.40, 1),
    },
}

FONTS = [
    "Times New Roman",
    "Arial",
    "Calibri",
    "Verdana",
    "Georgia",
    "Courier New",
]
LINE_SPACINGS = [1.0, 1.15, 1.5, 2.0]
ALIGN_ITEMS = [
    ("left", "Лево"),
    ("justify", "Ширина"),
    ("center", "Центр"),
    ("right", "Право"),
]
ORIENT_ITEMS = [
    ("auto", "Авто"),
    ("portrait", "Книжн."),
    ("landscape", "Альбом."),
]
PAPER_ITEMS = [
    ("A4", "A4"),
    ("Letter", "Letter"),
]
COMMA_ITEMS = [
    ("auto", "Авто"),
    ("thousands", "Тысячи"),
    ("decimal", "Дробь"),
]
MARGIN_PRESETS = [
    ("Стандарт РФ", (2.0, 2.0, 3.0, 1.5)),
    ("Узкие", (1.0, 1.0, 1.0, 1.0)),
    ("Широкие", (2.5, 2.5, 3.0, 3.0)),
]

DEFAULT_OPTIONS = {
    "font_name": "Times New Roman",
    "font_size": 12,
    "line_spacing": 1.15,
    "align": "left",
    "first_line_indent": 0.0,
    "space_after": 6,
    "margin_top": 2.0,
    "margin_bottom": 2.0,
    "margin_left": 3.0,
    "margin_right": 1.5,
    "orientation": "auto",
    "paper_size": "A4",
    "comma_mode": "auto",
    "page_numbers": True,
    "table_borders": True,
    "table_header": True,
    "wrap_text": True,
    "zebra_rows": False,
}

# Цвета темы
BG_DARK = (0.055, 0.070, 0.098, 1)
CARD_BG = (0.098, 0.122, 0.165, 1)
CARD_INNER = (0.133, 0.165, 0.220, 1)
BORDER_SUBTLE = (0.20, 0.24, 0.32, 1)
TEXT_PRIMARY = (0.95, 0.96, 0.98, 1)
TEXT_MUTED = (0.58, 0.64, 0.74, 1)
BTN_PRIMARY = (0.24, 0.51, 0.96, 1)
BTN_PRIMARY_DIM = (0.18, 0.22, 0.30, 1)
ACCENT_TEAL = (0.14, 0.72, 0.50, 1)
ACCENT_AMBER = (0.92, 0.64, 0.18, 1)
DANGER = (0.90, 0.28, 0.30, 1)

IMAGE_FILTERS = [
    "*.jpg", "*.JPG",
    "*.jpeg", "*.JPEG",
    "*.png", "*.PNG",
    "*.webp", "*.WEBP",
]

Window.clearcolor = BG_DARK


def api_url(path: str) -> str:
    return f"{API_BASE_URL.rstrip('/')}/{path.lstrip('/')}"


def open_telegram_bot(start_param: str = ""):
    tg_url = f"tg://resolve?domain={TG_BOT_USERNAME}"
    web_url = f"https://t.me/{TG_BOT_USERNAME}"
    if start_param:
        tg_url += f"&start={start_param}"
        web_url += f"?start={start_param}"

    if platform == "android":
        from jnius import autoclass, cast

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        JavaString = autoclass("java.lang.String")
        activity = cast("android.app.Activity", PythonActivity.mActivity)

        for candidate in (tg_url, web_url):
            try:
                intent = Intent(Intent.ACTION_VIEW, Uri.parse(JavaString(candidate)))
                activity.startActivity(intent)
                return
            except Exception:
                continue
        return

    try:
        webbrowser.open(web_url)
    except Exception:
        pass


def save_crash_log(err_text: str):
    try:
        with open(
            "/storage/emulated/0/Download/photo2doc_crash.txt",
            "w",
            encoding="utf-8",
        ) as f:
            f.write(err_text)
    except Exception:
        pass


def build_error_widget(err_text: str) -> ScrollView:
    sv = ScrollView(do_scroll_x=False)
    box = BoxLayout(orientation="vertical", padding=dp(14), size_hint_y=None)
    box.bind(minimum_height=box.setter("height"))
    lbl = Label(
        text="Ошибка запуска:\n\n" + err_text,
        color=(1, 0.55, 0.55, 1),
        font_size=sp(12),
        halign="left",
        valign="top",
        size_hint_y=None,
    )
    lbl.bind(
        width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)),
        texture_size=lambda inst, ts: setattr(inst, "height", ts[1] + dp(12)),
    )
    box.add_widget(lbl)
    sv.add_widget(box)
    return sv


def _fmt_num(val: float) -> str:
    return f"{val:g}"


def _fmt_credits(n: int) -> str:
    val = abs(int(n))
    if 11 <= (val % 100) <= 14:
        word = "кредитов"
    elif val % 10 == 1:
        word = "кредит"
    elif val % 10 in (2, 3, 4):
        word = "кредита"
    else:
        word = "кредитов"
    return f"{int(n)} {word}"


def format_summary(opts: dict, fmt: str) -> str:
    margins = (
        f"{_fmt_num(opts['margin_top'])}/{_fmt_num(opts['margin_bottom'])}/"
        f"{_fmt_num(opts['margin_left'])}/{_fmt_num(opts['margin_right'])} см"
    )
    orient_map = {"auto": "Авто", "landscape": "Альбом.", "portrait": "Книжн."}
    orient = orient_map.get(opts["orientation"], "Авто")
    if fmt == "pdf":
        return f"{opts['paper_size']} • {orient} • Поля {margins}"
    if fmt == "xlsx":
        comma_map = {"auto": "", "thousands": " • Тысячи", "decimal": " • Дробь"}
        extra = comma_map.get(opts.get("comma_mode", "auto"), "")
        return f"{opts['font_name']} • {opts['font_size']} pt • {orient}{extra}"
    return (
        f"{opts['font_name']} • {opts['font_size']} pt • "
        f"Инт. {opts['line_spacing']} • {orient} • Поля {margins}"
    )


def _extract_error_detail(resp: requests.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict) and data.get("detail"):
            return str(data["detail"])
    except Exception:
        pass
    return (resp.text or "")[:180]


def load_rgb_image(path: str, max_side: int) -> PILImage.Image:
    with PILImage.open(path) as raw:
        img = ImageOps.exif_transpose(raw)
        has_alpha = img.mode in ("RGBA", "LA") or (
            img.mode == "P" and "transparency" in img.info
        )
        if has_alpha:
            rgba = img.convert("RGBA")
            bg = PILImage.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            img = bg
        else:
            img = img.convert("RGB")
        img.thumbnail((max_side, max_side))
        return img.copy()


def enhance_document_scan(img: PILImage.Image) -> PILImage.Image:
    """Быстрая C-уровневая нормализация освещения и повышение чёткости без цикла в Python."""
    gray = img.convert("L")
    small = gray.copy()
    small.thumbnail((120, 120))
    small = small.filter(ImageFilter.GaussianBlur(radius=8))
    resample = (
        PILImage.Resampling.BILINEAR
        if hasattr(PILImage, "Resampling")
        else PILImage.BILINEAR
    )
    bg = small.resize(gray.size, resample)

    inv_bg = ImageOps.invert(bg)
    norm = ImageChops.add(gray, inv_bg)

    black_pt, white_pt = 150, 236
    span = float(white_pt - black_pt)
    lut = [
        0 if v <= black_pt else (255 if v >= white_pt else int((v - black_pt) * 255.0 / span))
        for v in range(256)
    ]
    cleaned = norm.point(lut)
    cleaned = cleaned.filter(
        ImageFilter.UnsharpMask(radius=1.0, percent=135, threshold=2)
    )
    result = cleaned.convert("RGB")

    gray.close()
    small.close()
    bg.close()
    inv_bg.close()
    norm.close()
    cleaned.close()
    return result


def cm_to_px_150dpi(cm: float) -> int:
    return max(0, int(round(cm * 150.0 / 2.54)))


def make_pdf_page(
    path: str, opts: dict, apply_scan_filter: bool = True
) -> PILImage.Image:
    src = load_rgb_image(path, max_side=1800)
    try:
        base_w, base_h = (
            (1240, 1754) if opts["paper_size"] == "A4" else (1275, 1650)
        )
        orient = opts["orientation"]
        if orient == "auto":
            orient = "landscape" if src.width > src.height else "portrait"
        page_w, page_h = (base_h, base_w) if orient == "landscape" else (base_w, base_h)

        m_top = cm_to_px_150dpi(opts["margin_top"])
        m_bot = cm_to_px_150dpi(opts["margin_bottom"])
        m_left = cm_to_px_150dpi(opts["margin_left"])
        m_right = cm_to_px_150dpi(opts["margin_right"])

        inner_w = max(200, page_w - m_left - m_right)
        inner_h = max(200, page_h - m_top - m_bot)

        resample = (
            PILImage.Resampling.LANCZOS
            if hasattr(PILImage, "Resampling")
            else PILImage.LANCZOS
        )
        scale = min(inner_w / src.width, inner_h / src.height)
        new_w = max(1, int(src.width * scale))
        new_h = max(1, int(src.height * scale))
        fitted = src.resize((new_w, new_h), resample)

        if apply_scan_filter:
            processed = enhance_document_scan(fitted)
            fitted.close()
        else:
            processed = fitted

        page = PILImage.new("RGB", (page_w, page_h), (255, 255, 255))
        offset_x = m_left + (inner_w - processed.width) // 2
        offset_y = m_top + (inner_h - processed.height) // 2
        page.paste(processed, (offset_x, offset_y))
        processed.close()
        return page
    finally:
        src.close()


def compress_image(path: str, max_side: int = 1400, quality: int = 82) -> bytes:
    img = load_rgb_image(path, max_side)
    try:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue()
    finally:
        img.close()


def create_thumbnail(src_path: str, thumb_dir: str) -> str:
    os.makedirs(thumb_dir, exist_ok=True)
    out_path = os.path.join(thumb_dir, f"thumb_{uuid.uuid4().hex[:10]}.jpg")
    data = compress_image(src_path, max_side=360, quality=76)
    with open(out_path, "wb") as f:
        f.write(data)
    return out_path


def make_android_chooser(intent, title_text: str):
    from jnius import autoclass, cast

    Intent = autoclass("android.content.Intent")
    JavaString = autoclass("java.lang.String")
    title = cast("java.lang.CharSequence", JavaString(title_text))
    return Intent.createChooser(intent, title)


def save_output(data: bytes, filename: str, fmt: str, fallback_dir: str):
    """Сохраняет файл. Возвращает (display_path, abs_path_or_empty, uri_str_or_empty)."""
    mime = MIME_MAP.get(fmt, "application/octet-stream")

    if platform == "android":
        try:
            from android import api_version
            from jnius import autoclass, cast

            if api_version >= 29:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                ContentValues = autoclass("android.content.ContentValues")
                MediaStoreDownloads = autoclass("android.provider.MediaStore$Downloads")
                JavaString = autoclass("java.lang.String")

                activity = cast("android.app.Activity", PythonActivity.mActivity)
                resolver = activity.getContentResolver()

                values = ContentValues()
                values.put(JavaString("_display_name"), JavaString(filename))
                values.put(JavaString("mime_type"), JavaString(mime))
                values.put(JavaString("relative_path"), JavaString("Download/Photo2Doc"))

                uri = resolver.insert(MediaStoreDownloads.EXTERNAL_CONTENT_URI, values)
                if uri is not None:
                    out_stream = resolver.openOutputStream(uri)
                    if out_stream is not None:
                        try:
                            out_stream.write(data)
                            out_stream.flush()
                        finally:
                            out_stream.close()
                        return f"Загрузки/Photo2Doc/{filename}", "", str(uri.toString())
        except Exception:
            pass

    candidates = []
    if platform == "android":
        candidates.append("/storage/emulated/0/Download/Photo2Doc")
        candidates.append("/storage/emulated/0/Download")
    else:
        desktop_dl = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(desktop_dl):
            candidates.append(desktop_dl)
    if fallback_dir:
        candidates.append(fallback_dir)
    candidates.append(os.getcwd())

    last_err = None
    for directory in candidates:
        out_path = os.path.join(directory, filename)
        try:
            os.makedirs(directory, exist_ok=True)
            with open(out_path, "wb") as f:
                f.write(data)
            return out_path, out_path, ""
        except (PermissionError, OSError) as e:
            last_err = e
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
    raise last_err or OSError("Не удалось сохранить файл")


def open_document_entry(entry: dict) -> tuple[bool, str]:
    """Открывает конкретный документ по uri_str или abs_path. Возвращает (ok, err_msg)."""
    fmt = str(entry.get("fmt", "")).lower()
    mime = MIME_MAP.get(fmt, "*/*")
    uri_str = str(entry.get("uri_str") or "").strip()
    abs_path = str(entry.get("abs_path") or "").strip()

    if platform == "android":
        from jnius import autoclass, cast

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        JavaString = autoclass("java.lang.String")
        activity = cast("android.app.Activity", PythonActivity.mActivity)
        resolver = activity.getContentResolver()

        if uri_str:
            try:
                uri = Uri.parse(JavaString(uri_str))
                # Быстрая проверка, что файл не был удалён пользователем
                stream = resolver.openInputStream(uri)
                if stream is None:
                    return False, "Файл не найден (возможно, он удалён из Загрузок)."
                stream.close()

                intent = Intent(Intent.ACTION_VIEW)
                intent.setDataAndType(uri, JavaString(mime))
                # Флаги заставляют Word/WPS открыть НОВЫЙ документ, а не поднимать старую вкладку
                flags = (
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                    | Intent.FLAG_ACTIVITY_NEW_TASK
                    | Intent.FLAG_ACTIVITY_CLEAR_TOP
                    | Intent.FLAG_ACTIVITY_MULTIPLE_TASK
                )
                intent.addFlags(flags)
                chooser = make_android_chooser(intent, "Открыть документ")
                chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                activity.startActivity(chooser)
                return True, ""
            except Exception as e:
                return False, f"Не удалось открыть файл: {e}"

        if abs_path:
            if not os.path.isfile(abs_path):
                return False, "Файл не найден (возможно, он удалён)."
            return False, f"Открой вручную из папки:\n{abs_path}"

        return False, "Ссылка на файл недоступна."

    # Desktop (Windows / macOS / Linux)
    if abs_path and os.path.isfile(abs_path):
        try:
            if hasattr(os, "startfile"):
                os.startfile(abs_path)
            elif platform == "macosx":
                subprocess.Popen(["open", abs_path])
            else:
                subprocess.Popen(["xdg-open", abs_path])
            return True, ""
        except Exception as e:
            return False, f"Не удалось открыть файл: {e}"
    return False, "Файл не найден на диске."


def copy_uri_to_file(uri, cache_dir: str) -> str:
    from jnius import autoclass, cast

    os.makedirs(cache_dir, exist_ok=True)
    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    activity = cast("android.app.Activity", PythonActivity.mActivity)
    resolver = activity.getContentResolver()
    in_stream = resolver.openInputStream(uri)
    if in_stream is None:
        raise IOError("Не удалось прочитать выбранное фото")

    out_path = os.path.join(
        cache_dir, f"img_{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}.jpg"
    )
    buf = bytearray(65536)
    try:
        with open(out_path, "wb") as f:
            while True:
                read_len = in_stream.read(buf)
                if read_len <= 0:
                    break
                f.write(buf[:read_len])
    finally:
        in_stream.close()
    return out_path


class RoundedBox(BoxLayout):
    def __init__(
        self,
        bg_color=CARD_BG,
        border_color=BORDER_SUBTLE,
        border_width=1.0,
        radius=16,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._border_width = border_width
        self._radius = radius

        with self.canvas.before:
            self._c_border = Color(*border_color)
            self._border_rect = RoundedRectangle(radius=[dp(radius)])
            self._c_bg = Color(*bg_color)
            self._fill_rect = RoundedRectangle(radius=[dp(max(0, radius - border_width))])

        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *_):
        bw = dp(self._border_width)
        w = max(0.0, float(self.width))
        h = max(0.0, float(self.height))
        iw = max(0.0, w - 2.0 * bw)
        ih = max(0.0, h - 2.0 * bw)

        r_outer = max(0.0, min(dp(self._radius), w / 2.0, h / 2.0))
        r_inner = max(0.0, min(r_outer - bw, iw / 2.0, ih / 2.0))

        self._border_rect.pos = self.pos
        self._border_rect.size = (w, h)
        self._border_rect.radius = [r_outer]

        self._fill_rect.pos = (self.x + bw, self.y + bw)
        self._fill_rect.size = (iw, ih)
        self._fill_rect.radius = [r_inner]

    def set_style(self, bg_color=None, border_color=None, border_width=None):
        if bg_color is not None:
            self._c_bg.rgba = bg_color
        if border_color is not None:
            self._c_border.rgba = border_color
        if border_width is not None:
            self._border_width = border_width
        self._update_canvas()


class PillButton(ButtonBehavior, RoundedBox):
    def __init__(
        self,
        text="",
        bg_color=BTN_PRIMARY,
        border_color=None,
        text_color=TEXT_PRIMARY,
        font_size=15,
        bold=True,
        radius=14,
        **kwargs,
    ):
        self._base_bg = bg_color
        self._base_border = border_color if border_color is not None else bg_color
        self._base_text_color = text_color
        super().__init__(
            bg_color=bg_color,
            border_color=self._base_border,
            border_width=1.0,
            radius=radius,
            padding=[dp(10), dp(6), dp(10), dp(6)],
            **kwargs,
        )
        self.label = Label(
            text=text,
            font_size=sp(font_size),
            bold=bold,
            color=text_color,
            halign="center",
            valign="middle",
        )
        self.label.bind(size=self.label.setter("text_size"))
        self.add_widget(self.label)
        self.bind(disabled=self._refresh_visual, state=self._refresh_visual)

    def set_base_color(self, color, border_color=None):
        self._base_bg = color
        self._base_border = border_color if border_color is not None else color
        self._refresh_visual()

    def set_text(self, text: str):
        self.label.text = text

    def _refresh_visual(self, *_):
        if self.disabled:
            self.set_style(bg_color=BTN_PRIMARY_DIM, border_color=BORDER_SUBTLE)
            self.label.color = TEXT_MUTED
        elif self.state == "down":
            r, g, b, a = self._base_bg
            dim = (r * 0.80, g * 0.80, b * 0.80, a)
            self.set_style(bg_color=dim, border_color=dim)
            self.label.color = self._base_text_color
        else:
            self.set_style(bg_color=self._base_bg, border_color=self._base_border)
            self.label.color = self._base_text_color


class TabButton(ButtonBehavior, RoundedBox):
    def __init__(self, text="", active=False, **kwargs):
        super().__init__(
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            border_width=1.0,
            radius=12,
            padding=[dp(8), dp(6), dp(8), dp(6)],
            **kwargs,
        )
        self.label = Label(
            text=text,
            font_size=sp(13.5),
            bold=active,
            color=TEXT_PRIMARY if active else TEXT_MUTED,
            halign="center",
            valign="middle",
        )
        self.label.bind(size=self.label.setter("text_size"))
        self.add_widget(self.label)
        self.set_active(active)

    def set_text(self, text: str):
        self.label.text = text

    def set_active(self, active: bool):
        if active:
            self.set_style(bg_color=BTN_PRIMARY, border_color=BTN_PRIMARY, border_width=1.0)
            self.label.color = (1, 1, 1, 1)
            self.label.bold = True
        else:
            self.set_style(bg_color=CARD_BG, border_color=BORDER_SUBTLE, border_width=1.0)
            self.label.color = TEXT_MUTED
            self.label.bold = False


class ChipButton(ButtonBehavior, RoundedBox):
    def __init__(self, text, active=False, accent=BTN_PRIMARY, font_size=12.5, **kwargs):
        self._accent = accent
        super().__init__(
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            border_width=1.0,
            radius=10,
            padding=[dp(8), dp(6), dp(8), dp(6)],
            size_hint_y=None,
            height=dp(38),
            **kwargs,
        )
        self.label = Label(
            text=text,
            font_size=sp(font_size),
            bold=active,
            color=TEXT_PRIMARY,
            halign="center",
            valign="middle",
        )
        self.label.bind(size=self.label.setter("text_size"))
        self.add_widget(self.label)
        self.set_active(active)

    def set_active(self, active: bool):
        r, g, b, _ = self._accent
        if active:
            self.set_style(
                bg_color=(r * 0.28 + 0.07, g * 0.28 + 0.07, b * 0.28 + 0.10, 1),
                border_color=self._accent,
                border_width=1.8,
            )
            self.label.bold = True
            self.label.color = (1, 1, 1, 1)
        else:
            self.set_style(
                bg_color=CARD_INNER,
                border_color=BORDER_SUBTLE,
                border_width=1.0,
            )
            self.label.bold = False
            self.label.color = TEXT_MUTED


class CheckBadge(Widget):
    def __init__(self, accent, active=False, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(22), dp(22)), **kwargs)
        self._accent = accent
        with self.canvas:
            self._c_outer = Color(0.38, 0.44, 0.54, 1)
            self._outer = Ellipse()
            self._c_inner = Color(*CARD_INNER)
            self._inner = Ellipse()
            self._c_mark = Color(1, 1, 1, 0)
            self._mark = Line(width=dp(2.0), cap="round", joint="round")
        self.bind(pos=self._redraw, size=self._redraw)
        self.set_active(active)

    def set_accent(self, accent):
        self._accent = accent
        self.set_active(self._is_active)

    def set_active(self, active: bool):
        self._is_active = active
        if active:
            self._c_outer.rgba = self._accent
            self._c_inner.rgba = self._accent
            self._c_mark.rgba = (1, 1, 1, 1)
        else:
            self._c_outer.rgba = (0.38, 0.44, 0.54, 1)
            self._c_inner.rgba = CARD_INNER
            self._c_mark.rgba = (0, 0, 0, 0)
        self._redraw()

    def _redraw(self, *_):
        x, y = self.pos
        w, h = self.size
        bw = dp(1.8)
        self._outer.pos = (x, y)
        self._outer.size = (w, h)
        self._inner.pos = (x + bw, y + bw)
        self._inner.size = (max(0.0, w - 2 * bw), max(0.0, h - 2 * bw))
        self._mark.points = [
            x + w * 0.27, y + h * 0.50,
            x + w * 0.44, y + h * 0.32,
            x + w * 0.74, y + h * 0.68,
        ]


class DeleteBadge(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(26), dp(26)), **kwargs)
        with self.canvas:
            Color(*DANGER)
            self._bg = Ellipse()
            Color(1, 1, 1, 1)
            self._l1 = Line(width=dp(1.8), cap="round")
            self._l2 = Line(width=dp(1.8), cap="round")
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *_):
        x, y = self.pos
        w, h = self.size
        self._bg.pos = (x, y)
        self._bg.size = (w, h)
        m = dp(8)
        self._l1.points = [x + m, y + m, x + w - m, y + h - m]
        self._l2.points = [x + m, y + h - m, x + w - m, y + m]


class OptionToggle(ButtonBehavior, RoundedBox):
    def __init__(
        self,
        text,
        subtitle="",
        active=False,
        accent=ACCENT_TEAL,
        on_toggle=None,
        highlight_border=False,
        **kwargs,
    ):
        self._accent = accent
        self._active = active
        self._on_toggle = on_toggle
        self._highlight_border = highlight_border

        super().__init__(
            orientation="horizontal",
            bg_color=(0.08, 0.11, 0.15, 1),
            border_color=BORDER_SUBTLE,
            border_width=1.0,
            radius=12,
            padding=[dp(12), dp(10), dp(12), dp(10)],
            spacing=dp(10),
            size_hint_y=None,
            height=dp(58 if subtitle else 44),
            **kwargs,
        )

        badge_wrap = BoxLayout(size_hint=(None, 1), width=dp(24))
        self.badge = CheckBadge(accent=accent, active=active)
        self.badge.pos_hint = {"center_y": 0.5}
        badge_wrap.add_widget(self.badge)
        self.add_widget(badge_wrap)

        self.text_box = BoxLayout(
            orientation="vertical",
            spacing=dp(2),
            size_hint_y=None,
            pos_hint={"center_y": 0.5},
        )
        self.text_box.bind(minimum_height=self.text_box.setter("height"))

        self.lbl = Label(
            text=text,
            font_size=sp(13 if subtitle else 12.5),
            bold=bool(subtitle),
            color=TEXT_PRIMARY if active else TEXT_MUTED,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(20),
        )
        self.lbl.bind(
            width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)),
            texture_size=lambda inst, ts: setattr(
                inst, "height", max(dp(18), ts[1] + dp(2))
            ),
        )
        self.text_box.add_widget(self.lbl)

        self.sub_lbl = None
        if subtitle:
            self.sub_lbl = Label(
                text=subtitle,
                font_size=sp(11),
                color=TEXT_MUTED,
                halign="left",
                valign="middle",
                size_hint_y=None,
                height=dp(16),
            )
            self.sub_lbl.bind(
                width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)),
                texture_size=lambda inst, ts: setattr(
                    inst, "height", max(dp(15), ts[1] + dp(2))
                ),
            )
            self.text_box.add_widget(self.sub_lbl)

        self.add_widget(self.text_box)
        self._min_height = dp(56 if subtitle else 44)
        self.text_box.bind(height=self._sync_height)

        self.bind(on_release=self._handle_press)
        self._apply_style()

    def _sync_height(self, *_):
        self.height = max(self._min_height, self.text_box.height + dp(20))

    def set_accent(self, accent):
        self._accent = accent
        self.badge.set_accent(accent)
        self._apply_style()

    def set_value(self, active: bool):
        self._active = active
        self.badge.set_active(active)
        self._apply_style()

    def _apply_style(self):
        self.lbl.color = TEXT_PRIMARY if self._active else TEXT_MUTED
        if self._highlight_border and self._active:
            r, g, b, _ = self._accent
            self.set_style(
                bg_color=(r * 0.16 + 0.07, g * 0.16 + 0.07, b * 0.16 + 0.10, 1),
                border_color=self._accent,
                border_width=1.4,
            )
        else:
            self.set_style(
                bg_color=(0.08, 0.11, 0.15, 1),
                border_color=BORDER_SUBTLE,
                border_width=1.0,
            )

    def _handle_press(self, *_):
        self.set_value(not self._active)
        if self._on_toggle:
            self._on_toggle(self._active)


class StepperRow(BoxLayout):
    def __init__(self, title, value, step, lo, hi, unit, on_change, **kwargs):
        super().__init__(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(40),
            **kwargs,
        )
        self._value = value
        self._step = step
        self._lo = lo
        self._hi = hi
        self._unit = unit
        self._on_change = on_change

        lbl = Label(
            text=title,
            font_size=sp(13),
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
        )
        lbl.bind(size=lbl.setter("text_size"))
        self.add_widget(lbl)

        btn_minus = PillButton(
            "-",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            font_size=18,
            radius=10,
            size_hint=(None, 1),
            width=dp(42),
        )
        btn_minus.bind(on_release=lambda *_: self._delta(-self._step))
        self.add_widget(btn_minus)

        self.val_lbl = Label(
            text=self._fmt(),
            font_size=sp(13),
            bold=True,
            color=TEXT_PRIMARY,
            halign="center",
            valign="middle",
            size_hint=(None, 1),
            width=dp(74),
        )
        self.val_lbl.bind(size=self.val_lbl.setter("text_size"))
        self.add_widget(self.val_lbl)

        btn_plus = PillButton(
            "+",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            font_size=18,
            radius=10,
            size_hint=(None, 1),
            width=dp(42),
        )
        btn_plus.bind(on_release=lambda *_: self._delta(self._step))
        self.add_widget(btn_plus)

    def _fmt(self) -> str:
        if isinstance(self._step, int):
            return f"{int(round(self._value))} {self._unit}".strip()
        return f"{self._value:g} {self._unit}".strip()

    def set_value(self, value):
        self._value = value
        self.val_lbl.text = self._fmt()

    def _delta(self, d):
        new_val = round(self._value + d, 2)
        new_val = max(self._lo, min(self._hi, new_val))
        if isinstance(self._step, int):
            new_val = int(round(new_val))
        if new_val != self._value:
            self._value = new_val
            self.val_lbl.text = self._fmt()
            self._on_change(new_val)


class FormatCard(ButtonBehavior, RoundedBox):
    def __init__(self, fmt_key: str, on_select, **kwargs):
        meta = FORMAT_META[fmt_key]
        super().__init__(
            orientation="vertical",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            border_width=1.2,
            radius=14,
            padding=[dp(10), dp(10), dp(10), dp(10)],
            spacing=dp(4),
            **kwargs,
        )
        self.fmt_key = fmt_key
        self._accent = meta["accent"]
        self._on_select = on_select

        top = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(24))
        top.add_widget(Widget())
        self.badge = CheckBadge(accent=self._accent, active=False)
        top.add_widget(self.badge)
        self.add_widget(top)

        self.title_lbl = Label(
            text=meta["title"],
            font_size=sp(16),
            bold=True,
            color=TEXT_PRIMARY,
            halign="center",
            valign="middle",
        )
        self.title_lbl.bind(size=self.title_lbl.setter("text_size"))
        self.add_widget(self.title_lbl)

        self.sub_lbl = Label(
            text=meta["subtitle"],
            font_size=sp(11),
            color=TEXT_MUTED,
            halign="center",
            valign="top",
            size_hint_y=None,
            height=dp(18),
        )
        self.sub_lbl.bind(size=self.sub_lbl.setter("text_size"))
        self.add_widget(self.sub_lbl)

        self.bind(on_release=lambda *_: self._on_select(self.fmt_key))

    def set_active(self, active: bool):
        r, g, b, _ = self._accent
        self.badge.set_active(active)
        if active:
            self.set_style(
                bg_color=(r * 0.24 + 0.08, g * 0.24 + 0.08, b * 0.24 + 0.10, 1),
                border_color=self._accent,
                border_width=2.2,
            )
            self.title_lbl.color = (1, 1, 1, 1)
            self.sub_lbl.color = (0.85, 0.90, 0.96, 1)
        else:
            self.set_style(
                bg_color=CARD_INNER,
                border_color=BORDER_SUBTLE,
                border_width=1.0,
            )
            self.title_lbl.color = TEXT_PRIMARY
            self.sub_lbl.color = TEXT_MUTED


class SettingsSummaryRow(ButtonBehavior, RoundedBox):
    def __init__(self, on_open, **kwargs):
        super().__init__(
            orientation="horizontal",
            bg_color=(0.08, 0.11, 0.15, 1),
            border_color=(0.24, 0.30, 0.40, 1),
            border_width=1.0,
            radius=12,
            padding=[dp(12), dp(10), dp(12), dp(10)],
            spacing=dp(10),
            size_hint_y=None,
            height=dp(62),
            **kwargs,
        )
        self.text_box = BoxLayout(
            orientation="vertical",
            spacing=dp(3),
            size_hint_y=None,
            pos_hint={"center_y": 0.5},
        )
        self.text_box.bind(minimum_height=self.text_box.setter("height"))

        title = Label(
            text="Настройки форматирования",
            font_size=sp(13.5),
            bold=True,
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(20),
        )
        title.bind(
            width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)),
            texture_size=lambda inst, ts: setattr(
                inst, "height", max(dp(19), ts[1] + dp(2))
            ),
        )

        self.summary_lbl = Label(
            text="",
            font_size=sp(11.5),
            color=TEXT_MUTED,
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(18),
        )
        self.summary_lbl.bind(
            width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)),
            texture_size=lambda inst, ts: setattr(
                inst, "height", max(dp(17), ts[1] + dp(4))
            ),
        )
        self.text_box.add_widget(title)
        self.text_box.add_widget(self.summary_lbl)
        self.add_widget(self.text_box)

        hint = Label(
            text="Изм. >",
            font_size=sp(12.5),
            bold=True,
            color=(0.45, 0.68, 1.0, 1),
            size_hint=(None, 1),
            width=dp(52),
            halign="right",
            valign="middle",
        )
        hint.bind(size=hint.setter("text_size"))
        self.add_widget(hint)

        self.text_box.bind(height=self._sync_height)
        self.bind(on_release=lambda *_: on_open())

    def _sync_height(self, *_):
        self.height = max(dp(60), self.text_box.height + dp(22))

    def set_summary(self, text: str):
        self.summary_lbl.text = text


class ClickableBox(ButtonBehavior, BoxLayout):
    pass


class HistoryCard(RoundedBox):
    def __init__(self, entry: dict, on_open, on_delete, **kwargs):
        fmt = str(entry.get("fmt", "pdf")).lower()
        accent = FORMAT_META.get(fmt, FORMAT_META["pdf"])["accent"]
        super().__init__(
            orientation="horizontal",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            border_width=1.0,
            radius=12,
            padding=[dp(10), dp(10), dp(10), dp(10)],
            spacing=dp(10),
            size_hint_y=None,
            height=dp(72),
            **kwargs,
        )

        # Левая кликабельная область (без конфликта с кнопкой удаления справа)
        tap_area = ClickableBox(orientation="horizontal", spacing=dp(10))
        tap_area.bind(on_release=lambda *_: on_open(entry))

        badge = RoundedBox(
            bg_color=(accent[0] * 0.25 + 0.06, accent[1] * 0.25 + 0.06, accent[2] * 0.25 + 0.08, 1),
            border_color=accent,
            border_width=1.2,
            radius=10,
            size_hint=(None, None),
            size=(dp(52), dp(46)),
            pos_hint={"center_y": 0.5},
        )
        badge_lbl = Label(
            text=fmt.upper(),
            font_size=sp(11.5),
            bold=True,
            color=(1, 1, 1, 1),
            halign="center",
            valign="middle",
        )
        badge_lbl.bind(size=badge_lbl.setter("text_size"))
        badge.add_widget(badge_lbl)
        tap_area.add_widget(badge)

        info_box = BoxLayout(
            orientation="vertical",
            spacing=dp(2),
            size_hint_y=None,
            pos_hint={"center_y": 0.5},
        )
        info_box.bind(minimum_height=info_box.setter("height"))

        name_lbl = Label(
            text=str(entry.get("filename", "document")),
            font_size=sp(13),
            bold=True,
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(20),
            shorten=True,
            shorten_from="right",
        )
        name_lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)))

        meta_parts = [str(entry.get("created_at", ""))]
        pages = int(entry.get("pages", 1) or 1)
        meta_parts.append(f"{pages} стр.")
        tags = str(entry.get("tags", "")).strip()
        if tags:
            meta_parts.append(tags)

        meta_lbl = Label(
            text=" • ".join(p for p in meta_parts if p),
            font_size=sp(11),
            color=TEXT_MUTED,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(18),
        )
        meta_lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)))

        info_box.add_widget(name_lbl)
        info_box.add_widget(meta_lbl)
        tap_area.add_widget(info_box)
        self.add_widget(tap_area)

        del_wrap = BoxLayout(size_hint=(None, 1), width=dp(28))
        del_btn = DeleteBadge(pos_hint={"center_y": 0.5})
        del_btn.bind(on_release=lambda *_: on_delete(entry.get("id", "")))
        del_wrap.add_widget(del_btn)
        self.add_widget(del_wrap)


class ThumbCard(FloatLayout):
    def __init__(self, index: int, thumb_path: str, on_remove, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(112), dp(148)), **kwargs)
        frame = RoundedBox(
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            border_width=1.0,
            radius=12,
            padding=dp(6),
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
        )
        img = KivyImage(source=thumb_path, allow_stretch=True, keep_ratio=True)
        frame.add_widget(img)
        self.add_widget(frame)

        num_bg = RoundedBox(
            bg_color=(0.05, 0.07, 0.10, 0.85),
            border_color=(0.05, 0.07, 0.10, 0.85),
            border_width=0.5,
            radius=8,
            size_hint=(None, None),
            size=(dp(28), dp(22)),
            pos_hint={"x": 0.06, "top": 0.95},
        )
        num_lbl = Label(text=str(index), font_size=sp(11), bold=True, color=TEXT_PRIMARY)
        num_bg.add_widget(num_lbl)
        self.add_widget(num_bg)

        del_btn = DeleteBadge(pos_hint={"right": 0.96, "top": 0.96})
        del_btn.bind(on_release=lambda *_: on_remove(index - 1))
        self.add_widget(del_btn)


def _section_title(text: str) -> Label:
    lbl = Label(
        text=text,
        font_size=sp(13.5),
        bold=True,
        color=(0.76, 0.84, 0.96, 1),
        halign="left",
        valign="middle",
        size_hint_y=None,
        height=dp(24),
    )
    lbl.bind(size=lbl.setter("text_size"))
    return lbl
    
class Photo2DocApp(App):
    def build(self):
        try:
            return self._build_ui()
        except Exception:
            err = traceback.format_exc()
            save_crash_log(err)
            return build_error_widget(err)

    def on_pause(self):
        # Возвращаем True, чтобы Android не убивал приложение при сворачивании
        self._save_draft_photos()
        self._save_history()
        return True

    def on_resume(self):
        if getattr(self, "auth_token", ""):
            threading.Thread(target=self._refresh_me_bg, daemon=True).start()
            if not getattr(self, "is_busy", False):
                pending = self._load_pending_job()
                if pending and pending.get("job_id"):
                    self._resume_pending_job(pending)

    def on_stop(self):
        self._save_draft_photos()
        self._save_history()

    def _settings_path(self) -> str:
        return os.path.join(self.user_data_dir, "format_settings.json")

    def _auth_path(self) -> str:
        return os.path.join(self.user_data_dir, "auth.json")

    def _history_path(self) -> str:
        return os.path.join(self.user_data_dir, "history.json")

    def _draft_path(self) -> str:
        return os.path.join(self.user_data_dir, "draft_photos.json")

    def _pending_job_path(self) -> str:
        return os.path.join(self.user_data_dir, "pending_job.json")

    def _load_pending_job(self):
        try:
            p = self._pending_job_path()
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data.get("job_id"):
                    created_at = float(data.get("created_at") or 0.0)
                    if created_at and (time.time() - created_at) > 1800.0:
                        self._clear_pending_job()
                        return None
                    return data
        except Exception:
            pass
        return None

    def _save_pending_job(self, data: dict):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self._pending_job_path(), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception:
            pass

    def _clear_pending_job(self):
        try:
            p = self._pending_job_path()
            if os.path.exists(p):
                os.remove(p)
        except OSError:
            pass

    def _load_auth(self):
        try:
            p = self._auth_path()
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data.get("token"):
                    return str(data["token"]), data.get("user")
        except Exception:
            pass
        return "", None

    def _save_auth(self, token: str, user: dict):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self._auth_path(), "w", encoding="utf-8") as f:
                json.dump({"token": token, "user": user}, f, ensure_ascii=False)
        except Exception:
            pass

    def _clear_auth_local(self):
        self.auth_token = ""
        self.auth_user = None
        self._clear_pending_job()
        try:
            p = self._auth_path()
            if os.path.exists(p):
                os.remove(p)
        except OSError:
            pass
        self._apply_auth_pill()

    def _load_history(self) -> list:
        try:
            p = self._history_path()
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return [e for e in data if isinstance(e, dict)][:MAX_HISTORY_ITEMS]
        except Exception:
            pass
        return []

    def _save_history(self):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self._history_path(), "w", encoding="utf-8") as f:
                json.dump(
                    self.history_items[:MAX_HISTORY_ITEMS],
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def _load_draft_photos(self) -> list:
        try:
            p = self._draft_path()
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    valid = []
                    for item in data:
                        if not isinstance(item, dict):
                            continue
                        src = str(item.get("path") or "")
                        th = str(item.get("thumb") or "")
                        if src and th and os.path.isfile(src) and os.path.isfile(th):
                            valid.append({"path": src, "thumb": th})
                    return valid
        except Exception:
            pass
        return []

    def _save_draft_photos(self):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self._draft_path(), "w", encoding="utf-8") as f:
                json.dump(self.items, f, ensure_ascii=False)
        except Exception:
            pass

    def _remove_item_files(self, item: dict):
        thumb = str(item.get("thumb") or "")
        if thumb and os.path.isfile(thumb):
            try:
                os.remove(thumb)
            except OSError:
                pass
        # Удаляем исходник ТОЛЬКО если это наша копия внутри cache_dir
        src = str(item.get("path") or "")
        if src and self.cache_dir:
            try:
                abs_src = os.path.abspath(src)
                abs_cache = os.path.abspath(self.cache_dir)
                if abs_src.startswith(abs_cache + os.sep) and os.path.isfile(abs_src):
                    os.remove(abs_src)
            except OSError:
                pass

    def _load_prefs(self):
        opts = dict(DEFAULT_OPTIONS)
        handwriting = False
        scan_filter = True
        exact_layout = False
        path = self._settings_path()
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict):
                    src = saved.get("options", saved)
                    if isinstance(src, dict):
                        opts.update({k: src[k] for k in DEFAULT_OPTIONS if k in src})
                    if "handwriting" in saved:
                        handwriting = bool(saved["handwriting"])
                    if "scan_filter" in saved:
                        scan_filter = bool(saved["scan_filter"])
                    if "exact_layout" in saved:
                        exact_layout = bool(saved["exact_layout"])
        except Exception:
            pass
        return opts, handwriting, scan_filter, exact_layout

    def _save_prefs(self):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            payload = {
                "options": self.fmt_options,
                "handwriting": self.handwriting_enabled,
                "scan_filter": self.scan_filter_enabled,
                "exact_layout": self.exact_layout_enabled,
            }
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _build_ui(self):
        self.title = "Photo2Doc"
        self.cache_dir = os.path.join(self.user_data_dir, "cache")
        self.thumb_dir = os.path.join(self.user_data_dir, "thumbs")

        self.items: list[dict] = self._load_draft_photos()
        self.history_items: list[dict] = self._load_history()
        self.selected_format = "pdf"
        self.active_tab = "create"
        (
            self.fmt_options,
            self.handwriting_enabled,
            self.scan_filter_enabled,
            self.exact_layout_enabled,
        ) = self._load_prefs()
        self.auth_token, self.auth_user = self._load_auth()
        self.is_busy = False
        self.last_saved_entry: dict | None = self.history_items[0] if self.history_items else None
        self._pending_camera_uri = None
        self._activity_bound = False
        self._active_auth_popup = None

        if platform == "android":
            self._bind_android_activity()

        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.root_box = BoxLayout(
            orientation="vertical",
            padding=[dp(16), dp(20), dp(16), dp(24)],
            spacing=dp(14),
            size_hint_y=None,
        )
        self.root_box.bind(minimum_height=self.root_box.setter("height"))
        scroll.add_widget(self.root_box)

        # Заголовок
        header = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        header.bind(minimum_height=header.setter("height"))

        top_row = BoxLayout(
            orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8)
        )
        title_lbl = Label(
            text="Photo2Doc",
            font_size=sp(24),
            bold=True,
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
        )
        title_lbl.bind(size=title_lbl.setter("text_size"))
        top_row.add_widget(title_lbl)

        self.btn_auth = PillButton(
            text="Войти",
            bg_color=CARD_INNER,
            border_color=BTN_PRIMARY,
            font_size=13,
            radius=18,
            size_hint=(None, None),
            size=(dp(132), dp(34)),
            pos_hint={"center_y": 0.5},
        )
        self.btn_auth.bind(on_release=lambda *_: self.on_auth_pill_press())
        top_row.add_widget(self.btn_auth)
        header.add_widget(top_row)

        subtitle_lbl = Label(
            text="Сфотографируй или выбери документы, затем формат",
            font_size=sp(13),
            color=TEXT_MUTED,
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(30),
        )
        subtitle_lbl.bind(
            size=lambda inst, val: setattr(inst, "text_size", (max(1, val[0]), None)),
            texture_size=lambda inst, val: setattr(
                inst, "height", max(dp(20), val[1] + dp(4))
            ),
        )
        header.add_widget(subtitle_lbl)
        self.root_box.add_widget(header)

        # Переключатель вкладок: Создать | История
        tabs_row = BoxLayout(
            orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(42)
        )
        self.btn_tab_create = TabButton("Создать", active=True)
        self.btn_tab_history = TabButton(self._history_tab_title(), active=False)
        self.btn_tab_create.bind(on_release=lambda *_: self._switch_tab("create"))
        self.btn_tab_history.bind(on_release=lambda *_: self._switch_tab("history"))
        tabs_row.add_widget(self.btn_tab_create)
        tabs_row.add_widget(self.btn_tab_history)
        self.root_box.add_widget(tabs_row)

        # Контейнер активной вкладки
        self.content_area = BoxLayout(orientation="vertical", size_hint_y=None)
        self.content_area.bind(minimum_height=self.content_area.setter("height"))
        self.root_box.add_widget(self.content_area)

        # ===== ВКЛАДКА 1: СОЗДАТЬ =====
        self.create_box = BoxLayout(
            orientation="vertical", spacing=dp(14), size_hint_y=None
        )
        self.create_box.bind(minimum_height=self.create_box.setter("height"))

        photos_card = RoundedBox(
            orientation="vertical",
            padding=dp(14),
            spacing=dp(12),
            size_hint_y=None,
        )
        photos_card.bind(minimum_height=photos_card.setter("height"))

        photos_header = BoxLayout(
            orientation="horizontal", size_hint_y=None, height=dp(30), spacing=dp(8)
        )
        self.photos_title = Label(
            text="1. Фотографии (0)",
            font_size=sp(15),
            bold=True,
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
        )
        self.photos_title.bind(size=self.photos_title.setter("text_size"))
        photos_header.add_widget(self.photos_title)

        self.btn_clear = PillButton(
            text="Очистить",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            text_color=TEXT_MUTED,
            font_size=12,
            bold=False,
            radius=10,
            size_hint=(None, None),
            size=(dp(88), dp(30)),
        )
        self.btn_clear.bind(on_release=lambda *_: self.clear_photos())
        photos_header.add_widget(self.btn_clear)
        photos_card.add_widget(photos_header)

        self.preview_container = BoxLayout(
            orientation="vertical", size_hint_y=None, height=dp(156)
        )
        self.empty_box = RoundedBox(
            bg_color=(0.075, 0.094, 0.130, 1),
            border_color=(0.24, 0.29, 0.38, 1),
            border_width=1.2,
            radius=12,
            padding=dp(16),
        )
        empty_lbl = Label(
            text="Здесь появятся превью твоих фото.\nНажми «Камера» или «Галерея» ниже.",
            font_size=sp(13),
            color=TEXT_MUTED,
            halign="center",
            valign="middle",
        )
        empty_lbl.bind(size=empty_lbl.setter("text_size"))
        self.empty_box.add_widget(empty_lbl)

        self.thumb_scroll = ScrollView(
            do_scroll_y=False, do_scroll_x=True, bar_width=dp(2)
        )
        self.thumb_strip = BoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            padding=[dp(2), dp(2), dp(2), dp(2)],
            size_hint=(None, 1),
        )
        self.thumb_strip.bind(minimum_width=self.thumb_strip.setter("width"))
        self.thumb_scroll.add_widget(self.thumb_strip)

        self.preview_container.add_widget(self.empty_box)
        photos_card.add_widget(self.preview_container)

        src_row = BoxLayout(
            orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(50)
        )
        self.btn_camera = PillButton(
            text="Камера",
            bg_color=(0.20, 0.48, 0.90, 1),
            font_size=15,
            radius=12,
        )
        self.btn_camera.bind(on_release=lambda *_: self.open_camera())

        self.btn_gallery = PillButton(
            text="Галерея",
            bg_color=CARD_INNER,
            border_color=(0.30, 0.38, 0.50, 1),
            font_size=15,
            radius=12,
        )
        self.btn_gallery.bind(on_release=lambda *_: self.open_gallery())

        src_row.add_widget(self.btn_camera)
        src_row.add_widget(self.btn_gallery)
        photos_card.add_widget(src_row)
        self.create_box.add_widget(photos_card)

        self.fmt_card = RoundedBox(
            orientation="vertical",
            padding=dp(14),
            spacing=dp(12),
            size_hint_y=None,
        )
        self.fmt_card.bind(minimum_height=self.fmt_card.setter("height"))

        fmt_title = Label(
            text="2. Выбери формат результата",
            font_size=sp(15),
            bold=True,
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(24),
        )
        fmt_title.bind(size=fmt_title.setter("text_size"))
        self.fmt_card.add_widget(fmt_title)

        fmt_row = BoxLayout(
            orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(104)
        )
        self.format_cards: dict[str, FormatCard] = {}
        for key in ("pdf", "docx", "xlsx"):
            card = FormatCard(key, on_select=self.select_format)
            self.format_cards[key] = card
            fmt_row.add_widget(card)
        self.fmt_card.add_widget(fmt_row)

        self.settings_row = SettingsSummaryRow(on_open=self.open_formatting_popup)
        self.fmt_card.add_widget(self.settings_row)

        self.scan_toggle = OptionToggle(
            text="Скан-фильтр PDF: белый фон и чёткость",
            active=self.scan_filter_enabled,
            accent=FORMAT_META["pdf"]["accent"],
            on_toggle=self._set_scan_filter,
        )
        self.exact_toggle = OptionToggle(
            text="Точная копия (макет и таблицы)",
            subtitle="Таблицы в Word, ширины, слияния, подписи • +1 кредит/стр.",
            active=self.exact_layout_enabled,
            accent=ACCENT_AMBER,
            highlight_border=True,
            on_toggle=self._set_exact_layout,
        )
        self.handwriting_toggle = OptionToggle(
            text="Рукописный текст",
            subtitle="Фото 2000 px и разбор курсива • +1 кредит/стр.",
            active=self.handwriting_enabled,
            accent=FORMAT_META["docx"]["accent"],
            highlight_border=True,
            on_toggle=self._set_handwriting,
        )
        self.create_box.add_widget(self.fmt_card)

        self.btn_convert = PillButton(
            text="Создать PDF",
            bg_color=FORMAT_META["pdf"]["accent"],
            font_size=16,
            radius=14,
            size_hint_y=None,
            height=dp(56),
        )
        self.btn_convert.bind(on_release=lambda *_: self.start_conversion())
        self.create_box.add_widget(self.btn_convert)

        self.status_card = RoundedBox(
            orientation="vertical",
            padding=dp(14),
            spacing=dp(10),
            size_hint_y=None,
        )
        self.status_card.bind(minimum_height=self.status_card.setter("height"))

        self.status_lbl = Label(
            text="Добавь фото документа, выбери формат и нажми кнопку выше.",
            font_size=sp(13),
            color=TEXT_MUTED,
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(44),
        )
        self.status_lbl.bind(
            size=lambda inst, val: setattr(inst, "text_size", (max(1, val[0]), None)),
            texture_size=lambda inst, val: setattr(
                inst, "height", max(dp(36), val[1] + dp(6))
            ),
        )
        self.status_card.add_widget(self.status_lbl)

        self.btn_open_result = PillButton(
            text="Открыть последний файл",
            bg_color=(0.18, 0.52, 0.90, 1),
            font_size=14,
            radius=12,
            size_hint_y=None,
            height=dp(44),
        )
        self.btn_open_result.bind(on_release=lambda *_: self.open_saved_file())
        self.create_box.add_widget(self.status_card)

        # ===== ВКЛАДКА 2: ИСТОРИЯ (10 последних документов) =====
        self.history_box = RoundedBox(
            orientation="vertical",
            padding=dp(14),
            spacing=dp(12),
            size_hint_y=None,
        )
        self.history_box.bind(minimum_height=self.history_box.setter("height"))

        hist_hdr = BoxLayout(
            orientation="horizontal", size_hint_y=None, height=dp(32), spacing=dp(8)
        )
        hist_title = Label(
            text="Последние документы (до 10)",
            font_size=sp(15),
            bold=True,
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
        )
        hist_title.bind(size=hist_title.setter("text_size"))
        hist_hdr.add_widget(hist_title)

        self.btn_clear_history = PillButton(
            text="Очистить",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            text_color=TEXT_MUTED,
            font_size=12,
            bold=False,
            radius=10,
            size_hint=(None, None),
            size=(dp(88), dp(30)),
        )
        self.btn_clear_history.bind(on_release=lambda *_: self.clear_history())
        hist_hdr.add_widget(self.btn_clear_history)
        self.history_box.add_widget(hist_hdr)

        self.history_status_lbl = Label(
            text="Нажми на документ, чтобы открыть его.",
            font_size=sp(12),
            color=TEXT_MUTED,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(22),
        )
        self.history_status_lbl.bind(
            size=lambda inst, val: setattr(inst, "text_size", (max(1, val[0]), None)),
            texture_size=lambda inst, val: setattr(
                inst, "height", max(dp(20), val[1] + dp(4))
            ),
        )
        self.history_box.add_widget(self.history_status_lbl)

        self.history_list_box = BoxLayout(
            orientation="vertical", spacing=dp(10), size_hint_y=None
        )
        self.history_list_box.bind(
            minimum_height=self.history_list_box.setter("height")
        )
        self.history_box.add_widget(self.history_list_box)

        self.history_empty_box = RoundedBox(
            bg_color=(0.075, 0.094, 0.130, 1),
            border_color=(0.24, 0.29, 0.38, 1),
            border_width=1.2,
            radius=12,
            padding=dp(18),
            size_hint_y=None,
            height=dp(120),
        )
        h_empty_lbl = Label(
            text="История пока пуста.\nСозданные PDF, Word и Excel появятся здесь.",
            font_size=sp(13),
            color=TEXT_MUTED,
            halign="center",
            valign="middle",
        )
        h_empty_lbl.bind(size=h_empty_lbl.setter("text_size"))
        self.history_empty_box.add_widget(h_empty_lbl)

        self.content_area.add_widget(self.create_box)

        self._apply_auth_pill()
        self._apply_format_ui()
        self._apply_photos_ui()
        self._refresh_history_ui()
        if self.last_saved_entry is not None:
            self._show_open_button(self.last_saved_entry)
        if self.items:
            self.set_status(f"Восстановлено фото из прошлой сессии: {len(self.items)}.")

        if self.auth_token:
            threading.Thread(target=self._refresh_me_bg, daemon=True).start()
            pending = self._load_pending_job()
            if pending and pending.get("job_id"):
                self._resume_pending_job(pending)

        return scroll

    def _history_tab_title(self) -> str:
        cnt = len(self.history_items)
        return f"История ({cnt})" if cnt else "История"

    def _switch_tab(self, tab_name: str):
        if tab_name == self.active_tab:
            return
        self.active_tab = tab_name
        self.btn_tab_create.set_active(tab_name == "create")
        self.btn_tab_history.set_active(tab_name == "history")
        self.content_area.clear_widgets()
        if tab_name == "history":
            self._refresh_history_ui()
            self.content_area.add_widget(self.history_box)
        else:
            self.content_area.add_widget(self.create_box)

    @mainthread
    def _refresh_history_ui(self):
        self.btn_tab_history.set_text(self._history_tab_title())
        self.btn_clear_history.disabled = len(self.history_items) == 0
        self.history_list_box.clear_widgets()
        if not self.history_items:
            self.history_list_box.add_widget(self.history_empty_box)
            return
        for entry in self.history_items:
            self.history_list_box.add_widget(
                HistoryCard(
                    entry,
                    on_open=self._open_history_entry,
                    on_delete=self.remove_history_entry,
                )
            )

    def _dismiss_auth_popup_sync(self):
        popup = self._active_auth_popup
        self._active_auth_popup = None
        if popup is not None:
            try:
                popup.dismiss()
            except Exception:
                pass

    @mainthread
    def _close_active_auth_popup(self):
        self._dismiss_auth_popup_sync()

    @mainthread
    def _apply_auth_pill(self):
        if not self.auth_token or not self.auth_user:
            self.btn_auth.set_text("Войти")
            self.btn_auth.set_base_color(CARD_INNER, border_color=BTN_PRIMARY)
            return
        credits = int(self.auth_user.get("credits", 0))
        self.btn_auth.set_text(_fmt_credits(credits))
        if credits > 0:
            self.btn_auth.set_base_color((0.09, 0.30, 0.24, 1), border_color=ACCENT_TEAL)
        else:
            self.btn_auth.set_base_color((0.32, 0.12, 0.14, 1), border_color=DANGER)

    def on_auth_pill_press(self):
        if self.is_busy:
            return
        if self.auth_token and self.auth_user:
            self.open_profile_popup()
        else:
            self.open_login_popup()

    def _refresh_me_bg(self, on_done=None):
        token = self.auth_token
        if not token:
            return
        try:
            with requests.get(
                api_url("/me"),
                headers={"Authorization": f"Bearer {token}"},
                timeout=(8, 15),
            ) as resp:
                if resp.status_code == 401:
                    self._clear_auth_local_ui()
                    if on_done:
                        on_done(None, "Сессия истекла — войди заново.")
                    return
                if resp.status_code == 200:
                    user = resp.json()
                    self._update_user_ui(user)
                    if on_done:
                        on_done(user, "")
                    return
                if on_done:
                    on_done(None, f"Ошибка сервера ({resp.status_code})")
        except Exception as e:
            if on_done:
                on_done(None, f"Нет связи: {type(e).__name__}")

    @mainthread
    def _clear_auth_local_ui(self):
        self._clear_auth_local()

    @mainthread
    def _update_user_ui(self, user: dict, token: str | None = None):
        if token is not None:
            self.auth_token = token
        self.auth_user = user
        if self.auth_token:
            self._save_auth(self.auth_token, user)
        self._apply_auth_pill()

    @mainthread
    def _set_credits_ui(self, credits: int):
        updated_user = dict(self.auth_user or {})
        updated_user["credits"] = int(credits)
        self.auth_user = updated_user
        if self.auth_token:
            self._save_auth(self.auth_token, updated_user)
        self._apply_auth_pill()

    @mainthread
    def open_login_popup(self, hint_msg: str = ""):
        self._dismiss_auth_popup_sync()

        box = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(14))

        info = Label(
            text=(
                f"1. Открой Telegram-бот @{TG_BOT_USERNAME}\n"
                "2. Нажми «Поделиться номером»\n"
                "3. Введи 6-значный код ниже:"
            ),
            font_size=sp(13),
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(72),
        )
        info.bind(size=info.setter("text_size"))
        box.add_widget(info)

        btn_bot = PillButton(
            text=f"Открыть @{TG_BOT_USERNAME}",
            bg_color=(0.14, 0.52, 0.85, 1),
            font_size=14,
            radius=12,
            size_hint_y=None,
            height=dp(44),
        )
        btn_bot.bind(on_release=lambda *_: open_telegram_bot())
        box.add_widget(btn_bot)

        code_input = TextInput(
            hint_text="000000",
            multiline=False,
            input_filter="int",
            input_type="number",
            halign="center",
            font_size=sp(24),
            background_normal="",
            background_active="",
            background_color=CARD_INNER,
            foreground_color=TEXT_PRIMARY,
            hint_text_color=TEXT_MUTED,
            cursor_color=BTN_PRIMARY,
            size_hint_y=None,
            height=dp(52),
            padding=[dp(10), dp(12), dp(10), dp(12)],
        )
        code_input.bind(
            text=lambda inst, val: setattr(inst, "text", val[:6])
            if len(val) > 6
            else None
        )
        box.add_widget(code_input)

        err_lbl = Label(
            text=hint_msg,
            font_size=sp(12),
            color=(0.98, 0.48, 0.48, 1),
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(34),
        )
        err_lbl.bind(size=err_lbl.setter("text_size"))
        box.add_widget(err_lbl)

        btn_row = BoxLayout(
            orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(46)
        )
        btn_cancel = PillButton(
            "Закрыть",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            font_size=14,
            radius=12,
            size_hint_x=0.40,
        )
        btn_verify = PillButton(
            "Войти по коду",
            bg_color=ACCENT_TEAL,
            font_size=14,
            radius=12,
            size_hint_x=0.60,
        )
        btn_row.add_widget(btn_cancel)
        btn_row.add_widget(btn_verify)
        box.add_widget(btn_row)

        popup = Popup(
            title="Вход через Telegram",
            content=box,
            size_hint=(0.92, None),
            height=dp(360),
            background_color=BG_DARK,
        )
        self._active_auth_popup = popup

        @mainthread
        def set_login_state(busy: bool, msg: str = "", ok: bool = False):
            btn_verify.disabled = busy
            err_lbl.color = (0.45, 0.92, 0.68, 1) if ok else (0.98, 0.48, 0.48, 1)
            err_lbl.text = msg

        def do_verify(*_):
            code = code_input.text.strip()
            if len(code) != 6:
                set_login_state(False, "Введи ровно 6 цифр из Telegram-бота.")
                return
            set_login_state(True, "Проверяю код...", ok=True)

            def task():
                try:
                    with requests.post(
                        api_url("/auth/verify"),
                        json={"code": code},
                        timeout=(8, 15),
                    ) as resp:
                        if resp.status_code != 200:
                            set_login_state(False, _extract_error_detail(resp))
                            return
                        data = resp.json()
                        self._update_user_ui(data["user"], token=data["token"])
                        self._close_active_auth_popup()
                        self.set_status(
                            f"Вход выполнен! Баланс: {_fmt_credits(data['user']['credits'])}.",
                            success=True,
                        )
                except Exception as e:
                    set_login_state(False, f"Нет связи: {type(e).__name__}: {str(e)[:80]}")

            threading.Thread(target=task, daemon=True).start()

        btn_cancel.bind(on_release=lambda *_: popup.dismiss())
        btn_verify.bind(on_release=do_verify)
        popup.open()

    @mainthread
    def open_profile_popup(self, hint_msg: str = ""):
        self._dismiss_auth_popup_sync()
        user = self.auth_user or {}

        box = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(14))

        def profile_text(u):
            n = f"@{u.get('username')}" if u.get("username") else "без ника"
            ph = u.get("phone") or "не указан"
            cr = int(u.get("credits", 0))
            return (
                f"Ник: {n}\n"
                f"Телефон: {ph}\n"
                f"ID: {u.get('tg_id', '-')}\n\n"
                f"Баланс: {_fmt_credits(cr)}"
            )

        card = RoundedBox(
            orientation="vertical",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            radius=12,
            padding=dp(12),
            size_hint_y=None,
            height=dp(112),
        )
        info_lbl = Label(
            text=profile_text(user),
            font_size=sp(13.5),
            color=TEXT_PRIMARY,
            halign="left",
            valign="middle",
        )
        info_lbl.bind(size=info_lbl.setter("text_size"))
        card.add_widget(info_lbl)
        box.add_widget(card)

        tariff_lbl = Label(
            text=(
                "Обычный: 1 кредит • Макет: +1 • Рукописный: +1\n"
                "Офлайн PDF: бесплатно"
            ),
            font_size=sp(11.5),
            color=TEXT_MUTED,
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(36),
        )
        tariff_lbl.bind(size=tariff_lbl.setter("text_size"))
        box.add_widget(tariff_lbl)

        status_lbl = Label(
            text=hint_msg,
            font_size=sp(12),
            color=(0.98, 0.55, 0.45, 1) if hint_msg else TEXT_MUTED,
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(24),
        )
        status_lbl.bind(size=status_lbl.setter("text_size"))
        box.add_widget(status_lbl)

        btn_topup = PillButton(
            text="Пополнить в Telegram",
            bg_color=ACCENT_TEAL,
            font_size=15,
            radius=12,
            size_hint_y=None,
            height=dp(46),
        )
        btn_topup.bind(on_release=lambda *_: open_telegram_bot("buy"))
        box.add_widget(btn_topup)

        row = BoxLayout(
            orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(44)
        )
        btn_refresh = PillButton(
            "Обновить",
            bg_color=BTN_PRIMARY,
            font_size=14,
            radius=12,
        )
        btn_logout = PillButton(
            "Выйти",
            bg_color=(0.30, 0.12, 0.14, 1),
            border_color=DANGER,
            font_size=14,
            radius=12,
        )
        row.add_widget(btn_refresh)
        row.add_widget(btn_logout)
        box.add_widget(row)

        popup = Popup(
            title="Мой аккаунт",
            content=box,
            size_hint=(0.92, None),
            height=dp(380),
            background_color=BG_DARK,
        )
        self._active_auth_popup = popup

        @mainthread
        def on_refreshed(u, err):
            btn_refresh.disabled = False
            if u:
                info_lbl.text = profile_text(u)
                status_lbl.color = (0.45, 0.92, 0.68, 1)
                status_lbl.text = "Баланс обновлён."
            elif err:
                status_lbl.color = (0.98, 0.48, 0.48, 1)
                status_lbl.text = err

        def do_refresh(*_):
            btn_refresh.disabled = True
            status_lbl.text = "Обновляю..."
            threading.Thread(
                target=self._refresh_me_bg, args=(on_refreshed,), daemon=True
            ).start()

        def do_logout(*_):
            old_token = self.auth_token
            self._clear_auth_local()
            popup.dismiss()
            self.set_status("Ты вышел из аккаунта.")
            if old_token:
                def bg_out():
                    try:
                        requests.post(
                            api_url("/auth/logout"),
                            headers={"Authorization": f"Bearer {old_token}"},
                            timeout=(5, 10),
                        )
                    except Exception:
                        pass
                threading.Thread(target=bg_out, daemon=True).start()

        btn_refresh.bind(on_release=do_refresh)
        btn_logout.bind(on_release=do_logout)
        popup.open()

    def open_formatting_popup(self):
        if self.is_busy:
            return
        draft = dict(self.fmt_options)

        outer = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
        body = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=[dp(2), dp(2), dp(4), dp(8)],
            size_hint_y=None,
        )
        body.bind(minimum_height=body.setter("height"))
        sv.add_widget(body)
        outer.add_widget(sv)

        body.add_widget(_section_title("Шрифт (Word / Excel)"))
        font_grid = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(130))
        font_chips = {}

        def set_font(name):
            draft["font_name"] = name
            for k, c in font_chips.items():
                c.set_active(k == name)

        for name in FONTS:
            chip = ChipButton(name, active=(draft["font_name"] == name), font_size=12)
            chip.bind(on_release=lambda *_, n=name: set_font(n))
            font_chips[name] = chip
            font_grid.add_widget(chip)
        body.add_widget(font_grid)

        step_font_size = StepperRow(
            "Размер шрифта", draft["font_size"], 1, 8, 28, "pt",
            on_change=lambda v: draft.__setitem__("font_size", v),
        )
        body.add_widget(step_font_size)

        body.add_widget(_section_title("Межстрочный интервал (Word)"))
        ls_row = BoxLayout(
            orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(38)
        )
        ls_chips = {}

        def set_ls(val):
            draft["line_spacing"] = val
            for k, c in ls_chips.items():
                c.set_active(k == val)

        for val in LINE_SPACINGS:
            chip = ChipButton(str(val), active=(draft["line_spacing"] == val))
            chip.bind(on_release=lambda *_, v=val: set_ls(v))
            ls_chips[val] = chip
            ls_row.add_widget(chip)
        body.add_widget(ls_row)

        body.add_widget(_section_title("Выравнивание текста"))
        align_row = BoxLayout(
            orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(38)
        )
        align_chips = {}

        def set_align(val):
            draft["align"] = val
            for k, c in align_chips.items():
                c.set_active(k == val)

        for key, label in ALIGN_ITEMS:
            chip = ChipButton(label, active=(draft["align"] == key), font_size=11.5)
            chip.bind(on_release=lambda *_, k=key: set_align(k))
            align_chips[key] = chip
            align_row.add_widget(chip)
        body.add_widget(align_row)

        body.add_widget(_section_title("Абзац (Word)"))
        step_indent = StepperRow(
            "Красная строка", draft["first_line_indent"], 0.25, 0.0, 3.0, "см",
            on_change=lambda v: draft.__setitem__("first_line_indent", v),
        )
        step_space = StepperRow(
            "Интервал после", draft["space_after"], 2, 0, 18, "pt",
            on_change=lambda v: draft.__setitem__("space_after", v),
        )
        body.add_widget(step_indent)
        body.add_widget(step_space)

        body.add_widget(_section_title("Поля страницы (см)"))
        preset_row = BoxLayout(
            orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(38)
        )
        step_m_top = StepperRow(
            "Верхнее", draft["margin_top"], 0.5, 0.5, 5.0, "см",
            on_change=lambda v: draft.__setitem__("margin_top", v),
        )
        step_m_bot = StepperRow(
            "Нижнее", draft["margin_bottom"], 0.5, 0.5, 5.0, "см",
            on_change=lambda v: draft.__setitem__("margin_bottom", v),
        )
        step_m_left = StepperRow(
            "Левое", draft["margin_left"], 0.5, 0.5, 5.0, "см",
            on_change=lambda v: draft.__setitem__("margin_left", v),
        )
        step_m_right = StepperRow(
            "Правое", draft["margin_right"], 0.5, 0.5, 5.0, "см",
            on_change=lambda v: draft.__setitem__("margin_right", v),
        )

        def apply_margin_preset(vals):
            t, b, l, r = vals
            draft["margin_top"], draft["margin_bottom"] = t, b
            draft["margin_left"], draft["margin_right"] = l, r
            step_m_top.set_value(t)
            step_m_bot.set_value(b)
            step_m_left.set_value(l)
            step_m_right.set_value(r)

        for label, vals in MARGIN_PRESETS:
            chip = ChipButton(label, active=False, font_size=11.5)
            chip.bind(on_release=lambda *_, v=vals: apply_margin_preset(v))
            preset_row.add_widget(chip)
        body.add_widget(preset_row)
        body.add_widget(step_m_top)
        body.add_widget(step_m_bot)
        body.add_widget(step_m_left)
        body.add_widget(step_m_right)

        body.add_widget(_section_title("Ориентация листа"))
        orient_row = BoxLayout(
            orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(38)
        )
        orient_chips = {}

        def set_orient(val):
            draft["orientation"] = val
            for k, c in orient_chips.items():
                c.set_active(k == val)

        for key, label in ORIENT_ITEMS:
            chip = ChipButton(label, active=(draft["orientation"] == key), font_size=11.5)
            chip.bind(on_release=lambda *_, k=key: set_orient(k))
            orient_chips[key] = chip
            orient_row.add_widget(chip)
        body.add_widget(orient_row)

        body.add_widget(_section_title("Размер бумаги"))
        paper_row = BoxLayout(
            orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(38)
        )
        paper_chips = {}

        def set_paper(val):
            draft["paper_size"] = val
            for k, c in paper_chips.items():
                c.set_active(k == val)

        for key, label in PAPER_ITEMS:
            chip = ChipButton(label, active=(draft["paper_size"] == key), font_size=12)
            chip.bind(on_release=lambda *_, k=key: set_paper(k))
            paper_chips[key] = chip
            paper_row.add_widget(chip)
        body.add_widget(paper_row)

        body.add_widget(_section_title("Запятая перед 3 цифрами (Excel)"))
        comma_hint = Label(
            text="30,840 -> Тысячи (30 840) или Дробь (30,840). 0,375 всегда дробь.",
            font_size=sp(11),
            color=TEXT_MUTED,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(30),
        )
        comma_hint.bind(
            width=lambda inst, w: setattr(inst, "text_size", (max(1, w), None)),
            texture_size=lambda inst, ts: setattr(
                inst, "height", max(dp(18), ts[1] + dp(4))
            ),
        )
        body.add_widget(comma_hint)

        comma_row = BoxLayout(
            orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(38)
        )
        comma_chips = {}

        def set_comma(val):
            draft["comma_mode"] = val
            for k, c in comma_chips.items():
                c.set_active(k == val)

        for key, label in COMMA_ITEMS:
            chip = ChipButton(
                label,
                active=(draft.get("comma_mode", "auto") == key),
                accent=FORMAT_META["xlsx"]["accent"],
                font_size=11.5,
            )
            chip.bind(on_release=lambda *_, k=key: set_comma(k))
            comma_chips[key] = chip
            comma_row.add_widget(chip)
        body.add_widget(comma_row)

        body.add_widget(_section_title("Дополнительно"))
        tog_pages = OptionToggle(
            "Нумерация страниц (Word)",
            active=draft["page_numbers"],
            accent=FORMAT_META["docx"]["accent"],
            on_toggle=lambda v: draft.__setitem__("page_numbers", v),
        )
        tog_borders = OptionToggle(
            "Границы таблицы (Excel)",
            active=draft["table_borders"],
            accent=FORMAT_META["xlsx"]["accent"],
            on_toggle=lambda v: draft.__setitem__("table_borders", v),
        )
        tog_header = OptionToggle(
            "Жирная шапка и фильтр (Excel, обычный)",
            active=draft["table_header"],
            accent=FORMAT_META["xlsx"]["accent"],
            on_toggle=lambda v: draft.__setitem__("table_header", v),
        )
        tog_wrap = OptionToggle(
            "Перенос текста в ячейках (Excel)",
            active=draft["wrap_text"],
            accent=FORMAT_META["xlsx"]["accent"],
            on_toggle=lambda v: draft.__setitem__("wrap_text", v),
        )
        tog_zebra = OptionToggle(
            "Чередовать цвет строк (Excel, обычный)",
            active=draft["zebra_rows"],
            accent=FORMAT_META["xlsx"]["accent"],
            on_toggle=lambda v: draft.__setitem__("zebra_rows", v),
        )
        for t in (tog_pages, tog_borders, tog_header, tog_wrap, tog_zebra):
            body.add_widget(t)

        btn_row = BoxLayout(
            orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(48)
        )
        btn_reset = PillButton(
            "Сброс",
            bg_color=CARD_INNER,
            border_color=BORDER_SUBTLE,
            text_color=TEXT_MUTED,
            font_size=14,
            radius=12,
            size_hint_x=0.38,
        )
        btn_save = PillButton(
            "Применить",
            bg_color=BTN_PRIMARY,
            font_size=15,
            radius=12,
            size_hint_x=0.62,
        )
        btn_row.add_widget(btn_reset)
        btn_row.add_widget(btn_save)
        outer.add_widget(btn_row)

        popup = Popup(
            title="Форматирование документа",
            content=outer,
            size_hint=(0.95, 0.90),
            background_color=BG_DARK,
        )

        def do_reset(*_):
            draft.clear()
            draft.update(DEFAULT_OPTIONS)
            set_font(draft["font_name"])
            step_font_size.set_value(draft["font_size"])
            set_ls(draft["line_spacing"])
            set_align(draft["align"])
            step_indent.set_value(draft["first_line_indent"])
            step_space.set_value(draft["space_after"])
            apply_margin_preset((2.0, 2.0, 3.0, 1.5))
            set_orient(draft["orientation"])
            set_paper(draft["paper_size"])
            set_comma(draft["comma_mode"])
            tog_pages.set_value(draft["page_numbers"])
            tog_borders.set_value(draft["table_borders"])
            tog_header.set_value(draft["table_header"])
            tog_wrap.set_value(draft["wrap_text"])
            tog_zebra.set_value(draft["zebra_rows"])

        def do_save(*_):
            self.fmt_options = dict(draft)
            self._save_prefs()
            self._apply_format_ui()
            popup.dismiss()
            self.set_status("Настройки форматирования сохранены.")

        btn_reset.bind(on_release=do_reset)
        btn_save.bind(on_release=do_save)
        popup.open()
        
    def _bind_android_activity(self):
        if self._activity_bound:
            return
        try:
            from android import activity

            activity.bind(on_activity_result=self._on_activity_result)
            self._activity_bound = True
        except Exception as e:
            self.set_status(f"Ошибка инициализации Android: {e}", error=True)

    def _on_activity_result(self, request_code, result_code, intent):
        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")

            if request_code == REQ_CAPTURE_CAMERA:
                uri = self._pending_camera_uri
                self._pending_camera_uri = None
                if result_code == Activity.RESULT_OK and uri is not None:
                    self._ingest_android_uris([uri])
                elif uri is not None:
                    self._delete_uri_quietly(uri)
                return

            if request_code == REQ_PICK_IMAGES:
                if result_code != Activity.RESULT_OK or intent is None:
                    return
                uris = []
                clip = intent.getClipData()
                if clip is not None:
                    for i in range(clip.getItemCount()):
                        item_uri = clip.getItemAt(i).getUri()
                        if item_uri is not None:
                            uris.append(item_uri)
                elif intent.getData() is not None:
                    uris.append(intent.getData())
                if uris:
                    self._ingest_android_uris(uris)
        except Exception as e:
            self.set_status(f"Ошибка обработки фото: {e}", error=True)

    def _delete_uri_quietly(self, uri):
        try:
            from jnius import autoclass, cast

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = cast("android.app.Activity", PythonActivity.mActivity)
            activity.getContentResolver().delete(uri, None, None)
        except Exception:
            pass

    def _ingest_android_uris(self, uris):
        # Синхронно блокируем UI и переносим копирование + превью в фон (без ANR)
        self.is_busy = True
        self._set_busy_widgets(True)
        self.set_status("Загружаю фото и готовлю превью...")

        def task():
            added = []
            errors = 0
            for uri in uris:
                try:
                    path = copy_uri_to_file(uri, self.cache_dir)
                    thumb = create_thumbnail(path, self.thumb_dir)
                    added.append({"path": path, "thumb": thumb})
                except Exception:
                    errors += 1
            self._finish_add_items(added, errors)

        threading.Thread(target=task, daemon=True).start()

    def _add_paths_with_thumbs(self, paths: list[str], initial_errors: int = 0):
        self.is_busy = True
        self._set_busy_widgets(True)
        self.set_status("Подготавливаю превью...")

        def task():
            added = []
            errors = initial_errors
            for path in paths:
                try:
                    thumb = create_thumbnail(path, self.thumb_dir)
                    added.append({"path": path, "thumb": thumb})
                except Exception:
                    errors += 1
            self._finish_add_items(added, errors)

        threading.Thread(target=task, daemon=True).start()

    @mainthread
    def _finish_add_items(self, added: list[dict], errors: int):
        self.items.extend(added)
        if added:
            self._save_draft_photos()
        self.set_busy(False)
        self._apply_photos_ui()
        if added:
            msg = f"Добавлено фото: {len(added)}. Всего: {len(self.items)}."
            if errors:
                msg += f" Пропущено с ошибкой: {errors}."
            self.set_status(msg)
        else:
            self.set_status("Не удалось открыть изображения.", error=True)

    @mainthread
    def remove_photo(self, idx: int):
        if self.is_busy or not (0 <= idx < len(self.items)):
            return
        removed = self.items.pop(idx)
        self._remove_item_files(removed)
        self._save_draft_photos()
        self._apply_photos_ui()
        self.set_status(f"Осталось фото: {len(self.items)}")

    @mainthread
    def clear_photos(self):
        if self.is_busy or not self.items:
            return
        for item in self.items:
            self._remove_item_files(item)
        self.items.clear()
        self._save_draft_photos()
        self._apply_photos_ui()
        self.set_status("Список фото очищен.")

    def open_camera(self):
        if self.is_busy:
            return
        if platform != "android":
            self.set_status("Камера доступна на Android. На ПК используй «Галерея».")
            return
        try:
            from jnius import autoclass, cast

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            ContentValues = autoclass("android.content.ContentValues")
            MediaStore = autoclass("android.provider.MediaStore")
            MediaStoreMedia = autoclass("android.provider.MediaStore$Images$Media")
            JavaString = autoclass("java.lang.String")

            activity = cast("android.app.Activity", PythonActivity.mActivity)
            values = ContentValues()
            values.put(
                JavaString("_display_name"),
                JavaString(f"photo2doc_{datetime.now():%Y%m%d_%H%M%S}.jpg"),
            )
            values.put(JavaString("mime_type"), JavaString("image/jpeg"))

            uri = activity.getContentResolver().insert(
                MediaStoreMedia.EXTERNAL_CONTENT_URI, values
            )
            if uri is None:
                self.set_status("Не удалось создать файл для снимка.", error=True)
                return

            self._pending_camera_uri = uri
            intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
            intent.putExtra(
                MediaStore.EXTRA_OUTPUT, cast("android.os.Parcelable", uri)
            )
            activity.startActivityForResult(intent, REQ_CAPTURE_CAMERA)
        except Exception as e:
            if self._pending_camera_uri is not None:
                self._delete_uri_quietly(self._pending_camera_uri)
                self._pending_camera_uri = None
            self.set_status(f"Не удалось открыть камеру: {e}", error=True)

    def open_gallery(self):
        if self.is_busy:
            return
        if platform == "android":
            try:
                from jnius import autoclass, cast

                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Intent = autoclass("android.content.Intent")

                activity = cast("android.app.Activity", PythonActivity.mActivity)
                intent = Intent(Intent.ACTION_GET_CONTENT)
                intent.setType("image/*")
                intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, True)
                intent.addCategory(Intent.CATEGORY_OPENABLE)
                chooser = make_android_chooser(intent, "Выбери фото")
                activity.startActivityForResult(chooser, REQ_PICK_IMAGES)
            except Exception as e:
                self.set_status(f"Не удалось открыть галерею: {e}", error=True)
        else:
            self._open_desktop_picker()

    def _open_desktop_picker(self):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        home = os.path.expanduser("~")
        chooser = FileChooserIconView(
            path=home if os.path.isdir(home) else os.getcwd(),
            filters=IMAGE_FILTERS,
            multiselect=True,
        )
        row = BoxLayout(
            orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(44)
        )
        btn_cancel = PillButton("Отмена", bg_color=CARD_INNER, radius=10)
        btn_ok = PillButton("Добавить", bg_color=BTN_PRIMARY, radius=10)
        row.add_widget(btn_cancel)
        row.add_widget(btn_ok)
        box.add_widget(chooser)
        box.add_widget(row)

        popup = Popup(title="Выбор фото", content=box, size_hint=(0.95, 0.9))

        def confirm(*_):
            paths = [p for p in chooser.selection if os.path.isfile(p)]
            popup.dismiss()
            if paths:
                self._add_paths_with_thumbs(paths)

        btn_cancel.bind(on_release=lambda *_: popup.dismiss())
        btn_ok.bind(on_release=confirm)
        popup.open()

    def _record_history_entry(
        self,
        filename: str,
        fmt: str,
        display_path: str,
        abs_path: str,
        uri_str: str,
        pages: int,
        tags: str = "",
    ) -> dict:
        entry = {
            "id": uuid.uuid4().hex[:12],
            "filename": filename,
            "fmt": fmt,
            "display_path": display_path,
            "abs_path": abs_path,
            "uri_str": uri_str,
            "pages": pages,
            "tags": tags,
            "created_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
        }
        self._apply_new_history_entry(entry)
        return entry

    @mainthread
    def _apply_new_history_entry(self, entry: dict):
        self.history_items.insert(0, entry)
        del self.history_items[MAX_HISTORY_ITEMS:]
        self._save_history()
        self.last_saved_entry = entry
        self._show_open_button(entry)
        self._refresh_history_ui()

    def _open_history_entry(self, entry: dict):
        ok, err = open_document_entry(entry)
        if not ok and err:
            self.history_status_lbl.color = (0.98, 0.45, 0.45, 1)
            self.history_status_lbl.text = err
            self.set_status(err, error=True)
        else:
            self.history_status_lbl.color = (0.45, 0.92, 0.68, 1)
            self.history_status_lbl.text = f"Открыт: {entry.get('filename', '')}"

    def open_saved_file(self):
        if not self.last_saved_entry:
            return
        ok, err = open_document_entry(self.last_saved_entry)
        if not ok and err:
            self.set_status(err, error=True)

    @mainthread
    def remove_history_entry(self, entry_id: str):
        self.history_items = [e for e in self.history_items if e.get("id") != entry_id]
        self._save_history()
        self.last_saved_entry = self.history_items[0] if self.history_items else None
        if self.last_saved_entry is None:
            self._hide_open_button()
        else:
            self._show_open_button(self.last_saved_entry)
        self._refresh_history_ui()
        self.history_status_lbl.color = TEXT_MUTED
        self.history_status_lbl.text = "Запись убрана из списка (файл в Загрузках сохранён)."

    @mainthread
    def clear_history(self):
        if not self.history_items:
            return
        self.history_items.clear()
        self._save_history()
        self.last_saved_entry = None
        self._hide_open_button()
        self._refresh_history_ui()
        self.history_status_lbl.color = TEXT_MUTED
        self.history_status_lbl.text = "История очищена (файлы в Загрузках сохранены)."

    def _set_scan_filter(self, enabled: bool):
        self.scan_filter_enabled = enabled
        self._save_prefs()

    def _set_exact_layout(self, enabled: bool):
        self.exact_layout_enabled = enabled
        self._save_prefs()
        self._refresh_convert_label()

    def _set_handwriting(self, enabled: bool):
        self.handwriting_enabled = enabled
        self._save_prefs()
        self._refresh_convert_label()

    def _cost_per_page(self) -> int:
        return 1 + (1 if self.exact_layout_enabled else 0) + (1 if self.handwriting_enabled else 0)

    def _refresh_convert_label(self):
        meta = FORMAT_META[self.selected_format]
        count = len(self.items)
        if self.selected_format == "pdf":
            self.btn_convert.set_text(
                "Создать PDF (бесплатно)" if count else "Создать PDF"
            )
        else:
            if count:
                cost = count * self._cost_per_page()
                short = "Word" if self.selected_format == "docx" else "Excel"
                self.btn_convert.set_text(f"Создать {short} ({_fmt_credits(cost)})")
            else:
                self.btn_convert.set_text(meta["button"])

    def select_format(self, fmt_key: str):
        if self.is_busy:
            return
        self.selected_format = fmt_key
        self._apply_format_ui()

    def _apply_format_ui(self):
        for key, card in self.format_cards.items():
            card.set_active(key == self.selected_format)
        meta = FORMAT_META[self.selected_format]
        self.btn_convert.set_base_color(meta["accent"])
        self._refresh_convert_label()
        self.settings_row.set_summary(
            format_summary(self.fmt_options, self.selected_format)
        )

        for tog in (self.scan_toggle, self.exact_toggle, self.handwriting_toggle):
            if tog.parent is not None:
                self.fmt_card.remove_widget(tog)

        if self.selected_format == "pdf":
            self.fmt_card.add_widget(self.scan_toggle)
        else:
            self.handwriting_toggle.set_accent(meta["accent"])
            self.fmt_card.add_widget(self.exact_toggle)
            self.fmt_card.add_widget(self.handwriting_toggle)

    def _apply_photos_ui(self):
        count = len(self.items)
        self.photos_title.text = f"1. Фотографии ({count})"
        self.btn_clear.disabled = self.is_busy or count == 0
        self.btn_convert.disabled = self.is_busy or count == 0
        self._refresh_convert_label()

        self.preview_container.clear_widgets()
        self.thumb_strip.clear_widgets()
        if count == 0:
            self.preview_container.add_widget(self.empty_box)
        else:
            for idx, item in enumerate(self.items, start=1):
                self.thumb_strip.add_widget(
                    ThumbCard(idx, item["thumb"], on_remove=self.remove_photo)
                )
            self.preview_container.add_widget(self.thumb_scroll)

    @mainthread
    def _set_busy_widgets(self, busy: bool):
        self.btn_camera.disabled = busy
        self.btn_gallery.disabled = busy
        self.btn_auth.disabled = busy
        self.btn_clear.disabled = busy or not self.items
        self.btn_convert.disabled = busy or not self.items
        self.settings_row.disabled = busy
        self.scan_toggle.disabled = busy
        self.exact_toggle.disabled = busy
        self.handwriting_toggle.disabled = busy
        for card in self.format_cards.values():
            card.disabled = busy

    def set_busy(self, busy: bool):
        # Выставляем флаг СИНХРОННО, чтобы исключить двойной тап до следующего кадра
        self.is_busy = busy
        self._set_busy_widgets(busy)

    @mainthread
    def set_status(self, text: str, error: bool = False, success: bool = False):
        self.status_lbl.text = text
        if error:
            self.status_lbl.color = (0.98, 0.45, 0.45, 1)
            self.status_card.set_style(border_color=(0.75, 0.25, 0.28, 1))
        elif success:
            self.status_lbl.color = (0.45, 0.92, 0.68, 1)
            self.status_card.set_style(border_color=(0.16, 0.62, 0.42, 1))
        else:
            self.status_lbl.color = TEXT_MUTED
            self.status_card.set_style(border_color=BORDER_SUBTLE)

    @mainthread
    def _show_open_button(self, entry: dict):
        self.last_saved_entry = entry
        fname = str(entry.get("filename") or "")
        self.btn_open_result.set_text(
            f"Открыть: {fname}" if fname else "Открыть последний файл"
        )
        if self.btn_open_result.parent is None:
            self.status_card.add_widget(self.btn_open_result)

    @mainthread
    def _hide_open_button(self):
        self.last_saved_entry = None
        if self.btn_open_result.parent is not None:
            self.status_card.remove_widget(self.btn_open_result)

    def start_conversion(self):
        if self.is_busy:
            return
        if not self.items:
            self.set_status("Сначала добавь хотя бы одно фото.", error=True)
            return

        fmt = self.selected_format
        if fmt != "pdf":
            if not self.auth_token:
                self.open_login_popup("Для Word и Excel войди через Telegram-бот.")
                return
            limit = (
                MAX_SERVER_PHOTOS_EXACT
                if self.exact_layout_enabled
                else MAX_SERVER_PHOTOS_SIMPLE
            )
            if len(self.items) > limit:
                mode_lbl = "«Точной копии»" if self.exact_layout_enabled else "Word/Excel"
                self.set_status(
                    f"Для {mode_lbl} максимум {limit} фото за раз "
                    f"(сейчас {len(self.items)}). Убери лишние фото.",
                    error=True,
                )
                return

        # Мгновенная синхронная блокировка до запуска потока (защита от двойного списания)
        self.is_busy = True
        self._set_busy_widgets(True)

        files = [item["path"] for item in self.items]
        fallback_dir = self.user_data_dir
        opts = dict(self.fmt_options)

        if fmt == "pdf":
            self._run_pdf(files, fallback_dir, opts, self.scan_filter_enabled)
        else:
            self._run_server(
                fmt,
                files,
                fallback_dir,
                opts,
                self.handwriting_enabled,
                self.exact_layout_enabled,
            )

    def _run_pdf(
        self, files: list[str], fallback_dir: str, opts: dict, scan_filter: bool
    ):
        mode_txt = " (скан)" if scan_filter else " (оригинал)"
        self.set_status(
            f"Собираю PDF {opts['paper_size']} из {len(files)} фото{mode_txt}..."
        )

        def task():
            pages: list[PILImage.Image] = []
            try:
                pages = [
                    make_pdf_page(p, opts, apply_scan_filter=scan_filter) for p in files
                ]
                buf = io.BytesIO()
                pages[0].save(
                    buf,
                    format="PDF",
                    save_all=True,
                    append_images=pages[1:],
                    resolution=150.0,
                )
                out_name = f"scan_{datetime.now():%Y%m%d_%H%M%S}.pdf"
                display_path, abs_path, uri_str = save_output(
                    buf.getvalue(), out_name, "pdf", fallback_dir
                )
                self._record_history_entry(
                    filename=out_name,
                    fmt="pdf",
                    display_path=display_path,
                    abs_path=abs_path,
                    uri_str=uri_str,
                    pages=len(files),
                    tags="скан" if scan_filter else "оригинал",
                )
                self.set_status(
                    f"PDF сохранён:\n{display_path}\nДоступен во вкладке «История».",
                    success=True,
                )
            except Exception as e:
                self.set_status(f"Ошибка PDF: {e}", error=True)
            finally:
                for im in pages:
                    im.close()
                self.set_busy(False)

        threading.Thread(target=task, daemon=True).start()

    def _resume_pending_job(self, pending: dict):
        if self.is_busy or not self.auth_token:
            return
        job_id = str(pending.get("job_id") or "").strip()
        if not job_id:
            self._clear_pending_job()
            return
        fmt = str(pending.get("fmt") or "docx").lower()
        pages_cnt = int(pending.get("pages") or 1)
        tags_str = str(pending.get("tags") or "")
        fallback_dir = str(pending.get("fallback_dir") or self.user_data_dir)
        token = self.auth_token

        self.is_busy = True
        self._set_busy_widgets(True)
        self.set_status("Проверяю незавершённую задачу...")

        def task():
            try:
                self._poll_and_download_job(
                    job_id, fmt, pages_cnt, tags_str, fallback_dir, token
                )
            finally:
                self.set_busy(False)

        threading.Thread(target=task, daemon=True).start()

    def _poll_and_download_job(
        self,
        job_id: str,
        fmt: str,
        pages_cnt: int,
        tags_str: str,
        fallback_dir: str,
        token: str,
    ):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        deadline = time.monotonic() + 420.0
        net_errors = 0
        credits_left_val = None
        last_msg = ""

        # 1) Опрос статуса (короткие запросы, устойчивые к обрывам H+/4G)
        time.sleep(2.0)
        while time.monotonic() < deadline:
            try:
                with requests.get(
                    api_url(f"/convert/status/{job_id}"),
                    headers=headers,
                    timeout=(10, 20),
                ) as resp:
                    if resp.status_code == 401:
                        self._clear_pending_job()
                        self._clear_auth_local_ui()
                        detail = _extract_error_detail(resp)
                        self.set_status(detail, error=True)
                        self.open_login_popup(detail)
                        return
                    if resp.status_code == 404:
                        self._clear_pending_job()
                        self.set_status(
                            "Задача не найдена (возможно, сервер перезапустился). "
                            "Проверяю баланс...",
                            error=True,
                        )
                        self._refresh_me_bg()
                        return
                    if resp.status_code >= 500:
                        net_errors += 1
                        if net_errors >= 25:
                            self.set_status(
                                "Сервер временно недоступен. Попробуй позже — "
                                "задача сохранена и проверится при возврате.",
                                error=True,
                            )
                            return
                        time.sleep(3.5)
                        continue
                    if resp.status_code != 200:
                        self._clear_pending_job()
                        detail = _extract_error_detail(resp)
                        self.set_status(
                            f"Ошибка сервера ({resp.status_code}):\n{detail}",
                            error=True,
                        )
                        self._refresh_me_bg()
                        return

                    data = resp.json()
                    net_errors = 0
                    st = str(data.get("status") or "").lower()
                    msg = str(data.get("message") or "").strip()
                    cr = data.get("credits_left")
                    if isinstance(cr, int):
                        credits_left_val = cr
                        self._set_credits_ui(credits_left_val)

                    if st == "done":
                        break
                    if st == "error":
                        self._clear_pending_job()
                        err_txt = str(data.get("error") or "Ошибка обработки.")
                        self.set_status(err_txt, error=True)
                        self._refresh_me_bg()
                        return
                    if msg and msg != last_msg:
                        last_msg = msg
                        self.set_status(msg)
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
                net_errors += 1
                if net_errors == 1:
                    self.set_status("Связь прервалась, переподключаюсь...")
                if net_errors >= 25:
                    self.set_status(
                        "Нет связи с сервером. Задача сохранена — проверю её, "
                        "когда вернёшься в приложение.",
                        error=True,
                    )
                    return
                time.sleep(3.5)
                continue
            except Exception as e:
                net_errors += 1
                if net_errors >= 10:
                    self.set_status(f"Ошибка проверки статуса: {e}", error=True)
                    return
                time.sleep(3.0)
                continue

            time.sleep(3.0)
        else:
            self.set_status(
                "Время ожидания истекло. Если сервер доделает файл — проверю при возврате.",
                error=True,
            )
            return

        # 2) Скачивание готового файла (до 4 попыток при обрыве H+)
        self.set_status("Скачиваю готовый документ...")
        content = None
        last_dl_err = ""
        for dl_attempt in range(4):
            try:
                with requests.get(
                    api_url(f"/convert/result/{job_id}"),
                    headers=headers,
                    timeout=(12, 60),
                ) as resp:
                    if resp.status_code == 401:
                        self._clear_pending_job()
                        self._clear_auth_local_ui()
                        detail = _extract_error_detail(resp)
                        self.set_status(detail, error=True)
                        self.open_login_popup(detail)
                        return
                    if resp.status_code in (404, 502):
                        self._clear_pending_job()
                        detail = _extract_error_detail(resp)
                        self.set_status(detail, error=True)
                        self._refresh_me_bg()
                        return
                    if resp.status_code != 200:
                        last_dl_err = f"HTTP {resp.status_code}"
                        time.sleep(2.5)
                        continue

                    credits_hdr = resp.headers.get("X-Credits-Left")
                    if credits_hdr is not None and credits_hdr.isdigit():
                        credits_left_val = int(credits_hdr)
                        self._set_credits_ui(credits_left_val)

                    ctype = resp.headers.get("Content-Type", "").lower()
                    body = resp.content
                    if body and "text/html" not in ctype:
                        content = body
                        break
                    last_dl_err = "пустой ответ"
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                last_dl_err = type(e).__name__
                if dl_attempt < 3:
                    self.set_status(
                        f"Обрыв при скачивании, повторяю ({dl_attempt + 2}/4)..."
                    )
                    time.sleep(2.5)
                    continue
            except Exception as e:
                last_dl_err = str(e)[:80]
                break

        if content is None:
            self.set_status(
                f"Не удалось скачать готовый файл ({last_dl_err}). "
                "Попробую ещё раз при возврате в приложение.",
                error=True,
            )
            return

        self._clear_pending_job()
        out_name = f"scan_{datetime.now():%Y%m%d_%H%M%S}.{fmt}"
        display_path, abs_path, uri_str = save_output(
            content, out_name, fmt, fallback_dir
        )
        self._record_history_entry(
            filename=out_name,
            fmt=fmt,
            display_path=display_path,
            abs_path=abs_path,
            uri_str=uri_str,
            pages=pages_cnt,
            tags=tags_str,
        )
        left_txt = (
            f"\nОсталось: {_fmt_credits(credits_left_val)}"
            if credits_left_val is not None
            else ""
        )
        self.set_status(
            f"Готово! Сохранено:\n{display_path}{left_txt}\n"
            "Файл также добавлен во вкладку «История».",
            success=True,
        )

    def _run_server(
        self,
        fmt: str,
        files: list[str],
        fallback_dir: str,
        opts: dict,
        handwriting: bool,
        exact_layout: bool,
    ):
        token = self.auth_token
        request_id = uuid.uuid4().hex
        tags_list = []
        if exact_layout:
            tags_list.append("макет")
        if handwriting:
            tags_list.append("рукописный")
        tags_str = ", ".join(tags_list)
        label_tags = ", ".join([fmt.upper()] + tags_list)

        self.set_status(f"Загружаю {len(files)} фото ({label_tags})...")

        if handwriting:
            max_side, quality = 2000, 88
        elif exact_layout:
            max_side, quality = 1600, 82
        else:
            max_side, quality = 1400, 82

        def task():
            try:
                compressed = [
                    (
                        "files",
                        (
                            f"page_{idx}.jpg",
                            compress_image(path, max_side=max_side, quality=quality),
                            "image/jpeg",
                        ),
                    )
                    for idx, path in enumerate(files)
                ]
                headers = {"Authorization": f"Bearer {token}"} if token else {}
                form_data = {
                    "fmt": fmt,
                    "options": json.dumps(opts, ensure_ascii=False),
                    "handwriting": "1" if handwriting else "0",
                    "layout_mode": "exact" if exact_layout else "simple",
                    "request_id": request_id,
                }

                # До 2 попыток загрузки с одним request_id (сервер не спишет повторно)
                start_data = None
                for up_attempt in range(2):
                    try:
                        with requests.post(
                            api_url("/convert/start"),
                            headers=headers,
                            data=form_data,
                            files=compressed,
                            timeout=(12, 75),
                        ) as resp:
                            if resp.status_code == 401:
                                self._clear_auth_local_ui()
                                detail = _extract_error_detail(resp)
                                self.set_status(detail, error=True)
                                self.open_login_popup(detail)
                                return
                            if resp.status_code == 402:
                                detail = _extract_error_detail(resp)
                                self.set_status(detail, error=True)
                                self._refresh_me_bg()
                                self.open_profile_popup(detail)
                                return
                            if resp.status_code == 409:
                                detail = _extract_error_detail(resp)
                                self.set_status(detail, error=True)
                                self._refresh_me_bg()
                                return
                            if resp.status_code != 200:
                                detail = _extract_error_detail(resp)
                                self.set_status(
                                    f"Ошибка сервера ({resp.status_code}):\n{detail}",
                                    error=True,
                                )
                                self._refresh_me_bg()
                                return
                            start_data = resp.json()
                            break
                    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                        if up_attempt == 0:
                            self.set_status("Связь моргнула при загрузке, повторяю...")
                            time.sleep(2.0)
                            continue
                        self.set_status(
                            f"Не удалось загрузить фото:\n{type(e).__name__}: {str(e)[:100]}",
                            error=True,
                        )
                        self._refresh_me_bg()
                        return

                compressed.clear()
                job_id = str((start_data or {}).get("job_id") or "").strip()
                if not job_id:
                    self.set_status("Сервер не вернул ID задачи.", error=True)
                    self._refresh_me_bg()
                    return

                cr = start_data.get("credits_left")
                if isinstance(cr, int):
                    self._set_credits_ui(cr)

                self._save_pending_job(
                    {
                        "job_id": job_id,
                        "fmt": fmt,
                        "pages": len(files),
                        "tags": tags_str,
                        "fallback_dir": fallback_dir,
                        "created_at": time.time(),
                    }
                )
                self.set_status(f"Фото загружены. Обрабатываю {len(files)} стр...")

                self._poll_and_download_job(
                    job_id, fmt, len(files), tags_str, fallback_dir, token
                )
            except Exception as e:
                self.set_status(f"Ошибка: {e}", error=True)
                self._refresh_me_bg()
            finally:
                self.set_busy(False)

        threading.Thread(target=task, daemon=True).start()

if __name__ == "__main__":
    try:
        Photo2DocApp().run()
    except Exception:
        err_text = traceback.format_exc()
        save_crash_log(err_text)

        class CrashApp(App):
            def build(self):
                return build_error_widget(err_text)

        CrashApp().run()