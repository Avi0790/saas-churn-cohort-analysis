"""Checks on the data, the SQL definitions and the numbers quoted in the README."""
import json
import os
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from run_analysis import adjusted_churn  # noqa: E402


def run_sql(con, name):
    return con.execute((ROOT / "sql" / name).read_text()).df()


@pytest.fixture(scope="module")
def con():
    os.chdir(ROOT)  # the staging views use paths relative to the repo root
    con = duckdb.connect()
    con.execute((ROOT / "sql" / "00_staging.sql").read_text())
    return con


@pytest.fixture(scope="module")
def summary():
    return json.loads((ROOT / "outputs" / "summary.json").read_text())


def test_one_bill_per_account_per_month(con):
    assert con.execute("""SELECT COUNT(*) FROM (SELECT customer_id, billing_month FROM subscriptions
                          GROUP BY ALL HAVING COUNT(*) > 1)""").fetchone()[0] == 0


def test_no_billing_after_churn(con):
    assert con.execute("""SELECT COUNT(*) FROM subscriptions s JOIN customer_facts c USING (customer_id)
                          WHERE s.billing_month > c.churn_month""").fetchone()[0] == 0


def test_every_account_appears_once(con):
    assert con.execute("SELECT COUNT(*), COUNT(DISTINCT customer_id) FROM customer_facts").fetchone() == (6000, 6000)


def test_cohort_retention_starts_at_100_and_never_rises(con):
    cohorts = run_sql(con, "01_cohort_retention.sql")
    assert (cohorts[cohorts.month_number == 0].retention_pct == 100).all()
    assert (cohorts.groupby("cohort_month").active_customers.diff().dropna() <= 0).all()


def test_at_risk_list_is_repeatable(con):
    first, second = (run_sql(con, "05_at_risk_accounts.sql") for _ in range(2))
    assert first.equals(second)


def test_headline_churn_matches_the_sql(con, summary):
    rates = run_sql(con, "02_day14_adoption_churn.sql").set_index("segment").churn_rate_first_3m_pct
    assert rates["Not adopted by Day 14"] == summary["churn_first_3m_non_adopters_pct"]
    assert rates["Adopted by Day 14"] == summary["churn_first_3m_adopters_pct"]


def test_gap_survives_the_adjustment(con, summary):
    non_adopters, adopters = adjusted_churn(con)
    assert round(non_adopters, 1) == summary["adjusted_churn_first_3m_non_adopters_pct"]
    assert round(adopters, 1) == summary["adjusted_churn_first_3m_adopters_pct"]
    assert non_adopters > 2 * adopters


def test_readme_quotes_current_numbers(summary):
    readme = (ROOT / "README.md").read_text()
    for text in (f"{summary['churn_first_3m_non_adopters_pct']}%", f"{summary['churn_first_3m_adopters_pct']}%",
                 f"{summary['adjusted_churn_first_3m_non_adopters_pct']}% vs {summary['adjusted_churn_first_3m_adopters_pct']}%",
                 f"{summary['active_at_risk_accounts']:,}", f"${summary['at_risk_arr_usd'] / 1e6:.2f}M",
                 f"${summary['projected_recovered_arr_usd'] / 1e3:.0f}K"):
        assert text in readme, text
