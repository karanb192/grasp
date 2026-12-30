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
        self.assertTrue((ROOT / "skills" / claude["name"] / "scripts" / "grasp.py").is_file())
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

    def test_readme_install_lines_match_the_manifests(self):
        name = load(".claude-plugin/plugin.json")["name"]
        target = f"{name}@{load('.claude-plugin/marketplace.json')['name']}"
        self.assertEqual(target, f"{name}@{load('.agents/plugins/marketplace.json')['name']}")
        readme = (ROOT / "README.md").read_text()
        self.assertIn(f"claude plugin install {target}", readme)
        self.assertIn(f"codex plugin add {target}", readme)


if __name__ == "__main__":
    unittest.main()
