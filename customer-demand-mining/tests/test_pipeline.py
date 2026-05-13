from pathlib import Path
import subprocess
import sys
import unittest


class PipelineTest(unittest.TestCase):
    def test_pipeline_runs_with_mock_data(self):
        root = Path(__file__).resolve().parents[1]
        script = root / "src" / "run_pipeline.py"
        result = subprocess.run([sys.executable, str(script), "--root", str(root)], capture_output=True, text=True, check=True)
        self.assertIn("projects:", result.stdout)
        self.assertTrue((root / "outputs" / "requirement_pool" / "requirement_pool.csv").exists())
        self.assertTrue((root / "outputs" / "weekly_reports" / "weekly_product_report.md").exists())
        self.assertTrue((root / "outputs" / "backlog" / "product_backlog.csv").exists())


if __name__ == "__main__":
    unittest.main()
