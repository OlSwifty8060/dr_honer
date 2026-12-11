from dataclasses import dataclass


@dataclass
class Task:
    id: int | None
    title: str
    description: str = ""
    deadline: str | None = None  # Формат: "YYYY-MM-DD HH:MM"
    priority: str = "medium"     # "low" | "medium" | "high"
    is_done: bool = False
    notified: bool = False
