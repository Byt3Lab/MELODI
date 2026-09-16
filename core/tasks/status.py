"""
Standardized Task Status constants for MELODI ERP.
"""

class TaskStatus:
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    RETRY = "RETRY"

    @classmethod
    def all_statuses(cls) -> list[str]:
        return [cls.QUEUED, cls.RUNNING, cls.SUCCESS, cls.FAILED, cls.CANCELLED, cls.RETRY]
