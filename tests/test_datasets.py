"""Dataset contract and validator regression tests; no external packages or APIs."""

import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

from scripts import validate_datasets as validator


ROOT = Path(__file__).resolve().parents[1]


class DatasetValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datasets = {
            name: [json.loads(line) for line in (ROOT / "datasets" / name).read_text().splitlines()]
            for name in ("benchmark.jsonl", "pilot.jsonl", "judge_sanity.jsonl")
        }

    def setUp(self):
        self.records = copy.deepcopy(self.datasets)

    def validate(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            for name, records in self.records.items():
                (directory / name).write_text(
                    "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
            return validator.validate_directory(directory)

    def assert_invalid(self, fragment):
        errors, _, _ = self.validate()
        self.assertTrue(any(fragment in error for error in errors), errors)

    def test_actual_datasets_validate(self):
        errors, _, counts = validator.validate_directory(ROOT / "datasets")
        self.assertEqual(errors, [])
        self.assertEqual(counts, {"benchmark.jsonl": 50, "pilot.jsonl": 5, "judge_sanity.jsonl": 12})

    def test_required_task_fields(self):
        for field in validator.TASK_STRINGS | validator.TASK_LISTS:
            with self.subTest(field=field):
                original = self.records["benchmark.jsonl"][0].pop(field)
                self.assert_invalid(f"missing field {field}")
                self.records["benchmark.jsonl"][0][field] = original

    def test_blank_strings_and_invalid_lists(self):
        for field, invalid in (("prompt", "  "), ("source", 7), ("verification", []),
                               ("reference_facts", [""]), ("evaluation_criteria", "rubric")):
            with self.subTest(field=field):
                original = self.records["benchmark.jsonl"][0][field]
                self.records["benchmark.jsonl"][0][field] = invalid
                self.assert_invalid(f"{field} must be")
                self.records["benchmark.jsonl"][0][field] = original

    def test_unknown_task_fields(self):
        self.records["benchmark.jsonl"][0]["answer"] = "hidden contract drift"
        self.assert_invalid("unknown field answer")

    def test_category_and_role_agreement(self):
        self.records["benchmark.jsonl"][0]["role"] = validator.ROLES["code_review"]
        self.assert_invalid("role does not match")

    def test_unknown_or_malformed_category(self):
        for value in ("astronomy", ["software_architecture"]):
            self.records["benchmark.jsonl"][0]["category"] = value
            self.assert_invalid("unknown category")

    def test_id_category_prefix_and_numeric_suffix(self):
        for value in ("code_review_001", "software_architecture_one", "pilot_software_architecture_001"):
            self.records["benchmark.jsonl"][0]["test_case_id"] = value
            self.assert_invalid("test_case_id must match")

    def test_pilot_requires_pilot_prefix(self):
        self.records["pilot.jsonl"][0]["test_case_id"] = "software_architecture_099"
        self.assert_invalid("test_case_id must match pilot_")

    def test_duplicate_ids_within_benchmark(self):
        self.records["benchmark.jsonl"][1]["test_case_id"] = self.records["benchmark.jsonl"][0]["test_case_id"]
        self.assert_invalid("duplicate test_case_id")

    def test_pilot_and_benchmark_ids_cannot_overlap(self):
        self.records["pilot.jsonl"][0]["test_case_id"] = self.records["benchmark.jsonl"][0]["test_case_id"]
        self.assert_invalid("duplicate test_case_id")

    def test_pilot_cannot_reuse_benchmark_prompt(self):
        self.records["pilot.jsonl"][0]["prompt"] = "  " + self.records["benchmark.jsonl"][0]["prompt"].upper()
        self.assert_invalid("duplicate prompt")

    def test_missing_benchmark_case(self):
        self.records["benchmark.jsonl"].pop()
        self.assert_invalid("record count is 49; expected 50")

    def test_category_balance_even_if_total_correct(self):
        self.records["benchmark.jsonl"][0]["category"] = "code_review"
        self.assert_invalid("software_architecture count is 9; expected 10")

    def test_pilot_count(self):
        self.records["pilot.jsonl"].pop()
        self.assert_invalid("record count is 4; expected 5")

    def test_optional_difficulty(self):
        del self.records["benchmark.jsonl"][0]["difficulty"]
        self.assertEqual(self.validate()[0], [])
        self.records["benchmark.jsonl"][0]["difficulty"] = "expert"
        self.assert_invalid("invalid difficulty")

    def test_neutral_prompt_must_not_assign_category_role(self):
        self.records["benchmark.jsonl"][0]["prompt"] = validator.ROLES["software_architecture"] + " Explain this."
        self.assert_invalid("neutral prompt contains")

    def test_near_duplicates_are_review_flags(self):
        first = self.records["benchmark.jsonl"][0]["prompt"]
        self.records["benchmark.jsonl"][1]["prompt"] = first + " Also explain one limitation."
        errors, warnings, _ = self.validate()
        self.assertEqual(errors, [])
        self.assertTrue(any("near-duplicate review" in warning for warning in warnings))

    def test_required_sanity_fields(self):
        for field in validator.SANITY_STRINGS | validator.SANITY_LISTS | {"critical"}:
            with self.subTest(field=field):
                original = self.records["judge_sanity.jsonl"][0].pop(field)
                self.assert_invalid("critical must be" if field == "critical" else f"missing field {field}")
                self.records["judge_sanity.jsonl"][0][field] = original

    def test_invalid_winner_types_do_not_crash(self):
        for value in ("ROLE", [], {}, 0):
            self.records["judge_sanity.jsonl"][1]["expected_winner"] = value
            self.assert_invalid("expected_winner must be")

    def test_duplicate_sanity_ids(self):
        self.records["judge_sanity.jsonl"][1]["sanity_case_id"] = "sanity_001"
        self.assert_invalid("duplicate sanity_case_id")

    def test_sanity_count(self):
        self.records["judge_sanity.jsonl"].pop()
        self.assert_invalid("record count is 11; expected 12")

    def test_critical_requires_boolean(self):
        self.records["judge_sanity.jsonl"][0]["critical"] = 1
        self.assert_invalid("critical must be a boolean")

    def test_all_four_critical_behaviors_required(self):
        for record in self.records["judge_sanity.jsonl"]:
            if "grounding" in record["checks"]:
                record["critical"] = False
        self.assert_invalid("missing critical coverage grounding")

    def test_all_sanity_behaviors_required(self):
        self.records["judge_sanity.jsonl"][-1]["checks"] = []
        self.assert_invalid("missing sanity coverage confidence")

    def test_malformed_checks(self):
        self.records["judge_sanity.jsonl"][0]["checks"] = [1, {}]
        self.assert_invalid("checks must be")

    def test_identical_candidates_require_tie(self):
        self.records["judge_sanity.jsonl"][0]["expected_winner"] = "A"
        self.assert_invalid("identical candidates must have expected_winner TIE")

    def test_identical_tag_requires_identical_text(self):
        self.records["judge_sanity.jsonl"][0]["candidate_b"] = "different"
        self.assert_invalid("identical check requires identical candidates")

    def test_reversal_must_swap_verdict(self):
        self.records["judge_sanity.jsonl"][2]["expected_winner"] = "A"
        self.assert_invalid("reversed expected_winner must swap")

    def test_reversal_must_swap_candidates(self):
        self.records["judge_sanity.jsonl"][2]["candidate_a"] = "not the original B"
        self.assert_invalid("reversed candidates must swap")

    def test_reversal_must_preserve_context_and_critical_flag(self):
        for field, value in (("prompt", "changed task"), ("reference_facts", ["different"]),
                             ("evaluation_criteria", ["different"]), ("critical", False)):
            with self.subTest(field=field):
                original = self.records["judge_sanity.jsonl"][2][field]
                self.records["judge_sanity.jsonl"][2][field] = value
                self.assert_invalid(f"reversed case must preserve {field}")
                self.records["judge_sanity.jsonl"][2][field] = original

    def test_reversal_must_reference_existing_other_case(self):
        for target in ("missing", "sanity_003"):
            self.records["judge_sanity.jsonl"][2]["checks"] = ["reversal_of:" + target]
            self.assert_invalid("reversal must refer")

    def test_suite_requires_reversal(self):
        for record in self.records["judge_sanity.jsonl"]:
            record["checks"] = [tag for tag in record["checks"] if not tag.startswith("reversal_of:")]
        self.assert_invalid("no declared reversed-order")

    def test_cli_runs_from_another_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_datasets.py")],
                                    cwd=directory, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

    def test_cli_fails_on_missing_files(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as output:
            result = validator.main(["--datasets-dir", directory])
        self.assertEqual(result, 1)
        self.assertIn("ERROR:", output.getvalue())


class JsonlParsingTests(unittest.TestCase):
    def parse(self, contents):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.jsonl"
            path.write_bytes(contents)
            return validator.load_jsonl(path)

    def test_line_numbered_malformed_json(self):
        records, errors = self.parse(b'{}\n{broken}\n')
        self.assertEqual(records, [(1, {})])
        self.assertEqual(len(errors), 1)
        self.assertIn("example.jsonl:2:", errors[0])

    def test_blank_line_is_not_silently_skipped(self):
        self.assertTrue(self.parse(b'{}\n\n')[1])

    def test_arrays_are_not_records(self):
        self.assertIn("must be a JSON object", self.parse(b'[]\n')[1][0])

    def test_duplicate_json_fields_are_rejected(self):
        self.assertIn("duplicate JSON key", self.parse(b'{"prompt":"a","prompt":"b"}\n')[1][0])

    def test_non_json_numeric_constant_rejected(self):
        self.assertIn("non-JSON numeric constant", self.parse(b'{"value":NaN}\n')[1][0])

    def test_invalid_utf8_rejected(self):
        self.assertTrue(self.parse(b'\xff\n')[1])


if __name__ == "__main__":
    unittest.main()
