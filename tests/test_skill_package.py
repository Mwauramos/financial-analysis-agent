import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "agensi" / "sec-company-analysis"


class AgensiPackageTests(unittest.TestCase):
    def test_skill_frontmatter_script_and_text_only_package(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: sec-company-financial-analysis\n"))
        self.assertIn("description:", skill.split("---", 2)[1])
        self.assertIn("references/metric-limitations.md", skill)
        script_path = SKILL_ROOT / "scripts" / "run_analysis.py"
        self.assertLess(script_path.stat().st_size, 20_000)
        self.assertIn("financial_analysis_agent import analyze_companies", script_path.read_text(encoding="utf-8"))
        allowed = {".md", ".py"}
        files = [path for path in SKILL_ROOT.rglob("*") if path.is_file()]
        self.assertEqual({path.suffix for path in files}, allowed)
        self.assertLess(sum(path.stat().st_size for path in files), 50 * 1024 * 1024)
        self.assertFalse(any(path.name in {".env", ".git"} for path in files))

    def test_listing_draft_has_example_and_known_limitations(self):
        listing = (ROOT / "agensi" / "listing-draft.md").read_text(encoding="utf-8")
        self.assertIn("## See it in action", listing)
        self.assertIn("### Known limitations", listing)
        self.assertGreater(len(listing), 700)


if __name__ == "__main__":
    unittest.main()
