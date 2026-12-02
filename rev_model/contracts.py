"""Each client's contract over time, renewed or ended by Jev at every term end."""

from dataclasses import dataclass
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from orcaset import (
    Effect,
    KeyedFn,
    Maybe,
    Period,
    Series,
    Thunk,
    Val,
    get,
    get_at,
    isna,
    query,
)
from pydantic import BaseModel, ConfigDict

from rev_model.clients import Client, JsonPeriod, clients
from rev_model.jev import Renewal, TerminationReason, forecast_renewals

# Whole years, so each client renews at most once per calendar year.
RENEWAL_TERM = relativedelta(years=3)

forecaster = Val(forecast_renewals, name="Renewal forecaster")


class RenewalTerm(BaseModel):
    model_config = ConfigDict(frozen=True)

    term: JsonPeriod
    annual_contract_value: float
    value_step_up: float


class ActiveContract(BaseModel):
    """A contract in force. Jev judges its renewal from this record's JSON."""

    model_config = ConfigDict(frozen=True)

    client: Client
    term: JsonPeriod
    annual_contract_value: float
    prior_renewals: tuple[RenewalTerm, ...]


@dataclass(frozen=True)
class EndedContract:
    termination_date: date
    termination_reason: TerminationReason
    annual_contract_value: float
    """Value of the final term, lost at termination."""


type ContractState = ActiveContract | EndedContract
type ContractSeries = Series[date, ContractState, Maybe[ContractState]]


@KeyedFn.define(name="Renewal decisions")
def renewals(year: int) -> Effect[dict[str, Renewal]]:
    """Jev's decision for every contract whose term ends in ``year``, by client id.

    A year is judged as one concurrent batch, the first time any of its
    renewals is read.
    """
    due: list[ActiveContract] = []
    for client in clients:
        held = yield from get_at(contracts[client.id], date(year - 1, 12, 31))
        if isinstance(held, ActiveContract) and held.term.end.year == year:
            due.append(held)
    forecast = yield from get(forecaster)
    return forecast(due)


def build_contract(client: Client) -> ContractSeries:
    """The contract in force from each term start, or how it ended.

    Term dates follow from the opening term alone, so each state is a thunk:
    reading the dates never asks Jev for a decision.
    """
    opening = client.opening_term

    @Series.define(query.last, seed=opening.start, name=f"{client.name} contract")
    def contract(on: date) -> tuple[date, ContractState | Thunk[ContractState], date]:
        if on == opening.start:
            signed = ActiveContract(
                client=client,
                term=opening,
                annual_contract_value=client.opening_annual_contract_value,
                prior_renewals=(),
            )
            return on, signed, opening.end

        def renewed() -> Effect[ContractState]:
            prior = yield from get_at(contract, on - timedelta(days=1))
            if isinstance(prior, EndedContract):
                return prior
            if isna(prior):
                raise ValueError(f"No contract for {client.name} before {on}")
            decision = (yield from get_at(renewals, on.year))[client.id]
            if decision.termination is not None:
                return EndedContract(
                    termination_date=on,
                    termination_reason=decision.termination.reason,
                    annual_contract_value=prior.annual_contract_value,
                )
            term = Period(on, on + RENEWAL_TERM)
            value = prior.annual_contract_value * (1.0 + decision.value_step_up)
            renewal = RenewalTerm(
                term=term,
                annual_contract_value=value,
                value_step_up=decision.value_step_up,
            )
            return ActiveContract(
                client=client,
                term=term,
                annual_contract_value=value,
                prior_renewals=(*prior.prior_renewals, renewal),
            )

        return on, Thunk(renewed), on + RENEWAL_TERM

    return contract


contracts = {client.id: build_contract(client) for client in clients}
