import asyncio
import logging
import os
import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from typing import Optional

import customtkinter as ctk
import pystray
from dotenv import dotenv_values, set_key
from PIL import Image, ImageDraw

import database
import monitor

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
LOG_FILE = BASE_DIR / "monitor.log"
os.chdir(BASE_DIR)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class QueueLogHandler(logging.Handler):
    def __init__(self, log_queue: queue.Queue) -> None:
        super().__init__()
        self.log_queue = log_queue
        self.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S")
        )

    def emit(self, record: logging.LogRecord) -> None:
        self.log_queue.put(self.format(record))


def create_tray_icon(color: str) -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, size - 6, size - 6), fill=color, outline="#ffffff", width=3)
    return img


def format_brl(value: Optional[float]) -> str:
    if value is None:
        return "—"
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class PromoMonitorApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        database.init_db()

        self.title("Telegram Promo Monitor")
        self.geometry("1080x680")
        self.minsize(900, 560)
        self.protocol("WM_DELETE_WINDOW", self.hide_to_tray)

        # Logging setup (file + UI queue)
        self.log_queue: queue.Queue[str] = queue.Queue()
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.INFO)
        file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
        )
        root_logger.addHandler(file_handler)
        root_logger.addHandler(QueueLogHandler(self.log_queue))

        # Monitor thread state
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.stop_event: Optional[asyncio.Event] = None
        self.monitor_thread: Optional[threading.Thread] = None
        self.status_text = "Parado"

        # Keywords state (for Settings UI)
        self.keywords: list[str] = []

        # Tray icon
        self.tray_icon = pystray.Icon(
            "telegram-promo-monitor",
            create_tray_icon("#6b7280"),
            "Monitor de Promoções (Parado)",
            menu=pystray.Menu(
                pystray.MenuItem("Abrir painel", self._tray_show, default=True),
                pystray.MenuItem("Testar ntfy", self._tray_test_ntfy),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Sair", self._tray_quit),
            ),
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

        self._build_layout()
        self.load_env_into_ui()
        self.refresh_history()
        self.refresh_stats()
        self._poll_logs()

        # Inicia o monitor automaticamente se o .env já existir
        if ENV_FILE.exists():
            self.start_monitor()

    # ── Layout ────────────────────────────────────────────────────────────
    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        sidebar = ctk.CTkFrame(self, width=210, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(6, weight=1)

        ctk.CTkLabel(
            sidebar,
            text="Promo Monitor",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, padx=20, pady=(24, 6), sticky="w")

        self.status_badge = ctk.CTkLabel(
            sidebar,
            text="● Parado",
            text_color="#9ca3af",
            font=ctk.CTkFont(size=13),
        )
        self.status_badge.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")

        self.nav_buttons = {}
        nav_items = [
            ("history", "Histórico"),
            ("stats", "Preços & Média"),
            ("settings", "Configurações"),
            ("logs", "Logs"),
        ]
        for idx, (key, label) in enumerate(nav_items, start=2):
            btn = ctk.CTkButton(
                sidebar,
                text=label,
                anchor="w",
                fg_color="transparent",
                text_color="#e5e7eb",
                hover_color="#374151",
                height=38,
                command=lambda k=key: self.show_tab(k),
            )
            btn.grid(row=idx, column=0, padx=12, pady=3, sticky="ew")
            self.nav_buttons[key] = btn

        # Bottom controls
        self.toggle_btn = ctk.CTkButton(
            sidebar,
            text="Iniciar Monitor",
            fg_color="#16a34a",
            hover_color="#15803d",
            command=self.toggle_monitor,
        )
        self.toggle_btn.grid(row=7, column=0, padx=16, pady=(10, 6), sticky="ew")

        ctk.CTkButton(
            sidebar,
            text="Testar ntfy",
            fg_color="#374151",
            hover_color="#4b5563",
            command=self.test_ntfy_async,
        ).grid(row=8, column=0, padx=16, pady=(0, 20), sticky="ew")

        # Content container
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.tabs: dict[str, ctk.CTkFrame] = {
            "history": self._build_history_tab(),
            "stats": self._build_stats_tab(),
            "settings": self._build_settings_tab(),
            "logs": self._build_logs_tab(),
        }
        self.show_tab("history")

    def show_tab(self, key: str) -> None:
        for k, frame in self.tabs.items():
            if k == key:
                frame.grid(row=0, column=0, sticky="nsew")
                self.nav_buttons[k].configure(fg_color="#1f6aa5")
            else:
                frame.grid_forget()
                self.nav_buttons[k].configure(fg_color="transparent")

        if key == "history":
            self.refresh_history()
        elif key == "stats":
            self.refresh_stats()

    # ── Histórico Tab ─────────────────────────────────────────────────────
    def _build_history_tab(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        # Header + Search bar
        bar = ctk.CTkFrame(frame)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        bar.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            bar, placeholder_text="Buscar por modelo, cupom, palavra-chave..."
        )
        self.search_entry.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        self.search_entry.bind("<Return>", lambda _: self.refresh_history())

        self.chat_filter = ctk.CTkOptionMenu(
            bar, values=["Todos"], width=170, command=lambda _: self.refresh_history()
        )
        self.chat_filter.grid(row=0, column=1, padx=(0, 8), pady=10)

        self.max_price_entry = ctk.CTkEntry(bar, placeholder_text="Preço máx", width=100)
        self.max_price_entry.grid(row=0, column=2, padx=(0, 8), pady=10)
        self.max_price_entry.bind("<Return>", lambda _: self.refresh_history())

        ctk.CTkButton(bar, text="Buscar", width=90, command=self.refresh_history).grid(
            row=0, column=3, padx=(0, 10), pady=10
        )

        # Summary strip
        self.summary_label = ctk.CTkLabel(
            frame,
            text="Carregando...",
            anchor="w",
            text_color="#9ca3af",
            font=ctk.CTkFont(size=12),
        )
        self.summary_label.grid(row=1, column=0, sticky="ew", pady=(0, 6), padx=4)

        # Scrollable promo list
        self.history_scroll = ctk.CTkScrollableFrame(frame)
        self.history_scroll.grid(row=2, column=0, sticky="nsew")
        self.history_scroll.grid_columnconfigure(0, weight=1)
        return frame

    def refresh_history(self) -> None:
        query = self.search_entry.get().strip()
        chat = self.chat_filter.get()
        max_price_raw = self.max_price_entry.get().strip().replace(",", ".")
        max_price = None
        if max_price_raw:
            try:
                max_price = float(max_price_raw)
            except ValueError:
                max_price = None

        chats = ["Todos"] + database.get_distinct_chats()
        self.chat_filter.configure(values=chats)
        if chat not in chats:
            self.chat_filter.set("Todos")
            chat = "Todos"

        promos = database.search_promos(
            query=query, chat_title=chat, max_price=max_price, limit=150
        )
        prices = [p["price"] for p in promos if p["price"] is not None]
        if prices:
            self.summary_label.configure(
                text=f"{len(promos)} promoções  |  Mín: {format_brl(min(prices))}  |  Média: {format_brl(sum(prices)/len(prices))}  |  Máx: {format_brl(max(prices))}"
            )
        else:
            self.summary_label.configure(text=f"{len(promos)} promoções encontradas")

        for widget in self.history_scroll.winfo_children():
            widget.destroy()

        if not promos:
            ctk.CTkLabel(
                self.history_scroll,
                text="Nenhuma promoção registrada ainda.",
                text_color="#9ca3af",
            ).grid(row=0, column=0, pady=40)
            return

        for idx, p in enumerate(promos):
            card = ctk.CTkFrame(self.history_scroll)
            card.grid(row=idx, column=0, sticky="ew", pady=4, padx=4)
            card.grid_columnconfigure(0, weight=1)

            header = ctk.CTkFrame(card, fg_color="transparent")
            header.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))
            header.grid_columnconfigure(0, weight=1)

            title_parts = [p["chat_title"], p["created_at"].replace("T", " ")]
            ctk.CTkLabel(
                header,
                text="  •  ".join(title_parts),
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#93c5fd",
                anchor="w",
            ).grid(row=0, column=0, sticky="w")

            badges = []
            if p["price"] is not None:
                badges.append(format_brl(p["price"]))
            if p["coupon"]:
                badges.append(f"Cupom: {p['coupon']}")
            if badges:
                ctk.CTkLabel(
                    header,
                    text="  |  ".join(badges),
                    font=ctk.CTkFont(size=12, weight="bold"),
                    text_color="#4ade80",
                ).grid(row=0, column=1, padx=(8, 0))

            snippet = p["text"].strip()
            if len(snippet) > 260:
                snippet = snippet[:260] + "..."
            ctk.CTkLabel(
                card,
                text=snippet,
                justify="left",
                anchor="w",
                wraplength=740,
            ).grid(row=1, column=0, sticky="ew", padx=12, pady=4)

            footer = ctk.CTkFrame(card, fg_color="transparent")
            footer.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 8))
            footer.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                footer,
                text=f"Tags: {p['matched_keywords'] or '—'}",
                text_color="#9ca3af",
                font=ctk.CTkFont(size=11),
                anchor="w",
            ).grid(row=0, column=0, sticky="w")

            if p["url"]:
                ctk.CTkButton(
                    footer,
                    text="Abrir link",
                    width=84,
                    height=26,
                    command=lambda u=p["url"]: webbrowser.open(u),
                ).grid(row=0, column=1, padx=(6, 0))

            ctk.CTkButton(
                footer,
                text="Excluir",
                width=68,
                height=26,
                fg_color="#7f1d1d",
                hover_color="#991b1b",
                command=lambda pid=p["id"]: self._delete_promo(pid),
            ).grid(row=0, column=2, padx=(6, 0))

    def _delete_promo(self, promo_id: int) -> None:
        database.delete_promo(promo_id)
        self.refresh_history()
        self.refresh_stats()

    # ── Estatísticas / Histórico de Preço Tab ──────────────────────────────
    def _build_stats_tab(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        bar = ctk.CTkFrame(frame)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        bar.grid_columnconfigure(0, weight=1)

        self.stats_query_entry = ctk.CTkEntry(
            bar, placeholder_text="Filtrar produto/termo para histórico de preço (ex: 25g64, oled, 240hz)"
        )
        self.stats_query_entry.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        self.stats_query_entry.bind("<Return>", lambda _: self.refresh_stats())

        ctk.CTkButton(bar, text="Calcular", width=100, command=self.refresh_stats).grid(
            row=0, column=1, padx=(0, 10), pady=10
        )

        # Metric cards
        metrics = ctk.CTkFrame(frame, fg_color="transparent")
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for i in range(4):
            metrics.grid_columnconfigure(i, weight=1)

        self.metric_labels: dict[str, ctk.CTkLabel] = {}
        for i, (key, title, color) in enumerate(
            [
                ("count", "Registros c/ preço", "#e5e7eb"),
                ("min", "Menor preço", "#4ade80"),
                ("avg", "Preço médio", "#60a5fa"),
                ("max", "Maior preço", "#f87171"),
            ]
        ):
            card = ctk.CTkFrame(metrics)
            card.grid(row=0, column=i, sticky="ew", padx=4)
            ctk.CTkLabel(card, text=title, text_color="#9ca3af", font=ctk.CTkFont(size=12)).pack(
                pady=(12, 2)
            )
            val = ctk.CTkLabel(
                card, text="—", text_color=color, font=ctk.CTkFont(size=20, weight="bold")
            )
            val.pack(pady=(0, 12))
            self.metric_labels[key] = val

        # Pure tk Canvas chart (no matplotlib dependency)
        chart_frame = ctk.CTkFrame(frame)
        chart_frame.grid(row=2, column=0, sticky="nsew")
        chart_frame.grid_rowconfigure(0, weight=1)
        chart_frame.grid_columnconfigure(0, weight=1)

        self.chart_canvas = tk.Canvas(
            chart_frame, bg="#1f2937", highlightthickness=0
        )
        self.chart_canvas.grid(row=0, column=0, sticky="nsew", padx=12, pady=12)
        self.chart_canvas.bind("<Configure>", lambda _: self.refresh_stats())
        return frame

    def refresh_stats(self) -> None:
        query = self.stats_query_entry.get().strip()
        stats = database.get_price_stats(query=query)

        self.metric_labels["count"].configure(text=str(stats["count"]))
        self.metric_labels["min"].configure(text=format_brl(stats["min"]))
        self.metric_labels["avg"].configure(text=format_brl(stats["avg"]))
        self.metric_labels["max"].configure(text=format_brl(stats["max"]))

        c = self.chart_canvas
        c.delete("all")
        w = max(c.winfo_width(), 300)
        h = max(c.winfo_height(), 200)
        pad_l, pad_r, pad_t, pad_b = 75, 25, 25, 35

        series = stats["series"]
        if not series:
            c.create_text(
                w / 2,
                h / 2,
                text="Sem dados de preço para exibir",
                fill="#9ca3af",
                font=("Segoe UI", 12),
            )
            return

        prices = [r["price"] for r in series]
        p_min, p_max = min(prices), max(prices)
        if p_min == p_max:
            p_min *= 0.9
            p_max *= 1.1

        # Grid + Y labels
        for i in range(5):
            y = pad_t + (h - pad_t - pad_b) * (i / 4)
            val = p_max - (p_max - p_min) * (i / 4)
            c.create_line(pad_l, y, w - pad_r, y, fill="#374151")
            c.create_text(
                pad_l - 8, y, text=format_brl(val), fill="#9ca3af", anchor="e", font=("Segoe UI", 9)
            )

        # Average dashed line
        avg = stats["avg"]
        avg_y = pad_t + (h - pad_t - pad_b) * ((p_max - avg) / (p_max - p_min))
        c.create_line(pad_l, avg_y, w - pad_r, avg_y, fill="#60a5fa", dash=(4, 4), width=1)

        # Points & line
        n = len(series)
        pts = []
        for i, r in enumerate(series):
            x = pad_l + (w - pad_l - pad_r) * (i / (n - 1) if n > 1 else 0.5)
            y = pad_t + (h - pad_t - pad_b) * ((p_max - r["price"]) / (p_max - p_min))
            pts.append((x, y, r))

        if len(pts) >= 2:
            flat = [coord for x, y, _ in pts for coord in (x, y)]
            c.create_line(*flat, fill="#4ade80", width=2)

        for x, y, r in pts:
            c.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#4ade80", outline="#111827")

        # First and last date labels
        c.create_text(
            pad_l, h - 14, text=series[0]["created_at"][:10], fill="#9ca3af", anchor="w", font=("Segoe UI", 9)
        )
        if n > 1:
            c.create_text(
                w - pad_r, h - 14, text=series[-1]["created_at"][:10], fill="#9ca3af", anchor="e", font=("Segoe UI", 9)
            )

    # ── Configurações Tab ─────────────────────────────────────────────────
    def _build_settings_tab(self) -> ctk.CTkFrame:
        frame = ctk.CTkScrollableFrame(self.container)
        frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            frame, text="Variáveis de Ambiente (.env)", font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 12))

        self.env_entries: dict[str, ctk.CTkEntry] = {}
        fields = [
            ("TELEGRAM_API_ID", "Telegram API ID", False),
            ("TELEGRAM_API_HASH", "Telegram API Hash", True),
            ("NTFY_TOPIC", "Tópico ntfy.sh", False),
            ("TELEGRAM_FOLDER", "Pasta do Telegram (ex: Promo)", False),
            ("ALLOWED_CHATS", "Chats permitidos (opcional, vírgula)", False),
        ]
        for idx, (key, label, is_secret) in enumerate(fields, start=1):
            ctk.CTkLabel(frame, text=label, anchor="w").grid(
                row=idx, column=0, sticky="w", padx=12, pady=6
            )
            entry = ctk.CTkEntry(frame, show="*" if is_secret else "")
            entry.grid(row=idx, column=1, sticky="ew", padx=12, pady=6)
            self.env_entries[key] = entry

        # Keywords manager
        ctk.CTkLabel(
            frame, text="Palavras-chave", font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=7, column=0, columnspan=2, sticky="w", padx=12, pady=(20, 8))

        kw_bar = ctk.CTkFrame(frame, fg_color="transparent")
        kw_bar.grid(row=8, column=0, columnspan=2, sticky="ew", padx=12)
        kw_bar.grid_columnconfigure(0, weight=1)

        self.new_kw_entry = ctk.CTkEntry(
            kw_bar, placeholder_text="Adicionar palavra-chave (ex: 300hz, mini led, oled)"
        )
        self.new_kw_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.new_kw_entry.bind("<Return>", lambda _: self.add_keyword())

        ctk.CTkButton(kw_bar, text="Adicionar", width=100, command=self.add_keyword).grid(
            row=0, column=1
        )

        self.kw_list_frame = ctk.CTkFrame(frame)
        self.kw_list_frame.grid(row=9, column=0, columnspan=2, sticky="ew", padx=12, pady=10)

        self.save_feedback = ctk.CTkLabel(frame, text="", text_color="#4ade80")
        self.save_feedback.grid(row=10, column=0, columnspan=2, sticky="w", padx=12)

        ctk.CTkButton(
            frame,
            text="Salvar e Reiniciar Monitor",
            height=38,
            command=self.save_env_and_restart,
        ).grid(row=11, column=0, columnspan=2, sticky="w", padx=12, pady=(6, 16))
        return frame

    def load_env_into_ui(self) -> None:
        values = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
        for key, entry in self.env_entries.items():
            entry.delete(0, "end")
            entry.insert(0, str(values.get(key) or ""))

        kw_raw = str(values.get("KEYWORDS") or "")
        self.keywords = [k.strip() for k in kw_raw.split(",") if k.strip()]
        self._render_keywords()

    def _render_keywords(self) -> None:
        for w in self.kw_list_frame.winfo_children():
            w.destroy()
        if not self.keywords:
            ctk.CTkLabel(
                self.kw_list_frame, text="Nenhuma palavra-chave configurada.", text_color="#9ca3af"
            ).pack(pady=10)
            return

        row_frame = None
        for idx, kw in enumerate(self.keywords):
            if idx % 4 == 0:
                row_frame = ctk.CTkFrame(self.kw_list_frame, fg_color="transparent")
                row_frame.pack(fill="x", padx=6, pady=4)
            chip = ctk.CTkButton(
                row_frame,
                text=f"{kw}  ✕",
                height=28,
                width=110,
                fg_color="#374151",
                hover_color="#7f1d1d",
                command=lambda k=kw: self.remove_keyword(k),
            )
            chip.pack(side="left", padx=4)

    def add_keyword(self) -> None:
        kw = self.new_kw_entry.get().strip()
        if kw and kw.lower() not in {k.lower() for k in self.keywords}:
            self.keywords.append(kw)
            self._render_keywords()
        self.new_kw_entry.delete(0, "end")

    def remove_keyword(self, kw: str) -> None:
        self.keywords = [k for k in self.keywords if k != kw]
        self._render_keywords()

    def save_env_and_restart(self) -> None:
        ENV_FILE.touch(exist_ok=True)
        for key, entry in self.env_entries.items():
            set_key(str(ENV_FILE), key, entry.get().strip(), quote_mode="never")
        set_key(str(ENV_FILE), "KEYWORDS", ",".join(self.keywords), quote_mode="never")
        self.save_feedback.configure(text="Salvo! Reiniciando monitor...")
        self.stop_monitor()
        self.after(600, self.start_monitor)

    # ── Logs Tab ──────────────────────────────────────────────────────────
    def _build_logs_tab(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ctk.CTkLabel(top, text="Logs ao vivo", font=ctk.CTkFont(size=15, weight="bold")).pack(
            side="left"
        )
        ctk.CTkButton(
            top,
            text="Limpar",
            width=80,
            height=28,
            fg_color="#374151",
            command=lambda: self.log_box.delete("1.0", "end"),
        ).pack(side="right")

        self.log_box = ctk.CTkTextbox(frame, font=ctk.CTkFont(family="Consolas", size=12))
        self.log_box.grid(row=1, column=0, sticky="nsew")
        return frame

    def _poll_logs(self) -> None:
        try:
            while True:
                line = self.log_queue.get_nowait()
                self.log_box.insert("end", line + "\n")
                self.log_box.see("end")
        except queue.Empty:
            pass
        self.after(300, self._poll_logs)

    # ── Monitor control ───────────────────────────────────────────────────
    def _update_status(self, status: str) -> None:
        def _apply() -> None:
            self.status_text = status
            color_map = {
                "Rodando": "#22c55e",
                "Conectando...": "#f59e0b",
                "Parado": "#6b7280",
            }
            color = color_map.get(status, "#ef4444")
            self.status_badge.configure(text=f"● {status}", text_color=color)
            self.tray_icon.title = f"Monitor de Promoções ({status})"
            self.tray_icon.icon = create_tray_icon(color)
            if status in ("Rodando", "Conectando..."):
                self.toggle_btn.configure(
                    text="Parar Monitor", fg_color="#dc2626", hover_color="#b91c1c"
                )
            else:
                self.toggle_btn.configure(
                    text="Iniciar Monitor", fg_color="#16a34a", hover_color="#15803d"
                )

        self.after(0, _apply)

    def start_monitor(self) -> None:
        if self.monitor_thread and self.monitor_thread.is_alive():
            return
        self._update_status("Conectando...")

        def _worker() -> None:
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            self.stop_event = asyncio.Event()
            try:
                self.loop.run_until_complete(
                    monitor.run_monitor(
                        stop_event=self.stop_event,
                        on_promo=lambda _: self.after(0, self.refresh_history),
                        on_status=self._update_status,
                    )
                )
            except Exception as exc:
                logging.error("Erro no monitor: %s", exc)
                self._update_status("Erro")
            finally:
                self.loop.close()
                self._update_status("Parado")

        self.monitor_thread = threading.Thread(target=_worker, daemon=True)
        self.monitor_thread.start()

    def stop_monitor(self) -> None:
        if self.loop and self.stop_event and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.stop_event.set)

    def toggle_monitor(self) -> None:
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.stop_monitor()
        else:
            self.start_monitor()

    def test_ntfy_async(self) -> None:
        def _send() -> None:
            try:
                cfg = monitor.load_config()
                monitor.send_ntfy_sync(
                    cfg["ntfy_topic"],
                    "TESTE - MONITOR DE PROMOS",
                    "Notificação ntfy.sh funcionando pelo app!",
                    None,
                )
                logging.info("Notificação de teste ntfy enviada.")
            except Exception as exc:
                logging.error("Falha ao enviar teste ntfy: %s", exc)

        threading.Thread(target=_send, daemon=True).start()

    # ── Tray handlers ─────────────────────────────────────────────────────
    def hide_to_tray(self) -> None:
        self.withdraw()

    def _tray_show(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self.after(0, self.deiconify)

    def _tray_test_ntfy(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self.test_ntfy_async()

    def _tray_quit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self.stop_monitor()
        icon.stop()
        self.after(0, self.destroy)


if __name__ == "__main__":
    app = PromoMonitorApp()
    app.mainloop()
