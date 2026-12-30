import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text())


class Packaging(unittest.TestCase):
    def test_both_plugins_package_the_same_skill(self):
        claude = load(".claude-plugin/plugin.json")
        codex = load(".codex-plugin/plugin.json")
        skill = (ROOT / codex["skills"] / codex["name"] / "SKILL.md").read_text()
        self.assertEqual(claude["name"], codex["name"])
        self.assertEqual(claude["version"], codex["version"])
        self.assertRegex(claude["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(re.search(r"^name: (.+)$", skill, re.M).group(1), codex["name"])
        for part in ("scripts/grasp.py", "references/model.md", "references/items.md"):
            self.assertTrue((ROOT / "skills" / claude["name"] / part).is_file(), part)
        self.assertIn("$" + codex["name"], (ROOT / "skills" / codex["name"] / "agents" / "openai.yaml").read_text())

    def test_each_marketplace_lists_the_plugin_at_the_repo_root(self):
        name = load(".claude-plugin/plugin.json")["name"]
        claude = load(".claude-plugin/marketplace.json")
        codex = load(".agents/plugins/marketplace.json")
        self.assertEqual([p["source"] for p in claude["plugins"] if p["name"] == name], ["./"])
        self.assertEqual(
            [p["source"] for p in codex["plugins"] if p["name"] == name],
            [{"source": "local", "path": "./"}],
        )

    def test_readme_install_blocks_match_the_manifests(self):
        name = load(".claude-plugin/plugin.json")["name"]
        target = f"{name}@{load('.claude-plugin/marketplace.json')['name']}"
        self.assertEqual(target, f"{name}@{load('.agents/plugins/marketplace.json')['name']}")
        readme = (ROOT / "README.md").read_text()
        install = readme.split("## Install\n", 1)[1].split("<details>", 1)[0]
        blocks = [block.strip().splitlines() for block in re.findall(r"```sh\n(.*?)```", install, re.S)]
        self.assertEqual(
            blocks,
            [
                ["claude plugin marketplace add karanb192/grasp", f"claude plugin install {target}"],
                ["codex plugin marketplace add karanb192/grasp", f"codex plugin add {target}"],
            ],
        )

    def test_the_requests_shown_to_a_learner_stay_in_step(self):
        skill = (ROOT / "skills" / "grasp" / "SKILL.md").read_text()
        header = skill.split("---", 2)[1]
        hint = re.search(r'^argument-hint: "\[(.+)\]"$', header, re.M).group(1)
        requests = hint.split(" | ")
        self.assertEqual(
            requests,
            ["check TOPIC", "learn TOPIC", "continue my lesson", "keep LINK", "review", "progress", "help"],
        )
        # Claude Code shows angle brackets in a description as escaped text.
        description = header.replace("description: >-", "")
        self.assertNotRegex(description, r"[<>]")
        # A bare "help" in the description would load the skill during unrelated work.
        self.assertNotIn('"help"', description)

        def spans(text):
            return [span.lower().replace("<", "").replace(">", "") for span in re.findall(r"`([^`]+)`", text)]

        shown = spans(skill.split("## Show the requests\n", 1)[1].split("\n## ", 1)[0])
        table = spans((ROOT / "README.md").read_text().split("All requests and what they do", 1)[1].split("</details>", 1)[0])
        # The hint has room for one word after keep; the lists spell out all three.
        full = {"keep link": "keep link, file or note"}
        wanted = [full.get(request.lower(), request.lower()) for request in requests if request != "help"]
        wanted += ["show my map", "show my full card"]
        for request in wanted:
            self.assertIn(request, shown)
            self.assertIn(request, table)
        self.assertIn("help", table)

    def test_codex_starter_prompts_fit_the_directory_limits(self):
        prompts = load(".codex-plugin/plugin.json")["interface"]["defaultPrompt"]
        self.assertTrue(1 <= len(prompts) <= 3)
        self.assertEqual(len(set(prompts)), len(prompts))
        for prompt in prompts:
            self.assertLessEqual(len(prompt), 128, prompt)
            self.assertIn("Grasp", prompt)


if __name__ == "__main__":
    unittest.main()
