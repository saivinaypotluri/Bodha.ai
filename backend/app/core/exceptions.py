class AppError(Exception):
    code: str = "APP_ERROR"
    status_code: int = 500

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class AuthError(AppError):
    code = "AUTH_ERROR"
    status_code = 401


class ForbiddenError(AppError):
    code = "FORBIDDEN"
    status_code = 403


class NotFoundError(AppError):
    code = "NOT_FOUND"
    status_code = 404


class ValidationAppError(AppError):
    code = "VALIDATION_ERROR"
    status_code = 422


class RateLimitError(AppError):
    code = "RATE_LIMIT"
    status_code = 429


class IngestionError(AppError):
    code = "INGESTION_ERROR"
    status_code = 502


class TopicAccessError(AppError):
    code = "TOPIC_ACCESS_DENIED"
    status_code = 403


class LLMUnavailableError(AppError):
    code = "LLM_UNAVAILABLE"
    status_code = 503
