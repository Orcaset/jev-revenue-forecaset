"""Client data rows for the B2B multi-year contract revenue forecast."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Annotated

from orcaset import Period
from pydantic import BaseModel, ConfigDict, PlainSerializer, TypeAdapter


@dataclass(frozen=True)
class CrmNote:
    date: date
    text: str


def _period_json(period: Period) -> dict[str, str]:
    return {"start": period.start.isoformat(), "end": period.end.isoformat()}


JsonPeriod = Annotated[Period, PlainSerializer(_period_json, when_used="json")]


class Client(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    opening_term: JsonPeriod
    opening_annual_contract_value: float
    first_contract_start: int
    ttm_usage_growth_pct: float
    crm_notes: tuple[CrmNote, ...]


clients = TypeAdapter(tuple[Client, ...]).validate_json(
    (Path(__file__).parent.parent / "data" / "clients.json").read_bytes()
)
