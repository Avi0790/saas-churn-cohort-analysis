"""Generate a synthetic B2B SaaS dataset (customers, subscriptions, usage events).

The data is simulated: churn risk is driven by plan, acquisition channel, company size
and -- most strongly -- whether the account adopts the core feature in its first 14 days.
Seeded for reproducibility.
"""
from pathlib import Path
import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
OUT = Path(__file__).resolve().parents[1] / "data"
OUT.mkdir(exist_ok=True)

N_CUSTOMERS = 6000
START, END = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-10-31")
PLANS = {"Starter": 49, "Growth": 149, "Pro": 399}
CHANNELS = {"Organic": 450, "Paid Search": 1600, "Partner": 1200, "Outbound Sales": 4200}  # CAC
SIZES = ["1-10", "11-50", "51-200", "201+"]
FEATURES = ["dashboards", "integrations", "automations", "reports", "api"]
CORE = "automations"


def main():
    days = (END - pd.Timestamp("2026-08-31")).days
    signup = START + pd.to_timedelta(RNG.integers(0, (pd.Timestamp("2026-08-31") - START).days, N_CUSTOMERS), unit="D")
    plan = RNG.choice(list(PLANS), N_CUSTOMERS, p=[0.55, 0.33, 0.12])
    channel = RNG.choice(list(CHANNELS), N_CUSTOMERS, p=[0.35, 0.30, 0.15, 0.20])
    size = RNG.choice(SIZES, N_CUSTOMERS, p=[0.40, 0.33, 0.18, 0.09])
    region = RNG.choice(["North America", "EMEA", "APAC", "LATAM"], N_CUSTOMERS, p=[0.5, 0.25, 0.15, 0.10])

    # probability of adopting the core feature within 14 days
    p_adopt = 0.55 + np.where(plan == "Pro", 0.15, 0) + np.where(plan == "Starter", -0.10, 0) \
        + np.where(channel == "Outbound Sales", 0.10, 0)
    adopted14 = RNG.random(N_CUSTOMERS) < p_adopt
    core_day = np.where(adopted14, RNG.integers(1, 15, N_CUSTOMERS),
                        np.where(RNG.random(N_CUSTOMERS) < 0.35, RNG.integers(15, 90, N_CUSTOMERS), -1))

    customers = pd.DataFrame({
        "customer_id": np.arange(1, N_CUSTOMERS + 1), "signup_date": signup.normalize(), "plan": plan,
        "acquisition_channel": channel, "company_size": size, "region": region,
        "cac_usd": [CHANNELS[c] * RNG.uniform(0.8, 1.2) for c in channel],
    })
    customers["cac_usd"] = customers["cac_usd"].round(2)

    subs, events = [], []
    for i, row in customers.iterrows():
        base = 0.030 + {"Starter": 0.012, "Growth": 0.0, "Pro": -0.010}[row.plan] \
            + {"1-10": 0.008, "11-50": 0.0, "51-200": -0.006, "201+": -0.010}[row.company_size] \
            + (0.008 if row.acquisition_channel == "Paid Search" else 0)
        if not adopted14[i]:
            base *= 2.4
        seats = max(1, int(RNG.gamma(2, {"1-10": 1, "11-50": 3, "51-200": 6, "201+": 12}[row.company_size])))
        price = PLANS[row.plan]
        month = row.signup_date.to_period("M")
        last = END.to_period("M")
        status = "active"
        while month <= last:
            mrr = price * (1 + 0.05 * (seats - 1)) if row.plan != "Starter" else price
            churn_now = RNG.random() < base * (0.7 if month > row.signup_date.to_period("M") + 5 else 1.0)
            subs.append((row.customer_id, month.to_timestamp(), round(mrr, 2), seats, "churned" if churn_now else "active"))
            # usage: a few feature events per active month
            n_ev = RNG.poisson(6 if adopted14[i] else 2)
            for _ in range(n_ev):
                d = month.to_timestamp() + pd.Timedelta(days=int(RNG.integers(0, 28)))
                if d < row.signup_date:
                    d = row.signup_date
                f = RNG.choice(FEATURES)
                if f == CORE and (core_day[i] < 0 or d < row.signup_date + pd.Timedelta(days=int(core_day[i]))):
                    f = "dashboards"
                events.append((row.customer_id, d, f, int(RNG.integers(1, 30))))
            if churn_now:
                status = "churned"
                break
            if RNG.random() < 0.03:  # expansion
                seats += int(RNG.integers(1, 4))
            month += 1
        if core_day[i] > 0:
            events.append((row.customer_id, row.signup_date + pd.Timedelta(days=int(core_day[i])), CORE, int(RNG.integers(1, 30))))

    sub_df = pd.DataFrame(subs, columns=["customer_id", "billing_month", "mrr_usd", "seats", "month_status"])
    ev_df = pd.DataFrame(events, columns=["customer_id", "event_date", "feature", "event_count"])
    customers.to_csv(OUT / "customers.csv", index=False)
    sub_df.to_csv(OUT / "subscriptions.csv", index=False)
    ev_df.to_csv(OUT / "usage_events.csv", index=False)
    print(f"customers={len(customers):,} subscription_rows={len(sub_df):,} usage_rows={len(ev_df):,} "
          f"total={len(customers)+len(sub_df)+len(ev_df):,}")


if __name__ == "__main__":
    main()
