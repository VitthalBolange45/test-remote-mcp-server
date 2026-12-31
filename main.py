import sqlite3
import json
from pathlib import Path
from datetime import datetime
from fastmcp import FastMCP

mcp = FastMCP("Daily Expense Tracker")

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "expenses.db"
CATEGORY_PATH = BASE_DIR / "category.json"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL CHECK(amount > 0),
                category TEXT NOT NULL,
                subcategory TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def load_categories():
    with open(CATEGORY_PATH, "r", encoding="utf-8") as file:
        return json.load(file)["categories"]


def validate_date_range(start_date, end_date):
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Date format must be YYYY-MM-DD.")

    if start > end:
        raise ValueError("Start date cannot be after end date.")

    return start_date, end_date


initialize_database()


# RESOURCE: Categories and Subcategories

@mcp.resource("categories://all")
def get_all_categories() -> str:
    """Provides all available categories and subcategories."""

    return json.dumps(
        load_categories(),
        indent=4,
        ensure_ascii=False
    )


# TOOL 1: Add Expense

@mcp.tool()
def add_expense(
    amount: float,
    category: str,
    subcategory: str,
    description: str = ""
) -> dict:
    """Add a new expense with amount, category, subcategory and description."""

    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    categories = load_categories()

    if category not in categories:
        raise ValueError(f"Invalid category: {category}")

    if subcategory not in categories[category]:
        raise ValueError(f"Invalid subcategory: {subcategory}")

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO expenses
            (amount, category, subcategory, description)
            VALUES (?, ?, ?, ?)
            """,
            (amount, category, subcategory, description)
        )
        conn.commit()

        expense_id = cursor.lastrowid

    return {
        "success": True,
        "message": "Expense added successfully.",
        "expense": {
            "id": expense_id,
            "amount": amount,
            "category": category,
            "subcategory": subcategory,
            "description": description
        }
    }


# TOOL 2: List Expenses Within Date Range

@mcp.tool()
def list_expenses(
    start_date: str,
    end_date: str
) -> dict:
    """List all expenses within the selected date range."""

    start_date, end_date = validate_date_range(
        start_date, end_date
    )

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, amount, category, subcategory, description
            FROM expenses
            WHERE date(created_at) BETWEEN ? AND ?
            ORDER BY created_at DESC
            """,
            (start_date, end_date)
        ).fetchall()

    expenses = [dict(row) for row in rows]

    return {
        "start_date": start_date,
        "end_date": end_date,
        "total_expense": round(
            sum(item["amount"] for item in expenses), 2
        ),
        "total_transactions": len(expenses),
        "expenses": expenses
    }


# TOOL 3: Category Wise Expense

@mcp.tool()
def category_wise_expense(
    start_date: str,
    end_date: str
) -> dict:
    """Calculate category and subcategory expenses within a date range."""

    start_date, end_date = validate_date_range(
        start_date, end_date
    )

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                category,
                subcategory,
                SUM(amount) AS total_amount,
                COUNT(*) AS transaction_count
            FROM expenses
            WHERE date(created_at) BETWEEN ? AND ?
            GROUP BY category, subcategory
            ORDER BY total_amount DESC
            """,
            (start_date, end_date)
        ).fetchall()

    summary = {}

    for row in rows:
        category = row["category"]

        if category not in summary:
            summary[category] = {
                "total_amount": 0,
                "transaction_count": 0,
                "subcategories": []
            }

        summary[category]["total_amount"] += row["total_amount"]
        summary[category]["transaction_count"] += row["transaction_count"]

        summary[category]["subcategories"].append({
            "subcategory": row["subcategory"],
            "amount": round(row["total_amount"], 2),
            "transaction_count": row["transaction_count"]
        })

    for category in summary:
        summary[category]["total_amount"] = round(
            summary[category]["total_amount"], 2
        )

    return {
        "start_date": start_date,
        "end_date": end_date,
        "category_summary": summary,
        "grand_total": round(
            sum(item["total_amount"] for item in summary.values()), 2
        )
    }


# TOOL 4: Monthly Expense Summary

@mcp.tool()
def monthly_expense_summary(month: str) -> dict:
    """Generate monthly expense summary with category breakdown."""

    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        raise ValueError("Month format must be YYYY-MM.")

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                category,
                SUM(amount) AS total_amount,
                COUNT(*) AS transaction_count
            FROM expenses
            WHERE strftime('%Y-%m', created_at) = ?
            GROUP BY category
            ORDER BY total_amount DESC
            """,
            (month,)
        ).fetchall()

        overall = conn.execute(
            """
            SELECT
                COALESCE(SUM(amount), 0) AS total_expense,
                COUNT(*) AS total_transactions
            FROM expenses
            WHERE strftime('%Y-%m', created_at) = ?
            """,
            (month,)
        ).fetchone()

    return {
        "month": month,
        "total_expense": round(overall["total_expense"], 2),
        "total_transactions": overall["total_transactions"],
        "category_breakdown": [
            {
                "category": row["category"],
                "amount": round(row["total_amount"], 2),
                "transaction_count": row["transaction_count"]
            }
            for row in rows
        ]
    }


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
