from __future__ import annotations

import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageDraw
from tkcalendar import Calendar

from app.constants import (
    APP_NAME,
    APP_TITLE,
    BUNDLED_LOGO_PATH,
    DEFAULT_SHEET_NAME,
    LOGO_PATH,
    MANUAL_STATUSES,
    MASTER_CATEGORY_PIPELINE_STATUS,
    MASTER_CATEGORY_PRIORITY_STAGE,
    MASTER_CATEGORY_TASK_STATUS,
    PALETTE,
    PIPELINE_STATUSES,
    PRIORITY_STAGES,
    TASK_PRIORITIES,
)
from app.database import DatabaseManager
from app.services.core import (
    DashboardService,
    ExcelImportService,
    MasterDataService,
    OpportunityService,
    TaskService,
    UserService,
    ValidationError,
)


ctk.set_appearance_mode("light")


def join_meta(*parts: str) -> str:
    return " | ".join(part for part in parts if part)


def title_case_health(health: str) -> str:
    return health if health else "No Status"


def truncate_text(text: str | None, limit: int) -> str:
    clean = " ".join((text or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: max(0, limit - 3)].rstrip() + "..."


def format_opportunity_revenue(value: str | None) -> str:
    text = (value or "").strip()
    if not text:
        return "-"
    return text


def format_opportunity_date(value: str | None) -> str:
    text = (value or "").strip()
    if not text:
        return "-"
    try:
        return datetime.fromisoformat(text).strftime("%Y-%m-%d")
    except ValueError:
        return text


def bind_click(widget, callback):
    widget.bind("<Button-1>", callback)


def resolve_logo_path() -> Path | None:
    for candidate in (BUNDLED_LOGO_PATH, LOGO_PATH):
        if Path(candidate).exists():
            return Path(candidate)
    return None


class HoverTip:
    def __init__(self, widget, text: str):
        self.widget = widget
        self.text = text
        self.tip_window: tk.Toplevel | None = None
        widget.bind("<Enter>", self.show)
        widget.bind("<Leave>", self.hide)

    def show(self, _event=None):
        if self.tip_window or not self.text.strip():
            return
        root_x = self.widget.winfo_rootx()
        root_y = self.widget.winfo_rooty()
        height = self.widget.winfo_height()
        self.tip_window = tk.Toplevel(self.widget)
        self.tip_window.wm_overrideredirect(True)
        self.tip_window.configure(bg=PALETTE["ink_900"])
        self.tip_window.geometry(f"+{root_x + 12}+{root_y + height + 8}")
        label = tk.Label(
            self.tip_window,
            text=self.text,
            justify="left",
            bg=PALETTE["ink_900"],
            fg="white",
            padx=10,
            pady=6,
            wraplength=420,
        )
        label.pack()

    def hide(self, _event=None):
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None


class TaskMNGApp(ctk.CTk):
    def __init__(self, db: DatabaseManager | None = None):
        super().__init__()
        self.db = db or DatabaseManager()
        self.db.initialize()
        self.title(APP_TITLE)
        self.geometry("1500x920")
        self.minsize(1220, 800)
        self.configure(fg_color=PALETTE["surface_1"])

        self.dashboard_service = DashboardService(self.db)
        self.opportunity_service = OpportunityService(self.db)
        self.task_service = TaskService(self.db)
        self.user_service = UserService(self.db)
        self.import_service = ExcelImportService(self.db)
        self.master_data_service = MasterDataService(self.db)

        self.current_view: str | None = None
        self.views: dict[str, BaseView] = {}
        self.pending_view_refresh: dict[str, str] = {}
        self.toast_frame: ctk.CTkFrame | None = None
        self.toast_after_id: str | None = None
        self.sidebar_collapsed = False
        self.sidebar_width_expanded = 214
        self.sidebar_width_collapsed = 78
        self.sidebar_animation_after_id: str | None = None
        self.sidebar_target_width = self.sidebar_width_expanded
        self.nav_button_labels = {
            "dashboard": "Dashboard",
            "opportunities": "Opportunities",
            "board": "Task Board",
            "settings": "Settings",
        }
        self.window_icon = None
        self.brand_logo_large = None
        self.brand_logo_small = None
        self.nav_icons: dict[str, ctk.CTkImage] = {}

        self._load_brand_assets()
        self._build_shell()
        self.show_view("dashboard")

    def _load_brand_assets(self):
        logo_path = resolve_logo_path()
        if not logo_path:
            return
        self.window_icon = tk.PhotoImage(file=str(logo_path))
        self.iconphoto(False, self.window_icon)
        image = Image.open(logo_path)
        self.brand_logo_large = ctk.CTkImage(light_image=image, dark_image=image, size=(76, 76))
        self.brand_logo_small = ctk.CTkImage(light_image=image, dark_image=image, size=(34, 34))

    def _make_nav_icon(self, key: str) -> ctk.CTkImage:
        size = 22
        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        ink = (27, 33, 89, 255)
        accent = (92, 96, 232, 255)
        if key == "dashboard":
            for x, y in ((3, 3), (12, 3), (3, 12), (12, 12)):
                draw.rounded_rectangle((x, y, x + 7, y + 7), radius=2, outline=ink, width=2, fill=accent if x == 3 and y == 3 else None)
        elif key == "opportunities":
            draw.rounded_rectangle((4, 4, 17, 17), radius=4, outline=ink, width=2)
            draw.line((7, 8, 15, 8), fill=accent, width=2)
            draw.line((7, 12, 13, 12), fill=ink, width=2)
        elif key == "board":
            draw.rounded_rectangle((3, 4, 7, 18), radius=2, fill=accent)
            draw.rounded_rectangle((10, 7, 14, 18), radius=2, fill=ink)
            draw.rounded_rectangle((17, 5, 20, 15), radius=2, fill=accent)
        else:
            draw.ellipse((5, 5, 17, 17), outline=ink, width=2)
            draw.ellipse((9, 9, 13, 13), fill=accent)
            draw.line((11, 2, 11, 6), fill=ink, width=2)
            draw.line((11, 16, 11, 20), fill=ink, width=2)
            draw.line((2, 11, 6, 11), fill=ink, width=2)
            draw.line((16, 11, 20, 11), fill=ink, width=2)
        return ctk.CTkImage(light_image=image, dark_image=image, size=(size, size))

    def _prepare_nav_icons(self):
        self.nav_icons = {key: self._make_nav_icon(key) for key in self.nav_button_labels}

    def apply_window_icon(self, window):
        if self.window_icon is not None:
            window.iconphoto(False, self.window_icon)

    def _build_shell(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._prepare_nav_icons()

        self.sidebar = ctk.CTkFrame(self, width=self.sidebar_width_expanded, corner_radius=0, fg_color=PALETTE["surface_0"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        self.sidebar_top = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.sidebar_top.pack(fill="x", padx=16, pady=(14, 8))
        self.sidebar_top.grid_columnconfigure(0, weight=1)
        self.toggle_button = ctk.CTkButton(
            self.sidebar_top,
            text="<",
            width=34,
            height=34,
            corner_radius=17,
            fg_color=PALETTE["surface_2"],
            text_color=PALETTE["ink_900"],
            command=self.toggle_sidebar,
        )
        self.toggle_button.grid(row=0, column=1, sticky="e")

        self.brand = ctk.CTkFrame(self.sidebar, fg_color=PALETTE["primary_700"], corner_radius=24)
        self.brand.pack(fill="x", padx=14, pady=(0, 10))
        self.brand.grid_columnconfigure(1, weight=1)

        self.brand_logo = ctk.CTkLabel(self.brand, text="", image=self.brand_logo_large)
        self.brand_logo.grid(row=0, column=0, rowspan=2, padx=(16, 12), pady=16, sticky="w")
        self.brand_title = ctk.CTkLabel(
            self.brand,
            text=APP_NAME,
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="white",
        )
        self.brand_title.grid(row=0, column=1, sticky="sw", padx=(0, 16), pady=(16, 2))
        self.brand_subtitle = ctk.CTkLabel(
            self.brand,
            text="Local-first desktop workflow",
            font=ctk.CTkFont(size=12),
            text_color="#EEF0FF",
            justify="left",
        )
        self.brand_subtitle.grid(row=1, column=1, sticky="nw", padx=(0, 16), pady=(0, 16))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for key, label in self.nav_button_labels.items():
            button = ctk.CTkButton(
                self.sidebar,
                text=label,
                image=self.nav_icons[key],
                compound="left",
                anchor="w",
                height=46,
                corner_radius=18,
                fg_color="transparent",
                hover_color=PALETTE["surface_2"],
                text_color=PALETTE["ink_900"],
                font=ctk.CTkFont(size=14, weight="bold"),
                border_spacing=14,
                command=lambda name=key: self.show_view(name),
            )
            button.pack(fill="x", padx=12, pady=4)
            self.nav_buttons[key] = button

        self.footer = ctk.CTkLabel(
            self.sidebar,
            text="Theme: violet to lilac\nData: local SQLite",
            justify="left",
            text_color=PALETTE["ink_700"],
            font=ctk.CTkFont(size=11),
        )
        self.footer.pack(side="bottom", anchor="w", padx=14, pady=14)

        self.content = ctk.CTkFrame(self, fg_color=PALETTE["surface_1"], corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self.views["dashboard"] = DashboardView(self.content, self)
        self.views["opportunities"] = OpportunitiesView(self.content, self)
        self.views["board"] = BoardView(self.content, self)
        self.views["settings"] = SettingsView(self.content, self)

        for view in self.views.values():
            view.grid(row=0, column=0, sticky="nsew")

    def _apply_sidebar_state(self, collapsed: bool):
        self.sidebar_collapsed = collapsed
        self.sidebar_target_width = self.sidebar_width_collapsed if collapsed else self.sidebar_width_expanded
        self.toggle_button.configure(text=">" if collapsed else "<")
        self.brand_logo.configure(image=self.brand_logo_small if collapsed else self.brand_logo_large)
        self.brand_title.configure(text="" if collapsed else APP_NAME, font=ctk.CTkFont(size=22, weight="bold"))
        self.brand_subtitle.configure(text="" if collapsed else "Local-first desktop workflow")
        self.footer.configure(text="" if collapsed else "Theme: violet to lilac\nData: local SQLite")
        self.brand.grid_columnconfigure(1, weight=0 if collapsed else 1)
        for key, button in self.nav_buttons.items():
            button.configure(
                text="" if collapsed else self.nav_button_labels[key],
                anchor="center" if collapsed else "w",
                width=50 if collapsed else 0,
                border_spacing=0 if collapsed else 14,
            )
        self.sidebar_top.pack_configure(padx=12 if collapsed else 16)
        self.brand.pack_configure(padx=10 if collapsed else 14)
        self.footer.pack_configure(padx=10 if collapsed else 14)
        self.update_idletasks()

    def _animate_sidebar(self, target_width: int):
        if self.sidebar_animation_after_id:
            self.after_cancel(self.sidebar_animation_after_id)
            self.sidebar_animation_after_id = None
        current_width = int(float(self.sidebar.cget("width")))
        if current_width == target_width:
            self.sidebar.configure(width=target_width)
            return
        delta = target_width - current_width
        step = max(8, abs(delta) // 5)
        next_width = current_width + step if delta > 0 else current_width - step
        if (delta > 0 and next_width > target_width) or (delta < 0 and next_width < target_width):
            next_width = target_width
        self.sidebar.configure(width=next_width)
        self.update_idletasks()
        if next_width != target_width:
            self.sidebar_animation_after_id = self.after(12, lambda: self._animate_sidebar(target_width))
        else:
            self.sidebar_animation_after_id = None

    def toggle_sidebar(self):
        self._apply_sidebar_state(not self.sidebar_collapsed)
        self._animate_sidebar(self.sidebar_target_width)

    def schedule_view_refresh(self, name: str, delay_ms: int = 1):
        if name not in self.views:
            return
        if name in self.pending_view_refresh:
            self.after_cancel(self.pending_view_refresh[name])
        after_id = self.after(delay_ms, lambda view_name=name: self._run_view_refresh(view_name))
        self.pending_view_refresh[name] = after_id

    def _run_view_refresh(self, name: str):
        self.pending_view_refresh.pop(name, None)
        if name not in self.views:
            return
        view = self.views[name]
        view.refresh()
        view.mark_clean()

    def show_view(self, name: str):
        self.current_view = name
        self.views[name].tkraise()
        for key, button in self.nav_buttons.items():
            button.configure(
                fg_color=PALETTE["primary_500"] if key == name else "transparent",
                text_color="white" if key == name else PALETTE["ink_900"],
            )
        view = self.views[name]
        if view.needs_refresh():
            self.schedule_view_refresh(name)

    def refresh_views(self, *names: str):
        targets = names or tuple(self.views.keys())
        for name in targets:
            if name in self.views:
                self.views[name].mark_dirty()
                if name == self.current_view:
                    self.schedule_view_refresh(name)

    def show_toast(self, message: str, level: str = "info"):
        colors = {
            "info": (PALETTE["primary_700"], "white"),
            "success": (PALETTE["success"], "white"),
            "warning": (PALETTE["warning"], PALETTE["ink_900"]),
            "error": (PALETTE["danger"], "white"),
        }
        bg_color, text_color = colors.get(level, colors["info"])
        if self.toast_after_id:
            self.after_cancel(self.toast_after_id)
            self.toast_after_id = None
        if self.toast_frame:
            self.toast_frame.destroy()
            self.toast_frame = None

        self.toast_frame = ctk.CTkFrame(self.content, fg_color=bg_color, corner_radius=18)
        self.toast_frame.place(relx=1.0, x=-24, y=20, anchor="ne")
        ctk.CTkLabel(
            self.toast_frame,
            text=message,
            text_color=text_color,
            justify="left",
            wraplength=460,
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(padx=18, pady=12)

        def _hide():
            if self.toast_frame:
                self.toast_frame.destroy()
                self.toast_frame = None
            self.toast_after_id = None

        self.toast_after_id = self.after(10000, _hide)


class BaseView(ctk.CTkFrame):
    def __init__(self, master, app: TaskMNGApp):
        super().__init__(master, fg_color=PALETTE["surface_1"], corner_radius=0)
        self.app = app
        self.is_dirty = True
        self.has_refreshed = False

    def refresh(self):
        return None

    def mark_dirty(self):
        self.is_dirty = True

    def mark_clean(self):
        self.is_dirty = False
        self.has_refreshed = True

    def needs_refresh(self) -> bool:
        return self.is_dirty or not self.has_refreshed

    def toast(self, message: str, level: str = "info"):
        self.app.show_toast(message, level)


class VirtualizedList(ctk.CTkFrame):
    def __init__(self, master, item_height: int, fg_color: str, empty_text: str, overscan: int = 3):
        super().__init__(master, fg_color=fg_color, corner_radius=0)
        self.item_height = item_height
        self.empty_text = empty_text
        self.overscan = overscan
        self.items: list[dict] = []
        self.renderer = None
        self.rendered_range: tuple[int, int] | None = None

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(self, bg=PALETTE["surface_1"], highlightthickness=0, bd=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar = ctk.CTkScrollbar(self, orientation="vertical", command=self._on_scrollbar)
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=self._on_canvas_scroll)

        self.inner = ctk.CTkFrame(self.canvas, fg_color="transparent")
        self.inner_window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.top_spacer = tk.Frame(self.inner, height=0, bg=PALETTE["surface_1"])
        self.top_spacer.pack(fill="x")
        self.content = ctk.CTkFrame(self.inner, fg_color="transparent")
        self.content.pack(fill="x")
        self.bottom_spacer = tk.Frame(self.inner, height=0, bg=PALETTE["surface_1"])
        self.bottom_spacer.pack(fill="x")

        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.inner.bind("<Configure>", self._on_inner_configure)

    def set_items(self, items: list[dict], renderer):
        self.items = items
        self.renderer = renderer
        self.rendered_range = None
        self._render_visible(force=True)

    def _on_scrollbar(self, *args):
        self.canvas.yview(*args)
        self._render_visible()

    def _on_canvas_scroll(self, first, last):
        self.scrollbar.set(first, last)
        self._render_visible()

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self.inner_window, width=event.width)
        self._render_visible()

    def _on_inner_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_mousewheel(self, event):
        delta = event.delta
        if delta == 0 and getattr(event, "num", None) == 4:
            delta = 120
        elif delta == 0 and getattr(event, "num", None) == 5:
            delta = -120
        direction = -1 if delta > 0 else 1
        self.canvas.yview_scroll(direction, "units")
        self._render_visible()
        return "break"

    def _bind_mousewheel_recursive(self, widget):
        widget.bind("<MouseWheel>", self._on_mousewheel)
        widget.bind("<Button-4>", self._on_mousewheel)
        widget.bind("<Button-5>", self._on_mousewheel)
        for child in widget.winfo_children():
            self._bind_mousewheel_recursive(child)

    def _set_spacer_height(self, spacer, value: int):
        spacer.configure(height=max(0, value))
        spacer.pack_propagate(False)

    def _render_visible(self, force: bool = False):
        if self.renderer is None:
            return
        total = len(self.items)
        if total == 0:
            if force or self.rendered_range != (0, 0):
                for child in self.content.winfo_children():
                    child.destroy()
                self._set_spacer_height(self.top_spacer, 0)
                self._set_spacer_height(self.bottom_spacer, 0)
                ctk.CTkLabel(self.content, text=self.empty_text, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=8, pady=8)
                self.rendered_range = (0, 0)
            return

        viewport_height = max(self.canvas.winfo_height(), self.item_height)
        top_y = max(self.canvas.canvasy(0), 0)
        start = max(0, int(top_y // self.item_height) - self.overscan)
        end = min(total, int((top_y + viewport_height) // self.item_height) + self.overscan + 1)
        target_range = (start, end)
        if not force and target_range == self.rendered_range:
            return

        for child in self.content.winfo_children():
            child.destroy()
        self._set_spacer_height(self.top_spacer, start * self.item_height)
        self._set_spacer_height(self.bottom_spacer, max(0, (total - end) * self.item_height))

        for item in self.items[start:end]:
            widget = self.renderer(self.content, item)
            if widget is not None:
                self._bind_mousewheel_recursive(widget)

        self.rendered_range = target_range
        self.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))


class DashboardView(BaseView):
    def __init__(self, master, app: TaskMNGApp):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.hero = ctk.CTkFrame(self, fg_color=PALETTE["primary_700"], corner_radius=28)
        self.hero.grid(row=0, column=0, padx=24, pady=(24, 18), sticky="ew")
        self.hero.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.hero,
            text="Daily control center",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color="white",
        ).grid(row=0, column=0, sticky="w", padx=24, pady=(20, 6))
        ctk.CTkLabel(
            self.hero,
            text="Track overdue work, due-soon actions, and recent momentum in one place.",
            text_color="#EEF0FF",
        ).grid(row=1, column=0, sticky="w", padx=24, pady=(0, 20))

        self.kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_row.grid(row=1, column=0, padx=24, sticky="ew")
        self.kpi_row.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.kpi_labels: dict[str, ctk.CTkLabel] = {}
        for idx, label in enumerate(("Opportunities", "Tasks", "Overdue", "Due Soon")):
            card = ctk.CTkFrame(self.kpi_row, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
            card.grid(row=0, column=idx, padx=(0 if idx == 0 else 12, 0), pady=8, sticky="nsew")
            ctk.CTkLabel(card, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=18, pady=(16, 8))
            value = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=26, weight="bold"), text_color=PALETTE["ink_900"])
            value.pack(anchor="w", padx=18, pady=(0, 16))
            self.kpi_labels[label] = value

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=2, column=0, padx=24, pady=(10, 24), sticky="nsew")
        self.body.grid_columnconfigure((0, 1), weight=1)
        self.body.grid_rowconfigure(0, weight=1)

        self.overdue_panel = ItemListPanel(self.body, "Overdue Tasks")
        self.overdue_panel.grid(row=0, column=0, padx=(0, 12), sticky="nsew")
        self.recent_panel = ItemListPanel(self.body, "Recent Tasks")
        self.recent_panel.grid(row=0, column=1, padx=(12, 0), sticky="nsew")

    def refresh(self):
        metrics = self.app.dashboard_service.metrics()
        self.kpi_labels["Opportunities"].configure(text=str(metrics["opportunity_count"]))
        self.kpi_labels["Tasks"].configure(text=str(metrics["task_count"]))
        self.kpi_labels["Overdue"].configure(text=str(metrics["overdue_count"]))
        self.kpi_labels["Due Soon"].configure(text=str(metrics["due_soon_count"]))
        self.overdue_panel.render_items(metrics["overdue_tasks"], mode="health")
        self.recent_panel.render_items(metrics["recent_tasks"], mode="status")


class OpportunitiesView(BaseView):
    def __init__(self, master, app: TaskMNGApp):
        super().__init__(master, app)
        self.selected_opportunity_id: int | None = None
        self.selected_stage_id: int | None = None
        self.selected_task_id: int | None = None
        self.current_tasks: list[dict] = []
        self.current_opportunity: dict | None = None
        self.current_stages: list[dict] = []
        self.tasks_by_stage: dict[int, list[dict]] = {}
        self.opportunities_cache: list[dict] = []
        self.search_var = tk.StringVar()
        self.task_search_var = tk.StringVar()
        self.task_stage_filter_var = tk.StringVar(value="All Pairs")
        self.task_status_filter_var = tk.StringVar(value="All Task Statuses")
        self._list_render_after_id: str | None = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, padx=24, pady=(24, 12), sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="Opportunities", font=ctk.CTkFont(size=28, weight="bold"), text_color=PALETTE["ink_900"]).grid(
            row=0, column=0, sticky="w"
        )
        actions = ctk.CTkFrame(header, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="e")
        action_specs = (
            ("Import Excel", self.import_excel, True),
            ("New Opportunity", self.open_new_opportunity, True),
        )
        for idx, (label, command, primary) in enumerate(action_specs):
            ctk.CTkButton(
                actions,
                text=label,
                height=36,
                corner_radius=14,
                fg_color=PALETTE["primary_500"] if primary else PALETTE["surface_0"],
                text_color="white" if primary else PALETTE["ink_900"],
                border_width=0 if primary else 1,
                border_color=PALETTE["border_soft"],
                command=command,
            ).grid(row=0, column=idx, padx=(0, 10))

        self.list_panel = ctk.CTkFrame(self, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
        self.list_panel.grid(row=1, column=0, padx=(24, 12), pady=(0, 24), sticky="nsew")
        self.list_panel.grid_columnconfigure(0, weight=1)
        self.list_panel.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(self.list_panel, text="Opportunity List", font=ctk.CTkFont(size=18, weight="bold"), text_color=PALETTE["ink_900"]).grid(
            row=0, column=0, sticky="w", padx=18, pady=(18, 10)
        )
        self.search_entry = ctk.CTkEntry(self.list_panel, textvariable=self.search_var, placeholder_text="Search opportunity")
        self.search_entry.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda _event: self._schedule_list_render())
        self.list_virtual = VirtualizedList(
            self.list_panel,
            item_height=94,
            fg_color=PALETTE["surface_1"],
            empty_text="No opportunities found.",
            overscan=4,
        )
        self.list_virtual.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="nsew")

        self.detail_panel = ctk.CTkFrame(self, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
        self.detail_panel.grid(row=1, column=1, padx=(12, 24), pady=(0, 24), sticky="nsew")
        self.detail_panel.grid_columnconfigure(0, weight=1)
        self.detail_panel.grid_rowconfigure(5, weight=1)

        self.summary_title = ctk.CTkLabel(
            self.detail_panel,
            text="Select an opportunity",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=PALETTE["ink_900"],
        )
        self.summary_title.grid(row=0, column=0, sticky="w", padx=18, pady=(18, 6))
        self.summary_strip = ctk.CTkFrame(self.detail_panel, fg_color="transparent")
        self.summary_strip.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 8))

        self.detail_actions = ctk.CTkFrame(self.detail_panel, fg_color="transparent")
        self.detail_actions.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 10))
        self.detail_actions.grid_columnconfigure(4, weight=1)
        self.edit_opp_button = ctk.CTkButton(self.detail_actions, text="Edit Opportunity", command=self.open_edit_opportunity)
        self.edit_opp_button.grid(row=0, column=0, padx=(0, 8))
        self.delete_opp_button = ctk.CTkButton(
            self.detail_actions,
            text="Delete Opportunity",
            fg_color=PALETTE["danger"],
            hover_color="#B94E66",
            command=self.confirm_delete_opportunity,
        )
        self.delete_opp_button.grid(row=0, column=1, padx=(0, 12))
        ctk.CTkButton(
            self.detail_actions,
            text="Add Pair",
            command=lambda: self._scroll_to_widget(self.stage_table_card),
        ).grid(row=0, column=2, padx=(0, 8))
        ctk.CTkButton(
            self.detail_actions,
            text="Add Task",
            command=lambda: self._scroll_to_widget(self.task_table_card),
        ).grid(row=0, column=3, padx=(0, 8))

        self.table_filters = ctk.CTkFrame(self.detail_panel, fg_color=PALETTE["surface_1"], border_width=1, border_color=PALETTE["border_soft"])
        self.table_filters.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 10))
        self.table_filters.grid_columnconfigure((0, 1, 2), weight=1)
        self.task_stage_filter = ctk.CTkOptionMenu(
            self.table_filters,
            values=["All Pairs"],
            variable=self.task_stage_filter_var,
            command=lambda _value: self.render_task_table(),
        )
        self.task_stage_filter.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        self.task_status_filter = ctk.CTkOptionMenu(
            self.table_filters,
            values=["All Task Statuses"],
            variable=self.task_status_filter_var,
            command=lambda _value: self.render_task_table(),
        )
        self.task_status_filter.grid(row=0, column=1, sticky="ew", padx=12, pady=12)
        self.task_search_entry = ctk.CTkEntry(self.table_filters, textvariable=self.task_search_var, placeholder_text="Search task, owner, PIC, next action")
        self.task_search_entry.grid(row=0, column=2, sticky="ew", padx=12, pady=12)
        self.task_search_entry.bind("<KeyRelease>", lambda _event: self.render_task_table())

        self.stage_table_card = ctk.CTkFrame(self.detail_panel, fg_color=PALETTE["surface_1"], border_width=1, border_color=PALETTE["border_soft"])
        self.stage_table_card.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 10))
        self.stage_table_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.stage_table_card,
            text="Stage-Status Pairs",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=PALETTE["ink_900"],
        ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 8))
        self.stage_table_scroll = ctk.CTkScrollableFrame(self.stage_table_card, fg_color="transparent", height=220)
        self.stage_table_scroll.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 8))

        self.task_table_card = ctk.CTkFrame(self.detail_panel, fg_color=PALETTE["surface_1"], border_width=1, border_color=PALETTE["border_soft"])
        self.task_table_card.grid(row=5, column=0, sticky="nsew", padx=18, pady=(0, 18))
        self.task_table_card.grid_columnconfigure(0, weight=1)
        self.task_table_card.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            self.task_table_card,
            text="Task Table",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=PALETTE["ink_900"],
        ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 8))
        self.task_table_scroll = ctk.CTkScrollableFrame(self.task_table_card, fg_color="transparent")
        self.task_table_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))

    def refresh(self):
        opportunities = self.app.opportunity_service.list_opportunities()
        self.opportunities_cache = opportunities
        if opportunities and self.selected_opportunity_id is None:
            self.selected_opportunity_id = opportunities[0]["id"]
        visible_ids = {opportunity["id"] for opportunity in opportunities}
        if self.selected_opportunity_id and self.selected_opportunity_id not in visible_ids:
            self.selected_opportunity_id = opportunities[0]["id"] if opportunities else None
        self.render_opportunities()
        if self.selected_opportunity_id:
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
        else:
            self.clear_detail()

    def _schedule_list_render(self, delay_ms: int = 120):
        if self._list_render_after_id:
            self.after_cancel(self._list_render_after_id)
        self._list_render_after_id = self.after(delay_ms, self._flush_list_render)

    def _flush_list_render(self):
        self._list_render_after_id = None
        selection_changed = self.render_opportunities()
        if selection_changed and self.selected_opportunity_id:
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
        elif not self.selected_opportunity_id:
            self.clear_detail()

    def clear_detail(self):
        self.current_opportunity = None
        self.current_stages = []
        self.current_tasks = []
        self.selected_stage_id = None
        self.selected_task_id = None
        self.summary_title.configure(text="Select an opportunity")
        for child in self.summary_strip.winfo_children():
            child.destroy()
        for child in self.stage_table_scroll.winfo_children():
            child.destroy()
        for child in self.task_table_scroll.winfo_children():
            child.destroy()
        ctk.CTkLabel(self.stage_table_scroll, text="No opportunity selected.", text_color=PALETTE["ink_700"]).pack(anchor="w", padx=8, pady=8)
        ctk.CTkLabel(self.task_table_scroll, text="No opportunity selected.", text_color=PALETTE["ink_700"]).pack(anchor="w", padx=8, pady=8)
        self._update_action_states()

    def _scroll_to_widget(self, widget):
        widget.focus_set()

    def _visible_opportunities(self) -> list[dict]:
        search_term = self.search_var.get().strip().lower()
        if not search_term:
            return self.opportunities_cache
        return [
            opportunity
            for opportunity in self.opportunities_cache
            if search_term in (opportunity["title"] or "").lower()
            or search_term in (opportunity.get("department_name") or "").lower()
            or search_term in (opportunity.get("external_pic_name") or "").lower()
        ]

    def render_opportunities(self) -> bool:
        opportunities = self._visible_opportunities()
        if not opportunities:
            self.selected_opportunity_id = None
            self.list_virtual.set_items([], self._render_opportunity_card)
            return False
        previous_selection = self.selected_opportunity_id
        if self.selected_opportunity_id not in {item["id"] for item in opportunities}:
            self.selected_opportunity_id = opportunities[0]["id"]
        self.list_virtual.set_items(opportunities, self._render_opportunity_card)
        return previous_selection != self.selected_opportunity_id

    def _render_opportunity_card(self, parent, opportunity: dict):
        selected = opportunity["id"] == self.selected_opportunity_id
        card = ctk.CTkFrame(
            parent,
            height=82,
            fg_color=PALETTE["primary_500"] if selected else PALETTE["surface_0"],
            border_width=1,
            border_color=PALETTE["border_soft"],
            corner_radius=16,
        )
        card.pack(fill="x", padx=4, pady=6)
        card.pack_propagate(False)
        title_color = "white" if selected else PALETTE["ink_900"]
        sub_color = "#EEF0FF" if selected else PALETTE["ink_700"]
        title_label = ctk.CTkLabel(
            card,
            text=truncate_text(opportunity["title"], 42),
            text_color=title_color,
            font=ctk.CTkFont(size=15, weight="bold"),
            justify="left",
            anchor="w",
        )
        title_label.pack(fill="x", padx=14, pady=(12, 4))
        meta_label = ctk.CTkLabel(
            card,
            text=join_meta(
                opportunity.get("department_name") or "-",
                opportunity.get("pipeline_status") or "-",
                f"Open tasks: {opportunity.get('open_task_count') or 0}",
            ),
            text_color=sub_color,
            font=ctk.CTkFont(size=12),
            justify="left",
            anchor="w",
        )
        meta_label.pack(fill="x", padx=14, pady=(0, 12))
        full_text = (
            f"{opportunity['title']}\n"
            f"Department: {opportunity.get('department_name') or '-'}\n"
            f"External PIC: {opportunity.get('external_pic_name') or '-'}\n"
            f"Status: {opportunity.get('pipeline_status') or '-'}"
        )
        HoverTip(card, full_text)
        callback = lambda _event, opportunity_id=opportunity["id"]: self.load_detail(opportunity_id)
        bind_click(card, callback)
        bind_click(title_label, callback)
        bind_click(meta_label, callback)
        return card

    def _stage_display_label(self, stage: dict) -> str:
        return f"{stage.get('stage_name') or stage.get('name') or '-'} | {stage.get('stage_status') or '-'}"

    def load_detail(self, opportunity_id: int, reselect_stage: bool = True, refresh_list: bool = True):
        self.selected_opportunity_id = opportunity_id
        detail = self.app.opportunity_service.get_opportunity_detail(opportunity_id)
        opportunity = detail["opportunity"]
        stages = detail["stages"]
        self.current_opportunity = opportunity
        self.current_stages = stages
        self.current_tasks = detail["tasks"]
        self.tasks_by_stage = {}
        for task in self.current_tasks:
            self.tasks_by_stage.setdefault(task["phase_id"], []).append(task)
        self.summary_title.configure(text=opportunity["title"])
        self._render_summary_strip()
        if stages and (not reselect_stage or self.selected_stage_id not in {stage["id"] for stage in stages}):
            self.selected_stage_id = stages[0]["id"]
        elif not stages:
            self.selected_stage_id = None
        self._render_stage_table()
        self.render_task_table()
        if refresh_list:
            self.render_opportunities()
        self._update_action_states()

    def _render_summary_strip(self):
        for child in self.summary_strip.winfo_children():
            child.destroy()
        if not self.current_opportunity:
            return
        facts = [
            ("Department", self.current_opportunity.get("department_name") or "-"),
            ("External PIC", self.current_opportunity.get("external_pic_name") or "-"),
            ("Opportunity Status", self.current_opportunity.get("pipeline_status") or "-"),
            ("Expected Revenue", self.current_opportunity.get("expected_revenue") or "-"),
            ("Target Start Time", format_opportunity_date(self.current_opportunity.get("target_start_time"))),
            ("Stage Pairs", str(len(self.current_stages))),
            ("Tasks", str(len(self.current_tasks))),
        ]
        for index, (label, value) in enumerate(facts):
            card = ctk.CTkFrame(self.summary_strip, fg_color=PALETTE["surface_1"], border_width=1, border_color=PALETTE["border_soft"])
            card.grid(row=index // 3, column=index % 3, sticky="ew", padx=(0 if index % 3 == 0 else 8, 0), pady=(0, 8))
            self.summary_strip.grid_columnconfigure(index % 3, weight=1)
            ctk.CTkLabel(card, text=label, text_color=PALETTE["ink_700"], font=ctk.CTkFont(size=11)).pack(anchor="w", padx=12, pady=(10, 2))
            ctk.CTkLabel(card, text=truncate_text(value, 48), text_color=PALETTE["ink_900"], font=ctk.CTkFont(size=13, weight="bold")).pack(
                anchor="w", padx=12, pady=(0, 10)
            )
        detail = ctk.CTkLabel(
            self.summary_strip,
            text=f"Detail: {self.current_opportunity.get('detail') or '-'}",
            text_color=PALETTE["ink_700"],
            justify="left",
            wraplength=920,
        )
        detail.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(0, 4))

    def _tasks_for_stage(self, stage_id: int) -> list[dict]:
        return self.tasks_by_stage.get(stage_id, [])

    def _pair_options(self) -> list[tuple[str, int]]:
        return [(self._stage_display_label(stage), stage["id"]) for stage in self.current_stages]

    def _render_stage_table(self):
        for child in self.stage_table_scroll.winfo_children():
            child.destroy()
        if not self.current_opportunity:
            return

        header = ctk.CTkFrame(self.stage_table_scroll, fg_color="transparent")
        header.pack(fill="x", padx=6, pady=(0, 6))
        header.grid_columnconfigure((0, 1, 2), weight=1)
        for idx, label in enumerate(("Stage", "Status", "Description")):
            ctk.CTkLabel(header, text=label, text_color=PALETTE["ink_700"], font=ctk.CTkFont(size=11, weight="bold")).grid(
                row=0, column=idx, sticky="w", padx=(0 if idx == 0 else 8, 0)
            )

        create_row = ctk.CTkFrame(self.stage_table_scroll, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
        create_row.pack(fill="x", padx=4, pady=(0, 8))
        create_row.grid_columnconfigure(2, weight=1)
        stage_values = self.app.master_data_service.priority_stages(include_inactive=True) or PRIORITY_STAGES
        status_values = self.app.master_data_service.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        add_stage = ctk.CTkComboBox(create_row, values=stage_values or [""])
        add_stage.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        add_stage.set(stage_values[0] if stage_values else "")
        add_status = ctk.CTkOptionMenu(create_row, values=status_values or [""])
        add_status.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=10)
        add_status.set(status_values[0] if status_values else "")
        add_desc = ctk.CTkEntry(create_row, placeholder_text="Description")
        add_desc.grid(row=0, column=2, sticky="ew", padx=(0, 10), pady=10)
        ctk.CTkButton(
            create_row,
            text="Add Pair",
            width=96,
            command=lambda: self._create_stage_inline(add_stage.get(), add_status.get(), add_desc.get()),
        ).grid(row=0, column=3, padx=(0, 10), pady=10)

        for stage in self.current_stages:
            row = ctk.CTkFrame(self.stage_table_scroll, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
            row.pack(fill="x", padx=4, pady=(0, 8))
            row.grid_columnconfigure(2, weight=1)
            stage_name = ctk.CTkComboBox(row, values=stage_values or [""])
            stage_name.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
            stage_name.set(stage.get("stage_name") or "")
            stage_status = ctk.CTkOptionMenu(row, values=status_values or [""])
            stage_status.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=10)
            stage_status.set(stage.get("stage_status") or status_values[0])
            stage_desc = ctk.CTkEntry(row)
            stage_desc.grid(row=0, column=2, sticky="ew", padx=(0, 10), pady=10)
            if stage.get("description"):
                stage_desc.insert(0, stage["description"])
            ctk.CTkButton(
                row,
                text="Save",
                width=74,
                command=lambda stage_id=stage["id"], name_widget=stage_name, status_widget=stage_status, desc_widget=stage_desc: self._save_stage_inline(
                    stage_id, name_widget.get(), status_widget.get(), desc_widget.get()
                ),
            ).grid(row=0, column=3, padx=(0, 8), pady=10)
            ctk.CTkButton(
                row,
                text="Delete",
                width=78,
                fg_color=PALETTE["danger"],
                hover_color="#B94E66",
                command=lambda stage_id=stage["id"]: self._confirm_delete_stage_inline(stage_id),
            ).grid(row=0, column=4, padx=(0, 10), pady=10)

    def _filtered_task_items(self) -> list[dict]:
        items = list(self.current_tasks)
        pair_filter = self.task_stage_filter_var.get()
        if pair_filter != "All Pairs":
            items = [item for item in items if item.get("stage_label") == pair_filter]
        status_filter = self.task_status_filter_var.get()
        if status_filter != "All Task Statuses":
            items = [item for item in items if item.get("manual_status") == status_filter]
        search_term = self.task_search_var.get().strip().lower()
        if search_term:
            items = [
                item
                for item in items
                if search_term in (item.get("title") or "").lower()
                or search_term in (item.get("owner_name") or "").lower()
                or search_term in (item.get("pic_name") or "").lower()
                or search_term in (item.get("next_action") or "").lower()
                or search_term in (item.get("stage_label") or "").lower()
            ]
        return items

    def render_task_table(self):
        for child in self.task_table_scroll.winfo_children():
            child.destroy()
        if not self.current_opportunity:
            return

        pair_labels = [label for label, _stage_id in self._pair_options()]
        self.task_stage_filter.configure(values=["All Pairs"] + pair_labels if pair_labels else ["All Pairs"])
        if self.task_stage_filter_var.get() not in ["All Pairs"] + pair_labels:
            self.task_stage_filter_var.set("All Pairs")
        task_statuses = self.app.master_data_service.task_statuses(include_inactive=True) or MANUAL_STATUSES
        self.task_status_filter.configure(values=["All Task Statuses"] + task_statuses)
        if self.task_status_filter_var.get() not in ["All Task Statuses"] + task_statuses:
            self.task_status_filter_var.set("All Task Statuses")

        header = ctk.CTkFrame(self.task_table_scroll, fg_color="transparent")
        header.pack(fill="x", padx=6, pady=(0, 6))
        header.grid_columnconfigure(1, weight=2)
        header.grid_columnconfigure(6, weight=2)
        columns = ["Pair", "Task", "Owner", "PIC", "Manual", "Deadline", "Next Action", "Save", "Delete"]
        for idx, label in enumerate(columns):
            ctk.CTkLabel(header, text=label, text_color=PALETTE["ink_700"], font=ctk.CTkFont(size=11, weight="bold")).grid(
                row=0, column=idx, sticky="w", padx=(0 if idx == 0 else 8, 0)
            )

        self._render_task_row(self.task_table_scroll, None, is_new=True)
        for task in self._filtered_task_items():
            self._render_task_row(self.task_table_scroll, task, is_new=False)

    def _render_task_row(self, parent, task: dict | None, is_new: bool):
        row = ctk.CTkFrame(parent, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
        row.pack(fill="x", padx=4, pady=(0, 8))
        row.grid_columnconfigure(1, weight=2)
        row.grid_columnconfigure(6, weight=2)

        pair_options = self._pair_options()
        pair_labels = [label for label, _stage_id in pair_options] or [""]
        pair_map = {label: stage_id for label, stage_id in pair_options}
        user_values = [user["display_name"] for user in self.app.user_service.list_users()]
        task_statuses = self.app.master_data_service.task_statuses(include_inactive=True) or MANUAL_STATUSES

        pair_widget = ctk.CTkOptionMenu(row, values=pair_labels)
        pair_widget.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        if task:
            pair_widget.set(task.get("stage_label") or pair_labels[0])
        elif pair_labels:
            pair_widget.set(pair_labels[0])

        title_widget = ctk.CTkEntry(row)
        title_widget.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=10)
        if task:
            title_widget.insert(0, task.get("title") or "")

        owner_widget = ctk.CTkComboBox(row, values=user_values or [""])
        owner_widget.grid(row=0, column=2, sticky="ew", padx=(0, 8), pady=10)
        owner_widget.set((task or {}).get("owner_name") or "")

        pic_widget = ctk.CTkComboBox(row, values=user_values or [""])
        pic_widget.grid(row=0, column=3, sticky="ew", padx=(0, 8), pady=10)
        pic_widget.set((task or {}).get("pic_name") or "")

        status_widget = ctk.CTkOptionMenu(row, values=task_statuses)
        status_widget.grid(row=0, column=4, sticky="ew", padx=(0, 8), pady=10)
        status_widget.set((task or {}).get("manual_status") or task_statuses[0])

        deadline_widget = DatePickerField(row, self.app, initial_value=(task or {}).get("deadline"))
        deadline_widget.grid(row=0, column=5, sticky="ew", padx=(0, 8), pady=10)

        next_action_widget = ctk.CTkEntry(row)
        next_action_widget.grid(row=0, column=6, sticky="ew", padx=(0, 8), pady=10)
        if task and task.get("next_action"):
            next_action_widget.insert(0, task["next_action"])

        if is_new:
            action_command = lambda: self._create_task_inline(
                pair_map.get(pair_widget.get()),
                title_widget.get(),
                owner_widget.get(),
                pic_widget.get(),
                status_widget.get(),
                deadline_widget.get(),
                next_action_widget.get(),
            )
        else:
            action_command = lambda: self._save_task_inline(
                task["id"],
                pair_map.get(pair_widget.get()),
                title_widget.get(),
                owner_widget.get(),
                pic_widget.get(),
                status_widget.get(),
                deadline_widget.get(),
                next_action_widget.get(),
            )
        ctk.CTkButton(row, text="Add" if is_new else "Save", width=70, command=action_command).grid(row=0, column=7, padx=(0, 8), pady=10)
        if is_new:
            ctk.CTkLabel(row, text="", width=60).grid(row=0, column=8, padx=(0, 10), pady=10)
        else:
            ctk.CTkButton(
                row,
                text="Delete",
                width=74,
                fg_color=PALETTE["danger"],
                hover_color="#B94E66",
                command=lambda task_id=task["id"]: self._confirm_delete_task_inline(task_id),
            ).grid(row=0, column=8, padx=(0, 10), pady=10)

    def _create_stage_inline(self, stage_name: str, stage_status: str, description: str = ""):
        try:
            self.app.opportunity_service.create_stage(self.selected_opportunity_id, stage_name, stage_status, description)
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
            self.app.refresh_views("dashboard", "board")
            self.toast("Stage-status pair created.", "success")
        except ValidationError as exc:
            self.toast(f"Create stage failed: {exc}", "error")

    def _save_stage_inline(self, stage_id: int, stage_name: str, stage_status: str, description: str = ""):
        try:
            self.app.opportunity_service.update_stage(stage_id, stage_name, stage_status, description)
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
            self.app.refresh_views("board")
            self.toast("Stage-status pair updated.", "success")
        except ValidationError as exc:
            self.toast(f"Update stage failed: {exc}", "error")

    def _confirm_delete_stage_inline(self, stage_id: int):
        ConfirmDialog(
            self.app,
            title="Delete Stage-Status",
            message="Archive this stage-status pair and all tasks inside it?",
            confirm_label="Delete Pair",
            on_confirm=lambda: self._delete_stage_inline(stage_id),
        )

    def _delete_stage_inline(self, stage_id: int):
        try:
            self.app.opportunity_service.archive_stage(stage_id)
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
            self.app.refresh_views("dashboard", "board")
            self.toast("Stage-status pair deleted.", "success")
        except ValidationError as exc:
            self.toast(f"Delete stage failed: {exc}", "error")

    def _create_task_inline(
        self,
        phase_id: int | None,
        title: str,
        owner_name: str,
        pic_name: str,
        manual_status: str,
        deadline: str,
        next_action: str,
    ):
        try:
            if not phase_id:
                raise ValidationError("Select a stage-status pair first.")
            self.app.task_service.create_task(
                opportunity_id=self.selected_opportunity_id,
                phase_id=phase_id,
                title=title,
                owner_name=owner_name,
                pic_name=pic_name,
                manual_status=manual_status,
                deadline=deadline or None,
                next_action=next_action,
            )
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
            self.app.refresh_views("dashboard", "board")
            self.toast("Task added.", "success")
        except ValidationError as exc:
            self.toast(f"Create task failed: {exc}", "error")

    def _save_task_inline(
        self,
        task_id: int,
        phase_id: int | None,
        title: str,
        owner_name: str,
        pic_name: str,
        manual_status: str,
        deadline: str,
        next_action: str,
    ):
        try:
            if not phase_id:
                raise ValidationError("Select a stage-status pair first.")
            self.app.task_service.update_task(
                task_id,
                phase_id=phase_id,
                title=title,
                owner_name=owner_name,
                pic_name=pic_name,
                manual_status=manual_status,
                deadline=deadline or None,
                next_action=next_action,
            )
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
            self.app.refresh_views("dashboard", "board")
            self.toast("Task updated.", "success")
        except ValidationError as exc:
            self.toast(f"Update task failed: {exc}", "error")

    def _confirm_delete_task_inline(self, task_id: int):
        ConfirmDialog(
            self.app,
            title="Delete Task",
            message="Archive this task?",
            confirm_label="Delete Task",
            on_confirm=lambda: self._delete_task_inline(task_id),
        )

    def _delete_task_inline(self, task_id: int):
        try:
            self.app.task_service.archive_task(task_id)
            self.load_detail(self.selected_opportunity_id, reselect_stage=True, refresh_list=False)
            self.app.refresh_views("dashboard", "board")
            self.toast("Task deleted.", "success")
        except ValidationError as exc:
            self.toast(f"Delete task failed: {exc}", "error")

    def _update_action_states(self):
        opp_state = "normal" if self.selected_opportunity_id else "disabled"
        self.edit_opp_button.configure(state=opp_state)
        self.delete_opp_button.configure(state=opp_state)

    def import_excel(self):
        path = filedialog.askopenfilename(
            title="Select workbook",
            filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            report = self.app.import_service.import_workbook(path, DEFAULT_SHEET_NAME)
            self.toast(
                (
                    f"Import completed. Opportunities: {report.opportunities_created}, "
                    f"Stages: {report.phases_created}, Tasks: {report.tasks_created}, Skipped: {report.skipped_rows}"
                ),
                "success",
            )
            self.app.refresh_views("dashboard", "opportunities", "board", "settings")
        except ValidationError as exc:
            self.toast(f"Import failed: {exc}", "error")

    def open_new_opportunity(self):
        OpportunityDialog(self.app, on_submit=self._create_opportunity)

    def open_edit_opportunity(self):
        if not self.current_opportunity:
            self.toast("Select an opportunity first.", "warning")
            return
        OpportunityDialog(self.app, on_submit=self._update_opportunity, initial_data=self.current_opportunity, dialog_title="Edit Opportunity")

    def _create_opportunity(self, payload: dict):
        try:
            opportunity_id = self.app.opportunity_service.create_opportunity(**payload)
            self.selected_opportunity_id = opportunity_id
            self.selected_stage_id = None
            self.selected_task_id = None
            self.refresh()
            self.load_detail(opportunity_id, reselect_stage=False)
            self.app.refresh_views("dashboard", "board")
            self.toast("Opportunity created successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Create opportunity failed: {exc}", "error")
            raise

    def _update_opportunity(self, payload: dict):
        try:
            self.app.opportunity_service.update_opportunity(self.selected_opportunity_id, **payload)
            self.load_detail(self.selected_opportunity_id, reselect_stage=True)
            self.app.refresh_views("dashboard", "board")
            self.toast("Opportunity updated successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Update opportunity failed: {exc}", "error")
            raise

    def confirm_delete_opportunity(self):
        if not self.selected_opportunity_id:
            self.toast("Select an opportunity first.", "warning")
            return
        ConfirmDialog(
            self.app,
            title="Delete Opportunity",
            message="Archive this opportunity and all its stages/tasks?",
            confirm_label="Delete Opportunity",
            on_confirm=self._delete_opportunity,
        )

    def _delete_opportunity(self):
        try:
            self.app.opportunity_service.archive_opportunity(self.selected_opportunity_id)
            self.selected_opportunity_id = None
            self.selected_stage_id = None
            self.selected_task_id = None
            self.app.refresh_views("dashboard", "opportunities", "board")
            opportunities = self._visible_opportunities()
            if opportunities:
                self.load_detail(opportunities[0]["id"], reselect_stage=False)
            else:
                self.clear_detail()
            self.toast("Opportunity deleted successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Delete opportunity failed: {exc}", "error")
            raise

    def _selected_stage(self) -> dict | None:
        return next((stage for stage in self.current_stages if stage["id"] == self.selected_stage_id), None)

    def open_new_stage(self):
        if not self.selected_opportunity_id:
            self.toast("Select an opportunity before creating a stage.", "warning")
            return
        StageDialog(self.app, on_submit=self._create_stage, dialog_title="Add Stage-Status")

    def open_edit_stage(self):
        stage = self._selected_stage()
        if not stage:
            self.toast("Select a stage first.", "warning")
            return
        StageDialog(self.app, on_submit=self._update_stage, initial_data=stage, dialog_title="Edit Stage")

    def _create_stage(self, payload: dict):
        try:
            stage_id = self.app.opportunity_service.create_stage(self.selected_opportunity_id, **payload)
            self.selected_stage_id = stage_id
            self.load_detail(self.selected_opportunity_id)
            self.toast("Stage created successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Create stage failed: {exc}", "error")
            raise

    def _update_stage(self, payload: dict):
        try:
            self.app.opportunity_service.update_stage(self.selected_stage_id, **payload)
            self.load_detail(self.selected_opportunity_id, reselect_stage=True)
            self.toast("Stage updated successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Update stage failed: {exc}", "error")
            raise

    def confirm_delete_stage(self):
        if not self.selected_stage_id:
            self.toast("Select a stage first.", "warning")
            return
        ConfirmDialog(
            self.app,
            title="Delete Stage",
            message="Archive the selected stage and all tasks inside it?",
            confirm_label="Delete Stage",
            on_confirm=self._delete_stage,
        )

    def _delete_stage(self):
        try:
            self.app.opportunity_service.archive_stage(self.selected_stage_id)
            self.selected_stage_id = None
            self.selected_task_id = None
            self.load_detail(self.selected_opportunity_id, reselect_stage=False)
            self.app.refresh_views("dashboard", "board")
            self.toast("Stage deleted successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Delete stage failed: {exc}", "error")
            raise

    def _stage_dialog_options(self) -> list[tuple[str, int]]:
        return [(self._stage_display_label(stage), stage["id"]) for stage in self.current_stages] or [("General | TT", self.selected_stage_id or 0)]

    def open_new_task(self, stage_id: int | None = None):
        if not self.selected_opportunity_id:
            self.toast("Select an opportunity before creating a task.", "warning")
            return
        if not self.current_stages:
            self.toast("Create a stage before adding a task.", "warning")
            return
        if stage_id is not None:
            self.selected_stage_id = stage_id
        if not self.selected_stage_id:
            self.selected_stage_id = self.current_stages[0]["id"]
        TaskDialog(
            self.app,
            on_submit=self._create_task,
            stage_options=self._stage_dialog_options(),
            selected_stage_id=self.selected_stage_id,
        )

    def open_edit_task(self):
        task = self._selected_task()
        if not task:
            self.toast("Select a task first.", "warning")
            return
        TaskDialog(
            self.app,
            on_submit=self._update_task,
            stage_options=self._stage_dialog_options(),
            selected_stage_id=task["phase_id"],
            initial_data=task,
            dialog_title="Edit Task",
        )

    def _create_task(self, payload: dict):
        try:
            payload["opportunity_id"] = self.selected_opportunity_id
            task_id = self.app.task_service.create_task(**payload)
            self.selected_stage_id = payload["phase_id"]
            self.load_detail(self.selected_opportunity_id)
            self.selected_task_id = task_id
            self._render_task_focus()
            self.render_tasks()
            self.app.refresh_views("dashboard", "board")
            self.toast("Task created successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Create task failed: {exc}", "error")
            raise

    def _update_task(self, payload: dict):
        try:
            self.app.task_service.update_task(self.selected_task_id, **payload)
            self.selected_stage_id = payload["phase_id"]
            self.load_detail(self.selected_opportunity_id, reselect_stage=True)
            self.app.refresh_views("dashboard", "board")
            self.toast("Task updated successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Update task failed: {exc}", "error")
            raise

    def confirm_delete_task(self):
        if not self.selected_task_id:
            self.toast("Select a task first.", "warning")
            return
        ConfirmDialog(
            self.app,
            title="Delete Task",
            message="Archive the selected task?",
            confirm_label="Delete Task",
            on_confirm=self._delete_task,
        )

    def _delete_task(self):
        try:
            self.app.task_service.archive_task(self.selected_task_id)
            self.selected_task_id = None
            self.load_detail(self.selected_opportunity_id, reselect_stage=True)
            self.app.refresh_views("dashboard", "board")
            self.toast("Task deleted successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Delete task failed: {exc}", "error")
            raise


class BoardView(BaseView):
    def __init__(self, master, app: TaskMNGApp):
        super().__init__(master, app)
        self._refresh_after_id: str | None = None
        self.page_size = 5
        self.visible_counts: dict[str, int] = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(24, 10))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="Task Board", font=ctk.CTkFont(size=28, weight="bold"), text_color=PALETTE["ink_900"]).grid(
            row=0, column=0, sticky="w"
        )

        self.status_filter_var = tk.StringVar(value="All Statuses")
        self.pic_filter_var = tk.StringVar(value="All PICs")
        self.search_var = tk.StringVar()

        filters = ctk.CTkFrame(self, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
        filters.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 12))
        filters.grid_columnconfigure((0, 1, 2), weight=1)
        self.status_filter = ctk.CTkOptionMenu(
            filters,
            values=["All Statuses"],
            variable=self.status_filter_var,
            command=self._set_status_filter,
        )
        self.status_filter.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        self.pic_filter = ctk.CTkOptionMenu(
            filters,
            values=["All PICs"],
            variable=self.pic_filter_var,
            command=self._set_pic_filter,
        )
        self.pic_filter.grid(row=0, column=1, sticky="ew", padx=12, pady=12)
        self.search_entry = ctk.CTkEntry(filters, textvariable=self.search_var, placeholder_text="Search opportunity")
        self.search_entry.grid(row=0, column=2, sticky="ew", padx=12, pady=12)
        self.search_entry.bind("<KeyRelease>", lambda _event: self._schedule_refresh(reset_pages=True))

        self.board = ctk.CTkFrame(self, fg_color="transparent")
        self.board.grid(row=2, column=0, padx=24, pady=(0, 24), sticky="nsew")

    def _schedule_refresh(self, delay_ms: int = 120, reset_pages: bool = False):
        if reset_pages:
            self.visible_counts = {}
        if self._refresh_after_id:
            self.after_cancel(self._refresh_after_id)
        self._refresh_after_id = self.after(delay_ms, self._run_scheduled_refresh)

    def _run_scheduled_refresh(self):
        self._refresh_after_id = None
        self.refresh()

    def _set_status_filter(self, _value: str):
        self._schedule_refresh(delay_ms=10, reset_pages=True)

    def _set_pic_filter(self, _value: str):
        self._schedule_refresh(delay_ms=10, reset_pages=True)

    def _create_task_card(self, parent, task: dict, statuses: list[str]):
        card = ctk.CTkFrame(parent, fg_color=PALETTE["surface_1"], border_width=1, border_color=PALETTE["border_soft"])
        card.pack(fill="x", padx=2, pady=6)
        title_label = ctk.CTkLabel(
            card,
            text=truncate_text(task["title"], 28),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=PALETTE["ink_900"],
            justify="left",
            anchor="w",
        )
        title_label.pack(fill="x", padx=10, pady=(10, 3))
        opp_label = ctk.CTkLabel(
            card,
            text=truncate_text(task["opportunity_title"], 30),
            justify="left",
            anchor="w",
            text_color=PALETTE["ink_900"],
            font=ctk.CTkFont(size=11),
        )
        opp_label.pack(fill="x", padx=10)
        people_label = ctk.CTkLabel(
            card,
            text=truncate_text(
                f"Stage: {task.get('stage_name') or '-'} | PIC: {task.get('pic_name') or '-'}",
                34,
            ),
            justify="left",
            anchor="w",
            text_color=PALETTE["ink_700"],
            font=ctk.CTkFont(size=10),
        )
        people_label.pack(fill="x", padx=10, pady=(2, 0))
        status_label = ctk.CTkLabel(
            card,
            text=truncate_text(f"{title_case_health(task['health_status'])} | {task.get('deadline') or '-'}", 30),
            justify="left",
            anchor="w",
            text_color=PALETTE["ink_700"],
            font=ctk.CTkFont(size=10),
        )
        status_label.pack(fill="x", padx=10, pady=(2, 8))
        full_text = (
            f"{task['title']}\n"
            f"Opportunity: {task['opportunity_title']}\n"
            f"Stage: {task.get('stage_name') or '-'} | Stage status: {task.get('stage_status') or '-'}\n"
            f"PIC: {task.get('pic_name') or '-'} | Owner: {task.get('owner_name') or '-'}\n"
            f"Status: {task['manual_status']} | Health: {title_case_health(task['health_status'])}\n"
            f"Deadline: {task.get('deadline') or '-'}\n"
            f"Next: {task.get('next_action') or '-'}"
        )
        HoverTip(card, full_text)
        status_button = ctk.CTkButton(
            card,
            text=task["manual_status"],
            height=30,
            corner_radius=12,
            fg_color="#3D8AC8",
            hover_color="#2F6D9E",
            anchor="w",
            command=lambda button_ref=None, task_id=task["id"]: None,
        )
        status_button.configure(command=lambda task_id=task["id"], button=status_button: self._open_status_menu(button, task_id, statuses))
        status_button.pack(fill="x", padx=10, pady=(0, 10))
        return card

    def _open_status_menu(self, anchor_widget, task_id: int, statuses: list[str]):
        menu = tk.Menu(self, tearoff=0, bg="white", fg=PALETTE["ink_900"], activebackground=PALETTE["surface_2"])
        for status in statuses:
            menu.add_command(label=status, command=lambda value=status: self.change_status(task_id, value))
        try:
            menu.tk_popup(anchor_widget.winfo_rootx(), anchor_widget.winfo_rooty() + anchor_widget.winfo_height() + 2)
        finally:
            menu.grab_release()

    def _board_statuses(self, tasks: list[dict]) -> list[str]:
        active = self.app.master_data_service.task_statuses() or MANUAL_STATUSES
        used = [task["manual_status"] for task in tasks if task.get("manual_status")]
        ordered = list(active)
        for status in used:
            if status not in ordered:
                ordered.append(status)
        return ordered

    def refresh(self):
        if self._refresh_after_id:
            self.after_cancel(self._refresh_after_id)
            self._refresh_after_id = None
        for child in self.board.winfo_children():
            child.destroy()
        status_value = self.status_filter_var.get()
        pic_value = self.pic_filter_var.get()
        status_filter = None if status_value == "All Statuses" else status_value
        pic_filter = None if pic_value == "All PICs" else pic_value
        search_term = self.search_var.get().strip()

        available_statuses = self.app.master_data_service.task_statuses() or MANUAL_STATUSES
        self.status_filter.configure(values=["All Statuses"] + available_statuses)
        if self.status_filter_var.get() not in ["All Statuses"] + available_statuses:
            self.status_filter_var.set("All Statuses")

        pic_values = self.app.task_service.list_task_pics()
        self.pic_filter.configure(values=["All PICs"] + pic_values)
        if self.pic_filter_var.get() not in ["All PICs"] + pic_values:
            self.pic_filter_var.set("All PICs")

        query_statuses = [status_filter] if status_filter else available_statuses
        limit_map = {status: self.visible_counts.get(status, self.page_size) for status in query_statuses}
        snapshot = self.app.task_service.board_snapshot(
            status_filter=status_filter,
            pic_filter=pic_filter,
            search_term=search_term,
            limits_by_status=limit_map,
        )
        statuses = snapshot["statuses"]
        counts_by_status = snapshot["counts_by_status"]
        items_by_status = snapshot["items_by_status"]

        for idx in range(max(1, len(statuses))):
            self.board.grid_columnconfigure(idx, weight=1)
        for idx, status in enumerate(statuses):
            col = ctk.CTkFrame(self.board, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
            col.grid(row=0, column=idx, padx=6, sticky="nsew")
            col.grid_rowconfigure(2, weight=1)
            col.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(col, text=status, font=ctk.CTkFont(size=15, weight="bold"), text_color=PALETTE["ink_900"]).pack(
                anchor="w", padx=12, pady=(12, 6)
            )
            loaded_count = len(items_by_status.get(status, []))
            total_count = counts_by_status.get(status, 0)
            ctk.CTkLabel(
                col,
                text=f"Showing {loaded_count}/{total_count} task(s)",
                text_color=PALETTE["ink_700"],
                font=ctk.CTkFont(size=11),
            ).pack(
                anchor="w", padx=12, pady=(0, 8)
            )
            scroll = ctk.CTkScrollableFrame(col, fg_color="transparent", height=680)
            scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            items = items_by_status.get(status, [])
            if not items:
                ctk.CTkLabel(scroll, text="No tasks", text_color=PALETTE["ink_700"], font=ctk.CTkFont(size=11)).pack(anchor="w", padx=6, pady=6)
            else:
                for task in items:
                    self._create_task_card(scroll, task, statuses)

            if total_count > loaded_count:
                ctk.CTkButton(
                    col,
                    text=f"Load more ({total_count - loaded_count} left)",
                    height=34,
                    corner_radius=12,
                    fg_color=PALETTE["surface_2"],
                    text_color=PALETTE["ink_900"],
                    hover_color=PALETTE["border_soft"],
                    command=lambda current_status=status: self._load_more(current_status),
                ).pack(fill="x", padx=12, pady=(0, 12))

    def _load_more(self, status: str):
        self.visible_counts[status] = self.visible_counts.get(status, self.page_size) + self.page_size
        self.refresh()

    def change_status(self, task_id: int, value: str):
        try:
            self.app.task_service.update_task_status(task_id, value)
            self.app.refresh_views("board", "opportunities", "dashboard")
            self.toast(f"Task status updated to {value}.", "success")
        except ValidationError as exc:
            self.toast(f"Status update failed: {exc}", "error")


class SettingsView(BaseView):
    def __init__(self, master, app: TaskMNGApp):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(self, text="Settings", font=ctk.CTkFont(size=28, weight="bold"), text_color=PALETTE["ink_900"]).grid(
            row=0, column=0, sticky="w", padx=24, pady=(24, 14)
        )
        self.card = ctk.CTkFrame(self, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
        self.card.grid(row=1, column=0, padx=24, pady=(0, 24), sticky="nsew")
        self.card.grid_columnconfigure(0, weight=1)
        self.card.grid_rowconfigure(1, weight=1)
        self.db_label = ctk.CTkLabel(self.card, text="", justify="left", text_color=PALETTE["ink_700"])
        self.db_label.grid(row=0, column=0, sticky="w", padx=18, pady=(18, 10))

        self.tabs = ctk.CTkTabview(self.card, fg_color=PALETTE["surface_1"])
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 18))
        for label in ("PIC", "Task Status", "Pipeline Status", "Stage"):
            self.tabs.add(label)

        self.pic_frame = ctk.CTkScrollableFrame(self.tabs.tab("PIC"), fg_color="transparent")
        self.pic_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.task_status_frame = ctk.CTkScrollableFrame(self.tabs.tab("Task Status"), fg_color="transparent")
        self.task_status_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.pipeline_status_frame = ctk.CTkScrollableFrame(self.tabs.tab("Pipeline Status"), fg_color="transparent")
        self.pipeline_status_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.stage_frame = ctk.CTkScrollableFrame(self.tabs.tab("Stage"), fg_color="transparent")
        self.stage_frame.pack(fill="both", expand=True, padx=10, pady=10)

    def refresh(self):
        self.db_label.configure(text=f"Database path:\n{self.app.db.db_path}")
        self._render_users()
        self._render_master_category(self.task_status_frame, MASTER_CATEGORY_TASK_STATUS, "No task statuses yet.")
        self._render_master_category(self.pipeline_status_frame, MASTER_CATEGORY_PIPELINE_STATUS, "No pipeline statuses yet.")
        self._render_master_category(self.stage_frame, MASTER_CATEGORY_PRIORITY_STAGE, "No stages yet.")

    def _render_users(self):
        for child in self.pic_frame.winfo_children():
            child.destroy()
        ctk.CTkButton(
            self.pic_frame,
            text="Add PIC",
            height=36,
            fg_color=PALETTE["primary_500"],
            command=self._open_add_pic,
        ).pack(anchor="w", padx=6, pady=(4, 12))
        users = self.app.user_service.list_users()
        if not users:
            ctk.CTkLabel(self.pic_frame, text="No PIC master data yet.", text_color=PALETTE["ink_700"]).pack(anchor="w", padx=8, pady=8)
            return
        for user in users:
            row = ctk.CTkFrame(self.pic_frame, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
            row.pack(fill="x", padx=4, pady=6)
            ctk.CTkLabel(
                row,
                text=user["display_name"],
                text_color=PALETTE["ink_900"],
                font=ctk.CTkFont(size=14, weight="bold"),
            ).grid(row=0, column=0, sticky="w", padx=12, pady=12)
            ctk.CTkButton(row, text="Rename", width=88, command=lambda user_id=user["id"], name=user["display_name"]: self._open_rename_pic(user_id, name)).grid(
                row=0, column=1, padx=(8, 6), pady=8
            )
            ctk.CTkButton(
                row,
                text="Delete",
                width=92,
                fg_color=PALETTE["danger"],
                hover_color="#B94E66",
                command=lambda user_id=user["id"]: self._confirm_deactivate_pic(user_id),
            ).grid(row=0, column=2, padx=(0, 10), pady=8)

    def _render_master_category(self, container, category: str, empty_message: str):
        for child in container.winfo_children():
            child.destroy()
        label_map = {
            MASTER_CATEGORY_TASK_STATUS: "Add Status",
            MASTER_CATEGORY_PIPELINE_STATUS: "Add Pipeline Status",
            MASTER_CATEGORY_PRIORITY_STAGE: "Add Stage",
        }
        ctk.CTkButton(
            container,
            text=label_map[category],
            height=36,
            fg_color=PALETTE["primary_500"],
            command=lambda current_category=category: self._open_add_master_value(current_category),
        ).pack(anchor="w", padx=6, pady=(4, 12))
        values = self.app.master_data_service.list_values(category)
        if not values:
            ctk.CTkLabel(container, text=empty_message, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=8, pady=8)
            return
        for item in values:
            row = ctk.CTkFrame(container, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
            row.pack(fill="x", padx=4, pady=6)
            title = item["value"]
            ctk.CTkLabel(row, text=title, text_color=PALETTE["ink_900"], font=ctk.CTkFont(size=14, weight="bold")).grid(
                row=0, column=0, sticky="w", padx=12, pady=12
            )
            ctk.CTkButton(
                row,
                text="Rename",
                width=88,
                command=lambda value_id=item["id"], value=item["value"], current_category=category: self._open_rename_master_value(
                    current_category, value_id, value
                ),
            ).grid(row=0, column=1, padx=(8, 6), pady=8)
            ctk.CTkButton(
                row,
                text="Delete",
                width=92,
                fg_color=PALETTE["danger"],
                hover_color="#B94E66",
                command=lambda value_id=item["id"], current_category=category: self._confirm_deactivate_master_value(
                    current_category, value_id
                ),
            ).grid(row=0, column=2, padx=(0, 10), pady=8)

    def _open_add_pic(self):
        TextInputDialog(self.app, title="Add PIC", field_label="PIC name", on_submit=self._add_pic)

    def _add_pic(self, value: str):
        try:
            self.app.user_service.ensure_user(value)
            self.app.refresh_views("settings", "board", "opportunities")
            self.toast("PIC added successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Add PIC failed: {exc}", "error")
            raise

    def _open_rename_pic(self, user_id: int, name: str):
        TextInputDialog(self.app, title="Rename PIC", field_label="PIC name", on_submit=lambda value: self._rename_pic(user_id, value), initial_value=name)

    def _rename_pic(self, user_id: int, value: str):
        try:
            self.app.user_service.rename_user(user_id, value)
            self.app.refresh_views("settings", "board", "opportunities")
            self.toast("PIC renamed successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Rename PIC failed: {exc}", "error")
            raise

    def _confirm_deactivate_pic(self, user_id: int):
        ConfirmDialog(
            self.app,
            title="Delete PIC",
            message="Delete this PIC from master data?",
            confirm_label="Delete",
            on_confirm=lambda: self._deactivate_pic(user_id),
        )

    def _deactivate_pic(self, user_id: int):
        try:
            self.app.user_service.deactivate_user(user_id)
            self.app.refresh_views("settings", "board", "opportunities")
            self.toast("PIC deleted successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Delete PIC failed: {exc}", "error")
            raise

    def _open_add_master_value(self, category: str):
        label_map = {
            MASTER_CATEGORY_TASK_STATUS: "Task status",
            MASTER_CATEGORY_PIPELINE_STATUS: "Pipeline status",
            MASTER_CATEGORY_PRIORITY_STAGE: "Stage",
        }
        TextInputDialog(
            self.app,
            title=f"Add {label_map[category]}",
            field_label=label_map[category],
            on_submit=lambda value: self._add_master_value(category, value),
        )

    def _add_master_value(self, category: str, value: str):
        try:
            self.app.master_data_service.add_value(category, value)
            self.app.refresh_views("settings", "board", "opportunities")
            self.toast("Master data added successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Add master data failed: {exc}", "error")
            raise

    def _open_rename_master_value(self, category: str, value_id: int, value: str):
        TextInputDialog(
            self.app,
            title="Rename Master Data",
            field_label="Value",
            on_submit=lambda new_value: self._rename_master_value(category, value_id, new_value),
            initial_value=value,
        )

    def _rename_master_value(self, category: str, value_id: int, value: str):
        try:
            self.app.master_data_service.rename_value(category, value_id, value)
            self.app.refresh_views("settings", "board", "opportunities", "dashboard")
            self.toast("Master data updated successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Update master data failed: {exc}", "error")
            raise

    def _confirm_deactivate_master_value(self, category: str, value_id: int):
        ConfirmDialog(
            self.app,
            title="Delete Master Data",
            message="Delete this master data item?",
            confirm_label="Delete",
            on_confirm=lambda: self._deactivate_master_value(category, value_id),
        )

    def _deactivate_master_value(self, category: str, value_id: int):
        try:
            self.app.master_data_service.deactivate_value(category, value_id)
            self.app.refresh_views("settings", "board", "opportunities")
            self.toast("Master data deleted successfully.", "success")
        except ValidationError as exc:
            self.toast(f"Delete master data failed: {exc}", "error")
            raise


class ItemListPanel(ctk.CTkFrame):
    def __init__(self, master, title: str):
        super().__init__(master, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=18, weight="bold"), text_color=PALETTE["ink_900"]).grid(
            row=0, column=0, sticky="w", padx=18, pady=(18, 12)
        )
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color=PALETTE["surface_1"])
        self.list_frame.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

    def render_items(self, items: list[dict], mode: str = "status"):
        for child in self.list_frame.winfo_children():
            child.destroy()
        if not items:
            ctk.CTkLabel(self.list_frame, text="No items to show right now.", text_color=PALETTE["ink_700"]).pack(anchor="w", padx=8, pady=8)
            return
        for item in items:
            frame = ctk.CTkFrame(self.list_frame, fg_color=PALETTE["surface_0"], border_width=1, border_color=PALETTE["border_soft"])
            frame.pack(fill="x", padx=4, pady=6)
            full_text = f"{item['title']}\n{item.get('opportunity_title') or ''}\n{item.get('deadline') or '-'}"
            title_label = ctk.CTkLabel(
                frame,
                text=truncate_text(item["title"], 44),
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=PALETTE["ink_900"],
                anchor="w",
            )
            title_label.pack(fill="x", padx=12, pady=(12, 4))
            badge_text = item.get("health_status") if mode == "health" else item.get("manual_status")
            sub = join_meta(item.get("opportunity_title") or "", badge_text or "", item.get("deadline") or "-")
            sub_label = ctk.CTkLabel(frame, text=truncate_text(sub, 64), text_color=PALETTE["ink_700"], anchor="w")
            sub_label.pack(fill="x", padx=12, pady=(0, 12))
            HoverTip(frame, full_text)
            HoverTip(title_label, full_text)
            HoverTip(sub_label, full_text)


class BaseModalDialog(ctk.CTkToplevel):
    def __init__(self, app: TaskMNGApp, title: str, geometry: str, min_size: tuple[int, int]):
        super().__init__(app)
        self.app = app
        app.apply_window_icon(self)
        self.title(title)
        self.geometry(geometry)
        self.minsize(*min_size)
        self.configure(fg_color=PALETTE["surface_0"])
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grab_set()
        self.transient(app)
        self.lift()
        self.focus_force()

        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.body.grid(row=0, column=0, sticky="nsew", padx=20, pady=(20, 10))
        self.footer = ctk.CTkFrame(self, fg_color=PALETTE["surface_0"], corner_radius=0)
        self.footer.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 20))


class OpportunityDialog(BaseModalDialog):
    def __init__(self, app: TaskMNGApp, on_submit, initial_data: dict | None = None, dialog_title: str = "New Opportunity"):
        super().__init__(app, title=dialog_title, geometry="560x700", min_size=(520, 620))
        self.on_submit = on_submit
        self.initial_data = initial_data or {}
        self.inputs: dict[str, object] = {}

        pipeline_values = app.master_data_service.pipeline_statuses() or PIPELINE_STATUSES
        current_pipeline = self.initial_data.get("pipeline_status")
        stage_values = app.master_data_service.priority_stages() or PRIORITY_STAGES
        current_stage = self.initial_data.get("priority_stage")
        self.default_pipeline_status = current_pipeline or pipeline_values[0]
        self.default_priority_stage = current_stage or stage_values[0]

        self._add_entry("title", "Title", self.initial_data.get("title"))
        self._add_entry("department_name", "Department", self.initial_data.get("department_name"))
        self._add_entry("external_pic_name", "External PIC", self.initial_data.get("external_pic_name"))
        self._add_currency_entry("expected_revenue", "Doanh thu du kien", self.initial_data.get("expected_revenue"))
        self._add_date_picker("target_start_time", "Target start time", self.initial_data.get("target_start_time"), dialog_title="Select Target Start Time")
        self._add_textbox("detail", "Detail", height=160, initial_value=self.initial_data.get("detail"))

        ctk.CTkLabel(
            self.body,
            text="Stage-status pairs are managed in the opportunity detail workspace.",
            text_color=PALETTE["ink_700"],
            wraplength=460,
            justify="left",
        ).pack(anchor="w", padx=6, pady=(18, 6))

        ctk.CTkButton(
            self.footer,
            text="Save Opportunity",
            height=42,
            fg_color=PALETTE["primary_500"],
            hover_color=PALETTE["primary_700"],
            command=self.submit,
        ).pack(fill="x", padx=4, pady=4)

    def _add_entry(self, key: str, label: str, initial_value: str | None = None):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(18, 6))
        entry = ctk.CTkEntry(self.body, height=38)
        entry.pack(fill="x", padx=6)
        if initial_value:
            entry.insert(0, initial_value)
        self.inputs[key] = entry

    def _add_option(self, key: str, label: str, values: list[str], current_value: str):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(18, 6))
        option = ctk.CTkOptionMenu(self.body, values=list(values))
        option.pack(fill="x", padx=6)
        option.set(current_value)
        self.inputs[key] = option

    def _add_textbox(self, key: str, label: str, height: int, initial_value: str | None = None):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(18, 6))
        text = ctk.CTkTextbox(self.body, height=height)
        text.pack(fill="both", padx=6, pady=(0, 8))
        if initial_value:
            text.insert("1.0", initial_value)
        self.inputs[key] = text

    def _add_date_picker(self, key: str, label: str, initial_value: str | None = None, dialog_title: str = "Select date"):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(18, 6))
        field = DatePickerField(self.body, self.app, initial_value=initial_value, dialog_title=dialog_title)
        field.pack(fill="x", padx=6)
        self.inputs[key] = field

    def _add_currency_entry(self, key: str, label: str, initial_value: str | None = None):
        self._add_entry(key, label, format_opportunity_revenue(initial_value))

    def submit(self):
        payload = {
            "title": self.inputs["title"].get(),
            "department_name": self.inputs["department_name"].get(),
            "external_pic_name": self.inputs["external_pic_name"].get(),
            "expected_revenue": self.inputs["expected_revenue"].get(),
            "target_start_time": self.inputs["target_start_time"].get(),
            "pipeline_status": self.default_pipeline_status,
            "priority_stage": self.default_priority_stage,
            "detail": self.inputs["detail"].get("1.0", tk.END).strip(),
        }
        try:
            self.on_submit(payload)
            self.destroy()
        except ValidationError:
            pass


class TextInputDialog(ctk.CTkToplevel):
    def __init__(self, app: TaskMNGApp, title: str, field_label: str, on_submit, initial_value: str = ""):
        super().__init__(app)
        app.apply_window_icon(self)
        self.on_submit = on_submit
        self.title(title)
        self.geometry("420x190")
        self.configure(fg_color=PALETTE["surface_0"])
        self.grab_set()
        self.transient(app)
        self.lift()
        ctk.CTkLabel(self, text=field_label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=24, pady=(24, 8))
        self.entry = ctk.CTkEntry(self, height=38)
        self.entry.pack(fill="x", padx=24)
        if initial_value:
            self.entry.insert(0, initial_value)
        ctk.CTkButton(
            self,
            text="Save",
            height=42,
            fg_color=PALETTE["primary_500"],
            hover_color=PALETTE["primary_700"],
            command=self.submit,
        ).pack(fill="x", padx=24, pady=24)

    def submit(self):
        try:
            self.on_submit(self.entry.get())
            self.destroy()
        except ValidationError:
            pass


class ConfirmDialog(ctk.CTkToplevel):
    def __init__(self, app: TaskMNGApp, title: str, message: str, confirm_label: str, on_confirm):
        super().__init__(app)
        app.apply_window_icon(self)
        self.on_confirm = on_confirm
        self.title(title)
        self.geometry("440x210")
        self.configure(fg_color=PALETTE["surface_0"])
        self.grab_set()
        self.transient(app)
        self.lift()
        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=18, weight="bold"), text_color=PALETTE["ink_900"]).pack(anchor="w", padx=24, pady=(24, 10))
        ctk.CTkLabel(self, text=message, justify="left", text_color=PALETTE["ink_700"], wraplength=360).pack(anchor="w", padx=24)
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=24, pady=24)
        ctk.CTkButton(actions, text="Cancel", fg_color=PALETTE["surface_2"], text_color=PALETTE["ink_900"], command=self.destroy).pack(
            side="left", expand=True, fill="x", padx=(0, 8)
        )
        ctk.CTkButton(actions, text=confirm_label, fg_color=PALETTE["danger"], hover_color="#B94E66", command=self.submit).pack(
            side="left", expand=True, fill="x", padx=(8, 0)
        )

    def submit(self):
        try:
            self.on_confirm()
            self.destroy()
        except ValidationError:
            pass


class CalendarDialog(ctk.CTkToplevel):
    def __init__(self, app: TaskMNGApp, title: str, initial_value: str | None, on_submit):
        super().__init__(app)
        app.apply_window_icon(self)
        self.on_submit = on_submit
        self.title(title)
        self.geometry("320x360")
        self.resizable(False, False)
        self.configure(fg_color=PALETTE["surface_0"])
        self.grab_set()
        self.transient(app)
        self.lift()

        selected_date = None
        if initial_value:
            try:
                selected_date = datetime.fromisoformat(initial_value).date()
            except ValueError:
                selected_date = None

        ctk.CTkLabel(
            self,
            text="Select date",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=PALETTE["ink_900"],
        ).pack(anchor="w", padx=20, pady=(20, 10))

        self.calendar = Calendar(
            self,
            selectmode="day",
            date_pattern="yyyy-mm-dd",
            background=PALETTE["primary_700"],
            foreground="white",
            headersbackground=PALETTE["primary_500"],
            headersforeground="white",
            selectbackground=PALETTE["primary_500"],
            normalbackground="white",
            normalforeground=PALETTE["ink_900"],
            weekendbackground="white",
            weekendforeground=PALETTE["ink_900"],
            bordercolor=PALETTE["border_soft"],
        )
        self.calendar.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        if selected_date:
            self.calendar.selection_set(selected_date)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(0, 20))
        ctk.CTkButton(
            actions,
            text="Cancel",
            fg_color=PALETTE["surface_2"],
            text_color=PALETTE["ink_900"],
            command=self.destroy,
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))
        ctk.CTkButton(
            actions,
            text="Select",
            fg_color=PALETTE["primary_500"],
            hover_color=PALETTE["primary_700"],
            command=self.submit,
        ).pack(side="left", expand=True, fill="x", padx=(6, 0))

    def submit(self):
        self.on_submit(self.calendar.get_date())
        self.destroy()


class DatePickerField(ctk.CTkFrame):
    def __init__(
        self,
        master,
        app: TaskMNGApp,
        initial_value: str | None = None,
        placeholder: str = "YYYY-MM-DD",
        dialog_title: str = "Select date",
    ):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.dialog_title = dialog_title
        self.value_var = tk.StringVar(value=initial_value or "")
        self.grid_columnconfigure(0, weight=1)

        self.entry = ctk.CTkEntry(self, textvariable=self.value_var, height=38, placeholder_text=placeholder)
        self.entry.grid(row=0, column=0, sticky="ew")
        self.entry.configure(state="readonly")

        self.pick_button = ctk.CTkButton(
            self,
            text="Calendar",
            width=86,
            height=38,
            fg_color=PALETTE["surface_2"],
            text_color=PALETTE["ink_900"],
            hover_color=PALETTE["border_soft"],
            command=self.open_picker,
        )
        self.pick_button.grid(row=0, column=1, padx=(8, 0))

        self.clear_button = ctk.CTkButton(
            self,
            text="Clear",
            width=62,
            height=38,
            fg_color=PALETTE["surface_2"],
            text_color=PALETTE["ink_900"],
            hover_color=PALETTE["border_soft"],
            command=self.clear,
        )
        self.clear_button.grid(row=0, column=2, padx=(8, 0))

    def open_picker(self):
        CalendarDialog(self.app, title=self.dialog_title, initial_value=self.get() or None, on_submit=self.set)

    def get(self) -> str:
        return self.value_var.get().strip()

    def set(self, value: str):
        self.entry.configure(state="normal")
        self.value_var.set(value)
        self.entry.configure(state="readonly")

    def clear(self):
        self.set("")


class StageDialog(BaseModalDialog):
    def __init__(self, app: TaskMNGApp, on_submit, initial_data: dict | None = None, dialog_title: str = "Add Stage-Status"):
        super().__init__(app, title=dialog_title, geometry="520x420", min_size=(480, 360))
        self.on_submit = on_submit
        self.initial_data = initial_data or {}
        self.inputs: dict[str, object] = {}

        stage_values = app.master_data_service.priority_stages(include_inactive=True) or PRIORITY_STAGES
        current_stage = self.initial_data.get("stage_name") or self.initial_data.get("name")
        if current_stage and current_stage not in stage_values:
            stage_values = stage_values + [current_stage]
        status_values = app.master_data_service.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        current_status = self.initial_data.get("stage_status") or self.initial_data.get("phase_status")
        if current_status and current_status not in status_values:
            status_values = status_values + [current_status]

        self._add_combo("stage_name", "Stage", stage_values, current_stage or stage_values[0])
        self._add_option("stage_status", "Stage Status", status_values, current_status or status_values[0])
        self._add_textbox("description", "Description", height=120, initial_value=self.initial_data.get("description"))

        ctk.CTkButton(
            self.footer,
            text="Save Stage-Status",
            height=42,
            fg_color=PALETTE["primary_500"],
            hover_color=PALETTE["primary_700"],
            command=self.submit,
        ).pack(fill="x", padx=4, pady=4)

    def _add_combo(self, key: str, label: str, values: list[str], initial_value: str):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        combo = ctk.CTkComboBox(self.body, values=values or [""])
        combo.pack(fill="x", padx=6)
        combo.set(initial_value)
        self.inputs[key] = combo

    def _add_option(self, key: str, label: str, values: list[str], current_value: str):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        option = ctk.CTkOptionMenu(self.body, values=list(values))
        option.pack(fill="x", padx=6)
        option.set(current_value)
        self.inputs[key] = option

    def _add_textbox(self, key: str, label: str, height: int, initial_value: str | None = None):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        text = ctk.CTkTextbox(self.body, height=height)
        text.pack(fill="both", padx=6, pady=(0, 8))
        if initial_value:
            text.insert("1.0", initial_value)
        self.inputs[key] = text

    def submit(self):
        payload = {
            "stage_name": self.inputs["stage_name"].get(),
            "stage_status": self.inputs["stage_status"].get(),
            "description": self.inputs["description"].get("1.0", tk.END).strip(),
        }
        try:
            self.on_submit(payload)
            self.destroy()
        except ValidationError:
            pass


class TaskDialog(BaseModalDialog):
    def __init__(
        self,
        app: TaskMNGApp,
        on_submit,
        stage_options: list[tuple[str, int]],
        selected_stage_id: int,
        initial_data: dict | None = None,
        dialog_title: str = "Add Task",
    ):
        super().__init__(app, title=dialog_title, geometry="560x780", min_size=(520, 680))
        self.on_submit = on_submit
        self.initial_data = initial_data or {}
        self.stage_options = stage_options
        self.stage_name_to_id = {name: stage_id for name, stage_id in stage_options}
        self.inputs: dict[str, object] = {}

        user_values = [user["display_name"] for user in app.user_service.list_users()]
        status_values = app.master_data_service.task_statuses() or MANUAL_STATUSES
        current_status = self.initial_data.get("manual_status")
        if current_status and current_status not in status_values:
            status_values = status_values + [current_status]
        current_owner = self.initial_data.get("owner_name")
        if current_owner and current_owner not in user_values:
            user_values = user_values + [current_owner]
        current_pic = self.initial_data.get("pic_name")
        if current_pic and current_pic not in user_values:
            user_values = user_values + [current_pic]

        selected_stage_name = next((name for name, stage_id in stage_options if stage_id == selected_stage_id), stage_options[0][0])

        self._add_option("stage_name", "Stage", [name for name, _stage_id in stage_options], self.initial_data.get("stage_label") or selected_stage_name)
        self._add_entry("title", "Task title", self.initial_data.get("title"))
        self._add_combo("owner_name", "Owner", user_values, self.initial_data.get("owner_name"))
        self._add_combo("pic_name", "PIC", user_values, self.initial_data.get("pic_name"))
        self._add_option("manual_status", "Manual status", status_values, current_status or status_values[0])
        self._add_date_field("deadline", "Deadline", self.initial_data.get("deadline"))
        self._add_entry("next_action", "Next action", self.initial_data.get("next_action"))
        self._add_textbox("latest_update_summary", "Latest update summary", height=180, initial_value=self.initial_data.get("latest_update_summary"))

        ctk.CTkButton(
            self.footer,
            text="Save Task",
            height=42,
            fg_color=PALETTE["primary_500"],
            hover_color=PALETTE["primary_700"],
            command=self.submit,
        ).pack(fill="x", padx=4, pady=4)

    def _add_entry(self, key: str, label: str, initial_value: str | None = None):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        entry = ctk.CTkEntry(self.body, height=38)
        entry.pack(fill="x", padx=6)
        if initial_value:
            entry.insert(0, initial_value)
        self.inputs[key] = entry

    def _add_date_field(self, key: str, label: str, initial_value: str | None = None):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        field = DatePickerField(self.body, self.app, initial_value=initial_value, dialog_title="Select Deadline")
        field.pack(fill="x", padx=6)
        self.inputs[key] = field

    def _add_combo(self, key: str, label: str, values: list[str], initial_value: str | None = None):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        combo = ctk.CTkComboBox(self.body, values=values or [""])
        combo.pack(fill="x", padx=6)
        combo.set(initial_value or "")
        self.inputs[key] = combo

    def _add_option(self, key: str, label: str, values: list[str], current_value: str):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        option = ctk.CTkOptionMenu(self.body, values=list(values))
        option.pack(fill="x", padx=6)
        option.set(current_value)
        self.inputs[key] = option

    def _add_textbox(self, key: str, label: str, height: int, initial_value: str | None = None):
        ctk.CTkLabel(self.body, text=label, text_color=PALETTE["ink_700"]).pack(anchor="w", padx=6, pady=(16, 6))
        text = ctk.CTkTextbox(self.body, height=height)
        text.pack(fill="both", padx=6, pady=(0, 8))
        if initial_value:
            text.insert("1.0", initial_value)
        self.inputs[key] = text

    def submit(self):
        stage_name = self.inputs["stage_name"].get()
        payload = {
            "phase_id": self.stage_name_to_id[stage_name],
            "title": self.inputs["title"].get(),
            "owner_name": self.inputs["owner_name"].get(),
            "pic_name": self.inputs["pic_name"].get(),
            "manual_status": self.inputs["manual_status"].get(),
            "deadline": self.inputs["deadline"].get() or None,
            "next_action": self.inputs["next_action"].get(),
            "priority": self.initial_data.get("priority", TASK_PRIORITIES[1]),
            "latest_update_summary": self.inputs["latest_update_summary"].get("1.0", tk.END).strip(),
        }
        try:
            self.on_submit(payload)
            self.destroy()
        except ValidationError:
            pass
