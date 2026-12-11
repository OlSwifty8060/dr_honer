from datetime import datetime, timedelta
from urllib.parse import quote
import aiofiles

from models import Task


def _escape_ics_text(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _format_ics_dt(dt_str: str) -> str:
    dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
    return dt.strftime("%Y%m%dT%H%M00")


def _build_vevent(task: Task, now_stamp: str) -> list[str]:
    start_ics = _format_ics_dt(task.deadline)  # type: ignore[arg-type]
    end_dt = datetime.strptime(task.deadline, "%Y-%m-%d %H:%M") + timedelta(hours=1)  # type: ignore[arg-type]
    end_ics = end_dt.strftime("%Y%m%dT%H%M00")
    uid = f"taskflow-{task.id or now_stamp}@local"
    summary = _escape_ics_text(task.title)
    description = _escape_ics_text(task.description or f"Приоритет: {task.priority}")

    return [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{now_stamp}",
        f"DTSTART:{start_ics}",
        f"DTEND:{end_ics}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        "END:VEVENT",
    ]


async def export_to_ics(tasks: list[Task], filepath: str = "tasks.ics") -> str:
    now_stamp = datetime.now().strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TaskFlow//Course Project//RU",
        "CALSCALE:GREGORIAN",
    ]

    for task in tasks:
        if not task.is_done and task.deadline:
            lines.extend(_build_vevent(task, now_stamp))

    lines.append("END:VCALENDAR")
    content = "\r\n".join(lines) + "\r\n"

    async with aiofiles.open(filepath, mode="w", encoding="utf-8") as file:
        await file.write(content)

    return filepath


def build_google_calendar_url(task: Task) -> str:
    base_url = "https://calendar.google.com/calendar/render?action=TEMPLATE"
    params = [f"text={quote(task.title)}"]

    if task.description:
        params.append(f"details={quote(task.description)}")

    if task.deadline:
        start_dt = datetime.strptime(task.deadline, "%Y-%m-%d %H:%M")
        end_dt = start_dt + timedelta(hours=1)
        dates_param = f"{start_dt.strftime('%Y%m%dT%H%M00')}/{end_dt.strftime('%Y%m%dT%H%M00')}"
        params.append(f"dates={quote(dates_param)}")

    return f"{base_url}&{'&'.join(params)}"
