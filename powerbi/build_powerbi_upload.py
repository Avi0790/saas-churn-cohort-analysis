"""Build powerbi/churn_powerbi_data.xlsx: one Excel table per sheet, ready to upload to the Power BI service."""
from pathlib import Path
import json
import pandas as pd
from openpyxl import Workbook
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"

mrr = pd.read_csv(OUT / "mrr_churn.csv", parse_dates=["billing_month"])
mrr = mrr.assign(mrr_churn_rate=mrr.mrr_churn_pct / 100, logo_churn_rate=mrr.logo_churn_pct / 100)[
    ["billing_month", "mrr", "churned_mrr", "paying_customers", "churned_customers", "mrr_churn_rate", "logo_churn_rate"]]
cohort = pd.read_csv(OUT / "cohort_retention.csv", parse_dates=["cohort_month"])
cohort = cohort[cohort.month_number <= 12].assign(
    cohort=lambda d: d.cohort_month.dt.strftime("%Y-%m"), retention_rate=lambda d: d.retention_pct / 100)[
    ["cohort", "month_number", "active_customers", "cohort_size", "retention_rate"]]
ltv = pd.read_csv(OUT / "ltv_cac.csv")
risk = pd.read_csv(OUT / "at_risk_accounts.csv")
risk = risk[risk.risk_tier.isin(["High", "Medium"])].assign(
    adopted_core_d14=lambda d: d.adopted_core_d14.map({True: "Yes", False: "No", "True": "Yes", "False": "No"}))
adopt = pd.read_csv(OUT / "day14_adoption_churn.csv").assign(
    churn_rate_first_3m=lambda d: d.churn_rate_first_3m_pct / 100)[["segment", "customers", "churn_rate_first_3m", "avg_tenure_months"]]

# KPI row, using the same definitions as powerbi/DAX_measures.md
subs = pd.read_csv(ROOT / "powerbi" / "fact_subscriptions.csv")
cust = pd.read_csv(ROOT / "powerbi" / "dim_customer.csv")
arpa = subs.mrr_usd.sum() / len(subs)
logo_churn = (subs.month_status == "churned").mean()
at_risk = cust[(~cust.is_churned) & (~cust.adopted_core_d14)]
summary = json.loads((OUT / "summary.json").read_text())
kpi = pd.DataFrame([{
    "latest_mrr": round(mrr.mrr.iloc[-1], 0),
    "avg_mrr_churn_rate": round(subs[subs.month_status == "churned"].mrr_usd.sum() / subs.mrr_usd.sum(), 4),
    "ltv_to_cac": round(arpa * 0.8 / logo_churn / cust.cac_usd.mean(), 2),
    "at_risk_arr": round(at_risk.current_mrr.sum() * 12, 0),
    "at_risk_accounts": len(at_risk),
    "projected_recovered_arr": summary["projected_recovered_arr_usd"],
}])
print(kpi.T)

wb = Workbook()
wb.remove(wb.active)
for name, df in {"MRR_Trend": mrr, "Cohort_Retention": cohort, "LTV_CAC": ltv,
                 "At_Risk_Accounts": risk, "Day14_Adoption": adopt, "KPIs": kpi}.items():
    ws = wb.create_sheet(name)
    ws.append(list(df.columns))
    for row in df.itertuples(index=False):
        ws.append([v.to_pydatetime() if hasattr(v, "to_pydatetime") else v for v in row])
    ref = f"A1:{get_column_letter(df.shape[1])}{len(df) + 1}"
    t = Table(displayName=name, ref=ref)
    t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(t)
wb.save(ROOT / "powerbi" / "churn_powerbi_data.xlsx")
print("saved")
