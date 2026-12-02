"""Revenue by client and cohort, and revenue lost to churn by termination reason."""

import math
from datetime import date

from orcaset import (
    YF,
    Effect,
    Maybe,
    Period,
    Series,
    Thunk,
    date_union,
    get_at,
    ops,
    period_union,
    query,
)

from rev_model.clients import Client, clients
from rev_model.contracts import (
    RENEWAL_TERM,
    ActiveContract,
    EndedContract,
    contracts,
)
from rev_model.jev import TerminationReason


def build_revenue(client: Client) -> Series[Period, float, Maybe[float]]:
    """Contract value accrued over each term; nothing once the contract has ended."""

    @Series.define(
        query.accrue_drop(YF.cmonthly),
        seed=client.opening_term,
        name=f"{client.name} revenue",
    )
    def revenue(term: Period) -> tuple[Period, Thunk[float], Period]:
        def amount() -> Effect[float]:
            held = yield from get_at(contracts[client.id], term.start)
            if isinstance(held, ActiveContract):
                return held.annual_contract_value * YF.cmonthly(*term)
            return 0.0

        return term, Thunk(amount), term.from_end(RENEWAL_TERM)

    return revenue


revenue = {client.id: build_revenue(client) for client in clients}

total_revenue = ops.add(
    *revenue.values(), merge_keys=period_union, name="Total revenue"
)

# Clients grouped by the year of their first contract.
cohort_revenue = {
    year: ops.add(
        *(revenue[c.id] for c in clients if c.first_contract_start == year),
        merge_keys=period_union,
        name=f"{year} cohort",
    )
    for year in sorted({c.first_contract_start for c in clients})
}

# Cumulative annual contract value of the contracts ended for each reason.
lost_revenue: dict[TerminationReason, Series[date, Maybe[float], Maybe[float]]] = {
    reason: ops.mapn(
        list(contracts.values()),
        fn=lambda held, reason=reason: math.fsum(
            c.annual_contract_value
            for c in held
            if isinstance(c, EndedContract) and c.termination_reason == reason
        ),
        merge_keys=date_union,
        name=reason.value,
    )
    for reason in TerminationReason
}

total_lost_revenue = ops.add(
    *lost_revenue.values(),
    merge_keys=date_union,
    name="Total cumulative lost revenue",
)
