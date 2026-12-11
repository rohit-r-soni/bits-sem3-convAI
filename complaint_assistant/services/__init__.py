"""Mock back-end services. They stand in for a hospital HIS / CRM and are the ONLY source of facts."""
from .errors import FailureInjectionMixin, ServiceError
from .policy import ComplaintPolicy, PolicyKnowledgeBase
from .records import HospitalRecordsService
from .tickets import TicketService

__all__ = ["FailureInjectionMixin", "ServiceError", "ComplaintPolicy", "PolicyKnowledgeBase",
           "HospitalRecordsService", "TicketService"]
