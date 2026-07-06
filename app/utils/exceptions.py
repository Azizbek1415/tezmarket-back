"""
Custom application exceptions.

These are caught by the global exception handlers registered in
app.middleware.error_handler and converted into consistent JSON responses:

    {
        "error": {
            "code": "SOME_ERROR_CODE",
            "message": "Human readable message"
        }
    }
"""
from fastapi import status


class AppException(Exception):
    """Base class for all custom application exceptions."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "APP_ERROR"

    def __init__(self, message: str = "An error occurred", error_code: str | None = None):
        self.message = message
        if error_code:
            self.error_code = error_code
        super().__init__(message)


class NotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "NOT_FOUND"

    def __init__(self, message: str = "Resource not found"):
        super().__init__(message)


class AlreadyExistsError(AppException):
    status_code = status.HTTP_409_CONFLICT
    error_code = "ALREADY_EXISTS"

    def __init__(self, message: str = "Resource already exists"):
        super().__init__(message)


class InvalidCredentialsError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "INVALID_CREDENTIALS"

    def __init__(self, message: str = "Invalid email or password"):
        super().__init__(message)


class TokenError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "INVALID_TOKEN"

    def __init__(self, message: str = "Invalid or expired token"):
        super().__init__(message)


class PermissionDeniedError(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "PERMISSION_DENIED"

    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(message)


class ValidationAppError(AppException):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "VALIDATION_ERROR"

    def __init__(self, message: str = "Validation failed"):
        super().__init__(message)
