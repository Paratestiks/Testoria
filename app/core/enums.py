import enum


class UserRole(str, enum.Enum):
    CLIENT = "client"
    PSYCHOLOGIST = "psychologist"


class LinkStatus(str, enum.Enum):
    ACTIVE = "active"
    DISCONNECTED = "disconnected"


class RecommendationStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"


class QuestionType(str, enum.Enum):
    SINGLE_CHOICE = "single_choice"
    MULTIPLE_CHOICE = "multiple_choice"
    FREE_TEXT = "free_text"
    SCALE = "scale"


class TextInputEventType(str, enum.Enum):
    INSERT = "insert"
    DELETE = "delete"
    REPLACE = "replace"
    FOCUS = "focus"
    BLUR = "blur"