"""
Comprehensive Error Handling for CRM Backend
Provides consistent JSON error responses and prevents HTML error pages
"""

import logging
import traceback
from datetime import datetime
from typing import Optional, Tuple

from flask import jsonify, request
from werkzeug.exceptions import HTTPException
from sqlalchemy.exc import SQLAlchemyError, IntegrityError, OperationalError

# Optional pydantic support
try:
    from pydantic import ValidationError as PydanticValidationError
    PYDANTIC_AVAILABLE = True
except ImportError:
    PYDANTIC_AVAILABLE = False
    PydanticValidationError = None

logger = logging.getLogger(__name__)


class APIError(Exception):
    """Base API error class"""
    def __init__(self, message: str, status_code: int = 400, details: Optional[dict] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class ValidationError(APIError):
    """Validation error for invalid input"""
    def __init__(self, message: str = "Invalid input data", details: Optional[dict] = None):
        super().__init__(message, 400, details)


class NotFoundError(APIError):
    """Resource not found error"""
    def __init__(self, message: str = "Resource not found", details: Optional[dict] = None):
        super().__init__(message, 404, details)


class ConflictError(APIError):
    """Resource conflict error"""
    def __init__(self, message: str = "Resource conflict", details: Optional[dict] = None):
        super().__init__(message, 409, details)


class AuthenticationError(APIError):
    """Authentication error"""
    def __init__(self, message: str = "Authentication failed", details: Optional[dict] = None):
        super().__init__(message, 401, details)


class AuthorizationError(APIError):
    """Authorization error"""
    def __init__(self, message: str = "Permission denied", details: Optional[dict] = None):
        super().__init__(message, 403, details)


class RateLimitError(APIError):
    """Rate limit exceeded error"""
    def __init__(self, message: str = "Rate limit exceeded", details: Optional[dict] = None):
        super().__init__(message, 429, details)


class InternalServerError(APIError):
    """Internal server error"""
    def __init__(self, message: str = "Internal server error", details: Optional[dict] = None):
        super().__init__(message, 500, details)


def format_error_response(
    message: str,
    status_code: int,
    details: Optional[dict] = None,
    include_request_id: bool = True
) -> Tuple[dict, int]:
    """
    Format error response in consistent JSON format
    Returns (response_dict, status_code)
    """
    response = {
        "error": True,
        "message": message,
        "status_code": status_code,
    }
    
    if details:
        response["details"] = details
    
    if include_request_id:
        # Add request ID for tracking (if available)
        request_id = getattr(request, 'request_id', None)
        if request_id:
            response["request_id"] = request_id
    
    return response, status_code


def handle_validation_error(error: Exception) -> Tuple[dict, int]:
    """Handle validation errors"""
    if PYDANTIC_AVAILABLE and isinstance(error, PydanticValidationError):
        details = {
            "errors": [
                {
                    "field": ".".join(str(loc) for loc in err["loc"]),
                    "message": err["msg"],
                    "type": err["type"]
                }
                for err in error.errors()
            ]
        }
        return format_error_response("Validation failed", 400, details)
    
    if isinstance(error, ValidationError):
        return format_error_response(error.message, error.status_code, error.details)
    
    return format_error_response("Validation failed", 400)


def handle_database_error(error: Exception) -> Tuple[dict, int]:
    """Handle database errors"""
    logger.error(f"Database error: {error}")
    
    if isinstance(error, IntegrityError):
        # Handle unique constraint violations
        error_msg = str(error.orig) if hasattr(error, 'orig') else str(error)
        if "duplicate" in error_msg.lower() or "unique" in error_msg.lower():
            return format_error_response("Resource already exists", 409)
        return format_error_response("Database constraint violation", 400)
    
    if isinstance(error, OperationalError):
        return format_error_response("Database operation failed", 500)
    
    if isinstance(error, SQLAlchemyError):
        return format_error_response("Database error", 500)
    
    return format_error_response("Database error", 500)


def handle_http_error(error: HTTPException) -> Tuple[dict, int]:
    """Handle HTTP errors"""
    return format_error_response(error.description, error.code)


def handle_generic_error(error: Exception) -> Tuple[dict, int]:
    """Handle generic errors"""
    logger.error(f"Unhandled error: {error}")
    logger.error(traceback.format_exc())
    
    # Don't expose internal errors in production
    message = "Internal server error"
    details = None
    
    # In development, include more details
    from flask import current_app
    if current_app.config.get("DEBUG", False):
        message = str(error)
        details = {
            "type": type(error).__name__,
            "traceback": traceback.format_exc()
        }
    
    return format_error_response(message, 500, details)


def register_error_handlers(app):
    """Register all error handlers with Flask app"""
    
    @app.errorhandler(APIError)
    def handle_api_error(error):
        """Handle custom API errors"""
        logger.warning(f"API Error: {error.message}")
        return jsonify(format_error_response(error.message, error.status_code, error.details)[0]), error.status_code
    
    @app.errorhandler(ValidationError)
    def handle_validation_error_handler(error):
        """Handle validation errors"""
        response, status_code = handle_validation_error(error)
        return jsonify(response), status_code
    
    @app.errorhandler(NotFoundError)
    def handle_not_found_error(error):
        """Handle not found errors"""
        response, status_code = format_error_response(error.message, error.status_code, error.details)
        return jsonify(response), status_code
    
    @app.errorhandler(ConflictError)
    def handle_conflict_error(error):
        """Handle conflict errors"""
        response, status_code = format_error_response(error.message, error.status_code, error.details)
        return jsonify(response), status_code
    
    @app.errorhandler(AuthenticationError)
    def handle_authentication_error(error):
        """Handle authentication errors"""
        response, status_code = format_error_response(error.message, error.status_code, error.details)
        return jsonify(response), status_code
    
    @app.errorhandler(AuthorizationError)
    def handle_authorization_error(error):
        """Handle authorization errors"""
        response, status_code = format_error_response(error.message, error.status_code, error.details)
        return jsonify(response), status_code
    
    @app.errorhandler(RateLimitError)
    def handle_rate_limit_error(error):
        """Handle rate limit errors"""
        response, status_code = format_error_response(error.message, error.status_code, error.details)
        return jsonify(response), status_code
    
    @app.errorhandler(InternalServerError)
    def handle_internal_server_error(error):
        """Handle internal server errors"""
        logger.error(f"Internal server error: {error.message}")
        response, status_code = format_error_response(error.message, error.status_code, error.details)
        return jsonify(response), status_code
    
    @app.errorhandler(SQLAlchemyError)
    def handle_sqlalchemy_error(error):
        """Handle SQLAlchemy errors"""
        response, status_code = handle_database_error(error)
        return jsonify(response), status_code
    
    @app.errorhandler(IntegrityError)
    def handle_integrity_error(error):
        """Handle integrity errors"""
        response, status_code = handle_database_error(error)
        return jsonify(response), status_code
    
    @app.errorhandler(OperationalError)
    def handle_operational_error(error):
        """Handle operational errors"""
        response, status_code = handle_database_error(error)
        return jsonify(response), status_code
    
    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        """Handle HTTP exceptions"""
        response, status_code = handle_http_error(error)
        return jsonify(response), status_code
    
    @app.errorhandler(ValueError)
    def handle_value_error(error):
        """Handle value errors"""
        logger.warning(f"Value error: {error}")
        return jsonify(format_error_response(str(error), 400)[0]), 400
    
    @app.errorhandler(KeyError)
    def handle_key_error(error):
        """Handle key errors"""
        logger.warning(f"Key error: {error}")
        return jsonify(format_error_response(f"Missing required field: {error}", 400)[0]), 400
    
    @app.errorhandler(TypeError)
    def handle_type_error(error):
        """Handle type errors"""
        logger.warning(f"Type error: {error}")
        return jsonify(format_error_response("Invalid data type", 400)[0]), 400
    
    @app.errorhandler(Exception)
    def handle_generic_exception(error):
        """Handle all unhandled exceptions"""
        response, status_code = handle_generic_error(error)
        return jsonify(response), status_code


def validate_json_request(request, required_fields: Optional[list] = None, optional_fields: Optional[dict] = None):
    """
    Validate JSON request with required and optional fields
    Returns (is_valid, error_response)
    """
    if not request.is_json:
        response, status_code = format_error_response("Request must be JSON", 400)
        return False, (jsonify(response), status_code)
    
    try:
        data = request.get_json()
    except Exception as e:
        logger.error(f"Failed to parse JSON: {e}")
        response, status_code = format_error_response("Invalid JSON format", 400)
        return False, (jsonify(response), status_code)
    
    if data is None:
        response, status_code = format_error_response("Request body is required", 400)
        return False, (jsonify(response), status_code)
    
    # Check required fields
    if required_fields:
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            response, status_code = format_error_response(
                f"Missing required fields: {', '.join(missing_fields)}",
                400,
                {"missing_fields": missing_fields}
            )
            return False, (jsonify(response), status_code)
    
    # Validate optional field types if specified
    if optional_fields:
        invalid_fields = []
        for field, field_type in optional_fields.items():
            if field in data and not isinstance(data[field], field_type):
                invalid_fields.append({
                    "field": field,
                    "expected_type": field_type.__name__,
                    "received_type": type(data[field]).__name__
                })
        
        if invalid_fields:
            response, status_code = format_error_response(
                "Invalid field types",
                400,
                {"invalid_fields": invalid_fields}
            )
            return False, (jsonify(response), status_code)
    
    return True, None


def validate_query_params(request, allowed_params: Optional[list] = None, required_params: Optional[list] = None):
    """
    Validate query parameters
    Returns (is_valid, error_response)
    """
    if allowed_params:
        invalid_params = [param for param in request.args if param not in allowed_params]
        if invalid_params:
            response, status_code = format_error_response(
                f"Invalid query parameters: {', '.join(invalid_params)}",
                400,
                {"invalid_params": invalid_params, "allowed_params": allowed_params}
            )
            return False, (jsonify(response), status_code)
    
    if required_params:
        missing_params = [param for param in required_params if param not in request.args]
        if missing_params:
            response, status_code = format_error_response(
                f"Missing required query parameters: {', '.join(missing_params)}",
                400,
                {"missing_params": missing_params}
            )
            return False, (jsonify(response), status_code)
    
    return True, None