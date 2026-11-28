from __future__ import annotations

from enum import StrEnum


class Language(StrEnum):
    EN = "en"
    HI = "hi"
    MR = "mr"


class TripStatus(StrEnum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class StopStatus(StrEnum):
    PENDING = "pending"
    ARRIVED = "arrived"
    DEPARTED = "departed"


class StopEventType(StrEnum):
    ARRIVAL = "arrival"
    DEPARTURE = "departure"
    EXCEPTION = "exception"


class ExceptionType(StrEnum):
    PASSENGER_DID_NOT_GET_OFF = "passenger_did_not_get_off"
    STOP_CHANGED = "stop_changed"
    SAFETY_MEDICAL = "safety_medical"
    OTHER = "other"


class CallJobStatus(StrEnum):
    SCHEDULED = "scheduled"
    QUEUED = "queued"
    DIALING = "dialing"
    COMPLETED = "completed"
    NO_ANSWER = "no_answer"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CallStatus(StrEnum):
    QUEUED = "queued"
    RINGING = "ringing"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    NO_ANSWER = "no_answer"
    FAILED = "failed"
    DECLINED = "declined"


class FeedbackSource(StrEnum):
    AGENT = "agent"
    WEBHOOK = "webhook"
    FALLBACK = "fallback"
    SIMULATOR = "simulator"


class IssueCategory(StrEnum):
    SAFETY = "safety"
    PUNCTUALITY = "punctuality"
    CLEANLINESS = "cleanliness"
    STAFF = "staff"
    STOP_BOARDING = "stop_boarding"
    BUS_CONDITION = "bus_condition"
    OTHER = "other"


class IssueSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IssueStatus(StrEnum):
    OPEN = "open"
    IN_REVIEW = "in_review"
    RESOLVED = "resolved"


class IssueNoteKind(StrEnum):
    COMMENT = "comment"
    STATUS_CHANGE = "status_change"
    RESOLUTION = "resolution"


class AlertSource(StrEnum):
    AGENT = "agent"
    CONDUCTOR = "conductor"
    OPS = "ops"
    SYSTEM = "system"


class AlertType(StrEnum):
    STOP_MISMATCH = "stop_mismatch"
    SAFETY = "safety"
    OPERATIONAL = "operational"
    PASSENGER = "passenger"
    OTHER = "other"


class ConductorAlertType(StrEnum):
    SAFETY = "safety"
    OPERATIONAL = "operational"
    PASSENGER = "passenger"
    OTHER = "other"


class AlertSeverity(StrEnum):
    WARNING = "warning"
    URGENT = "urgent"


class AlertStatus(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class EventSource(StrEnum):
    AGENT = "agent"
    WEBHOOK = "webhook"
    FALLBACK = "fallback"
    SIMULATOR = "simulator"
    SYSTEM = "system"
