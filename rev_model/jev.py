import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dotenv import load_dotenv
from typesafe_sdk import AsyncTypeSafeClient, Choice

load_dotenv()

if TYPE_CHECKING:
    from rev_model.contracts import ActiveContract

RENEWAL_BUCKETS: dict[str, float] = {
    "non_renewal": -1.0,
    "down_10": -0.10,
    "down_5": -0.05,
    "flat": 0.0,
    "up_5": 0.05,
    "up_10": 0.10,
    "up_25": 0.25,
    "up_50": 0.50,
}

RENEWAL_CRITERIA: dict[str, str] = {
    "non_renewal": "Client does not renew; annual contract value goes to zero (-100%)",
    "down_10": "Renews at roughly 10% lower annual contract value (-10%)",
    "down_5": "Renews at roughly 5% lower annual contract value (-5%)",
    "flat": "Renews at the same annual contract value (0%)",
    "up_5": "Renews at roughly 5% higher annual contract value (+5%)",
    "up_10": "Renews at roughly 10% higher annual contract value (+10%)",
    "up_25": "Renews at roughly 25% higher annual contract value (+25%)",
    "up_50": "Renews with roughly 50% higher annual contract value — major expansion (+50%)",
}


class TerminationReason(StrEnum):
    BUDGET_CUT = "budget_cut"
    LOST_CHAMPION = "lost_champion"
    COMPETITOR = "competitor"
    LOW_ADOPTION = "low_adoption"
    UNCLEAR = "unclear"


TERMINATION_REASONS: dict[TerminationReason, str] = {
    TerminationReason.BUDGET_CUT: (
        "The contract ends because the client is cutting spend — a budget freeze, "
        "a finance cut list, or a failed funding vote — even if people still use the product."
    ),
    TerminationReason.LOST_CHAMPION: (
        "The contract ends because the sponsor left and the new owner will not keep it."
    ),
    TerminationReason.COMPETITOR: (
        "The contract ends because the client is switching to a competitor or alternative product."
    ),
    TerminationReason.LOW_ADOPTION: (
        "The contract ends because usage has collapsed and the product is no longer embedded, "
        "and the notes do not point to a budget cut, a lost champion, or a competitor."
    ),
    TerminationReason.UNCLEAR: "The contract ends, but the notes do not support a specific reason.",
}

RENEWAL_QUESTION = Choice(
    instructions=(
        "When `term` ends, what happens to `annual_contract_value` at renewal? "
        "Consider `client` — CRM notes, usage trend, and tenure — and any "
        "`prior_renewals`. Judge `term` and `annual_contract_value`. "
        "`client.opening_term` and `client.opening_annual_contract_value` are "
        "the contract at the start of the forecast."
    ),
    criteria=RENEWAL_CRITERIA,
)

TERMINATION_QUESTION = Choice(
    instructions=(
        "Assume `term` is not renewed. Why does the contract end? Consider "
        "`client` — CRM notes, usage trend, and tenure — and any "
        "`prior_renewals`. The in-force contract is `term` and "
        "`annual_contract_value`."
    ),
    criteria={reason.value: text for reason, text in TERMINATION_REASONS.items()},
)


@dataclass(frozen=True)
class Termination:
    reason: TerminationReason
    confidence: float
    probabilities: dict[TerminationReason, float]


@dataclass(frozen=True)
class Renewal:
    bucket: str
    confidence: float
    probabilities: dict[str, float]
    termination: Termination | None

    @property
    def value_step_up(self) -> float:
        return RENEWAL_BUCKETS[self.bucket]


num_calls = 0
"""Number of Jev `system_one` calls made in this process. Read as `rev_model.jev.num_calls`."""


async def _forecast(ts: AsyncTypeSafeClient, contract: ActiveContract) -> Renewal:
    global num_calls
    num_calls += 1
    response = await ts.system_one(
        state=contract.model_dump(mode="json"),
        questions={
            "renewal_outcome": RENEWAL_QUESTION,
            "termination_reason": TERMINATION_QUESTION,
        },
        model="jev-latest",
    )
    outcome = response.choices["renewal_outcome"]
    termination = None
    if outcome.choice == "non_renewal":
        reason = response.choices["termination_reason"]
        termination = Termination(
            reason=TerminationReason(reason.choice),
            confidence=reason.confidence,
            probabilities={
                TerminationReason(name): probability
                for name, probability in reason.probabilities.items()
            },
        )
    return Renewal(
        bucket=outcome.choice,
        confidence=outcome.confidence,
        probabilities=dict(outcome.probabilities),
        termination=termination,
    )


def forecast_renewals(contracts: Sequence[ActiveContract]) -> dict[str, Renewal]:
    """Judge every contract concurrently, by client id. One failure fails the batch."""
    if not contracts:
        return {}

    async def run() -> list[Renewal]:
        async with AsyncTypeSafeClient() as ts:
            return await asyncio.gather(*(_forecast(ts, c) for c in contracts))

    renewals = asyncio.run(run())
    return {c.client.id: r for c, r in zip(contracts, renewals, strict=True)}


if __name__ == "__main__":
    from rev_model.clients import clients
    from rev_model.contracts import ActiveContract

    client = clients[0]
    contract = ActiveContract(
        client=client,
        term=client.opening_term,
        annual_contract_value=client.opening_annual_contract_value,
        prior_renewals=(),
    )
    r = forecast_renewals([contract])[client.id]
    print(f"Client: {client.name}")
    print(
        f"Forecast: bucket={r.bucket}, value_step_up={r.value_step_up:+.0%}, "
        f"confidence={r.confidence:.2f}, probabilities={r.probabilities}"
    )
    if r.termination is not None:
        print(
            f"Termination: reason={r.termination.reason}, "
            f"confidence={r.termination.confidence:.2f}, "
            f"probabilities={r.termination.probabilities}"
        )
