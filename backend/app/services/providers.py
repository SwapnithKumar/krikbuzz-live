"""Provider-independent cricket data integration layer.

Cleanly separates core Krikbuzz Live scoring & UI from where match/fixture/result data
comes from. Clearly distinguishes:
  - live_feed        : External verified real-time provider
  - demo_simulation  : Built-in continuous realistic demo simulator
  - historical       : Archived / seeded historical match records

No scraping or fabricated real-world live scores are performed here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from sqlalchemy.orm import Session

from app.models import ProviderSyncState

DataSourceMode = Literal["live_feed", "demo_simulation", "historical"]


@dataclass(frozen=True)
class ProviderHealth:
    provider_id: str
    display_name: str
    mode: DataSourceMode
    status: Literal["healthy", "degraded", "unconfigured", "offline"]
    enabled: bool
    note: str
    last_sync_at: datetime | None = None


class CricketDataProvider(Protocol):
    provider_id: str
    display_name: str
    mode: DataSourceMode

    def health(self) -> ProviderHealth: ...

    async def sync_fixtures(self, db: Session) -> int: ...

    async def fetch_live_matches(self) -> list[dict[str, Any]]: ...


class DemoSimulatorProvider:
    """Built-in realistic simulation provider — always visibly labeled DEMO SIMULATION."""

    provider_id = "krikbuzz-demo-sim"
    display_name = "Krikbuzz Demo Simulator"
    mode: DataSourceMode = "demo_simulation"

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.provider_id,
            display_name=self.display_name,
            mode=self.mode,
            status="healthy",
            enabled=True,
            note="Built-in rules-engine simulator generating labeled demo deliveries.",
            last_sync_at=datetime.now(UTC),
        )

    async def sync_fixtures(self, db: Session) -> int:
        # Fixtures are seeded idempotently on startup
        return 0

    async def fetch_live_matches(self) -> list[dict[str, Any]]:
        return []


class ExternalCricketAPIAdapter:
    """Adapter slot for licensed external cricket data APIs (e.g. CricAPI / Sportradar).

    Remains safely unconfigured until API credentials are provided via environment variables.
    The platform continues operating normally even if an external provider is unavailable.
    """

    def __init__(self, api_key: str = "", base_url: str = "") -> None:
        self.provider_id = "external-live-feed"
        self.display_name = "Licensed Live Cricket Feed"
        self.mode: DataSourceMode = "live_feed"
        self._api_key = api_key.strip()
        self._base_url = base_url.strip()

    def health(self) -> ProviderHealth:
        if not self._api_key or not self._base_url:
            return ProviderHealth(
                provider_id=self.provider_id,
                display_name=self.display_name,
                mode=self.mode,
                status="unconfigured",
                enabled=False,
                note="No external cricket feed API key configured. Running safely on demo/persisted data.",
            )
        return ProviderHealth(
            provider_id=self.provider_id,
            display_name=self.display_name,
            mode=self.mode,
            status="degraded",
            enabled=True,
            note="External feed configured; adapter awaits live polling sync.",
        )

    async def sync_fixtures(self, db: Session) -> int:
        if not self._api_key or not self._base_url:
            return 0
        return 0

    async def fetch_live_matches(self) -> list[dict[str, Any]]:
        return []


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: list[CricketDataProvider] = [
            DemoSimulatorProvider(),
            ExternalCricketAPIAdapter(),
        ]

    def list_statuses(self, db: Session | None = None) -> list[dict[str, Any]]:
        statuses: list[dict[str, Any]] = []
        for provider in self._providers:
            h = provider.health()
            records_synced = 0
            last_error = None
            if db is not None:
                row = db.get(ProviderSyncState, h.provider_id)
                if row is not None:
                    records_synced = row.records_synced
                    last_error = row.last_error
            statuses.append(
                {
                    "id": h.provider_id,
                    "display_name": h.display_name,
                    "mode": h.mode,
                    "status": h.status,
                    "enabled": h.enabled,
                    "note": h.note,
                    "records_synced": records_synced,
                    "last_error": last_error,
                    "last_sync_at": h.last_sync_at.isoformat() if h.last_sync_at else None,
                }
            )
        return statuses

    def sync_registry_rows(self, db: Session) -> None:
        for provider in self._providers:
            h = provider.health()
            row = db.get(ProviderSyncState, h.provider_id)
            if row is None:
                db.add(
                    ProviderSyncState(
                        id=h.provider_id,
                        display_name=h.display_name,
                        mode=h.mode,
                        status=h.status,
                        enabled=h.enabled,
                        last_sync_at=h.last_sync_at,
                    )
                )
            else:
                row.status = h.status
                row.enabled = h.enabled
                if h.last_sync_at:
                    row.last_sync_at = h.last_sync_at
        db.flush()


provider_registry = ProviderRegistry()
