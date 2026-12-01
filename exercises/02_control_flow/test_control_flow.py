import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).parent


def run_script(script: Path, user_input: str = "") -> str:
    return subprocess.run(
        [sys.executable, str(script)],
        input=user_input,
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    ).stdout


class ControlFlowTests(unittest.TestCase):
    def test_factorial_checks_domain(self):
        script = ROOT / "loops" / "factorial.py"
        for value, expected in (("0", 1), ("5", 120)):
            with self.subTest(value=value):
                output = run_script(script, value + "\n")
                self.assertIn(f"Factorial using a for loop: {expected}", output)
                self.assertIn(f"Factorial using a while loop: {expected}", output)
        for value in ("-3", "abc"):
            with self.subTest(value=value):
                self.assertIn(
                    "Please enter a non-negative integer.", run_script(script, value + "\n")
                )

    def test_vowel_checker_requires_one_english_letter(self):
        script = ROOT / "conditionals" / "vowel_or_consonant.py"
        for value, expected in (
            ("A", "A is a vowel"),
            ("b", "b is a consonant"),
            ("1", "Please enter one English letter."),
            ("ae", "Please enter one English letter."),
            ("", "Please enter one English letter."),
        ):
            with self.subTest(value=value):
                self.assertIn(expected, run_script(script, value + "\n"))

    def test_perfect_and_harshad_are_distinct(self):
        script = ROOT / "loops" / "perfect_and_harshad_numbers.py"
        output = run_script(script, "18\n")
        self.assertIn("Perfect (using a loop): False", output)
        self.assertIn("Perfect (using a comprehension): False", output)
        self.assertIn("Harshad: True", output)
        self.assertIn("Please enter a positive integer.", run_script(script, "0\n"))

    def test_pattern_outputs_match_documented_examples(self):
        scripts = sorted((ROOT / "patterns").glob("*.py"))
        self.assertTrue(scripts)
        for script in scripts:
            with self.subTest(script=script.name):
                expected = script.read_text(encoding="utf-8").split("\n\n", 1)[0]
                expected = [line.removeprefix("# ").rstrip() for line in expected.splitlines()]
                actual = [line.rstrip() for line in run_script(script).splitlines()]
                self.assertEqual(actual, expected)
