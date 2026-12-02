"""Generate the Power BI project (PBIP: TMDL semantic model + PBIR report) for the churn dashboard.

Output: powerbi/ChurnDashboard.pbip  (open it in Power BI Desktop)
Data is loaded straight from this public GitHub repo, so no local file paths need changing.
"""
from pathlib import Path
import json
import shutil

ROOT = Path(__file__).resolve().parent
NAME = "ChurnDashboard"
RAW = "https://raw.githubusercontent.com/Avi0790/saas-churn-cohort-analysis/main/"
SM, RP = ROOT / f"{NAME}.SemanticModel", ROOT / f"{NAME}.Report"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"

# ----------------------------------------------------------------------------- semantic model
# table -> (csv path in repo, [(column, tmdl dataType, M type, summarizeBy)])
TABLES = {
    "dim_customer": ("powerbi/dim_customer.csv", [
        ("customer_id", "int64", "Int64.Type", "none"), ("signup_date", "dateTime", "type date", "none"),
        ("plan", "string", "type text", "none"), ("acquisition_channel", "string", "type text", "none"),
        ("company_size", "string", "type text", "none"), ("region", "string", "type text", "none"),
        ("cac_usd", "double", "type number", "sum"), ("first_core_date", "dateTime", "type date", "none"),
        ("adopted_core_d14", "boolean", "BOOL", "none"), ("months_billed", "int64", "Int64.Type", "sum"),
        ("lifetime_revenue", "double", "type number", "sum"), ("churn_month", "dateTime", "type date", "none"),
        ("current_mrr", "double", "type number", "sum"), ("is_churned", "boolean", "BOOL", "none"),
    ]),
    "fact_subscriptions": ("powerbi/fact_subscriptions.csv", [
        ("customer_id", "int64", "Int64.Type", "none"), ("billing_month", "dateTime", "type date", "none"),
        ("mrr_usd", "double", "type number", "sum"), ("seats", "int64", "Int64.Type", "sum"),
        ("month_status", "string", "type text", "none"),
    ]),
    "cohort_retention": ("outputs/cohort_retention.csv", [
        ("cohort_month", "string", "MONTHTEXT", "none"), ("month_number", "int64", "Int64.Type", "none"),
        ("active_customers", "int64", "Int64.Type", "sum"), ("cohort_size", "int64", "Int64.Type", "sum"),
        ("retention_pct", "double", "type number", "none"),
    ]),
    "ltv_cac": ("outputs/ltv_cac.csv", [
        ("acquisition_channel", "string", "type text", "none"), ("plan", "string", "type text", "none"),
        ("customers", "int64", "Int64.Type", "sum"), ("avg_cac", "double", "type number", "none"),
        ("arpa", "double", "type number", "none"), ("monthly_churn_pct", "double", "type number", "none"),
        ("ltv", "double", "type number", "none"), ("ltv_to_cac", "double", "type number", "none"),
        ("ltv_cac_rank", "int64", "Int64.Type", "none"),
    ]),
    "at_risk_accounts": ("outputs/at_risk_accounts.csv", [
        ("customer_id", "int64", "Int64.Type", "none"), ("plan", "string", "type text", "none"),
        ("company_size", "string", "type text", "none"), ("region", "string", "type text", "none"),
        ("acquisition_channel", "string", "type text", "none"), ("current_mrr", "double", "type number", "sum"),
        ("adopted_core_d14", "boolean", "BOOL", "none"), ("events_last_30d", "double", "type number", "sum"),
        ("events_prior_30d", "double", "type number", "sum"), ("risk_tier", "string", "type text", "none"),
        ("mrr_quartile", "int64", "Int64.Type", "none"),
    ]),
}

MEASURES = {  # table -> [(name, DAX, formatString)]
    "fact_subscriptions": [
        ("MRR", "SUM ( fact_subscriptions[mrr_usd] )", "\\$#,0"),
        ("Churned MRR", 'CALCULATE ( [MRR], fact_subscriptions[month_status] = "churned" )', "\\$#,0"),
        ("MRR Churn %", "DIVIDE ( [Churned MRR], [MRR] )", "0.00%"),
        ("Customer Months", "COUNTROWS ( fact_subscriptions )", "#,0"),  # = paying customers within a single month
        ("Logo Churn %", 'DIVIDE ( CALCULATE ( [Customer Months], fact_subscriptions[month_status] = "churned" ), [Customer Months] )', "0.00%"),
        ("Latest MRR", "VAR m = MAX ( fact_subscriptions[billing_month] ) RETURN CALCULATE ( [MRR], fact_subscriptions[billing_month] = m )", "\\$#,0"),
        ("ARPA", "DIVIDE ( [MRR], [Customer Months] )", "\\$#,0.00"),
    ],
    "dim_customer": [
        ("Avg CAC", "AVERAGE ( dim_customer[cac_usd] )", "\\$#,0"),
        ("LTV", "DIVIDE ( [ARPA] * 0.80, [Logo Churn %] )", "\\$#,0"),
        ("LTV to CAC", "DIVIDE ( [LTV], [Avg CAC] )", "0.00"),
        ("At-Risk ARR", "CALCULATE ( SUM ( dim_customer[current_mrr] ) * 12, dim_customer[is_churned] = FALSE (), dim_customer[adopted_core_d14] = FALSE () )", "\\$#,0"),
        ("At-Risk Accounts", "CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[is_churned] = FALSE (), dim_customer[adopted_core_d14] = FALSE () )", "#,0"),
    ],
    "cohort_retention": [("Retention %", "DIVIDE ( AVERAGE ( cohort_retention[retention_pct] ), 100 )", "0%")],
    "ltv_cac": [("Segment LTV to CAC", "AVERAGE ( ltv_cac[ltv_to_cac] )", "0.0")],
}


def m_query(path, cols):
    types, bools, months = [], [], []
    for c, _, mt, _ in cols:
        if mt == "BOOL":
            bools.append(c)
        elif mt == "MONTHTEXT":
            months.append(c)
        else:
            types.append(f'{{"{c}", {mt}}}')
    steps = [
        f'Source = Csv.Document(Web.Contents("{RAW}{path}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv])',
        "Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])",
        f'Typed = Table.TransformColumnTypes(Promoted, {{{", ".join(types)}}}, "en-US")',
    ]
    last = "Typed"
    if bools:
        tx = ", ".join(f'{{"{c}", each Text.Lower(_) = "true", type logical}}' for c in bools)
        steps.append(f"Bools = Table.TransformColumns({last}, {{{tx}}})")
        last = "Bools"
    if months:
        tx = ", ".join(f'{{"{c}", each Text.Start(_, 7), type text}}' for c in months)
        steps.append(f"Months = Table.TransformColumns({last}, {{{tx}}})")
        last = "Months"
    body = ",\n".join("\t\t\t\t    " + s for s in steps)
    return f"\t\t\t\tlet\n{body}\n\t\t\t\tin\n\t\t\t\t    {last}\n"


def table_tmdl(name, path, cols):
    out = [f"table {name}\n"]
    for mname, dax, fmt in MEASURES.get(name, []):
        out.append(f"\tmeasure '{mname}' = {dax}\n\t\tformatString: {fmt}\n\n")
    for c, dt, _, summ in cols:
        out.append(f"\tcolumn {c}\n\t\tdataType: {dt}\n\t\tsummarizeBy: {summ}\n\t\tsourceColumn: {c}\n")
        if dt == "dateTime":
            out.append("\t\tformatString: yyyy-mm-dd\n")
        out.append("\n")
    out.append(f"\tpartition {name} = m\n\t\tmode: import\n\t\tsource =\n{m_query(path, cols)}\n")
    return "".join(out)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2))


def semantic_model():
    d = SM / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    write_json(SM / "definition.pbism", {
        "$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.0", "settings": {}})
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1567\n\n")
    refs = "".join(f"ref table {t}\n" for t in TABLES)
    (d / "model.tmdl").write_text(
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n" + refs)
    (d / "relationships.tmdl").write_text(
        "relationship subs_to_customer\n\tfromColumn: fact_subscriptions.customer_id\n\ttoColumn: dim_customer.customer_id\n\n")
    for t, (p, cols) in TABLES.items():
        (d / "tables" / f"{t}.tmdl").write_text(table_tmdl(t, p, cols))


# ----------------------------------------------------------------------------- report
def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def mea(entity, prop):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(field):
    kind = "Column" if "Column" in field else "Measure"
    e, p = field[kind]["Expression"]["SourceRef"]["Entity"], field[kind]["Property"]
    return {"field": field, "queryRef": f"{e}.{p}", "nativeQueryRef": p}


def title(text):
    return {"title": [{"properties": {
        "show": {"expr": {"Literal": {"Value": "true"}}},
        "text": {"expr": {"Literal": {"Value": f"'{text}'"}}}}}]}


def visual(page_dir, vid, vtype, x, y, w, h, roles, heading=None):
    v = {"visualType": vtype,
         "query": {"queryState": {r: {"projections": [proj(f) for f in fs]} for r, fs in roles.items()}},
         "drillFilterOtherVisuals": True}
    if heading:
        v["visualContainerObjects"] = title(heading)
    write_json(page_dir / "visuals" / vid / "visual.json", {
        "$schema": SCHEMA + "item/report/definition/visualContainer/1.0.0/schema.json",
        "name": vid, "position": {"x": x, "y": y, "z": 0, "width": w, "height": h}, "visual": v})


def page(pid, display, visuals):
    pdir = RP / "definition" / "pages" / pid
    write_json(pdir / "page.json", {
        "$schema": SCHEMA + "item/report/definition/page/1.0.0/schema.json",
        "name": pid, "displayName": display, "displayOption": "FitToPage", "height": 720, "width": 1280})
    for args in visuals:
        visual(pdir, *args)


def report():
    write_json(RP / "definition.pbir", {
        "$schema": SCHEMA + "item/report/definitionProperties/1.0.0/schema.json", "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    d = RP / "definition"
    write_json(d / "version.json", {
        "$schema": SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "1.0.0"})
    write_json(d / "report.json", {
        "$schema": SCHEMA + "item/report/definition/report/1.0.0/schema.json",
        "themeCollection": {}, "layoutOptimization": "None"})
    F, D, C, L, A = "fact_subscriptions", "dim_customer", "cohort_retention", "ltv_cac", "at_risk_accounts"
    pages = {
        "overview": ("Executive Overview", [
            ("kpi_mrr", "card", 20, 20, 300, 130, {"Values": [mea(F, "Latest MRR")]}, "Latest MRR"),
            ("kpi_churn", "card", 335, 20, 300, 130, {"Values": [mea(F, "MRR Churn %")]}, "Avg monthly MRR churn"),
            ("kpi_ltvcac", "card", 650, 20, 300, 130, {"Values": [mea(D, "LTV to CAC")]}, "LTV : CAC"),
            ("kpi_atrisk", "card", 965, 20, 295, 130, {"Values": [mea(D, "At-Risk ARR")]}, "At-risk ARR (no Day-14 adoption)"),
            ("mrr_trend", "clusteredColumnChart", 20, 170, 620, 530,
             {"Category": [col(F, "billing_month")], "Y": [mea(F, "MRR")]}, "MRR by month"),
            ("churn_trend", "lineChart", 655, 170, 605, 530,
             {"Category": [col(F, "billing_month")], "Y": [mea(F, "MRR Churn %"), mea(F, "Logo Churn %")]},
             "MRR churn % and logo churn % by month"),
        ]),
        "cohorts": ("Cohort Retention", [
            ("cohort_matrix", "pivotTable", 20, 20, 1240, 680,
             {"Rows": [col(C, "cohort_month")], "Columns": [col(C, "month_number")], "Values": [mea(C, "Retention %")]},
             "% of signup cohort still paying, by months since signup"),
        ]),
        "unit_economics": ("Unit Economics", [
            ("ltv_bar", "clusteredBarChart", 20, 20, 860, 680,
             {"Category": [col(L, "acquisition_channel")], "Series": [col(L, "plan")], "Y": [mea(L, "Segment LTV to CAC")]},
             "LTV : CAC by acquisition channel and plan"),
            ("plan_slicer", "slicer", 900, 20, 360, 200, {"Values": [col(D, "plan")]}, "Plan"),
            ("region_slicer", "slicer", 900, 240, 360, 220, {"Values": [col(D, "region")]}, "Region"),
            ("adoption_churn", "clusteredColumnChart", 900, 480, 360, 220,
             {"Category": [col(D, "adopted_core_d14")], "Y": [mea(F, "Logo Churn %")]}, "Monthly churn by Day-14 adoption"),
        ]),
        "at_risk": ("At-Risk Accounts", [
            ("tier_slicer", "slicer", 20, 20, 260, 200, {"Values": [col(A, "risk_tier")]}, "Risk tier"),
            ("q_slicer", "slicer", 20, 240, 260, 200, {"Values": [col(A, "mrr_quartile")]}, "MRR quartile (1 = top)"),
            ("risk_table", "tableEx", 300, 20, 960, 680, {"Values": [
                col(A, "customer_id"), col(A, "plan"), col(A, "company_size"), col(A, "region"),
                col(A, "acquisition_channel"), col(A, "current_mrr"), col(A, "events_last_30d"),
                col(A, "events_prior_30d"), col(A, "risk_tier")]}, "Active accounts flagged at risk"),
        ]),
    }
    for pid, (display, vs) in pages.items():
        page(pid, display, vs)
    write_json(d / "pages" / "pages.json", {
        "$schema": SCHEMA + "item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": list(pages), "activePageName": "overview"})


def main():
    for p in (SM, RP):
        shutil.rmtree(p, ignore_errors=True)
    semantic_model()
    report()
    write_json(ROOT / f"{NAME}.pbip", {
        "$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    (ROOT / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print("wrote", ROOT / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
