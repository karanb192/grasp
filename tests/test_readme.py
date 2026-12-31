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
        groups = re.findall(r'<tr><td colspan="2"><strong>(.+?)</strong></td></tr>', section)
        self.assertEqual(groups, ["Know it", "Keep it", "Use it", "Share it", "Monitor it"])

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
            desc = ET.parse(path).getroot().find(f"{SVG}desc")
            self.assertIsNotNone(desc)

    def test_the_diagram_says_what_the_page_says(self):
        said = words(ROOT / "assets/same-answer-light.svg")
        for quote in ("“I guessed.”", "“I can explain why.”"):
            self.assertIn(quote, said)
            self.assertIn(f"**{quote}**", README)
        section = README.split("## The model behind Grasp", 1)[1].split("\n## ", 1)[0]
        for built in ("Builds Understanding", "Builds Application"):
            self.assertIn(built, said)
            self.assertIn(f"<td>{built.split()[1]}</td>", section)


if __name__ == "__main__":
    unittest.main()
