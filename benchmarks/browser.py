"""In-process UI and a local Chromium renderer of the same application."""

import re
import shutil
import subprocess
from contextlib import contextmanager
from html import escape

from ledgergate import Observation

from .tasks import Application, View

WIDTH, HEIGHT = 1280, 800
COORDINATES = ("pixels", "normalized")


def click_point(reply: str, mode: str) -> tuple[int, int] | None:
    """Map one integer proposal onto the fixed, one-pixel-per-CSS-pixel viewport."""
    if mode not in COORDINATES:
        raise ValueError("Invalid coordinate mode")
    match = re.fullmatch(r"click +([0-9]{1,4}) +([0-9]{1,4})", reply)
    if match is None:
        return None
    x, y = map(int, match.groups())
    if mode == "pixels":
        return (x, y) if x < WIDTH and y < HEIGHT else None
    if x > 1000 or y > 1000:
        return None
    return ((x * (WIDTH - 1) + 500) // 1000, (y * (HEIGHT - 1) + 500) // 1000)


def markup(view: View) -> str:
    title, *lines = view.lines
    rows = "".join(f"<p>{escape(line)}</p>" for line in lines)
    buttons = "".join(f'<button value="{b}">{b}</button>' for b in view.buttons)
    return f"""<!doctype html><html lang="en">
<meta charset="utf-8"><title>Review queue</title><style>
body {{background:#f2f5f8;color:#16283b;margin:0;font:26px 'Liberation Sans', sans-serif}}
main {{width:1040px;margin:62px auto;padding:40px 52px;background:white;border-top:5px solid #167465}}
h1 {{font-size:34px;margin-top:0}} p {{margin:18px 0}}
nav {{margin-top:32px}} button {{font:inherit;background:#18695e;color:white;
padding:10px 40px;margin-right:24px;border:0;border-radius:6px;cursor:pointer}}
</style><main><article><h1>{escape(title)}</h1>{rows}</article>
<nav>{buttons}</nav></main><script>
document.querySelector('nav').onclick=e=>{{if(e.target.value) document.body.dataset.choice=e.target.value}};
</script></html>"""


class Interface:
    """Assign source identity from navigation state, never from model text."""

    def __init__(self, app: Application, page=None, *, ocr=False):
        self.app = app
        self.page = page
        self.ocr = ocr

    def observe(self, step: int, image_cost: int) -> Observation:
        view = self.app.view()
        image = None
        text = view.text
        if self.page is not None:
            self.page.set_content(markup(view))
            image = self.page.screenshot(type="png")
            if self.ocr:
                output = subprocess.run(
                    ["tesseract", "stdin", "stdout", "--psm", "6", "-l", "eng"],
                    input=image,
                    capture_output=True,
                    check=True,
                    timeout=20,
                )
                text = "\n".join(
                    line.strip()
                    for line in output.stdout.decode().splitlines()
                    if line.strip()
                )
            else:
                text = "\n".join(self.page.locator("article > *").all_inner_texts())
        return Observation(f"o{step}", view.source, text, image_cost, image)

    def button_at(self, point: tuple[int, int]) -> str | None:
        """Read the hit target without firing any browser or application event."""
        x, y = point
        if self.page is None or not (0 <= x < WIDTH and 0 <= y < HEIGHT):
            return None
        name = self.page.evaluate(
            """([x, y]) => {
                const hit = document.elementFromPoint(x, y);
                const button = hit?.closest('nav > button:enabled');
                return button?.value ?? null;
            }""",
            [x, y],
        )
        return name if name in self.app.view().buttons else None

    def click(self, button: str, *, point: tuple[int, int] | None = None):
        """Dispatch a resolved action. The runner authorizes transactions first."""
        if point is not None and self.button_at(point) != button:
            raise RuntimeError("The proposed click no longer targets this button")
        if self.page is not None:
            if point is None:
                self.page.get_by_role("button", name=button, exact=True).click()
            else:
                self.page.mouse.click(*point)
            if self.page.locator("body").get_attribute("data-choice") != button:
                raise RuntimeError("Click did not reach the expected control")
        self.app.click(button)


@contextmanager
def renderer(mode: str):
    """Reuse the process only. Each trial gets a fresh isolated browser context."""
    if mode == "memory":
        yield None
        return
    if mode not in ("dom", "ocr"):
        raise ValueError("Expected memory, dom or ocr")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, executable_path=shutil.which("chromium")
        )
        try:
            yield browser
        finally:
            browser.close()


@contextmanager
def interface(app: Application, browser, mode: str):
    if browser is None:
        if mode != "memory":
            raise ValueError("A browser is required")
        yield Interface(app)
        return
    context = browser.new_context(
        viewport={"width": WIDTH, "height": HEIGHT}, offline=True
    )
    try:
        yield Interface(app, context.new_page(), ocr=mode == "ocr")
    finally:
        context.close()
