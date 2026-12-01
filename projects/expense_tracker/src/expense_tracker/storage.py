"""Store and retrieve expenses using SQLite."""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Expense:
    description: str
    category: str
    amount_cents: int


def initialize(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            amount_cents INTEGER NOT NULL CHECK (amount_cents > 0)
        )
        """
    )


def add_expense(connection: sqlite3.Connection, expense: Expense) -> None:
    connection.execute(
        "INSERT INTO expenses (description, category, amount_cents) VALUES (?, ?, ?)",
        (expense.description, expense.category, expense.amount_cents),
    )


def read_expenses(connection: sqlite3.Connection) -> list[Expense]:
    rows = connection.execute(
        "SELECT description, category, amount_cents FROM expenses ORDER BY id"
    )
    return [Expense(description, category, cents) for description, category, cents in rows]
