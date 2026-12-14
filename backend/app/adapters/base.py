from dataclasses import asdict, dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class TargetStatus:
    id: str
    name: str
    kind: str
    configured: bool
    status: str
    address: str | None = None
    detail: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class TargetAdapter(Protocol):
    def health(self) -> TargetStatus: ...