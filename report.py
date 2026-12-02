"""Quarterly revenue by cohort and cumulative churn by reason, as a Markdown table."""

from datetime import date

from dateutil.relativedelta import relativedelta
from orcaset import Context, Period, formatter, stmt

from rev_model.revenue import (
    cohort_revenue,
    lost_revenue,
    total_lost_revenue,
    total_revenue,
)

quarters = Period.list(
    date(2026, 9, 30), relativedelta(months=3, day=31), date(2029, 9, 30)
)
statement = stmt.Stmt(
    stmt.Total(total_revenue, list(cohort_revenue.values())),
    stmt.Total(total_lost_revenue, list(lost_revenue.values())),
)
print(formatter.markdown_table(statement.values(Context(), quarters)))
