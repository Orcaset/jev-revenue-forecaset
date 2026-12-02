from datetime import date

from dateutil.relativedelta import relativedelta
from orcaset import Context, Period, formatter, stmt

from rev_model.clients import clients
from rev_model.revenue import (
    cohort_revenue,
    lost_revenue,
    revenue,
    total_lost_revenue,
    total_revenue,
)

ctx = Context()
years = Period.list(date(2025, 12, 31), relativedelta(years=1), date(2028, 12, 31))

print("\nClient statistics")
print(f"Total clients: {len(clients)}")
print(
    f"Avg in-place ACV: {sum(c.opening_annual_contract_value for c in clients) / len(clients):,.0f}"
)
print(
    f"In-place contract end dates: {min(c.opening_term.end for c in clients)} to {max(c.opening_term.end for c in clients)}"
)

for client in clients:
    print(
        formatter.fixed_width_table(stmt.Stmt(revenue[client.id]).values(ctx, years)),
        "\n",
    )

print("\nRevenue by client cohort")
by_cohort = stmt.Stmt(stmt.Total(total_revenue, list(cohort_revenue.values())))
print(formatter.fixed_width_table(by_cohort.values(ctx, years)))

print("\nCumulative revenue churn by termination reason")
by_reason = stmt.Stmt(stmt.Total(total_lost_revenue, list(lost_revenue.values())))
print(formatter.fixed_width_table(by_reason.values(ctx, years)))
