"""Compatibility exports for canonical profile ER models."""

from enum import Enum

from src.models.user_model import User, UserRole, VerificationStatus
from src.models.domain_model import Domain
from src.models.stage_model import Stage
from src.models.level_model import Level
from src.models.achievement_model import Achievement, UserAchievement
from src.models.event_registration_model import EventRegistration
from src.models.notification_type_model import NotificationType
from src.models.notification_model import Notification
from src.models.mission_submission_model import MissionSubmission
from src.models.level_progress_model import LevelProgress
from src.models.roadmap_model import Roadmap
from src.models.roadmap_detail_model import RoadmapDetail
from src.models.mission_model import Mission
from src.models.founder_assessment_model import FounderAssessment
from src.models.enums import ProgressStatus, RegistrationStatus
__all__ = [
    "User", "Domain", "Stage", "Level", "Roadmap", "Mission",
    "RoadmapDetail", "LevelProgress", "MissionSubmission",
    "FounderAssessment", "EventRegistration", "NotificationType",
    "Notification", "Achievement", "UserAchievement",
    "UserRole", "VerificationStatus", "ProgressStatus", "RegistrationStatus",
]


class ProgressStatus(str, Enum):
    LOCKED = "LOCKED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class RegistrationStatus(str, Enum):
    NOT_REGISTERED = "NOT_REGISTERED"
    REGISTERED = "REGISTERED"
