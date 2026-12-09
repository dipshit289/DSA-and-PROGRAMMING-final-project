import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import main as monitor
import student_dashboard as dashboard
from recommended_action import recommend_action
from water_quality import evaluate_water_quality, reading_pair


TODAY = date(2026, 10, 15)


# Build a dated test with five identical reading pairs.
def water_test(day, ph=7, turbidity=2):
    return {"date": day, "readings": [{"ph": ph, "turbidity": turbidity} for _ in range(5)]}


class MonitorTests(unittest.TestCase):
    # Give each test a private data folder and captured console output.
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.folder = Path(folder)
        self.enterContext(patch.object(monitor, "project_folder", folder))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.fountain = {"id": "F-0001", "location": monitor.locations["F-0001"]}
        self.write("water_records.json", [self.fountain])
        self.write("users.json", [{"username": "staff", "password": "demo"}])

    # Write a JSON fixture to the private data folder.
    def write(self, name, value):
        (self.folder / name).write_text(json.dumps(value), encoding="utf-8")

    # Run the actual menu on a fixed date and return its output.
    def menu(self, *choices, password="demo"):
        self.output.seek(0)
        self.output.truncate()
        with patch("builtins.input", side_effect=choices), patch("getpass.getpass", return_value=password):
            monitor.main(TODAY)
        return self.output.getvalue()

    # Check all four decisions and inclusive boundaries before display rounding.
    def test_quality_limits_and_actions(self):
        for ph, turbidity, flags, status in [
            (6.5, 5, (1, 1), "Within recorded test limits"),
            (8.5, 5.01, (1, 0), "Do not use - high cloudiness"),
            (6.496, 5, (0, 1), "Do not use - pH"),
            (8.501, 6, (0, 0), "Critical"),
        ]:
            with self.subTest(ph=ph, turbidity=turbidity):
                result = evaluate_water_quality(water_test("2026-10-10", ph, turbidity))
                self.assertEqual((result["ph_flag"], result["turbidity_flag"]), flags)
                self.assertTrue(result["status"].startswith(status))
                self.assertEqual((result["status"], result["action"]), recommend_action(*flags))
        for bad in (True, -1, 2, "1"):
            for flags in ((bad, 1), (1, bad)):
                with self.assertRaises(ValueError):
                    recommend_action(*flags)

    # Reproduce the documented October assessment and its maintenance reminders.
    def test_sample_dashboard_with_varied_readings(self):
        sample = water_test("2026-10-10")
        sample["readings"] = [{"ph": ph, "turbidity": turbidity} for ph, turbidity in
                              zip([7.2, 7.4, 7.3, 7.1, 7.5], [1.8, 2, 1.9, 2.1, 1.7])]
        self.fountain.update(test_history=[water_test("2026-10-20"), sample],
                             last_cleaned="2026-09-20", cleaning_cycle_days=30,
                             filter_replaced="2026-08-15", filter_cycle_months=3)
        self.write("water_records.json", [self.fountain])
        output = self.menu("1", "1", "1", "3", "4")
        for expected in ("10 October 2026", "7.30", "1.90 NTU", "20 October 2026", "Due soon",
                         "15 November 2026", "On schedule", "drinkability not confirmed"):
            self.assertIn(expected, output)

    # Retain an existing JSON measurement beyond the usual decimal precision.
    def test_decimal_literal_survives_maintenance_save(self):
        precise = "8.5000000000000000000000000000000000000001"
        self.fountain["test_history"] = [water_test("2026-10-15", precise)]
        raw = json.dumps([self.fountain]).replace(f'"{precise}"', precise)
        (self.folder / "water_records.json").write_text(raw, encoding="utf-8")
        output = self.menu("2", "staff", "2", "1", "3", "1", "3", "1", "3", "7")
        self.assertIn("Outside set range", output)
        saved = monitor.read_records()[0]["test_history"][0]
        self.assertEqual(evaluate_water_quality(saved)["average_ph"], Decimal(precise))

    # Incomplete tests and invalid pairs must produce no assessment.
    def test_invalid_readings(self):
        for ph, turbidity in [(True, 0), (15, 0), (-1, 0), (7, -1), ("NaN", 1), (7, "Infinity"), ("", 2)]:
            self.assertIsNone(reading_pair(ph, turbidity))
        for test in [None, {}, {"readings": []}, {"readings": [None] * 5}, water_test("", 7, "bad")]:
            self.assertIsNone(evaluate_water_quality(test))

    # Search across both histories and prefer the last entry on a tied date.
    def test_latest_search_and_retention(self):
        old = water_test("2026-09-01")
        first = water_test("2026-10-15")
        second = water_test("2026-10-15", 8)
        future = water_test("2026-10-20")
        self.fountain["test_history"] = [future, first, old, second]
        monitor.archive_tests(self.fountain, 1)
        self.assertEqual(self.fountain["archived_tests"], [old, first, second])
        self.assertEqual(self.fountain["test_history"], [future])
        self.assertIs(dashboard.latest_test(self.fountain, TODAY), second)
        self.assertIsNone(dashboard.latest_test(self.fountain, date(2025, 1, 1)))
        self.assertIsNone(dashboard.latest_test({"test_history": []}, TODAY))
        for invalid in (True, 0, -1, "2"):
            with self.assertRaises(ValueError):
                monitor.archive_tests(self.fountain, invalid)

    # Check leap years, month ends, invalid cycles, and all reminder windows.
    def test_schedule_boundaries(self):
        self.assertEqual(dashboard.due_date("2024-01-31", 1, "months"), date(2024, 2, 29))
        self.assertEqual(dashboard.due_date("2025-11-30", 3, "months"), date(2026, 2, 28))
        self.assertEqual(dashboard.due_date("2026-10-10", 5, "days"), TODAY)
        for args in [("bad", 1, "days"), ("9999-12-31", 1, "days"), ("2026-01-01", True, "days"),
                     ("2026-01-01", 1, "weeks")]:
            self.assertIsNone(dashboard.due_date(*args))
        for days, status in [(-1, "Overdue"), (0, "Due today"), (14, "Due soon"), (15, "On schedule")]:
            self.assertEqual(dashboard.due_status(TODAY + timedelta(days=days), TODAY), status)
        self.assertEqual(dashboard.due_status(None, TODAY), "No maintenance record")

    # Failed login keeps write actions unavailable while allowing student searches.
    def test_student_access_and_lookup(self):
        output = self.menu("2", "staff", "staff", "staff", "7", "5", "1", "9", "1", "3", "2", "1", "4", password="wrong")
        for message in ["attempt 3 of 3", "Invalid location number", "No water test recorded", "No archived water tests"]:
            self.assertIn(message, output)
        self.assertEqual(output.count("Invalid choice"), 2)
        self.assertEqual(monitor.load_json("water_records.json"), [self.fountain])

    # Retry a bad reading, preserve precise input, and display it after restarting.
    def test_personnel_encode_archive_and_reload(self):
        self.write("settings.json", {"max_active_test_records": 1})
        precise = "5.0000000000000001"
        output = self.menu("2", "staff", "1", "1", "", "15,5", *[f"7,{precise}"] * 5,
                           "1", "1", "2026-10-20", *(["7,2"] * 5), "7")
        self.assertIn("Invalid reading", output)
        saved = monitor.load_json("water_records.json")[0]
        self.assertEqual(len(saved["test_history"]), 1)
        archived = saved["archived_tests"][0]
        self.assertEqual(Decimal(str(archived["readings"][0]["turbidity"])), Decimal(precise))
        self.assertIn("high cloudiness", archived["alert"])
        output = self.menu("1", "1", "1", "3", "2", "1", "4")
        self.assertIn("Last test       : 15 October 2026", output)
        self.assertIn("Above set limit", output)
        self.assertIn(precise, output)

    # Retry invalid dates, cycles and conditions and persist each maintenance action.
    def test_maintenance_workflow(self):
        output = self.menu("2", "staff", "2", "1", "1", "2026-10-20", "2026-10-10", "0", "5",
                           "2", "1", "2", "2026-08-31", "2", "0", "2",
                           "2", "1", "3", "3", "2", "1", "x", "3", "1", "3", "7")
        self.assertEqual(output.count("Maintenance record saved"), 3)
        self.assertRegex(output, r"15 October 2026\s+Status\s*:\s*Due today")
        self.assertRegex(output, r"31 October 2026\s+Status\s*:\s*On schedule")
        self.assertEqual(monitor.load_json("water_records.json")[0]["filter_condition"], "REPLACEMENT REQUIRED")

    # Flag incomplete results in both views without interrupting the menu.
    def test_login_retry_logout_and_location_details(self):
        self.write("water_records.json", [self.fountain, {"id": "F-0002", "location": monitor.locations["F-0002"]}])
        output = self.menu("2", "wrong", "staff", "6", "1", "1", "2", "1", "2", "3", "4")
        for expected in ("attempt 1 of 3", "PERSONNEL MENU", "Logged out.", "Location : Multipurpose Hall",
                         "Last cleaning: Not recorded", "No active test results."):
            self.assertIn(expected, output)

    def test_location_order_and_choice(self):
        self.write("water_records.json", list(reversed(monitor.initial_records())))
        records = monitor.read_records()
        self.assertEqual([r["id"] for r in records], ["F-0001", "F-0002"])
        with patch("builtins.input", side_effect=["3", "2"]):
            self.assertEqual(monitor.select_fountain(records)["id"], "F-0002")
        self.assertIn("Invalid location number", self.output.getvalue())

    def test_map_from_both_menus(self):
        with patch("fountain_map.show_water_fountains_map") as open_map:
            self.menu("1", "3", "4")
            self.menu("2", "staff", "5", "7")
            self.assertEqual(open_map.call_count, 2)

    def test_terminal_width(self):
        self.fountain["filter_condition"] = "A" * 85
        self.fountain["test_history"] = [water_test("2026-10-10", 7, 8)]
        self.write("water_records.json", [self.fountain])
        output = self.menu("1", "1", "1", "2", "3", "4")
        self.assertTrue(all(len(line) <= 60 for line in output.splitlines()))
        self.assertIn("=" * 60, output.splitlines())
        self.assertIn("-" * 60, output.splitlines())
        self.assertIn("sediment filter", output)
        self.assertIn("a" * 84, "".join(output.split()))

    def test_flexible_dates(self):
        with patch("builtins.input", side_effect=["2026-2-30", "2026-2-9"]):
            self.assertEqual(monitor.ask_date("Date: ", TODAY), "2026-02-09")

    def test_incomplete_archived_test(self):
        self.fountain["archived_tests"] = [{"date": "2026-10-14", "readings": [{}]}]
        self.write("water_records.json", [self.fountain])
        output = self.menu("1", "1", "1", "3", "2", "1", "4")
        self.assertIn("Needs attention", output)
        self.assertIn("ARCHIVED WATER TESTS", output)
        self.assertIn("Thank you", output)

    # Reject malformed JSON, records, and test dates without rewriting the file.
    def test_corrupt_records_preserved(self):
        path = self.folder / "water_records.json"
        for content in ["{", "{}", "[null]", "[NaN]", '[{"id":"F-0001","location":"Gym","test_history":{}}]',
                        '[{"id":"F-0001","location":"Gym","test_history":[{"date":"2026-02-30"}]}]']:
            path.write_text(content, encoding="utf-8")
            self.assertIn("Cannot start", self.menu())
            self.assertEqual(path.read_text(encoding="utf-8"), content)

    # Start without optional files and report an invalid retention setting.
    def test_first_run_and_invalid_settings(self):
        for name in ("users.json", "water_records.json"):
            (self.folder / name).unlink()
        self.assertIn("No personnel accounts", self.menu("1", "4"))
        self.assertEqual(monitor.load_json("water_records.json"), monitor.initial_records())
        self.write("settings.json", {"max_active_test_records": False})
        self.assertIn("Cannot start", self.menu())

    # Keep the old record in memory and on disk when replacement fails.
    def test_failed_save_discards_edit(self):
        with patch("main.os.replace", side_effect=PermissionError("file is locked")):
            output = self.menu("2", "staff", "2", "1", "3", "3", "3", "1", "3", "7")
        self.assertIn("file is locked", output)
        self.assertIn("Filter condition : Not recorded", output)
        self.assertEqual(monitor.load_json("water_records.json"), [self.fountain])
        self.assertFalse(list(self.folder.glob("*.tmp")))

    # Prevent a second writer from overwriting another session's changes.
    def test_stale_writer_and_busy_lock(self):
        previous = monitor.read_records()
        edited = monitor.read_records()
        edited[0]["filter_condition"] = "NORMAL"
        monitor.save_records(edited, previous=previous)
        with self.assertRaisesRegex(ValueError, "Another session"):
            monitor.save_records(previous, previous=previous)
        # A second process holds the file until its input closes.
        script = (
            "import main, sys\n"
            "lock = main.start_save(sys.argv[1])\n"
            "print('ready', flush=True)\n"
            "sys.stdin.read()\n"
        )
        path = self.folder / "water_records.json"
        with subprocess.Popen([sys.executable, "-c", script, str(path)], cwd=Path(monitor.__file__).parent,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as writer:
            try:
                self.assertEqual(writer.stdout.readline().strip(), "ready")
                with self.assertRaises(OSError):
                    monitor.save_records(previous)
            finally:
                writer.kill()
                writer.wait(timeout=10)
        # The operating system releases the reservation even after a forced exit.
        monitor.save_records(edited, previous=edited)
        self.assertEqual(monitor.read_records(), edited)
        self.assertFalse(list(self.folder.glob("*.tmp")))

    # Leave the saved data intact if input ends during an unfinished test.
    def test_interrupted_entry(self):
        with patch("builtins.input", side_effect=["2", "staff", "1", "1", "", "7,2", EOFError()]):
            with patch("getpass.getpass", return_value="demo"):
                monitor.main(TODAY)
        self.assertIn("Closing the fountain monitor", self.output.getvalue())
        self.assertEqual(monitor.load_json("water_records.json"), [self.fountain])

    # Run each script from another directory with its established menu numbers.
    def test_all_launchers(self):
        source = Path(monitor.__file__).parent
        for name in ("fountain_locations.py", "main.py", "test.py", "k", "recommended_action.py", "student_dashboard.py", "water_quality.py"):
            shutil.copyfile(source / name, self.folder / name)
        for name, archive, leave in [("main.py", "4", "5"), ("test.py", "5", "4"), ("k", "4", "5")]:
            with self.subTest(name=name):
                result = subprocess.run([sys.executable, str(self.folder / name)],
                                        input="1\n9\n1\n1\n3\n2\n1\n4\n" if name == "main.py" else f"1\n1\n3\nF-0001\n{archive}\nF-0001\n{leave}\n",
                                        capture_output=True, text=True, timeout=10, cwd=self.folder.parent)
                self.assertEqual(result.returncode, 0, result.stderr)
                for expected in ("Invalid choice", "No water test recorded", "No archived water tests", "Thank you"):
                    self.assertIn(expected, result.stdout)


if __name__ == "__main__":
    unittest.main()
