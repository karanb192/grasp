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

        section = README.split("## Nine ways to tell what you know", 1)[1].split("\n## ", 1)[0]
        shown = re.findall(r"<td>(.+?)</td><td>(.+?)</td></tr>", section)
        self.assertEqual(shown, expected)
        grouped, spans = {}, {}
        for span, group, quality in re.findall(
            r'<th rowspan="(\d)" scope="rowgroup">(.+?)</th>|<td>(.+?)</td><td>', section
        ):
            if group:
                grouped[group] = []
                spans[group] = int(span)
            else:
                grouped[list(grouped)[-1]].append(quality)
        # A group cell that spans the wrong number of rows pushes the next rows sideways.
        self.assertEqual(spans, {group: len(rows) for group, rows in grouped.items()})
        self.assertEqual(section.count("<tbody>"), len(grouped))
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

    def test_every_link_inside_the_page_lands_on_a_heading(self):
        anchors = set()
        for heading in re.findall(r"^#+ (.+)$", README, flags=re.M):
            anchors.add(re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-"))
        targets = re.findall(r"\]\(#([^)]+)\)", README)
        self.assertTrue(targets)
        for target in targets:
            self.assertIn(target, anchors)
        # A link that lands on some other real heading would pass the check above.
        self.assertIn("[try the coin game](#which-would-you-bet-on)", README)
        self.assertIn("[two bets](#which-would-you-bet-on)", README)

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
        paths = [word for word in said if word.startswith(("“", "The first flip", "A test passes", "Builds "))]
        self.assertEqual(
            paths,
            [
                "“I guessed.”", "The first flip is tails.", "Builds Understanding",
                "“I can explain why.”", "A test passes on 80% of", "Builds Application",
            ],
        )
        section = README.split("## Nine ways to tell what you know", 1)[1].split("\n## ", 1)[0]
        for word in paths:
            if word.startswith("“"):
                self.assertIn(f"**{word}**", README)
            elif word.startswith("Builds "):
                self.assertIn(f"<td>{word.split()[1]}</td>", section)
        # Both lessons in the picture are ones the page gives, and each is a whole question.
        self.assertIn("the first flip came up tails", README)
        self.assertIn("passes independently on 80% of runs", README)
        for name in ("light", "dark"):
            spoken = " ".join(words(ROOT / f"assets/same-answer-{name}.svg"))
            self.assertIn(
                "The first flip is tails. Can three heads in a row still appear first? Why, or why not?", spoken
            )
            self.assertIn(
                "A test passes on 80% of runs, independently. Which is more likely to come first?", spoken
            )
        alt = re.search(r'alt="([^"]+)"', README).group(1)
        self.assertIn("passes independently on 80% of runs", alt)
        self.assertIn("three passes in a row or a failure followed by two passes", alt)

    def test_the_diagram_states_the_game(self):
        # The picture has to make sense to someone who sees it without the page.
        alts = re.findall(r'alt="([^"]+)"', README)
        self.assertEqual(len(alts), 1)
        self.assertIn("stop when the last three flips match HHH or THH", alts[0])
        self.assertIn("Which is more likely to appear first", README.split("<picture>", 1)[0])
        for name in ("light", "dark"):
            said = words(ROOT / f"assets/same-answer-{name}.svg")
            for line in (
                "Keep flipping a fair coin.",
                "Stop when the last three flips match one of these.",
                "Which is more likely to appear first?",
            ):
                self.assertIn(line, said)

    def test_the_diagram_keeps_the_answer_folded(self):
        # The page hides which pattern wins until the reader opens a fold; an image shows at a glance.
        # So the picture shows each pattern once, as the question, plus the one tail a lesson starts
        # from. Its words name the patterns only as a pair and carry none of the folded numbers.
        folded = r"(?i)\b(7|8|seven|eight|51\.2|48\.8)\b"
        described = re.findall(r'alt="([^"]+)"', README)
        for name in ("light", "dark"):
            path = ROOT / f"assets/same-answer-{name}.svg"
            said = words(path)
            self.assertEqual([word for word in said if word in ("H", "T")], list("HHHTHH") + ["T"])
            self.assertEqual(said.count("?"), 3)
            for word in said:
                self.assertNotRegex(word, r"\b[HT]{2,}\b")
                self.assertNotRegex(word, folded)
            root = ET.parse(path).getroot()
            described += [root.find(f"{SVG}title").text, root.find(f"{SVG}desc").text]
        for text in described:
            self.assertNotRegex(text.replace("HHH or THH", "", 1), r"\b[HT]{2,}\b")
            self.assertNotRegex(text, folded)


if __name__ == "__main__":
    unittest.main()
