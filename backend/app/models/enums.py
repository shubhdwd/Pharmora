
import enum

class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    PHARMACY_OWNER = "PHARMACY_OWNER"
    PHARMACY_STAFF = "PHARMACY_STAFF"

class SyncMode(str, enum.Enum):
    CONNECTOR = "CONNECTOR"
    MANUAL = "MANUAL"

class Criticality(str, enum.Enum):
    NORMAL = "NORMAL"
    CRITICAL = "CRITICAL"

class MatchStatus(str, enum.Enum):
    AUTO_MATCHED = "AUTO_MATCHED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    UNMATCHED = "UNMATCHED"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"

class IngestStatus(str, enum.Enum):
    PROCESSED = "PROCESSED"
    DUPLICATE = "DUPLICATE"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"

class AvailabilityStatus(str, enum.Enum):
    IN_STOCK = "IN_STOCK"
    LOW_STOCK = "LOW_STOCK"
    OUT_OF_STOCK = "OUT_OF_STOCK"
