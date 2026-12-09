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