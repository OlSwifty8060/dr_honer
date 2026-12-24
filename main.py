import flet as ft
from core.database import init_db
from gui.auth_view import build_auth_view
from gui.app_window import build_app_window


async def main(page: ft.Page):
    page.title = "CalendarTodo"
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 1220
    page.window.height = 780
    page.padding = 12

    await init_db()

    async def show_app(user: dict):
        page.controls.clear()
        view = await build_app_window(page, user, on_logout=show_auth)
        page.add(view)
        page.update()

    def show_auth():
        page.controls.clear()
        page.add(build_auth_view(page, on_success=show_app))
        page.update()

    show_auth()


if __name__ == "__main__":
    ft.app(target=main)
