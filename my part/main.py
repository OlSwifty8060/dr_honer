import asyncio
import tkinter as tk

from database import TaskRepository
from gui import TaskFlowApp
from scheduler import DeadlineScheduler


async def run_app() -> None:
    repo = TaskRepository()
    await repo.init_db()

    background_tasks: set[asyncio.Task] = set()
    app_holder: dict[str, TaskFlowApp | None] = {"app": None}

    def schedule_coro(coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        background_tasks.add(task)
        task.add_done_callback(background_tasks.discard)
        return task

    def on_due_callback(task) -> None:
        app = app_holder["app"]
        if app is not None and app.winfo_exists():
            app.show_notification(task)

    app = TaskFlowApp(repo=repo, on_async_task=schedule_coro)
    app_holder["app"] = app

    await app.refresh_tasks()

    scheduler = DeadlineScheduler()
    scheduler_task = schedule_coro(
        scheduler.run(repo=repo, on_due_callback=on_due_callback, interval=15)
    )

    try:
        while app.winfo_exists():
            app.update()
            await asyncio.sleep(0.02)
    except tk.TclError:
        pass
    finally:
        scheduler_task.cancel()
        for pending_task in list(background_tasks):
            pending_task.cancel()
        if background_tasks:
            await asyncio.gather(*background_tasks, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(run_app())
