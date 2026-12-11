import asyncio
from collections.abc import Callable
from datetime import datetime

from database import TaskRepository
from models import Task


class DeadlineScheduler:
    async def run(
        self,
        repo: TaskRepository,
        on_due_callback: Callable[[Task], None],
        interval: int = 15,
    ) -> None:
        while True:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            active_tasks = await repo.get_tasks(filter_by="active")

            for task in active_tasks:
                if task.deadline and not task.notified and task.deadline <= now_str:
                    on_due_callback(task)
                    if task.id is not None:
                        await repo.mark_as_notified(task.id)

            await asyncio.sleep(interval)
