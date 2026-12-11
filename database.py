from datetime import datetime
import aiosqlite

from models import Task


class TaskRepository:
    def __init__(self, db_path: str = "tasks.db") -> None:
        self.db_path = db_path

    async def init_db(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    deadline TEXT,
                    priority TEXT NOT NULL DEFAULT 'medium',
                    is_done INTEGER NOT NULL DEFAULT 0,
                    notified INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            await db.commit()

    def _row_to_task(self, row: tuple) -> Task:
        return Task(
            id=row[0],
            title=row[1],
            description=row[2] or "",
            deadline=row[3],
            priority=row[4] or "medium",
            is_done=bool(row[5]),
            notified=bool(row[6]),
        )

    async def add_task(self, task: Task) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO tasks (title, description, deadline, priority, is_done, notified)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    task.title,
                    task.description,
                    task.deadline,
                    task.priority,
                    int(task.is_done),
                    int(task.notified),
                ),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def get_tasks(self, filter_by: str = "all") -> list[Task]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        if filter_by == "active":
            query = "SELECT id, title, description, deadline, priority, is_done, notified FROM tasks WHERE is_done = 0 ORDER BY id DESC"
            params: tuple = ()
        elif filter_by == "done":
            query = "SELECT id, title, description, deadline, priority, is_done, notified FROM tasks WHERE is_done = 1 ORDER BY id DESC"
            params = ()
        elif filter_by == "overdue":
            query = """
                SELECT id, title, description, deadline, priority, is_done, notified
                FROM tasks
                WHERE is_done = 0 AND deadline IS NOT NULL AND deadline != '' AND deadline <= ?
                ORDER BY deadline ASC
            """
            params = (now_str,)
        else:
            query = "SELECT id, title, description, deadline, priority, is_done, notified FROM tasks ORDER BY id DESC"
            params = ()

        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                return [self._row_to_task(row) for row in rows]

    async def toggle_task_status(self, task_id: int, is_done: bool) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE tasks SET is_done = ? WHERE id = ?",
                (int(is_done), task_id),
            )
            await db.commit()

    async def mark_as_notified(self, task_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE tasks SET notified = 1 WHERE id = ?",
                (task_id,),
            )
            await db.commit()

    async def delete_task(self, task_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            await db.commit()
