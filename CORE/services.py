from datetime import date, datetime, timedelta

MONTH_NAMES_RU = [
    "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]

WEEKDAYS_RU = ["ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС"]


def validate_task_input(title: str, due_date: str = "", due_time: str = "") -> tuple[bool, str]:
    if not title or not title.strip():
        return False, "Введите название задачи."

    clean_date = (due_date or "").strip()
    clean_time = (due_time or "").strip()

    if clean_date:
        try:
            datetime.strptime(clean_date, "%Y-%m-%d")
        except ValueError:
            return False, "Дата должна быть в формате ГГГГ-ММ-ДД (например, 2026-12-25)."

    if clean_time:
        if not clean_date:
            return False, "Укажите дату, если задаёте время."
        try:
            datetime.strptime(clean_time, "%H:%M")
        except ValueError:
            return False, "Время должно быть в формате ЧЧ:ММ (например, 14:30)."

    return True, ""


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    month += delta
    if month < 1:
        return year - 1, 12
    if month > 12:
        return year + 1, 1
    return year, month


def build_month_grid(year: int, month: int) -> list[date]:
    first_day = date(year, month, 1)
    start_day = first_day - timedelta(days=first_day.weekday())
    return [start_day + timedelta(days=i) for i in range(42)]


def tasks_by_date(tasks: list[dict]) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {}
    for task in tasks:
        day = task.get("due_date")
        if day:
            result.setdefault(day, []).append(task)
    return result


def group_tasks(tasks: list[dict], today: date | None = None) -> dict[str, list[dict]]:
    today = today or date.today()
    today_str = today.isoformat()
    tomorrow_str = (today + timedelta(days=1)).isoformat()

    groups = {"today": [], "tomorrow": [], "upcoming": [], "no_date": []}
    for task in tasks:
        day = task.get("due_date")
        if not day:
            groups["no_date"].append(task)
        elif day == today_str or (day < today_str and not task.get("is_done")):
            groups["today"].append(task)
        elif day == tomorrow_str:
            groups["tomorrow"].append(task)
        elif day > tomorrow_str:
            groups["upcoming"].append(task)
    return groups
