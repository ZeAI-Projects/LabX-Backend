"""
Dashboard model compatibility exports.

All ORM classes are defined in their respective dedicated model files.
This module only re-exports them for backward compatibility.
"""

# User
from src.models.user_model import (
    User,
    UserRole,
    VerificationStatus,
)

# Domain and roadmap
from src.models.domain_model import Domain
from src.models.stage_model import Stage
from src.models.level_model import Level
from src.models.roadmap_model_file import Roadmap
from src.models.mission_model import Mission
from src.models.roadmap_detail_model import RoadmapDetail
from src.models.level_progress_model import LevelProgress
from src.models.mission_submission_model import MissionSubmission

# Assessments
from src.models.founder_assessment_model import FounderAssessment

# Events
from src.models.event_category_model import EventCategory
from src.models.event_format_model import EventFormat
from src.models.event_model import Event
from src.models.event_registration_model import EventRegistration

# Notifications
from src.models.notification_type_model import NotificationType
from src.models.notification_model import Notification

# Dashboard-related enums
from src.models.profile_model import (
    ProgressStatus,
    RegistrationStatus,
)


__all__ = [
    "User",
    "UserRole",
    "VerificationStatus",
    "Domain",
    "Stage",
    "Level",
    "Roadmap",
    "Mission",
    "RoadmapDetail",
    "LevelProgress",
    "MissionSubmission",
    "FounderAssessment",
    "EventCategory",
    "EventFormat",
    "Event",
    "EventRegistration",
    "NotificationType",
    "Notification",
    "ProgressStatus",
    "RegistrationStatus",
]