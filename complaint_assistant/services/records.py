"""Mock Hospital Information System: patients, doctors, departments and visits (read-only LOOKUP service)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Optional

from ..models import Doctor, Patient, Visit
from .errors import ServiceError


class HospitalRecordsService:
    def __init__(self, data_file: Path):
        raw = json.loads(Path(data_file).read_text(encoding="utf-8"))
        self.hospital_name: str = raw["hospital"]
        self.departments: dict[str, dict] = {d["id"]: d for d in raw["departments"]}
        self.doctors: dict[str, Doctor] = {d["id"]: Doctor(**d) for d in raw["doctors"]}
        self.patients: dict[str, Patient] = {p["id"]: Patient(**p) for p in raw["patients"]}
        self.visits: list[Visit] = [Visit(**v) for v in raw["visits"]]
        self.fail_next = 0  # failure injection for testing error handling

    # ------------------------------------------------------------------ helpers
    def _maybe_fail(self) -> None:
        if self.fail_next > 0:
            self.fail_next -= 1
            raise ServiceError("records", "Hospital records service is temporarily unavailable.")

    def department_name(self, dept_id: Optional[str]) -> str:
        if not dept_id:
            return "Unknown department"
        return self.departments.get(dept_id, {}).get("name", dept_id)

    def doctor_name(self, doctor_id: Optional[str]) -> Optional[str]:
        return self.doctors[doctor_id].name if doctor_id in self.doctors else None

    def describe_visit(self, v: Visit) -> str:
        who = self.doctor_name(v.doctor_id)
        when = v.date.strftime("%a %d %b %Y")
        dept = self.department_name(v.department)
        return f"{when}: {dept}" + (f" with {who}" if who else "") + f" ({v.type}, {v.id})"

    # ------------------------------------------------------------------ lookups
    def get_patient(self, patient_id: str) -> Optional[Patient]:
        self._maybe_fail()
        return self.patients.get(patient_id.upper())

    def get_visit(self, visit_id: str) -> Optional[Visit]:
        self._maybe_fail()
        return next((v for v in self.visits if v.id == visit_id.upper()), None)

    def doctor_matches(self, doctor_id: Optional[str], name_fragment: str) -> bool:
        """True if the doctor's name contains every word typed by the user (case-insensitive)."""
        if not doctor_id or doctor_id not in self.doctors:
            return False
        full = self.doctors[doctor_id].name.lower().replace("dr.", "").split()
        words = [w for w in name_fragment.lower().replace("dr.", "").replace("dr ", "").split() if w]
        return bool(words) and all(w in full for w in words)

    def find_doctors(self, name_fragment: str) -> list[Doctor]:
        return [d for d in self.doctors.values() if self.doctor_matches(d.id, name_fragment)]

    def find_visits(
        self,
        patient_id: str,
        visit_date: Optional[date] = None,
        department: Optional[str] = None,
        doctor_name: Optional[str] = None,
    ) -> list[Visit]:
        """Return the patient's visits matching every filter that is given, newest first."""
        self._maybe_fail()
        result = [v for v in self.visits if v.patient_id == patient_id.upper()]
        if visit_date:
            result = [v for v in result if v.date == visit_date]
        if department:
            result = [v for v in result if v.department == department]
        if doctor_name:
            result = [v for v in result if self.doctor_matches(v.doctor_id, doctor_name)]
        return sorted(result, key=lambda v: (v.date, v.id), reverse=True)

    def recent_visits(self, patient_id: str, limit: int = 3) -> list[Visit]:
        return self.find_visits(patient_id)[:limit]
