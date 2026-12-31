from datetime import date

NOTION_VERSION = "2022-06-28"

# Verified Notion Database IDs
DB_IDS = {
    "savings_goals": "43f61529-706a-818a-a824-c468e2a4b117",
    "monthly_tracker": "43f61529-706a-81d8-b216-c91d89520e41",
    "tbills": "43f61529-706a-81c6-a7b8-f57ff391777c",
    "investments": "43f61529-706a-8198-b065-ff4c38eef11a",
    "transactions": "43f61529-706a-8131-a582-cd42a04db619",
    "accounts": "43f61529-706a-81ae-b88d-ce7fb7fc9377",
    "project_50": "1e961529-706a-8267-8276-81d31c1d68d8",
    "weekly_resets": "44561529-706a-8127-966b-fab759c312bf",
    "monthly_resets": "44561529-706a-8133-b532-d56db2509bfc",
    "quarterly_resets": "44561529-706a-81c6-8b27-ff51514e0e26",
    "comrades_weekly": "44661529-706a-81da-8ee2-d9c7df5bd948",
    "comrades_runs": "44661529-706a-81fb-8857-cbbf13cff9a9",
}

SAVINGS_ACCOUNT_KEYWORDS = ("general savings", "fixed deposit", "topup", "emergency fund")
EASY_WORKOUT_TYPES = {"Easy Aerobic", "Recovery Flush", "Long Run"}

COMRADES_GOAL_KM = 1400.0
SHOE_RETIRE_KM = 550.0
DEFAULT_MONTHLY_GOALS_K = 6900.0

COMRADES_DATE = date(2027, 6, 13)
EXAMS_START = date(2027, 5, 25)
EXAMS_END = date(2027, 6, 8)
P50_START = date(2026, 12, 24)
P50_END = date(2027, 2, 11)

PALETTE = ["#10b981", "#6366f1", "#f59e0b", "#ec4899", "#06b6d4", "#a855f7", "#22c55e"]
MONTH_ORDER = ["Dec 2026", "Jan 2027", "Feb 2027", "Mar 2027", "Apr 2027", "May 2027", "Jun 2027"]
