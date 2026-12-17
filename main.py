import os
import math
import json
import shutil
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

# PC 테스트용 세로 화면 비율 (스마트폰 빌드 시 자동 무시됨)
from kivy.utils import platform
if platform not in ('android', 'ios'):
    from kivy.config import Config
    Config.set('graphics', 'width', '430')
    Config.set('graphics', 'height', '860')

# Kivy 한글 깨짐 방지
from kivy.core.text import LabelBase
for font_candidate in (
    "NanumGothic.ttf",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "NanumGothic.ttf"),
    "C:/Windows/Fonts/malgun.ttf",
    "/system/fonts/NotoSansCJK-Regular.ttc"
):
    if os.path.exists(font_candidate):
        LabelBase.register(name='Roboto', fn_regular=font_candidate)
        break

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.uix.checkbox import CheckBox
from kivy.uix.popup import Popup
from kivy.uix.image import Image as KivyImage
from kivy.uix.scrollview import ScrollView
from kivy.graphics import Color, Line, RoundedRectangle

Window.clearcolor = (0.93, 0.94, 0.96, 1)
Window.softinput_mode = ''

CUSTOMERS_FILENAME = "customers.json"
FUEL_PRICES_FILENAME = "fuel_prices.json"
BACKUP_DIRNAME = "backups"
MAX_BACKUPS = 3
MAX_SLIP_IMAGES = 10


class CardBox(BoxLayout):
    def __init__(self, bg_color=(1, 1, 1, 1), radius=14, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*bg_color)
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[radius])
        self.bind(pos=self._update_bg, size=self._update_bg)

    def _update_bg(self, *args):
        if hasattr(self, 'bg_rect'):
            self.bg_rect.pos = self.pos
            self.bg_rect.size = self.size


class RoundedButton(Button):
    def __init__(self, bg_color=(0.18, 0.32, 0.54, 1), radius=10, border_color=None, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.base_color = bg_color
        self.border_color = border_color
        self.radius = radius

        with self.canvas.before:
            self.bg_col_inst = Color(*bg_color)
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[radius])
            if border_color:
                Color(*border_color)
                self.border_line = Line(
                    rounded_rectangle=(self.x, self.y, self.width, self.height, radius),
                    width=1.2
                )
            else:
                self.border_line = None

        self.bind(pos=self._update_canvas, size=self._update_canvas, state=self._update_state)

    def _update_canvas(self, *args):
        if hasattr(self, 'bg_rect'):
            self.bg_rect.pos = self.pos
            self.bg_rect.size = self.size
        if getattr(self, 'border_line', None):
            self.border_line.rounded_rectangle = (self.x, self.y, self.width, self.height, self.radius)

    def _update_state(self, instance, value):
        if not hasattr(self, 'bg_col_inst'):
            return
        r, g, b, a = self.base_color
        if value == 'down':
            self.bg_col_inst.rgba = (max(0.0, r - 0.08), max(0.0, g - 0.08), max(0.0, b - 0.08), a)
        else:
            self.bg_col_inst.rgba = self.base_color


class StyledInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_active = ""
        self.background_color = (0.97, 0.98, 1.0, 1)
        self.foreground_color = (0.03, 0.05, 0.08, 1)
        self.hint_text_color = (0.42, 0.46, 0.54, 1)
        self.padding = [12, 10, 12, 10]
        self.font_size = "17sp"


class VehicleComboBox(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation='horizontal', spacing=4, **kwargs)
        self.vehicle_input = StyledInput(
            hint_text="차량번호 선택/입력",
            multiline=False,
            size_hint_x=0.84,
            font_size="16sp"
        )
        self.vehicle_spinner = Spinner(
            text="▼",
            values=(),
            size_hint_x=0.16,
            background_normal="",
            background_color=(0.18, 0.28, 0.44, 1),
            color=(1, 1, 1, 1),
            font_size="13sp",
            bold=True
        )
        self.vehicle_spinner.bind(text=self._on_spinner_select)
        self.add_widget(self.vehicle_input)
        self.add_widget(self.vehicle_spinner)

    def _on_spinner_select(self, spinner, selected_text):
        if selected_text and selected_text != "▼":
            self.vehicle_input.text = selected_text
            spinner.text = "▼"

    def set_vehicles(self, vehicles, auto_select_first=True):
        clean_list = [str(v).strip() for v in (vehicles or []) if v and str(v).strip()]
        self.vehicle_spinner.values = clean_list
        self.vehicle_spinner.text = "▼"
        if auto_select_first and clean_list:
            self.vehicle_input.text = clean_list[0]
        elif not clean_list:
            self.vehicle_input.text = ""

    @property
    def text(self):
        return (self.vehicle_input.text or "").strip()

    @text.setter
    def text(self, val):
        self.vehicle_input.text = str(val) if val is not None else ""


class SignaturePad(RelativeLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.has_signature = False
        self.strokes = []
        self._current_stroke = None
        self._draw_background()
        self.bind(size=self._update_rect)

    def _draw_background(self):
        with self.canvas.before:
            Color(0.99, 0.99, 1.0, 1)
            self.rect = RoundedRectangle(size=self.size, pos=(0, 0), radius=[10])
            Color(0.72, 0.76, 0.84, 1)
            self.border = Line(rounded_rectangle=(0, 0, self.width, self.height, 10), width=1.4)

    def _update_rect(self, instance, value):
        if hasattr(self, 'rect'):
            self.rect.pos = (0, 0)
            self.rect.size = instance.size
        if hasattr(self, 'border'):
            self.border.rounded_rectangle = (0, 0, instance.width, instance.height, 10)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            local_x, local_y = self.to_local(*touch.pos)
            self.has_signature = True
            self._current_stroke = [(local_x, local_y)]
            self.strokes.append(self._current_stroke)
            with self.canvas:
                Color(0.03, 0.05, 0.10, 1)
                touch.ud['line'] = Line(points=(local_x, local_y), width=3.0)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if 'line' in touch.ud and self.collide_point(*touch.pos):
            local_x, local_y = self.to_local(*touch.pos)
            touch.ud['line'].points += [local_x, local_y]
            if self._current_stroke is not None:
                self._current_stroke.append((local_x, local_y))
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if 'line' in touch.ud:
            self._current_stroke = None
            return True
        return super().on_touch_up(touch)

    def clear_pad(self):
        self.has_signature = False
        self.strokes = []
        self._current_stroke = None
        self.canvas.clear()
        self._draw_background()

    def draw_to_pil(self, draw, box_x, box_y, box_w, box_h):
        if not self.strokes or self.width <= 1 or self.height <= 1:
            return
        scale = min(box_w / float(self.width), box_h / float(self.height))
        scaled_w = self.width * scale
        scaled_h = self.height * scale
        off_x = box_x + (box_w - scaled_w) / 2.0
        off_y = box_y + (box_h - scaled_h) / 2.0
        for stroke in self.strokes:
            if not stroke:
                continue
            pts = [
                (off_x + kx * scale, off_y + (self.height - ky) * scale)
                for kx, ky in stroke
            ]
            if len(pts) == 1:
                x, y = pts[0]
                draw.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(8, 12, 25))
            else:
                draw.line(pts, fill=(8, 12, 25), width=4, joint="curve")


class SlipAppLayout(BoxLayout):
    def __init__(self, data_dir=".", **kwargs):
        super().__init__(orientation='vertical', padding=16, spacing=12, **kwargs)
        self.data_dir = data_dir or "."
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.backup_dir, exist_ok=True)
        self._cleanup_temp_files()

        if platform == 'android':
            self.request_android_permissions()

        self.customers = self.load_customers()
        self.fuel_prices = self.load_fuel_prices()
        self.is_loading_price = False
        self.final_qty = 0.0
        self.total_amount = 0

        # 0. 상단 헤더 타이틀 바
        header = CardBox(bg_color=(0.10, 0.20, 0.38, 1), size_hint_y=0.075, padding=[16, 8], spacing=10)
        title_lbl = Label(
            text="모바일 유류 거래명세표",
            font_size="20sp",
            bold=True,
            color=(1, 1, 1, 1),
            halign="left",
            valign="middle",
            size_hint_x=0.68
        )
        title_lbl.bind(size=title_lbl.setter('text_size'))
        header.add_widget(title_lbl)

        manage_btn = RoundedButton(
            text="데이터 관리",
            size_hint_x=0.32,
            bg_color=(0.20, 0.34, 0.56, 1),
            border_color=(0.45, 0.60, 0.82, 0.8),
            radius=9,
            color=(1, 1, 1, 1),
            font_size="14sp",
            bold=True
        )
        manage_btn.bind(on_press=self.open_data_manager_popup)
        header.add_widget(manage_btn)
        self.add_widget(header)

        # 1. 거래처 및 품목 입력 카드
        form_card = CardBox(orientation='vertical', padding=14, spacing=8, size_hint_y=0.46)
        form_grid = GridLayout(cols=2, spacing=[10, 8])

        def make_label(text):
            lbl = Label(
                text=text,
                size_hint_x=0.28,
                color=(0.06, 0.09, 0.14, 1),
                font_size="16sp",
                bold=True,
                halign="left",
                valign="middle"
            )
            lbl.bind(size=lbl.setter('text_size'))
            return lbl

        form_grid.add_widget(make_label("회사명"))
        company_box = BoxLayout(spacing=6)
        self.company_spinner = Spinner(
            text="거래처 선택",
            values=list(self.customers.keys()),
            size_hint_x=0.72,
            background_normal="",
            background_color=(0.16, 0.30, 0.52, 1),
            color=(1, 1, 1, 1),
            font_size="16sp",
            bold=True
        )
        self.company_spinner.bind(text=self.on_company_select)

        add_comp_btn = RoundedButton(
            text="+ 추가",
            size_hint_x=0.28,
            bg_color=(0.10, 0.48, 0.38, 1),
            radius=8,
            color=(1, 1, 1, 1),
            font_size="15sp",
            bold=True
        )
        add_comp_btn.bind(on_press=self.open_add_company_popup)

        company_box.add_widget(self.company_spinner)
        company_box.add_widget(add_comp_btn)
        form_grid.add_widget(company_box)

        form_grid.add_widget(make_label("차량번호"))
        self.vehicle_box = VehicleComboBox()
        form_grid.add_widget(self.vehicle_box)

        form_grid.add_widget(make_label("연락처"))
        self.phone_input = StyledInput(hint_text="010-0000-0000", multiline=False, font_size="17sp")
        form_grid.add_widget(self.phone_input)

        form_grid.add_widget(make_label("유종"))
        self.fuel_spinner = Spinner(
            text="경유",
            values=("경유", "등유"),
            background_normal="",
            background_color=(0.20, 0.24, 0.32, 1),
            color=(1, 1, 1, 1),
            font_size="17sp",
            bold=True
        )
        self.fuel_spinner.bind(text=self.on_fuel_change)
        form_grid.add_widget(self.fuel_spinner)

        form_grid.add_widget(make_label("단가 (원)"))
        initial_price = self.fuel_prices.get("경유", "")
        self.price_input = StyledInput(
            text=str(initial_price) if initial_price != "" else "",
            hint_text="예: 1650",
            multiline=False,
            input_filter="int",
            font_size="17sp"
        )
        self.price_input.bind(text=self.on_price_change)
        form_grid.add_widget(self.price_input)

        form_grid.add_widget(make_label("수량 (L)"))
        self.qty_input = StyledInput(hint_text="예: 200.8", multiline=False, input_filter="float", font_size="17sp")
        self.qty_input.bind(text=self.calculate_total)
        form_grid.add_widget(self.qty_input)

        form_card.add_widget(form_grid)
        self.add_widget(form_card)

        # 2. 절사 체크박스 & 실시간 합계 금액 강조 카드
        calc_card = CardBox(orientation='vertical', bg_color=(0.90, 0.93, 0.98, 1), padding=[12, 8], spacing=6, size_hint_y=0.15)
        opt_box = BoxLayout(spacing=4, size_hint_y=0.45)

        qty_chk_wrap = BoxLayout(spacing=0, size_hint_x=0.36)
        self.chk_qty_trunc = CheckBox(size_hint_x=0.26, color=(0.10, 0.20, 0.38, 1))
        self.chk_qty_trunc.bind(active=self.calculate_total)
        qty_chk_btn = Button(
            text="1L 이하 절사",
            size_hint_x=0.74,
            background_color=(0, 0, 0, 0),
            color=(0.06, 0.09, 0.14, 1),
            font_size="14sp",
            bold=True,
            halign="left"
        )
        qty_chk_btn.bind(on_press=lambda x: setattr(self.chk_qty_trunc, 'active', not self.chk_qty_trunc.active))
        qty_chk_wrap.add_widget(self.chk_qty_trunc)
        qty_chk_wrap.add_widget(qty_chk_btn)

        amt100_chk_wrap = BoxLayout(spacing=0, size_hint_x=0.32)
        self.chk_amt_trunc = CheckBox(size_hint_x=0.28, color=(0.10, 0.20, 0.38, 1))
        self.chk_amt_trunc.bind(active=self.calculate_total)
        amt100_chk_btn = Button(
            text="백원 절사",
            size_hint_x=0.72,
            background_color=(0, 0, 0, 0),
            color=(0.06, 0.09, 0.14, 1),
            font_size="14sp",
            bold=True,
            halign="left"
        )
        amt100_chk_btn.bind(on_press=lambda x: setattr(self.chk_amt_trunc, 'active', not self.chk_amt_trunc.active))
        amt100_chk_wrap.add_widget(self.chk_amt_trunc)
        amt100_chk_wrap.add_widget(amt100_chk_btn)

        amt1000_chk_wrap = BoxLayout(spacing=0, size_hint_x=0.32)
        self.chk_amt_1000_trunc = CheckBox(size_hint_x=0.28, color=(0.10, 0.20, 0.38, 1))
        self.chk_amt_1000_trunc.bind(active=self.calculate_total)
        amt1000_chk_btn = Button(
            text="천원 절사",
            size_hint_x=0.72,
            background_color=(0, 0, 0, 0),
            color=(0.06, 0.09, 0.14, 1),
            font_size="14sp",
            bold=True,
            halign="left"
        )
        amt1000_chk_btn.bind(on_press=lambda x: setattr(self.chk_amt_1000_trunc, 'active', not self.chk_amt_1000_trunc.active))
        amt1000_chk_wrap.add_widget(self.chk_amt_1000_trunc)
        amt1000_chk_wrap.add_widget(amt1000_chk_btn)

        opt_box.add_widget(qty_chk_wrap)
        opt_box.add_widget(amt100_chk_wrap)
        opt_box.add_widget(amt1000_chk_wrap)
        calc_card.add_widget(opt_box)

        total_row = BoxLayout(size_hint_y=0.55)
        total_title = Label(
            text="합계 금액",
            size_hint_x=0.23,
            color=(0.06, 0.09, 0.14, 1),
            font_size="16sp",
            bold=True,
            halign="left"
        )
        total_title.bind(size=total_title.setter('text_size'))

        self.total_label = Label(
            text="[b][color=#155DFC][ 경유 0L ][/color] [color=#0A0E17]0 원[/color][/b]",
            markup=True,
            size_hint_x=0.77,
            font_size="21sp",
            bold=True,
            color=(0.04, 0.06, 0.10, 1),
            halign="right"
        )
        self.total_label.bind(size=self.total_label.setter('text_size'))

        total_row.add_widget(total_title)
        total_row.add_widget(self.total_label)
        calc_card.add_widget(total_row)
        self.add_widget(calc_card)

        # 3. 서명 카드 영역
        sig_card = CardBox(orientation='vertical', padding=12, spacing=6, size_hint_y=0.22)
        sig_header = Label(
            text="인수자 서명 (아래 칸에 서명해 주세요)",
            size_hint_y=0.22,
            color=(0.06, 0.09, 0.14, 1),
            font_size="15sp",
            bold=True,
            halign="left"
        )
        sig_header.bind(size=sig_header.setter('text_size'))
        sig_card.add_widget(sig_header)

        self.sig_pad = SignaturePad(size_hint_y=0.78)
        sig_card.add_widget(self.sig_pad)
        self.add_widget(sig_card)

        # 4. 하단 실행 버튼
        btn_layout = BoxLayout(size_hint_y=0.085, spacing=10)
        clear_btn = RoundedButton(
            text="서명 지우기",
            size_hint_x=0.35,
            bg_color=(0.42, 0.46, 0.54, 1),
            radius=12,
            color=(1, 1, 1, 1),
            font_size="17sp",
            bold=True
        )
        clear_btn.bind(on_press=lambda x: self.sig_pad.clear_pad())

        submit_btn = RoundedButton(
            text="전표 생성 및 문자전송",
            size_hint_x=0.65,
            bg_color=(0.10, 0.20, 0.38, 1),
            radius=12,
            color=(1, 1, 1, 1),
            font_size="18sp",
            bold=True
        )
        submit_btn.bind(on_press=self.create_slip_and_send)

        btn_layout.add_widget(clear_btn)
        btn_layout.add_widget(submit_btn)
        self.add_widget(btn_layout)

        self.calculate_total()

    @property
    def customers_path(self):
        return os.path.join(self.data_dir, CUSTOMERS_FILENAME)

    @property
    def fuel_prices_path(self):
        return os.path.join(self.data_dir, FUEL_PRICES_FILENAME)

    @property
    def backup_dir(self):
        return os.path.join(self.data_dir, BACKUP_DIRNAME)

    def _cleanup_temp_files(self):
        temp_sig = os.path.join(self.data_dir, "temp_sig.png")
        if os.path.exists(temp_sig):
            try:
                os.remove(temp_sig)
            except OSError:
                pass

    def _cleanup_old_slips(self, keep_count=MAX_SLIP_IMAGES):
        try:
            slips = sorted(
                [
                    os.path.join(self.data_dir, f)
                    for f in os.listdir(self.data_dir)
                    if f.startswith("slip_") and f.endswith(".png")
                ],
                key=lambda p: os.path.getmtime(p)
            )
            while len(slips) > keep_count:
                oldest = slips.pop(0)
                try:
                    os.remove(oldest)
                except OSError:
                    pass
        except Exception as e:
            print(f"전표 이미지 정리 스킵: {e}")

    def _safe_int(self, raw_val, default=0):
        if raw_val is None:
            return default
        s = str(raw_val).strip().replace(",", "")
        if not s or s in ("-", "+"):
            return default
        try:
            val = int(s)
            if abs(val) > 10**12:
                return default
            return val
        except (ValueError, OverflowError):
            try:
                fval = float(s)
                if not math.isfinite(fval) or abs(fval) > 10**12:
                    return default
                return int(round(fval))
            except (ValueError, OverflowError):
                return default

    def _safe_float(self, raw_val, default=0.0):
        if raw_val is None:
            return default
        s = str(raw_val).strip().replace(",", "")
        if not s or s in ("-", "+", ".", "-.", "+."):
            return default
        try:
            val = float(s)
            if not math.isfinite(val) or abs(val) > 10**12:
                return default
            return val
        except (ValueError, OverflowError):
            return default

    def _fit_text(self, draw, text, font, max_width):
        s = str(text or "")
        if not s:
            return s
        bbox = draw.textbbox((0, 0), s, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return s
        ellipsis = "…"
        while len(s) > 1:
            s = s[:-1]
            candidate = s + ellipsis
            c_bbox = draw.textbbox((0, 0), candidate, font=font)
            if (c_bbox[2] - c_bbox[0]) <= max_width:
                return candidate
        return ellipsis

    def show_info_popup(self, title, message):
        msg_str = str(message)
        line_cnt = max(1, msg_str.count("\n") + 1)
        popup_height = min(0.72, max(0.46, 0.28 + line_cnt * 0.045))

        box = BoxLayout(orientation='vertical', padding=14, spacing=10)
        lbl = Label(
            text=msg_str,
            font_size="14sp",
            color=(0.06, 0.09, 0.14, 1),
            halign="left",
            valign="middle"
        )
        lbl.bind(size=lbl.setter('text_size'))
        btn = RoundedButton(
            text="확인",
            size_hint_y=None,
            height="50dp",
            bg_color=(0.10, 0.20, 0.38, 1),
            radius=10,
            color=(1, 1, 1, 1),
            font_size="16sp",
            bold=True
        )
        card = CardBox(orientation='vertical', bg_color=(1, 1, 1, 1), padding=14)
        card.add_widget(lbl)
        box.add_widget(card)
        box.add_widget(btn)

        popup = Popup(
            title=str(title),
            title_size="18sp",
            content=box,
            size_hint=(0.92, popup_height),
            background_color=(0.12, 0.18, 0.30, 0.98)
        )
        btn.bind(on_press=popup.dismiss)
        popup.open()

    # =========================================================
    # 백업 로직: 최대 3개 유지 + 가장 오래된 항목 덮어쓰기
    # =========================================================
    def _get_backup_entries_sorted(self):
        os.makedirs(self.backup_dir, exist_ok=True)
        entries = []

        for fname in os.listdir(self.backup_dir):
            if not fname.endswith(".json") or fname.endswith(".tmp"):
                continue
            fpath = os.path.join(self.backup_dir, fname)
            if not os.path.isfile(fpath):
                continue

            try:
                mtime = os.path.getmtime(fpath)
            except OSError:
                mtime = 0.0

            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("Invalid backup structure")

                created_at = str(data.get("created_at") or "").strip()
                parsed_ts = None
                if created_at:
                    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
                        try:
                            parsed_ts = datetime.strptime(created_at, fmt).timestamp()
                            break
                        except ValueError:
                            pass

                sort_key = min(mtime, parsed_ts) if (mtime > 0 and parsed_ts is not None) else (mtime or parsed_ts or 0.0)
                entries.append({
                    "path": fpath,
                    "created_at": created_at or fname,
                    "sort_key": sort_key,
                    "data": data,
                    "corrupted": False
                })
            except Exception:
                entries.append({
                    "path": fpath,
                    "created_at": fname,
                    "sort_key": mtime,
                    "data": {},
                    "corrupted": True
                })

        entries.sort(key=lambda item: item["sort_key"])
        return entries

    def _pick_target_backup_path(self, entries):
        """
        1) MAX_BACKUPS(3)보다 적으면 빈 슬롯(1~3)을 선택
        2) MAX_BACKUPS(3) 이상이면 초과분을 가장 오래된 것부터 먼저 삭제해 3개만 남긴 뒤,
           남은 3개 중 가장 오래된 파일 경로를 반환해 덮어쓴다.
        """
        os.makedirs(self.backup_dir, exist_ok=True)
        working = list(entries)

        if len(working) > MAX_BACKUPS:
            excess_count = len(working) - MAX_BACKUPS
            to_delete = working[:excess_count]
            for item in to_delete:
                try:
                    os.remove(item["path"])
                except OSError:
                    pass
            working = working[excess_count:]

        existing_paths = {e["path"] for e in working}
        if len(working) < MAX_BACKUPS:
            for idx in range(1, MAX_BACKUPS + 1):
                candidate = os.path.join(self.backup_dir, f"fuel_slip_backup_{idx}.json")
                if candidate not in existing_paths:
                    return candidate

        return working[0]["path"]

    def open_data_manager_popup(self, instance):
        entries_oldest_first = self._get_backup_entries_sorted()
        display_entries = list(reversed(entries_oldest_first[-MAX_BACKUPS:]))

        root = BoxLayout(orientation='vertical', padding=14, spacing=12)

        top_card = CardBox(orientation='vertical', bg_color=(1, 1, 1, 1), padding=14, spacing=10, size_hint_y=0.28)
        summary_lbl = Label(
            text=(
                f"[b]현재 데이터 상태[/b] (백업 최대 {MAX_BACKUPS}개 · 오래된 순 덮어쓰기)\n"
                f"등록 거래처 : {len(self.customers)}곳  |  "
                f"경유 {self.fuel_prices.get('경유') or '-'}원 / 등유 {self.fuel_prices.get('등유') or '-'}원"
            ),
            markup=True,
            font_size="14sp",
            color=(0.08, 0.12, 0.20, 1),
            halign="left",
            valign="middle",
            size_hint_y=0.52
        )
        summary_lbl.bind(size=summary_lbl.setter('text_size'))

        backup_now_btn = RoundedButton(
            text="지금 데이터 백업하기",
            size_hint_y=0.48,
            bg_color=(0.10, 0.48, 0.38, 1),
            radius=10,
            color=(1, 1, 1, 1),
            font_size="16sp",
            bold=True
        )
        top_card.add_widget(summary_lbl)
        top_card.add_widget(backup_now_btn)
        root.add_widget(top_card)

        list_card = CardBox(orientation='vertical', bg_color=(1, 1, 1, 1), padding=12, spacing=8, size_hint_y=0.60)
        list_title = Label(
            text=f"저장된 백업 내역 ({len(display_entries)}/{MAX_BACKUPS}건)",
            size_hint_y=0.12,
            font_size="15sp",
            bold=True,
            color=(0.10, 0.20, 0.38, 1),
            halign="left",
            valign="middle"
        )
        list_title.bind(size=list_title.setter('text_size'))
        list_card.add_widget(list_title)

        scroll = ScrollView(size_hint_y=0.88)
        list_box = BoxLayout(orientation='vertical', spacing=8, size_hint_y=None)
        list_box.bind(minimum_height=list_box.setter('height'))

        popup = Popup(
            title="데이터 백업 및 복원",
            title_size="19sp",
            content=root,
            size_hint=(0.92, 0.74),
            background_color=(0.12, 0.18, 0.30, 0.98)
        )

        def on_backup_click(_):
            popup.dismiss()
            self.create_backup(None)

        backup_now_btn.bind(on_press=on_backup_click)

        if not display_entries:
            empty_lbl = Label(
                text="저장된 백업 파일이 없습니다.\n위 버튼을 눌러 첫 백업을 생성해 주세요.",
                size_hint_y=None,
                height="140dp",
                color=(0.42, 0.46, 0.54, 1),
                font_size="15sp",
                halign="center",
                valign="middle"
            )
            empty_lbl.bind(size=empty_lbl.setter('text_size'))
            list_box.add_widget(empty_lbl)
        else:
            for item in display_entries:
                fpath = item["path"]
                display_text = self._format_backup_entry(item)

                row_card = CardBox(
                    orientation='horizontal',
                    bg_color=(0.94, 0.96, 0.99, 1),
                    radius=10,
                    padding=[12, 6],
                    spacing=8,
                    size_hint_y=None,
                    height="68dp"
                )
                info_lbl = Label(
                    text=display_text,
                    markup=True,
                    size_hint_x=0.72,
                    color=(0.08, 0.12, 0.20, 1),
                    font_size="14sp",
                    halign="left",
                    valign="middle"
                )
                info_lbl.bind(size=info_lbl.setter('text_size'))

                restore_btn = RoundedButton(
                    text="복원",
                    size_hint_x=0.28,
                    bg_color=(0.18, 0.34, 0.58, 1),
                    radius=8,
                    color=(1, 1, 1, 1),
                    font_size="14sp",
                    bold=True
                )
                restore_btn.bind(on_press=lambda _, path=fpath, p=popup: self._apply_backup(path, p))

                row_card.add_widget(info_lbl)
                row_card.add_widget(restore_btn)
                list_box.add_widget(row_card)

        scroll.add_widget(list_box)
        list_card.add_widget(scroll)
        root.add_widget(list_card)

        close_btn = RoundedButton(
            text="닫기",
            size_hint_y=0.11,
            bg_color=(0.42, 0.46, 0.54, 1),
            radius=10,
            color=(1, 1, 1, 1),
            font_size="16sp",
            bold=True
        )
        close_btn.bind(on_press=popup.dismiss)
        root.add_widget(close_btn)
        popup.open()

    def _format_backup_entry(self, entry):
        slot_name = os.path.basename(entry.get("path", ""))
        if entry.get("corrupted"):
            return f"[b][color=#B91C1C]손상된 백업 파일[/color][/b] [color=#6B7280]({slot_name})[/color]\n[color=#4B5563]복원 시 덮어쓰기 권장[/color]"
        data = entry.get("data") or {}
        created_at = entry.get("created_at") or slot_name
        comp_cnt = len(data.get("customers", {})) if isinstance(data.get("customers"), dict) else 0
        return f"[b]{created_at}[/b] [color=#6B7280]({slot_name})[/color]\n[color=#4B5563]거래처 {comp_cnt}곳 저장됨[/color]"

    def _sync_android_external_backups(self, internal_entries_oldest_first):
        if platform != 'android':
            return [], False
        saved_ext_paths = []
        try:
            from android.storage import primary_external_storage_path
            ext_download = os.path.join(primary_external_storage_path(), "Download", "FuelSlipBackup")
            os.makedirs(ext_download, exist_ok=True)

            active_entries = internal_entries_oldest_first[-MAX_BACKUPS:]
            active_names = {os.path.basename(e["path"]) for e in active_entries}

            for fname in os.listdir(ext_download):
                if fname.endswith(".json") and fname not in active_names:
                    try:
                        os.remove(os.path.join(ext_download, fname))
                    except OSError:
                        pass

            for entry in active_entries:
                src = entry["path"]
                dst = os.path.join(ext_download, os.path.basename(src))
                if os.path.exists(src):
                    shutil.copy2(src, dst)
                    saved_ext_paths.append(dst)
            return saved_ext_paths, True
        except Exception as e:
            print(f"외부 백업 동기화 스킵: {e}")
            return [], False

    def create_backup(self, instance):
        try:
            self.persist_fuel_prices()
            os.makedirs(self.backup_dir, exist_ok=True)
            entries = self._get_backup_entries_sorted()
            was_full = len(entries) >= MAX_BACKUPS
            target_path = self._pick_target_backup_path(entries)

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            payload = {
                "version": 1,
                "created_at": now_str,
                "customers": self._normalize_customers(self.customers),
                "fuel_prices": {
                    "경유": str(self.fuel_prices.get("경유", "")),
                    "등유": str(self.fuel_prices.get("등유", ""))
                }
            }

            temp_write_path = target_path + ".tmp"
            with open(temp_write_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(temp_write_path, target_path)

            updated_entries = self._get_backup_entries_sorted()
            ext_paths, ext_ok = self._sync_android_external_backups(updated_entries)

            mode_msg = (
                f"기존 백업 {MAX_BACKUPS}개가 가득 차 가장 오래된 백업({os.path.basename(target_path)})을 덮어썼습니다.\n"
                if was_full else
                f"백업이 저장되었습니다. (최대 {MAX_BACKUPS}개 유지)\n"
            )
            ext_note = ""
            if platform == 'android' and not ext_ok:
                ext_note = "\n※ 안드로이드 보안 정책으로 외부 다운로드 폴더 복사는 생략되었으나 앱 내부 백업은 정상 저장되었습니다."

            saved_paths = [target_path] + ext_paths
            self.show_info_popup(
                "백업 완료",
                mode_msg + f"저장 시각: {now_str}\n\n저장 위치:\n" + "\n".join(saved_paths) + ext_note
            )
        except Exception as e:
            self.show_info_popup("백업 실패", f"백업 중 오류가 발생했습니다:\n{e}")

    def _apply_backup(self, backup_path, popup):
        try:
            if not backup_path or not os.path.exists(backup_path):
                self.show_info_popup("복원 실패", "선택한 백업 파일을 찾을 수 없습니다.")
                return

            with open(backup_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            if not isinstance(data, dict):
                raise ValueError("백업 JSON 형식이 올바르지 않습니다.")

            restored_customers = data.get("customers", {})
            restored_prices = data.get("fuel_prices", {})
            if not isinstance(restored_customers, dict):
                restored_customers = {}
            if not isinstance(restored_prices, dict):
                restored_prices = {}

            self.customers = self._normalize_customers(restored_customers)
            self.fuel_prices = {
                "경유": str(restored_prices.get("경유", "")).strip(),
                "등유": str(restored_prices.get("등유", "")).strip()
            }

            self.save_customers(self.customers)
            self.save_fuel_prices(self.fuel_prices)

            self.company_spinner.values = list(self.customers.keys())
            self.company_spinner.text = "거래처 선택"
            self.vehicle_box.set_vehicles([], auto_select_first=False)
            self.phone_input.text = ""

            self.is_loading_price = True
            current_fuel = self.fuel_spinner.text if self.fuel_spinner.text in ("경유", "등유") else "경유"
            self.fuel_spinner.text = current_fuel
            self.price_input.text = self.fuel_prices.get(current_fuel, "")
            self.is_loading_price = False

            self.calculate_total()
            popup.dismiss()
            self.show_info_popup(
                "복원 완료",
                f"백업 데이터를 복원했습니다:\n{data.get('created_at', os.path.basename(backup_path))}"
            )
        except Exception as e:
            self.show_info_popup("복원 실패", f"백업 파일을 읽는 중 오류가 발생했습니다:\n{e}")

    # =========================================================
    # 안드로이드 11+(API 30+) 저장소 및 미디어 처리
    # =========================================================
    def _get_android_sdk_int(self):
        try:
            from jnius import autoclass
            BuildVersion = autoclass('android.os.Build$VERSION')
            return int(BuildVersion.SDK_INT)
        except Exception:
            return 30

    def request_android_permissions(self):
        if platform != 'android':
            return
        try:
            from android.permissions import request_permissions, Permission
            sdk_int = self._get_android_sdk_int()
            perms = []
            if sdk_int <= 29:
                perms.extend([
                    Permission.WRITE_EXTERNAL_STORAGE,
                    Permission.READ_EXTERNAL_STORAGE,
                ])
            if sdk_int >= 33 and hasattr(Permission, "READ_MEDIA_IMAGES"):
                perms.append(Permission.READ_MEDIA_IMAGES)
            if perms:
                request_permissions(perms)
        except Exception as e:
            print(f"권한 요청 스킵: {e}")

    def _insert_image_to_mediastore_android(self, image_path):
        from jnius import autoclass
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        ContentValues = autoclass('android.content.ContentValues')
        MediaStoreImages = autoclass('android.provider.MediaStore$Images$Media')
        BuildVersion = autoclass('android.os.Build$VERSION')
        JavaString = autoclass('java.lang.String')
        JavaInteger = autoclass('java.lang.Integer')

        current_activity = PythonActivity.mActivity
        resolver = current_activity.getContentResolver()
        abs_path = os.path.abspath(image_path)
        filename = os.path.basename(abs_path)
        title = os.path.splitext(filename)[0]

        values = ContentValues()
        values.put("title", JavaString(title))
        values.put("_display_name", JavaString(filename))
        values.put("mime_type", JavaString("image/png"))

        sdk_int = int(BuildVersion.SDK_INT)
        if sdk_int >= 29:
            values.put("relative_path", JavaString("Pictures/FuelSlips"))
            values.put("is_pending", JavaInteger(1))

        insert_uri = resolver.insert(MediaStoreImages.EXTERNAL_CONTENT_URI, values)
        if insert_uri is None:
            uri_str = MediaStoreImages.insertImage(resolver, abs_path, title, "유류 거래명세표")
            if uri_str:
                Uri = autoclass('android.net.Uri')
                return Uri.parse(uri_str)
            return None

        out_stream = resolver.openOutputStream(insert_uri)
        if out_stream is None:
            return None

        try:
            with open(abs_path, "rb") as f:
                while True:
                    chunk = f.read(8192)
                    if not chunk:
                        break
                    out_stream.write(bytearray(chunk))
            out_stream.flush()
        finally:
            try:
                out_stream.close()
            except Exception:
                pass

        if sdk_int >= 29:
            done_values = ContentValues()
            done_values.put("is_pending", JavaInteger(0))
            resolver.update(insert_uri, done_values, None, None)

        return insert_uri

    # =========================================================
    # 데이터 로드/저장 및 계산 방어 로직 (유가 저장: 종료 시 1회)
    # =========================================================
    def load_fuel_prices(self):
        default_prices = {"경유": "", "등유": ""}
        if os.path.exists(self.fuel_prices_path):
            try:
                with open(self.fuel_prices_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return {
                            "경유": str(data.get("경유", "")).strip(),
                            "등유": str(data.get("등유", "")).strip()
                        }
            except Exception as e:
                print(f"유가 파일 로드 실패, 기본값 사용: {e}")
        self.save_fuel_prices(default_prices)
        return default_prices

    def save_fuel_prices(self, data):
        clean_data = {
            "경유": str((data or {}).get("경유", "")).strip(),
            "등유": str((data or {}).get("등유", "")).strip()
        }
        tmp_path = self.fuel_prices_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(clean_data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.fuel_prices_path)

    def persist_fuel_prices(self):
        """현재 입력창/메모리 유가 값을 디스크에 1회 저장"""
        try:
            current_fuel = self.fuel_spinner.text if self.fuel_spinner.text in ("경유", "등유") else "경유"
            clean_price = "".join(ch for ch in (self.price_input.text or "").strip() if ch.isdigit())
            self.fuel_prices[current_fuel] = clean_price
            self.save_fuel_prices(self.fuel_prices)
        except Exception as e:
            print(f"유가 저장 스킵: {e}")

    def on_fuel_change(self, spinner, selected_fuel):
        fuel = selected_fuel if selected_fuel in ("경유", "등유") else "경유"
        self.is_loading_price = True
        saved_price = self.fuel_prices.get(fuel, "")
        self.price_input.text = str(saved_price) if saved_price != "" else ""
        self.is_loading_price = False
        self.calculate_total()

    def on_price_change(self, instance, value):
        if not self.is_loading_price:
            current_fuel = self.fuel_spinner.text if self.fuel_spinner.text in ("경유", "등유") else "경유"
            clean_price = "".join(ch for ch in (value or "").strip() if ch.isdigit())
            self.fuel_prices[current_fuel] = clean_price
        self.calculate_total()

    def _format_total_label(self, fuel, qty_disp, total_amount):
        fuel_color = "#155DFC" if fuel == "경유" else "#374151"
        safe_amt = self._safe_int(total_amount, 0)
        return (
            f"[b][color={fuel_color}][ {fuel} {qty_disp}L ][/color] "
            f"[color=#0A0E17]{safe_amt:,} 원[/color][/b]"
        )

    def _format_qty_display(self, qty_val):
        q = self._safe_float(qty_val, 0.0)
        if q < 0:
            q = 0.0
        if q.is_integer():
            return f"{int(q):,}"
        formatted = f"{q:,.3f}".rstrip("0").rstrip(".")
        return formatted if formatted else "0"

    def calculate_total(self, *args):
        fuel = self.fuel_spinner.text if self.fuel_spinner.text in ("경유", "등유") else "경유"
        price_str = (self.price_input.text or "").strip()
        qty_str = (self.qty_input.text or "").strip()

        raw_qty = self._safe_float(qty_str, 0.0)
        if raw_qty < 0:
            raw_qty = 0.0

        calc_qty = float(math.floor(raw_qty)) if self.chk_qty_trunc.active else raw_qty
        qty_disp = self._format_qty_display(calc_qty)

        if price_str and qty_str and raw_qty > 0:
            price = self._safe_int(price_str, 0)
            if price < 0:
                price = 0

            self.final_qty = calc_qty
            raw_product = price * calc_qty
            if not math.isfinite(raw_product) or abs(raw_product) > 10**12:
                raw_total = 0
            else:
                raw_total = int(round(raw_product))

            if self.chk_amt_1000_trunc.active:
                raw_total = (raw_total // 1000) * 1000
            elif self.chk_amt_trunc.active:
                raw_total = (raw_total // 100) * 100

            self.total_amount = max(0, raw_total)
            self.total_label.text = self._format_total_label(fuel, qty_disp, self.total_amount)
        else:
            self.final_qty = calc_qty
            self.total_amount = 0
            self.total_label.text = self._format_total_label(fuel, qty_disp, 0)

    def parse_vehicles(self, raw_vehicles):
        if isinstance(raw_vehicles, list):
            items = raw_vehicles
        elif isinstance(raw_vehicles, str):
            normalized = raw_vehicles.replace("/", ",").replace("\n", ",")
            items = normalized.split(",")
        else:
            items = []

        result = []
        for item in items:
            if item is None:
                continue
            v = str(item).strip()
            if v and v not in result:
                result.append(v)
        return result

    def _normalize_customers(self, data):
        converted = {}
        if not isinstance(data, dict):
            return converted
        for k, v in data.items():
            comp_name = str(k).strip() if k is not None else ""
            if not comp_name:
                continue
            if isinstance(v, str):
                converted[comp_name] = {"vehicles": [], "phone": v.strip()}
            elif isinstance(v, dict):
                vehicles = v.get("vehicles")
                if vehicles is None and v.get("vehicle"):
                    vehicles = self.parse_vehicles(v.get("vehicle"))
                converted[comp_name] = {
                    "vehicles": self.parse_vehicles(vehicles or []),
                    "phone": str(v.get("phone", "") or "").strip()
                }
        return converted

    def load_customers(self):
        if os.path.exists(self.customers_path):
            try:
                with open(self.customers_path, "r", encoding="utf-8") as f:
                    return self._normalize_customers(json.load(f))
            except Exception as e:
                print(f"거래처 파일 로드 실패, 빈 목록으로 시작: {e}")

        default_data = {}
        self.save_customers(default_data)
        return default_data

    def save_customers(self, data):
        clean_data = self._normalize_customers(data)
        tmp_path = self.customers_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(clean_data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.customers_path)

    def on_company_select(self, spinner, selected_company):
        info = self.customers.get(selected_company)
        if isinstance(info, dict):
            vehicles = self.parse_vehicles(info.get("vehicles", []))
            self.vehicle_box.set_vehicles(vehicles, auto_select_first=True)
            self.phone_input.text = str(info.get("phone", "") or "")

    def open_add_company_popup(self, instance):
        root_box = BoxLayout(orientation='vertical', padding=12, spacing=8)
        form_card = CardBox(orientation='vertical', bg_color=(1, 1, 1, 1), padding=12, spacing=6, size_hint_y=1)
        form_scroll = ScrollView(do_scroll_x=False, do_scroll_y=True, scroll_type=['bars', 'content'], bar_width="4dp")
        form_fields = BoxLayout(orientation='vertical', spacing=10, size_hint_y=None)
        form_fields.bind(minimum_height=form_fields.setter('height'))

        def create_field_row(label_text, hint_text):
            row = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None, height=dp(68))
            lbl = Label(
                text=label_text,
                size_hint_y=None,
                height=dp(24),
                color=(0.06, 0.09, 0.14, 1),
                font_size="16sp",
                bold=True,
                halign="left",
                valign="bottom"
            )
            lbl.bind(size=lbl.setter('text_size'))

            inp = StyledInput(
                hint_text=hint_text,
                multiline=False,
                size_hint_y=None,
                height=dp(40),
                font_size="17sp",
                padding=[12, 8, 12, 8]
            )
            row.add_widget(lbl)
            row.add_widget(inp)
            return row, inp

        row_comp, new_company_input = create_field_row("회사명 *", "예: (주)성실산업")
        row_vehicle, new_vehicle_input = create_field_row("차량번호 (여러 대는 쉼표로 구분)", "예: 80가1111, 80가2222")
        row_phone, new_phone_input = create_field_row("휴대폰 번호", "예: 01011112222")

        form_fields.add_widget(row_comp)
        form_fields.add_widget(row_vehicle)
        form_fields.add_widget(row_phone)
        form_scroll.add_widget(form_fields)
        form_card.add_widget(form_scroll)
        root_box.add_widget(form_card)

        popup_btns = BoxLayout(spacing=10, size_hint_y=None, height=dp(46))
        cancel_btn = RoundedButton(
            text="취소",
            size_hint_x=0.35,
            bg_color=(0.42, 0.46, 0.54, 1),
            radius=10,
            color=(1, 1, 1, 1),
            font_size="15sp",
            bold=True
        )
        save_btn = RoundedButton(
            text="거래처 등록하기",
            size_hint_x=0.65,
            bg_color=(0.10, 0.48, 0.38, 1),
            radius=10,
            color=(1, 1, 1, 1),
            font_size="15sp",
            bold=True
        )
        popup_btns.add_widget(cancel_btn)
        popup_btns.add_widget(save_btn)
        root_box.add_widget(popup_btns)

        popup = Popup(
            title="신규 거래처 등록",
            title_size="19sp",
            title_color=(1, 1, 1, 1),
            content=root_box,
            size_hint=(0.92, 0.66),
            pos_hint={'center_x': 0.5, 'center_y': 0.5},
            background_color=(0.12, 0.18, 0.30, 0.98),
            separator_color=(0.10, 0.48, 0.38, 1),
            separator_height=3
        )

        def _adjust_popup(*_):
            kb_h = float(getattr(Window, 'keyboard_height', 0) or 0)
            win_h = float(Window.height)
            if kb_h > 0:
                avail = max(dp(240), win_h - kb_h - dp(16))
                popup.size_hint = (0.92, None)
                popup.height = min(win_h * 0.66, avail)
                popup.pos_hint = {'center_x': 0.5, 'top': 0.98}
            else:
                popup.size_hint = (0.92, 0.66)
                popup.pos_hint = {'center_x': 0.5, 'center_y': 0.5}

        Window.bind(keyboard_height=_adjust_popup, size=_adjust_popup)
        popup.bind(on_dismiss=lambda *_: Window.unbind(keyboard_height=_adjust_popup, size=_adjust_popup))
        Clock.schedule_once(_adjust_popup, 0)

        def save_new_company(btn):
            comp = (new_company_input.text or "").strip()
            vehicles = self.parse_vehicles(new_vehicle_input.text)
            phone = (new_phone_input.text or "").strip()

            if comp:
                is_update = comp in self.customers
                existing_info = self.customers.get(comp, {})
                existing_vehicles = existing_info.get("vehicles", []) if isinstance(existing_info, dict) else []
                merged_vehicles = self.parse_vehicles(existing_vehicles + vehicles)
                existing_phone = existing_info.get("phone", "") if isinstance(existing_info, dict) else ""
                final_phone = phone if phone else existing_phone

                self.customers[comp] = {
                    "vehicles": merged_vehicles,
                    "phone": final_phone
                }
                self.save_customers(self.customers)
                self.company_spinner.values = list(self.customers.keys())
                self.company_spinner.text = comp
                self.vehicle_box.set_vehicles(merged_vehicles, auto_select_first=True)
                self.phone_input.text = final_phone
                popup.dismiss()

                vehicle_summary = ", ".join(merged_vehicles) if merged_vehicles else "없음"
                if is_update:
                    self.show_info_popup(
                        "거래처 수정 완료",
                        f"[{comp}] 정보가 수정되었습니다.\n\n등록 차량: {vehicle_summary}\n연락처: {final_phone or '미입력'}"
                    )
                else:
                    self.show_info_popup(
                        "거래처 등록 완료",
                        f"[{comp}] 거래처가 신규 등록되었습니다.\n\n등록 차량: {vehicle_summary}\n연락처: {final_phone or '미입력'}"
                    )
            else:
                new_company_input.hint_text = "회사명을 반드시 입력해 주세요!"
                new_company_input.hint_text_color = (0.85, 0.15, 0.15, 1)

        cancel_btn.bind(on_press=popup.dismiss)
        save_btn.bind(on_press=save_new_company)
        popup.open()

    def _resolve_font_path(self):
        candidates = (
            "NanumGothic.ttf",
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "NanumGothic.ttf"),
            os.path.join(self.data_dir, "NanumGothic.ttf"),
            "C:/Windows/Fonts/malgun.ttf",
            "/system/fonts/NotoSansCJK-Regular.ttc"
        )
        for candidate in candidates:
            if candidate and os.path.exists(candidate):
                return candidate
        return None

    def create_slip_and_send(self, instance):
        try:
            self.calculate_total()
            company = self.company_spinner.text if self.company_spinner.text not in ("", "거래처 선택") else "미선택"
            vehicle = self.vehicle_box.text or "미입력"
            fuel = self.fuel_spinner.text if self.fuel_spinner.text in ("경유", "등유") else "경유"
            price = max(0, self._safe_int(self.price_input.text, 0))
            qty = max(0.0, self._safe_float(self.final_qty, 0.0))
            total = max(0, self._safe_int(self.total_amount, 0))
            phone = "".join(ch for ch in (self.phone_input.text or "").strip() if ch.isdigit())
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

            qty_str = self._format_qty_display(qty)

            slip = Image.new("RGB", (600, 840), "white")
            draw = ImageDraw.Draw(slip)

            font_path = self._resolve_font_path()
            try:
                if font_path:
                    font_title = ImageFont.truetype(font_path, 38)
                    font_body = ImageFont.truetype(font_path, 26)
                    font_bold = ImageFont.truetype(font_path, 30)
                else:
                    raise OSError("Font file not found")
            except Exception:
                font_title = ImageFont.load_default()
                font_body = ImageFont.load_default()
                font_bold = ImageFont.load_default()

            draw.rectangle([20, 20, 580, 820], outline="black", width=3)
            draw.text((185, 40), "거 래 명 세 표", fill="black", font=font_title)
            draw.line([40, 100, 560, 100], fill="black", width=2)

            max_line_width = 505
            lines = [
                f"거래일시 : {now_str}",
                f"회 사 명 : {company}",
                f"차량번호 : {vehicle}",
                f"유    종 : {fuel}",
                f"단    가 : {price:,} 원",
                f"수    량 : {qty_str} L",
            ]

            y_pos = 123
            for line in lines:
                fitted = self._fit_text(draw, line, font_body, max_line_width)
                draw.text((50, y_pos), fitted, fill="black", font=font_body)
                y_pos += 50

            draw.rectangle([40, 430, 560, 495], fill=(242, 245, 250), outline="black", width=2)
            total_line = self._fit_text(draw, f"합계금액 : {total:,} 원", font_bold, 490)
            draw.text((55, 444), total_line, fill=(15, 50, 130), font=font_bold)
            draw.text((50, 520), "인 수 자 :           (서명)", fill="black", font=font_body)

            if self.sig_pad.has_signature:
                self.sig_pad.draw_to_pil(draw, 190, 565, 340, 190)

            ts_name = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            output_path = os.path.join(self.data_dir, f"slip_{ts_name}.png")
            slip.save(output_path)
            self._cleanup_old_slips(MAX_SLIP_IMAGES)

            vehicle_part = f" [{vehicle}]" if vehicle != "미입력" else ""
            msg_text = f"[{company}]{vehicle_part} {fuel} {qty_str}L ({total:,}원) 거래전표입니다."

            if platform == 'android':
                self.send_mms_android(phone, output_path, msg_text)
            else:
                self.show_pc_preview_popup(output_path, phone, msg_text)
        except Exception as e:
            self.show_info_popup("전표 생성 오류", f"전표 생성 중 오류가 발생했습니다:\n{e}")

    def _build_send_intent(self, phone_number, image_path, message_text, include_stream=True):
        from jnius import autoclass, cast
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        Intent = autoclass('android.content.Intent')

        current_activity = PythonActivity.mActivity
        intent = Intent(Intent.ACTION_SEND)
        intent.setType("image/png")

        if phone_number:
            intent.putExtra("address", phone_number)
        intent.putExtra("sms_body", message_text)
        intent.putExtra(Intent.EXTRA_TEXT, message_text)
        intent.putExtra(Intent.EXTRA_SUBJECT, "유류 거래명세표")

        if include_stream:
            content_uri = self._insert_image_to_mediastore_android(image_path)
            if content_uri is not None:
                ClipData = autoclass('android.content.ClipData')
                JavaString = autoclass('java.lang.String')
                intent.putExtra(Intent.EXTRA_STREAM, cast('android.os.Parcelable', content_uri))
                intent.setClipData(ClipData.newRawUri(JavaString(""), content_uri))
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            else:
                # Android 7+(API 24+) FileUriExposedException 방지를 위해 file:// 폴백 없이 텍스트 전송으로 전환
                intent.setType("text/plain")

        JavaString = autoclass('java.lang.String')
        chooser_title = cast('java.lang.CharSequence', JavaString("전표 문자 또는 앱 전송"))
        chooser = Intent.createChooser(intent, chooser_title)
        chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        return current_activity, chooser

    def send_mms_android(self, phone_number, image_path, message_text):
        try:
            current_activity, chooser_intent = self._build_send_intent(
                phone_number, image_path, message_text, include_stream=True
            )
            current_activity.startActivity(chooser_intent)
        except Exception as e:
            print(f"이미지 첨부 공유 실패, 텍스트 인텐트로 재시도: {e}")
            try:
                current_activity, text_intent = self._build_send_intent(
                    phone_number, image_path, message_text, include_stream=False
                )
                current_activity.startActivity(text_intent)
            except Exception as e2:
                self.show_info_popup("전송 오류", f"문자/공유 앱 호출 중 오류가 발생했습니다:\n{e2}")

    def show_pc_preview_popup(self, image_path, phone, msg_text):
        box = BoxLayout(orientation='vertical', padding=12, spacing=10)
        info_lbl = Label(
            text=f"[PC 테스트 모드 - 모바일에선 공유/문자앱 선택창이 열립니다]\n수신번호: {phone or '미입력'}\n문구: {msg_text}",
            size_hint_y=0.22,
            font_size="15sp",
            bold=True,
            halign="center"
        )
        preview_img = KivyImage(source=image_path, size_hint_y=0.66)
        close_btn = RoundedButton(
            text="확인 (닫기)",
            size_hint_y=0.12,
            bg_color=(0.10, 0.20, 0.38, 1),
            radius=10,
            font_size="17sp",
            bold=True
        )
        box.add_widget(info_lbl)
        box.add_widget(preview_img)
        box.add_widget(close_btn)

        popup = Popup(title="생성된 전표 미리보기", content=box, size_hint=(0.9, 0.85))
        close_btn.bind(on_press=popup.dismiss)
        popup.open()


class SlipScrollView(ScrollView):
    def __init__(self, sig_pad=None, **kwargs):
        super().__init__(**kwargs)
        self.sig_pad = sig_pad

    def on_touch_down(self, touch):
        if self.sig_pad is not None:
            sx, sy = self.sig_pad.to_widget(*touch.pos)
            if self.sig_pad.collide_point(sx, sy):
                touch.push()
                touch.x, touch.y = sx, sy
                res = self.sig_pad.on_touch_down(touch)
                touch.pop()
                return res
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if 'line' in touch.ud and self.sig_pad is not None:
            sx, sy = self.sig_pad.to_widget(*touch.pos)
            touch.push()
            touch.x, touch.y = sx, sy
            res = self.sig_pad.on_touch_move(touch)
            touch.pop()
            return res
        return super().on_touch_move(touch)


class FuelSlipApp(App):
    def build(self):
        base_dir = self.user_data_dir if platform == 'android' else os.path.dirname(os.path.abspath(__file__))
        self.root_layout = SlipAppLayout(data_dir=base_dir, size_hint_y=None)
        self._max_win_h = max(Window.height, 740)
        self.root_layout.height = self._max_win_h

        scroll = SlipScrollView(
            sig_pad=self.root_layout.sig_pad,
            size_hint=(1, None),
            do_scroll_x=False,
            do_scroll_y=True,
            scroll_type=['bars', 'content'],
            scroll_distance=10,
            bar_width="4dp"
        )
        scroll.add_widget(self.root_layout)

        def _is_descendant(w, ancestor):
            cur = w
            while cur is not None:
                if cur is ancestor:
                    return True
                cur = getattr(cur, 'parent', None)
            return False

        def _scroll_focused(_dt=0):
            for w in self.root_layout.walk(restrict=True):
                if isinstance(w, TextInput) and w.focus and _is_descendant(w, self.root_layout):
                    scroll.scroll_to(w, padding=dp(24))
                    break

        def _sync_layout(*_):
            kb_h = float(getattr(Window, 'keyboard_height', 0) or 0)
            win_h = float(Window.height)
            if win_h > self._max_win_h:
                self._max_win_h = win_h
            self.root_layout.height = self._max_win_h
            scroll.y = kb_h
            scroll.height = max(dp(220), win_h - kb_h)
            if kb_h > 0:
                Clock.schedule_once(_scroll_focused, 0.05)

        Window.bind(size=_sync_layout, keyboard_height=_sync_layout)
        _sync_layout()

        root_container = FloatLayout()
        root_container.add_widget(scroll)
        return root_container

    def on_pause(self):
        if hasattr(self, 'root_layout') and self.root_layout is not None:
            self.root_layout.persist_fuel_prices()
        return True

    def on_stop(self):
        if hasattr(self, 'root_layout') and self.root_layout is not None:
            self.root_layout.persist_fuel_prices()


if __name__ == '__main__':
    FuelSlipApp().run()
