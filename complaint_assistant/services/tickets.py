"""Mock complaint ticketing system (the WRITE service). Tickets persist to a JSON file."""
from __future__ import annotations

import json
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

from ..models import Ticket
from .errors import FailureInjectionMixin, ServiceError


def add_working_days(start: date, days: int) -> date:
    """SLA targets are in working days (Mon-Fri), as stated in the complaint policy."""
    d = start
    while days > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            days -= 1
    return d


class TicketService(FailureInjectionMixin):
    SERVICE_NAME = "tickets"
    FAILURE_MESSAGE = "Complaint ticketing system did not respond (HTTP 503)."

    #: Ticket lifecycle, in order. "Registered" is set on creation by this service;
    #: the later stages are set by the complaint-handling teams via `update_status`.
    STATUSES = ("Registered", "Under review", "Resolved", "Closed")

    def __init__(self, store_file: Path, seed_file: Optional[Path] = None):
        self.store_file = Path(store_file)
        self.store_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.store_file.exists():
            if seed_file and Path(seed_file).exists():
                shutil.copy(seed_file, self.store_file)
            else:
                self.store_file.write_text("[]", encoding="utf-8")

    # ------------------------------------------------------------------ storage
    def _load(self) -> list[Ticket]:
        return [Ticket(**t) for t in json.loads(self.store_file.read_text(encoding="utf-8"))]

    def _save(self, tickets: list[Ticket]) -> None:
        payload = [t.model_dump(mode="json") for t in tickets]
        tmp = self.store_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self.store_file)  # atomic on POSIX: never leaves a half-written store

    # ------------------------------------------------------------------ API
    def next_ticket_id(self, today: date, tickets: list[Ticket]) -> str:
        prefix = f"CMP-{today:%Y%m%d}-"
        nums = [int(t.ticket_id.rsplit("-", 1)[1]) for t in tickets if t.ticket_id.startswith(prefix)]
        return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"

    def create_ticket(self, fields: dict, today: date, sla_days: int) -> Ticket:
        """Create a ticket. `fields` holds everything except id/status/timestamps."""
        self._maybe_fail()
        tickets = self._load()
        ticket = Ticket(
            ticket_id=self.next_ticket_id(today, tickets),
            status="Registered",
            created_at=datetime.now().replace(microsecond=0).isoformat(),
            target_response_by=add_working_days(today, sla_days),
            **fields,
        )
        tickets.append(ticket)
        self._save(tickets)
        return ticket

    def update_status(self, ticket_id: str, status: str) -> Ticket:
        """Move a ticket to a new lifecycle status (mock CRM write). Persists atomically."""
        if status not in self.STATUSES:
            raise ValueError(f"Unknown ticket status {status!r}. Allowed: {', '.join(self.STATUSES)}")
        self._maybe_fail()
        tickets = self._load()
        ticket = next((t for t in tickets if t.ticket_id == ticket_id.upper()), None)
        if ticket is None:
            raise ServiceError("tickets", f"Ticket {ticket_id.upper()} not found.",
                               status_code=404, retryable=False)
        ticket.status = status
        self._save(tickets)
        return ticket

    def get_ticket(self, ticket_id: str) -> Optional[Ticket]:
        self._maybe_fail()
        return next((t for t in self._load() if t.ticket_id == ticket_id.upper()), None)

    def list_tickets(self, patient_id: Optional[str] = None) -> list[Ticket]:
        """Inspection helper for the CLI / scenario runner; not part of the failure-injected API."""
        tickets = self._load()
        return [t for t in tickets if patient_id is None or t.patient_id == patient_id]
