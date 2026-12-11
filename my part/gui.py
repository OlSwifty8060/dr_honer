from datetime import datetime
from tkinter import filedialog, messagebox
import webbrowser
import customtkinter as ctk

from calendar_export import build_google_calendar_url, export_to_ics
from database import TaskRepository
from models import Task


PRIORITY_TO_UI = {
    "low": ("Низкий", "#2e7d32"),
    "medium": ("Средний", "#ed6c02"),
    "high": ("Высокий", "#c62828"),
}

UI_TO_PRIORITY = {
    "Низкий": "low",
    "Средний": "medium",
    "Высокий": "high",
}

FILTER_LABELS = {
    "Все": "all",
    "Активные": "active",
    "Выполненные": "done",
    "Просроченные": "overdue",
}


class TaskFlowApp(ctk.CTk):
    def __init__(self, repo: TaskRepository, on_async_task) -> None:
        super().__init__()
        self.repo = repo
        self.on_async_task = on_async_task
        self.current_filter = "all"

        self.title("TaskFlow — Асинхронный менеджер задач")
        self.geometry("780x580")
        self.minsize(640, 460)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self._build_ui()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        create_frame = ctk.CTkFrame(self)
        create_frame.grid(row=0, column=0, padx=16, pady=(16, 8), sticky="ew")
        create_frame.grid_columnconfigure(0, weight=2)
        create_frame.grid_columnconfigure(1, weight=1)

        self.title_entry = ctk.CTkEntry(
            create_frame, placeholder_text="Название задачи (обязательно)"
        )
        self.title_entry.grid(row=0, column=0, padx=(10, 6), pady=(10, 6), sticky="ew")

        self.deadline_entry = ctk.CTkEntry(
            create_frame, placeholder_text="Дедлайн: ГГГГ-ММ-ДД ЧЧ:ММ"
        )
        self.deadline_entry.grid(row=0, column=1, padx=6, pady=(10, 6), sticky="ew")

        self.priority_menu = ctk.CTkOptionMenu(
            create_frame, values=["Низкий", "Средний", "Высокий"]
        )
        self.priority_menu.set("Средний")
        self.priority_menu.grid(row=0, column=2, padx=(6, 10), pady=(10, 6))

        self.desc_entry = ctk.CTkEntry(
            create_frame, placeholder_text="Описание или заметка к задаче (необязательно)"
        )
        self.desc_entry.grid(
            row=1, column=0, columnspan=2, padx=(10, 6), pady=(0, 10), sticky="ew"
        )

        self.add_btn = ctk.CTkButton(
            create_frame, text="Добавить задачу", command=self._handle_add_task
        )
        self.add_btn.grid(row=1, column=2, padx=(6, 10), pady=(0, 10))

        toolbar_frame = ctk.CTkFrame(self, fg_color="transparent")
        toolbar_frame.grid(row=1, column=0, padx=16, pady=4, sticky="ew")
        toolbar_frame.grid_columnconfigure(0, weight=1)

        self.filter_seg = ctk.CTkSegmentedButton(
            toolbar_frame,
            values=list(FILTER_LABELS.keys()),
            command=self._handle_filter_change,
        )
        self.filter_seg.set("Все")
        self.filter_seg.grid(row=0, column=0, sticky="w")

        self.export_btn = ctk.CTkButton(
            toolbar_frame,
            text="Экспорт в .ics (Apple / Google)",
            command=self._handle_export_ics,
        )
        self.export_btn.grid(row=0, column=1, sticky="e")

        self.tasks_frame = ctk.CTkScrollableFrame(self, label_text="Список задач")
        self.tasks_frame.grid(row=2, column=0, padx=16, pady=(6, 16), sticky="nsew")
        self.tasks_frame.grid_columnconfigure(0, weight=1)

    def _parse_deadline(self, raw_value: str) -> str | None:
        cleaned = raw_value.strip()
        if not cleaned:
            return None
        parsed = datetime.strptime(cleaned, "%Y-%m-%d %H:%M")
        return parsed.strftime("%Y-%m-%d %H:%M")

    def _handle_add_task(self) -> None:
        title = self.title_entry.get().strip()
        if not title:
            messagebox.showwarning("Внимание", "Введите название задачи.")
            return

        try:
            deadline = self._parse_deadline(self.deadline_entry.get())
        except ValueError:
            messagebox.showerror(
                "Ошибка формата даты",
                "Введите дедлайн в формате ГГГГ-ММ-ДД ЧЧ:ММ (например, 2026-12-20 18:30) или оставьте поле пустым.",
            )
            return

        task = Task(
            id=None,
            title=title,
            description=self.desc_entry.get().strip(),
            deadline=deadline,
            priority=UI_TO_PRIORITY[self.priority_menu.get()],
            is_done=False,
            notified=False,
        )
        self.on_async_task(self._add_task_coro(task))

    async def _add_task_coro(self, task: Task) -> None:
        await self.repo.add_task(task)
        self.title_entry.delete(0, "end")
        self.desc_entry.delete(0, "end")
        self.deadline_entry.delete(0, "end")
        await self.refresh_tasks()

    def _handle_filter_change(self, label: str) -> None:
        self.current_filter = FILTER_LABELS.get(label, "all")
        self.on_async_task(self.refresh_tasks())

    async def refresh_tasks(self) -> None:
        tasks = await self.repo.get_tasks(filter_by=self.current_filter)
        for widget in self.tasks_frame.winfo_children():
            widget.destroy()

        if not tasks:
            empty_label = ctk.CTkLabel(
                self.tasks_frame,
                text="Задач по выбранному фильтру пока нет.",
                text_color="gray70",
            )
            empty_label.grid(row=0, column=0, pady=24)
            return

        for idx, task in enumerate(tasks):
            self._render_task_card(row=idx, task=task)

    def _render_task_card(self, row: int, task: Task) -> None:
        card = ctk.CTkFrame(self.tasks_frame)
        card.grid(row=row, column=0, padx=4, pady=5, sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        checkbox = ctk.CTkCheckBox(
            card,
            text="",
            width=24,
            command=lambda t=task: self._handle_toggle_done(t),
        )
        if task.is_done:
            checkbox.select()
        checkbox.grid(row=0, column=0, rowspan=2, padx=(10, 6), pady=10, sticky="n")

        prio_text, prio_color = PRIORITY_TO_UI.get(
            task.priority, ("Средний", "#ed6c02")
        )
        title_text = f"[{prio_text}] {task.title}"
        title_label = ctk.CTkLabel(
            card,
            text=title_text,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=prio_color if not task.is_done else "gray55",
            anchor="w",
        )
        title_label.grid(row=0, column=1, padx=4, pady=(8, 2), sticky="w")

        meta_parts = []
        if task.deadline:
            meta_parts.append(f"Дедлайн: {task.deadline}")
        if task.description:
            meta_parts.append(task.description)
        meta_text = " | ".join(meta_parts) if meta_parts else "Без срока и описания"

        meta_label = ctk.CTkLabel(
            card,
            text=meta_text,
            font=ctk.CTkFont(size=12),
            text_color="gray70",
            anchor="w",
        )
        meta_label.grid(row=1, column=1, padx=4, pady=(0, 8), sticky="w")

        gcal_btn = ctk.CTkButton(
            card,
            text="В Google Календарь",
            width=140,
            fg_color="#2b5278",
            hover_color="#1f3d5a",
            command=lambda t=task: self._handle_open_gcal(t),
        )
        gcal_btn.grid(row=0, column=2, rowspan=2, padx=(6, 4), pady=10)

        del_btn = ctk.CTkButton(
            card,
            text="Удалить",
            width=80,
            fg_color="#8e2424",
            hover_color="#6b1818",
            command=lambda t=task: self._handle_delete_task(t),
        )
        del_btn.grid(row=0, column=3, rowspan=2, padx=(4, 10), pady=10)

    def _handle_toggle_done(self, task: Task) -> None:
        if task.id is None:
            return
        new_state = not task.is_done
        self.on_async_task(self._toggle_done_coro(task.id, new_state))

    async def _toggle_done_coro(self, task_id: int, is_done: bool) -> None:
        await self.repo.toggle_task_status(task_id, is_done)
        await self.refresh_tasks()

    def _handle_delete_task(self, task: Task) -> None:
        if task.id is None:
            return
        self.on_async_task(self._delete_task_coro(task.id))

    async def _delete_task_coro(self, task_id: int) -> None:
        await self.repo.delete_task(task_id)
        await self.refresh_tasks()

    def _handle_open_gcal(self, task: Task) -> None:
        url = build_google_calendar_url(task)
        webbrowser.open(url)

    def _handle_export_ics(self) -> None:
        filepath = filedialog.asksaveasfilename(
            title="Сохранить календарь (.ics)",
            defaultextension=".ics",
            initialfile="tasks.ics",
            filetypes=[("iCalendar файл", "*.ics"), ("Все файлы", "*.*")],
        )
        if not filepath:
            return
        self.on_async_task(self._export_ics_coro(filepath))

    async def _export_ics_coro(self, filepath: str) -> None:
        active_tasks = await self.repo.get_tasks(filter_by="active")
        saved_path = await export_to_ics(active_tasks, filepath=filepath)
        messagebox.showinfo(
            "Экспорт завершен",
            f"Активные задачи сохранены в файл:\n{saved_path}",
        )

    def show_notification(self, task: Task) -> None:
        if not self.winfo_exists():
            return

        popup = ctk.CTkToplevel(self)
        popup.title("Напоминание о дедлайне")
        popup.geometry("380x160")
        popup.attributes("-topmost", True)

        msg = f"Наступил дедлайн: {task.title}"
        if task.deadline:
            msg += f"\nВремя: {task.deadline}"

        label = ctk.CTkLabel(
            popup,
            text=msg,
            font=ctk.CTkFont(size=14, weight="bold"),
            wraplength=340,
        )
        label.pack(expand=True, padx=16, pady=(18, 8))

        ok_btn = ctk.CTkButton(popup, text="Ок", width=100, command=popup.destroy)
        ok_btn.pack(pady=(0, 16))
