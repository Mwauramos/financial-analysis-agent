import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "agensi" / "sec-company-analysis"


class AgensiPackageTests(unittest.TestCase):
    def test_openai_is_optional_and_not_a_core_install_dependency(self):
        project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        core_dependencies = project.split("dependencies = [", 1)[1].split("]", 1)[0]
        self.assertNotIn('"openai', core_dependencies)
        self.assertIn('[project.optional-dependencies]', project)
        self.assertIn('openai = ["openai>=', project)

    def test_skill_frontmatter_script_and_text_only_package(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: sec-company-financial-analysis\n"))
        self.assertIn("description:", skill.split("---", 2)[1])
        self.assertIn("references/metric-limitations.md", skill)
        self.assertIn("does not require an OpenAI API key", skill)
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
        self.assertIn("## Price\n\nFree", listing)
        self.assertIn("## See it in action", listing)
        self.assertIn("### Known limitations", listing)
        self.assertGreater(len(listing), 700)

    def test_mit_scope_excludes_agensi_skill_materials(self):
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)
        self.assertIn("does not apply to the Agensi skill package", license_text)


if __name__ == "__main__":
    unittest.main()
