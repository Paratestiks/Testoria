class ServiceError(Exception):
    """Базовое исключение сервисного слоя."""


class NotFoundError(ServiceError):
    """Запрошенная сущность не найдена."""


class ConflictError(ServiceError):
    """Конфликт состояния или уникального ограничения."""


class ForbiddenError(ServiceError):
    """Недостаточно прав или нарушено правило доступа между ролями/связями."""


class DomainValidationError(ServiceError):
    """Нарушение бизнес-инварианта."""

class AuthenticationError(ServiceError):
    """Ошибка аутентификации (неверные учётные данные или токен)"""

class IncompleteTestSubmissionError(DomainValidationError):
    """Тест отправлен не полностью: не даны ответы на часть вопросов"""

    def __init__(self, missing_positions: list[int], missing_question_ids: list[int]) -> None:
        self.missing_positions = missing_positions
        self.missing_question_ids = missing_question_ids
        if len(missing_positions) == 1:
            message = f"Заполните ответ в {missing_positions[0]} вопросе"
        else:
            joined = ", ".join(str(pos) for pos in missing_positions)
            message = f"Заполните ответы в вопросах: {joined}"
        super().__init__(message)