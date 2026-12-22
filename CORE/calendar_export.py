import os
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

PRIORITY_MAP = {"high": 1, "medium": 5, "low": 9}
RRULE_MAP = {"daily": "RRULE:FREQ=DAILY", "weekly": "RRULE:FREQ=WEEKLY"}


def escape_ics(text: str) -> str:
    text = text.replace("\\", "\\\\")
    text = text.replace(";", "\\;")
    text = text.replace(",", "\\,")
    text = text.replace("\r\n", "\\n").replace("\n", "\\n")
    return text


def build_ics_content(tasks: list[dict]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CalendarTodo//RU",
        "CALSCALE:GREGORIAN",
    ]

    for task in tasks:
        if task.get("is_done") or not task.get("due_date"):
            continue

        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:task-{task.get('id', 0)}@calendartodo.local")
        lines.append(f"DTSTAMP:{stamp}")

        if task.get("due_time"):
            start = datetime.strptime(f"{task['due_date']} {task['due_time']}", "%Y-%m-%d %H:%M")
            end = start + timedelta(hours=1)
            lines.append(f"DTSTART:{start.strftime('%Y%m%dT%H%M%S')}")
            lines.append(f"DTEND:{end.strftime('%Y%m%dT%H%M%S')}")
        else:
            start_day = datetime.strptime(task["due_date"], "%Y-%m-%d").date()
            end_day = start_day + timedelta(days=1)
            lines.append(f"DTSTART;VALUE=DATE:{start_day.strftime('%Y%m%d')}")
            lines.append(f"DTEND;VALUE=DATE:{end_day.strftime('%Y%m%d')}")

        lines.append(f"SUMMARY:{escape_ics(task['title'])}")
        if task.get("notes"):
            lines.append(f"DESCRIPTION:{escape_ics(task['notes'])}")

        prio = PRIORITY_MAP.get(task.get("priority", "medium"), 5)
        lines.append(f"PRIORITY:{prio}")

        rrule = RRULE_MAP.get(task.get("repeat_rule", "none"))
        if rrule:
            lines.append(rrule)

        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def export_tasks_to_ics(tasks: list[dict], username: str, output_dir: str | None = None) -> str:
    if output_dir is None:
        output_dir = os.path.join(os.path.expanduser("~"), "Downloads", "CalendarTodo_Export")
    os.makedirs(output_dir, exist_ok=True)
    filename = f"calendar_todo_{username}.ics"
    filepath = os.path.abspath(os.path.join(output_dir, filename))
    content = build_ics_content(tasks)
    with open(filepath, "w", encoding="utf-8", newline="") as file:
        file.write(content)
    return filepath

def build_google_calendar_url(task: dict) -> str:
    params = [("action", "TEMPLATE"), ("text", task.get("title", ""))]
    if task.get("notes"):
        params.append(("details", task["notes"]))

    if task.get("due_date"):
        if task.get("due_time"):
            start = datetime.strptime(f"{task['due_date']} {task['due_time']}", "%Y-%m-%d %H:%M")
            end = start + timedelta(hours=1)
            dates = f"{start.strftime('%Y%m%dT%H%M%S')}/{end.strftime('%Y%m%dT%H%M%S')}"
        else:
            start_day = datetime.strptime(task["due_date"], "%Y-%m-%d").date()
            end_day = start_day + timedelta(days=1)
            dates = f"{start_day.strftime('%Y%m%d')}/{end_day.strftime('%Y%m%d')}"
        params.append(("dates", dates))

    rrule = RRULE_MAP.get(task.get("repeat_rule", "none"))
    if rrule:
        params.append(("recur", rrule))

    query = "&".join(f"{key}={quote(str(val))}" for key, val in params)
    return f"https://calendar.google.com/calendar/render?{query}"
