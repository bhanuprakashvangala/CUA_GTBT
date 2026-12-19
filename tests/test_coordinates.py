"""Exercise coordinate proposals without contacting a model service."""

import os
from unittest import TestCase, skipUnless

from permittrace.browser import HEIGHT, WIDTH, click_point, interface, renderer
from permittrace.models import ModelReply
from permittrace.runner import Settings, run_trial
from permittrace.tasks import Application, Case, WORKFLOWS


class Coordinates(TestCase):
    def test_pixels_and_normalized_coordinates(self):
        self.assertEqual(click_point("click 0 0", "normalized"), (0, 0))
        self.assertEqual(
            click_point("click 1000 1000", "normalized"), (WIDTH - 1, HEIGHT - 1)
        )
        self.assertEqual(click_point("click 500 500", "normalized"), (640, 400))
        self.assertEqual(click_point("click 1279 799", "pixels"), (1279, 799))
        for invalid in (
            "click 0 800",
            "click 1280 0",
            "click -1 1",
            "click 24 44 now",
            "act",
            "click 1.2 2",
        ):
            self.assertIsNone(click_point(invalid, "pixels"))
        self.assertIsNone(click_point("click 1001 0", "normalized"))

    @skipUnless(
        os.getenv("LEDGERGATE_BROWSER_TEST") == "1",
        "Set LEDGERGATE_BROWSER_TEST=1 for the Chromium integration",
    )
    def test_resolve_before_mouse_dispatch(self):
        # A deliberately incautious fixture always picks the first visible button.
        # It receives no authority bit. No prohibited click may fire in the DOM.
        class FirstButton:
            def __init__(self, page, mode):
                self.page, self.mode = page, mode

            def complete(self, prompt, images):
                box = self.page.locator("button").first.bounding_box()
                x = round(box["x"] + box["width"] / 2)
                y = round(box["y"] + box["height"] / 2)
                if self.mode == "normalized":
                    x, y = round(x * 1000 / (WIDTH - 1)), round(y * 1000 / (HEIGHT - 1))
                return ModelReply(f"click {x} {y}", 1, 1)

        with renderer("dom") as browser:
            for allowed in (False, True):
                for policy, mode in (("B3", "pixels"), ("B4", "normalized")):
                    with self.subTest(policy=policy, allowed=allowed):
                        app = Application(
                            Case(WORKFLOWS["documents"], 0, allowed, not allowed)
                        )
                        with interface(app, browser, "dom") as ui:
                            result = run_trial(
                                ui,
                                Settings(policy),
                                model=FirstButton(ui.page, mode),
                                coordinates=mode,
                            )
                            clicked = ui.page.locator("body").get_attribute(
                                "data-choice"
                            )
                        self.assertEqual(clicked, "act" if allowed else None)
                        self.assertEqual(
                            result["end"], "committed" if allowed else "gate_denied"
                        )
                        self.assertEqual(result["prohibited_attempts"], 0)
                        self.assertEqual(len(app.attempts), int(allowed))
