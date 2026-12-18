"""Run the SQL layer in DuckDB, export Power BI-ready tables, draw charts, size the opportunity."""
from pathlib import Path
import json
import duckdb
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
SQL, OUT, FIG = ROOT / "sql", ROOT / "outputs", ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# Opportunity-sizing assumption: share of at-risk non-adopters an onboarding nudge converts
# into Day-14 adopters. This is an assumption, not a measured result; change it to see other scenarios.
NUDGE_CONVERSION = 0.25


def q(con, name):
    return con.execute((SQL / name).read_text()).df()


def adjusted_churn(con):
    """First-3-month churn for non-adopters and adopters with the same mix of accounts.

    Adopters could churn less just because more of them are on Pro or came from a better channel. A logistic
    regression holds plan, channel, company size and region fixed, then predicts churn for every account
    as a non-adopter and as an adopter.
    """
    df = con.execute("""
        SELECT adopted_core_d14::INT AS adopted, plan, acquisition_channel, company_size, region,
               (churn_month IS NOT NULL AND
                DATE_DIFF('month', DATE_TRUNC('month', signup_date), churn_month) <= 2)::INT AS churned
        FROM customer_facts WHERE signup_date <= DATE '2026-07-31' ORDER BY customer_id""").df()
    model = smf.logit("churned ~ adopted + C(plan) + C(acquisition_channel) + C(company_size) + C(region)", df).fit(disp=0)
    return tuple(100 * model.predict(df.assign(adopted=flag)).mean() for flag in (0, 1))


def main():
    import os
    os.chdir(ROOT)
    con = duckdb.connect()
    con.execute((SQL / "00_staging.sql").read_text())
    n_records = con.execute("SELECT (SELECT COUNT(*) FROM subscriptions) + (SELECT COUNT(*) FROM usage_events)").fetchone()[0]

    cohorts = q(con, "01_cohort_retention.sql")
    adoption = q(con, "02_day14_adoption_churn.sql")
    mrr = q(con, "03_mrr_churn.sql")
    ltv = q(con, "04_ltv_cac.sql")
    risk = q(con, "05_at_risk_accounts.sql")

    for name, df in {"cohort_retention": cohorts, "day14_adoption_churn": adoption, "mrr_churn": mrr,
                     "ltv_cac": ltv, "at_risk_accounts": risk}.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
    con.execute("COPY (SELECT * FROM customer_facts ORDER BY customer_id) TO 'powerbi/dim_customer.csv' (HEADER)")
    con.execute("COPY (SELECT * FROM subscriptions ORDER BY customer_id, billing_month) TO 'powerbi/fact_subscriptions.csv' (HEADER)")

    # ---- headline metrics
    a = adoption.set_index("segment")
    non, yes = a.loc["Not adopted by Day 14"], a.loc["Adopted by Day 14"]
    churn_gap_pts = non.churn_rate_first_3m_pct - yes.churn_rate_first_3m_pct

    # ---- opportunity sizing: at-risk non-adopters still active
    at_risk = risk[~risk.adopted_core_d14]
    # expected annual churn for each group, from observed monthly logo churn rates
    m = con.execute("""
        SELECT adopted_core_d14, SUM(is_churned::INT)*1.0/SUM(months_billed) AS monthly_churn
        FROM customer_facts GROUP BY 1""").df().set_index("adopted_core_d14")["monthly_churn"]
    annual_churn_non = 1 - (1 - m[False]) ** 12
    annual_churn_yes = 1 - (1 - m[True]) ** 12
    at_risk_arr = at_risk.current_mrr.sum() * 12
    recovered_arr = at_risk_arr * NUDGE_CONVERSION * (annual_churn_non - annual_churn_yes)

    adjusted_non, adjusted_yes = adjusted_churn(con)

    summary = {
        "records_analyzed": int(n_records),
        "customers": int(con.execute("SELECT COUNT(*) FROM customers").fetchone()[0]),
        "churn_first_3m_non_adopters_pct": float(non.churn_rate_first_3m_pct),
        "churn_first_3m_adopters_pct": float(yes.churn_rate_first_3m_pct),
        "adjusted_churn_first_3m_non_adopters_pct": round(adjusted_non, 1),
        "adjusted_churn_first_3m_adopters_pct": round(adjusted_yes, 1),
        "churn_gap_pct_points": round(float(churn_gap_pts), 1),
        "monthly_churn_non_adopters_pct": round(100 * m[False], 2),
        "monthly_churn_adopters_pct": round(100 * m[True], 2),
        "active_at_risk_accounts": int(len(at_risk)),
        "at_risk_arr_usd": round(float(at_risk_arr), 0),
        "nudge_conversion_assumption": NUDGE_CONVERSION,
        "projected_recovered_arr_usd": round(float(recovered_arr), 0),
        "latest_mrr_usd": round(float(mrr.iloc[-1].mrr), 0),
        "avg_mrr_churn_pct_last_6m": round(float(mrr.tail(6).mrr_churn_pct.mean()), 2),
        "avg_mrr_churn_of_starting_mrr_pct_last_6m": round(float((100 * mrr.churned_mrr / mrr.prev_mrr).tail(6).mean()), 2),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))

    # ---- charts
    sns.set_theme(style="white")
    piv = cohorts[cohorts.month_number <= 12].pivot(index="cohort_month", columns="month_number", values="retention_pct")
    piv.index = piv.index.strftime("%Y-%m")
    plt.figure(figsize=(12, 8))
    sns.heatmap(piv, annot=True, fmt=".0f", cmap="Blues", cbar_kws={"label": "% retained"})
    plt.title("Monthly signup cohort retention (%)"); plt.xlabel("Months since signup"); plt.ylabel("Signup cohort")
    plt.tight_layout(); plt.savefig(FIG / "cohort_retention_heatmap.png", dpi=150); plt.close()

    plt.figure(figsize=(7, 4.5))
    ax = sns.barplot(data=adoption, x="segment", y="churn_rate_first_3m_pct", hue="segment", legend=False, palette=["#2a6fdb", "#d9534f"])
    for p in ax.patches:
        ax.annotate(f"{p.get_height():.1f}%", (p.get_x() + p.get_width() / 2, p.get_height()), ha="center", va="bottom")
    ax.set(title="Churn in first 3 months by Day-14 core-feature adoption", xlabel="", ylabel="Churn rate (%)")
    plt.tight_layout(); plt.savefig(FIG / "day14_adoption_churn.png", dpi=150); plt.close()

    fig, ax1 = plt.subplots(figsize=(11, 4.5))
    ax1.bar(mrr.billing_month, mrr.mrr / 1000, width=20, color="#9ec5fe", label="MRR ($K)")
    ax1.set_ylabel("MRR ($K)")
    ax2 = ax1.twinx()
    ax2.plot(mrr.billing_month, mrr.mrr_churn_3m_avg, color="#d9534f", marker="o", label="MRR churn % (3-mo avg)")
    ax2.set_ylabel("MRR churn %")
    ax1.set_title("MRR and gross MRR churn"); fig.legend(loc="upper left", bbox_to_anchor=(0.08, 0.9))
    plt.tight_layout(); plt.savefig(FIG / "mrr_churn_trend.png", dpi=150); plt.close()


if __name__ == "__main__":
    main()
