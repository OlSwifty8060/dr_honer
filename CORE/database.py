import hashlib
from datetime import date
import aiosqlite

DB_PATH = "calendar_todo.db"


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


async def _connect(db_path: str):
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys = ON;")
    return db


async def init_db(db_path: str = DB_PATH) -> None:
    db = await _connect(db_path)
    try:
        await db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                due_date TEXT,
                due_time TEXT,
                priority TEXT NOT NULL DEFAULT 'medium',
                repeat_rule TEXT NOT NULL DEFAULT 'none',
                notes TEXT NOT NULL DEFAULT '',
                is_done INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS subtasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                is_done INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
            """
        )
        await db.commit()
    finally:
        await db.close()


async def register_user(username: str, password: str, db_path: str = DB_PATH):
    username = username.strip()
    if not username or not password.strip():
        return None, "Заполните логин и пароль."

    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, hash_password(password)),
        )
        await db.commit()
        return {"id": cursor.lastrowid, "username": username}, None
    except aiosqlite.IntegrityError:
        return None, "Такой логин уже занят."
    finally:
        await db.close()


async def login_user(username: str, password: str, db_path: str = DB_PATH):
    username = username.strip()
    if not username or not password.strip():
        return None, "Заполните логин и пароль."

    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,),
        )
        row = await cursor.fetchone()
        if not row or row["password_hash"] != hash_password(password):
            return None, "Неверный логин или пароль."
        return {"id": row["id"], "username": row["username"]}, None
    finally:
        await db.close()


async def create_task(
    user_id: int,
    title: str,
    due_date: str | None = None,
    due_time: str | None = None,
    priority: str = "medium",
    repeat_rule: str = "none",
    notes: str = "",
    db_path: str = DB_PATH,
) -> int:
    clean_date = (due_date or "").strip() or None
    clean_time = (due_time or "").strip() or None
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            """
            INSERT INTO tasks (user_id, title, due_date, due_time, priority, repeat_rule, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, title.strip(), clean_date, clean_time, priority, repeat_rule, notes.strip()),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def get_tasks(
    user_id: int,
    search: str = "",
    priority: str = "all",
    status: str = "all",
    db_path: str = DB_PATH,
) -> list[dict]:
    query = "SELECT * FROM tasks WHERE user_id = ?"
    params: list = [user_id]

    if priority in ("low", "medium", "high"):
        query += " AND priority = ?"
        params.append(priority)
    if status == "active":
        query += " AND is_done = 0"
    elif status == "done":
        query += " AND is_done = 1"

    query += " ORDER BY is_done ASC, due_date IS NULL, due_date ASC, due_time IS NULL, due_time ASC, id ASC"

    db = await _connect(db_path)
    try:
        cursor = await db.execute(query, params)
        rows = [dict(r) for r in await cursor.fetchall()]
    finally:
        await db.close()

    needle = search.strip().lower()
    if needle:
        rows = [
            t for t in rows
            if needle in t["title"].lower() or needle in t["notes"].lower()
        ]
    return rows


async def update_task(
    user_id: int,
    task_id: int,
    title: str,
    due_date: str | None = None,
    due_time: str | None = None,
    priority: str = "medium",
    repeat_rule: str = "none",
    notes: str = "",
    db_path: str = DB_PATH,
) -> bool:
    clean_date = (due_date or "").strip() or None
    clean_time = (due_time or "").strip() or None
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            """
            UPDATE tasks
            SET title = ?, due_date = ?, due_time = ?, priority = ?, repeat_rule = ?, notes = ?
            WHERE id = ? AND user_id = ?
            """,
            (title.strip(), clean_date, clean_time, priority, repeat_rule, notes.strip(), task_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def toggle_task(user_id: int, task_id: int, is_done: bool, db_path: str = DB_PATH) -> bool:
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            "UPDATE tasks SET is_done = ? WHERE id = ? AND user_id = ?",
            (1 if is_done else 0, task_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def delete_task(user_id: int, task_id: int, db_path: str = DB_PATH) -> bool:
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def get_stats(user_id: int, today_str: str | None = None, db_path: str = DB_PATH) -> dict:
    today_str = today_str or date.today().isoformat()
    tasks = await get_tasks(user_id, db_path=db_path)
    active = sum(1 for t in tasks if not t["is_done"])
    done = sum(1 for t in tasks if t["is_done"])
    overdue = sum(
        1 for t in tasks
        if not t["is_done"] and t["due_date"] and t["due_date"] < today_str
    )
    return {"active": active, "done": done, "overdue": overdue}


async def get_subtasks(user_id: int, task_id: int, db_path: str = DB_PATH) -> list[dict]:
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            """
            SELECT s.id, s.task_id, s.title, s.is_done
            FROM subtasks s
            JOIN tasks t ON t.id = s.task_id
            WHERE s.task_id = ? AND t.user_id = ?
            ORDER BY s.id ASC
            """,
            (task_id, user_id),
        )
        return [dict(r) for r in await cursor.fetchall()]
    finally:
        await db.close()


async def add_subtask(user_id: int, task_id: int, title: str, db_path: str = DB_PATH) -> int | None:
    title = title.strip()
    if not title:
        return None
    db = await _connect(db_path)
    try:
        owner = await db.execute(
            "SELECT id FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)
        )
        if not await owner.fetchone():
            return None
        cursor = await db.execute(
            "INSERT INTO subtasks (task_id, title) VALUES (?, ?)", (task_id, title)
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def toggle_subtask(user_id: int, subtask_id: int, is_done: bool, db_path: str = DB_PATH) -> bool:
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            """
            UPDATE subtasks SET is_done = ?
            WHERE id = ? AND task_id IN (SELECT id FROM tasks WHERE user_id = ?)
            """,
            (1 if is_done else 0, subtask_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def delete_subtask(user_id: int, subtask_id: int, db_path: str = DB_PATH) -> bool:
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            """
            DELETE FROM subtasks
            WHERE id = ? AND task_id IN (SELECT id FROM tasks WHERE user_id = ?)
            """,
            (subtask_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()

async def delete_done_tasks(user_id: int, db_path: str = DB_PATH) -> int:
    db = await _connect(db_path)
    try:
        cursor = await db.execute(
            "DELETE FROM tasks WHERE user_id = ? AND is_done = 1",
            (user_id,),
        )
        await db.commit()
        return cursor.rowcount
    finally:
        await db.close()
