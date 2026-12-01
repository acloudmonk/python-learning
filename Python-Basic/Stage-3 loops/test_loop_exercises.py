import subprocess
import sys
import unittest
from pathlib import Path

from dictionary_calculator import add, divide, multiply, subtract
from number_palindrome import is_palindrome


def run_exercise(filename: str, user_input: str) -> str:
    script = Path(__file__).with_name(filename)
    completed = subprocess.run(
        [sys.executable, str(script)],
        input=user_input,
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )
    return completed.stdout


class NumberPalindromeTests(unittest.TestCase):
    def test_palindromes(self):
        for number in (0, 7, 121, 1001, 10**30 + 1):
            with self.subTest(number=number):
                self.assertTrue(is_palindrome(number))

    def test_non_palindromes(self):
        for number in (10, 123, -121):
            with self.subTest(number=number):
                self.assertFalse(is_palindrome(number))

    def test_cli_reports_result(self):
        output = run_exercise("number_palindrome.py", "121\n")
        self.assertIn("Number is Palindrome", output)

    def test_cli_handles_invalid_input(self):
        output = run_exercise("number_palindrome.py", "abc\n")
        self.assertIn("Please enter a valid integer.", output)


class DictionaryCalculatorTests(unittest.TestCase):
    def test_arithmetic_functions(self):
        self.assertEqual(add(2.5, -0.5), 2.0)
        self.assertEqual(subtract(2.0, 5.0), -3.0)
        self.assertEqual(multiply(-2.0, 3.0), -6.0)
        self.assertEqual(divide(3.0, 2.0), 1.5)

    def test_dividing_by_zero_raises(self):
        with self.assertRaises(ZeroDivisionError):
            divide(9.0, 0.0)

    def test_cli_recovers_from_errors_and_keeps_calculating(self):
        output = run_exercise(
            "dictionary_calculator.py", "9\n1\nabc\n4\n9\n0\n4\n9\n3\n5\n"
        )
        for message in (
            "Invalid choice!",
            "Please enter valid numbers.",
            "Cannot divide by zero.",
            "The result is: 3.0",
            "Exiting the program...",
        ):
            with self.subTest(message=message):
                self.assertIn(message, output)
