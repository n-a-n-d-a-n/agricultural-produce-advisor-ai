"""Compile the Java sources and exercise the file interface in a temporary directory."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


class MonitorTest(unittest.TestCase):
    def test_alerts_and_empty_inventory(self):
        sources = Path(__file__).resolve().parent / "dsa"
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            data = work / "dsa"
            data.mkdir()
            subprocess.run(["javac", "-encoding", "UTF-8", "-d", folder,
                            str(sources / "StockMonitor.java"),
                            str(sources / "CropPriceAnalyzer.java")], check=True)
            stock = dict(id=42, user_id=1, crop_name="Onion", crop_mr="कांदा",
                         quantity_kg=20, harvest_date="2000-01-01",
                         storage_type="normal", status="active")
            for rows, ids in [([stock], [42]), ([], [])]:
                (data / "stock_data.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
                subprocess.run(["java", "-cp", folder, "StockMonitor"], cwd=work, check=True)
                report = json.loads((data / "alerts.json").read_text(encoding="utf-8"))
                self.assertEqual(report["total_alerts"], len(ids))
                self.assertEqual([row["stock_id"] for row in report["alerts"]], ids)


if __name__ == "__main__":
    unittest.main()
