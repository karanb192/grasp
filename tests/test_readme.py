import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()
SVG = "{http://www.w3.org/2000/svg}"


def words(path):
    return [" ".join("".join(node.itertext()).split()) for node in ET.parse(path).getroot().iter(f"{SVG}text")]


class Readme(unittest.TestCase):
    def test_the_nine_qualities_match_the_model(self):
        model = (ROOT / "skills/grasp/references/model.md").read_text()
        table = model.split("### Nine qualities", 1)[1].split("\n- ", 1)[0]
        expected = []
        for row in table.splitlines():
            match = re.match(r"\| \d (.+?) \| (.+?) \|", row)
            if match:
                expected.append((match.group(1), match.group(2)))
        self.assertEqual(len(expected), 9)

        section = README.split("## The model behind Grasp", 1)[1].split("\n## ", 1)[0]
        shown = re.findall(r"<tr><td>(.+?)</td><td>(.+?)</td></tr>", section)
        self.assertEqual(shown, expected)
        grouped = {}
        for group, quality in re.findall(r'colspan="2"><strong>(.+?)</strong>|<tr><td>(.+?)</td><td>', section):
            if group:
                grouped[group] = []
            else:
                grouped[list(grouped)[-1]].append(quality)
        self.assertEqual(
            grouped,
            {
                "Know it": ["Understanding", "Connection"],
                "Keep it": ["Retention", "Recall"],
                "Use it": ["Fluent performance", "Application", "Judgment"],
                "Share it": ["Articulation"],
                "Monitor it": ["Metacognition"],
            },
        )

    def test_every_image_in_the_readme_is_in_the_repo(self):
        paths = re.findall(r'(?:src|srcset)="([^"]+)"', README)
        self.assertTrue(paths)
        for path in paths:
            self.assertFalse(path.startswith(("http:", "https:", "/")), path)
            self.assertTrue((ROOT / path).is_file(), path)

    def test_the_diagram_reads_the_same_in_light_and_dark(self):
        light = ROOT / "assets/same-answer-light.svg"
        dark = ROOT / "assets/same-answer-dark.svg"
        self.assertEqual(words(light), words(dark))
        for path in (light, dark):
            text = path.read_text()
            self.assertNotIn("<script", text)
            self.assertNotRegex(text, r'href="|url\(')
            root = ET.parse(path).getroot()
            self.assertIsNotNone(root.find(f"{SVG}desc"))
            # A page can show the image for the other theme, so each file brings its own background.
            card = root.find(f"{SVG}rect")
            self.assertEqual((card.get("x"), card.get("y")), ("0.75", "0.75"))
            self.assertRegex(card.get("fill"), r"^#[0-9a-f]{6}$")

    def test_the_diagram_says_what_the_page_says(self):
        said = words(ROOT / "assets/same-answer-light.svg")
        paths = [word for word in said if word.startswith(("“", "Go back", "Try your", "Builds "))]
        self.assertEqual(
            paths,
            [
                "“I guessed.”", "Go back to the flips.", "Builds Understanding",
                "“I can explain why.”", "Try your argument on", "Builds Application",
            ],
        )
        section = README.split("## The model behind Grasp", 1)[1].split("\n## ", 1)[0]
        for word in paths:
            if word.startswith("“"):
                self.assertIn(f"**{word}**", README)
            elif word.startswith("Builds "):
                self.assertIn(f"<td>{word.split()[1]}</td>", section)

    def test_the_diagram_asks_the_question_and_keeps_the_answer_folded(self):
        # The page hides which pattern wins until the reader opens a fold; an image shows at a glance.
        # So the picture shows each pattern once, as the question, and its words name them only as a pair.
        described = re.findall(r'alt="([^"]+)"', README)
        for name in ("light", "dark"):
            path = ROOT / f"assets/same-answer-{name}.svg"
            said = words(path)
            self.assertEqual([word for word in said if word in ("H", "T")], list("HHHTHH"))
            self.assertEqual(said.count("?"), 3)
            for word in said:
                self.assertNotRegex(word, r"\b[HT]{2,}\b")
            root = ET.parse(path).getroot()
            described += [root.find(f"{SVG}title").text, root.find(f"{SVG}desc").text]
        for text in described:
            self.assertNotRegex(text.replace("HHH or THH", "", 1), r"\b[HT]{2,}\b")
            self.assertNotRegex(text, r"\d")


if __name__ == "__main__":
    unittest.main()
