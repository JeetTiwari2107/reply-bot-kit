"""Static accessibility and responsive-layout checks, not a browser or WCAG audit."""

from html.parser import HTMLParser
from pathlib import Path
import unittest


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        self.tags.append((tag, dict(attributes)))


class AccessibilityContract(unittest.TestCase):
    def test_customer_and_staff_pages_have_labelled_controls_and_landmarks(self):
        for name in ("index.html", "staff.html"):
            with self.subTest(page=name):
                page = Page((Path(__file__).parent / "static" / name).read_text(encoding="utf-8"))
                ids = [attrs["id"] for _, attrs in page.tags if "id" in attrs]
                labels = {attrs.get("for") for tag, attrs in page.tags if tag == "label"}
                self.assertEqual(len(ids), len(set(ids)))
                controls = [attrs.get("id") for tag, attrs in page.tags
                            if tag in {"input", "select", "textarea"}]
                self.assertTrue(controls)
                self.assertTrue(all(control in labels for control in controls))
                main = [attrs for tag, attrs in page.tags if tag == "main"]
                self.assertEqual(len(main), 1)
                self.assertEqual(main[0].get("tabindex"), "-1")
                self.assertTrue(any(tag == "a" and attrs.get("href") == "#" + main[0]["id"]
                                    and attrs.get("class") == "skip-link" for tag, attrs in page.tags))
                self.assertTrue(any(tag == "meta" and attrs.get("name") == "viewport"
                                    for tag, attrs in page.tags))
                self.assertTrue(any(attrs.get("role") == "log" for _, attrs in page.tags))

    def test_styles_cover_narrow_inbox_focus_and_touch_targets(self):
        css = (Path(__file__).parent / "static" / "app.css").read_text(encoding="utf-8")
        self.assertIn(":focus-visible", css)
        self.assertIn(".skip-link:focus", css)
        self.assertIn("@media (max-width: 48rem)", css)
        self.assertIn("grid-template-columns: 1fr", css)
        self.assertIn("min-height: 44px", css)


if __name__ == "__main__":
    unittest.main()
