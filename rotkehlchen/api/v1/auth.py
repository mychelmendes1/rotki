"""
JWT Authentication API endpoints for Rotki SaaS.

This module provides REST API endpoints for staff authentication using JWT tokens.
"""
from http import HTTPStatus
from typing import Any

from flask import Blueprint, request
from flask.views import MethodView
from marshmallow import Schema, fields

from rotkehlchen.api.v1.parser import resource_parser
from rotkehlchen.api.v1.schemas import AsyncQueryArgumentSchema
from rotkehlchen.db.postgres.auth import authenticate_staff, get_staff_from_token, verify_jwt_token


class LoginSchema(Schema):
    """Schema for login request validation."""
    email = fields.String(required=True)
    password = fields.String(required=True)


class TokenVerificationSchema(Schema):
    """Schema for token verification request."""
    token = fields.String(required=True)


def api_response(result: dict[str, Any], status_code: int = HTTPStatus.OK) -> tuple[dict, int]:
    """Helper function to format API responses."""
    return result, status_code


def wrap_in_ok_result(result: Any) -> dict[str, Any]:
    """Wrap successful result in standard format."""
    return {
        'result': result,
        'message': '',
    }


def wrap_in_fail_result(message: str, status_code: int = HTTPStatus.BAD_REQUEST) -> dict[str, Any]:
    """Wrap error message in standard format."""
    return {
        'result': None,
        'message': message,
    }


class StaffLoginResource(MethodView):
    """
    Resource for staff login endpoint.
    
    POST /api/1/staff/login
    """
    
    def post(self) -> tuple[dict, int]:
        """
        Authenticate staff member and return JWT token.
        
        Request body:
        {
            "email": "admin@rotki.com",
            "password": "admin123"
        }
        
        Success response (200):
        {
            "result": {
                "token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
                "staff": {
                    "id": 1,
                    "email": "admin@rotki.com",
                    "full_name": "Admin User",
                    "role": "admin"
                }
            },
            "message": ""
        }
        
        Error response (401):
        {
            "result": null,
            "message": "Invalid email or password"
        }
        """
        # Parse and validate request data
        try:
            data = request.get_json(force=True)
            if not data:
                return api_response(
                    wrap_in_fail_result('Request body is required'),
                    HTTPStatus.BAD_REQUEST,
                )
        except Exception as e:
            return api_response(
                wrap_in_fail_result(f'Invalid JSON: {e!s}'),
                HTTPStatus.BAD_REQUEST,
            )
        
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return api_response(
                wrap_in_fail_result('Email and password are required'),
                HTTPStatus.BAD_REQUEST,
            )
        
        # Authenticate staff
        auth_result = authenticate_staff(email, password)
        
        if not auth_result:
            return api_response(
                wrap_in_fail_result('Invalid email or password'),
                HTTPStatus.UNAUTHORIZED,
            )
        
        # Return success with token
        return api_response(
            wrap_in_ok_result(auth_result),
            HTTPStatus.OK,
        )


class StaffVerifyTokenResource(MethodView):
    """
    Resource for token verification endpoint.
    
    POST /api/1/staff/verify
    """
    
    def post(self) -> tuple[dict, int]:
        """
        Verify JWT token and return staff information.
        
        Request body:
        {
            "token": "eyJ0eXAiOiJKV1QiLCJhbGc..."
        }
        
        Success response (200):
        {
            "result": {
                "valid": true,
                "staff": {
                    "id": 1,
                    "email": "admin@rotki.com",
                    "full_name": "Admin User",
                    "role": "admin"
                }
            },
            "message": ""
        }
        
        Error response (401):
        {
            "result": {
                "valid": false
            },
            "message": "Invalid or expired token"
        }
        """
        # Parse request data
        try:
            data = request.get_json(force=True)
            if not data:
                return api_response(
                    wrap_in_fail_result('Request body is required'),
                    HTTPStatus.BAD_REQUEST,
                )
        except Exception as e:
            return api_response(
                wrap_in_fail_result(f'Invalid JSON: {e!s}'),
                HTTPStatus.BAD_REQUEST,
            )
        
        token = data.get('token')
        
        if not token:
            return api_response(
                wrap_in_fail_result('Token is required'),
                HTTPStatus.BAD_REQUEST,
            )
        
        # Verify token and get staff info
        staff_info = get_staff_from_token(token)
        
        if not staff_info:
            return api_response(
                wrap_in_fail_result('Invalid or expired token'),
                HTTPStatus.UNAUTHORIZED,
            )
        
        return api_response(
            wrap_in_ok_result({
                'valid': True,
                'staff': staff_info,
            }),
            HTTPStatus.OK,
        )


# Create Blueprint for auth routes
auth_blueprint = Blueprint('auth', __name__)

# Register routes
auth_blueprint.add_url_rule(
    '/api/1/staff/login',
    view_func=StaffLoginResource.as_view('staff_login'),
    methods=['POST'],
)

auth_blueprint.add_url_rule(
    '/api/1/staff/verify',
    view_func=StaffVerifyTokenResource.as_view('staff_verify'),
    methods=['POST'],
)


# RBAC Decorator
from functools import wraps
from flask import g


def require_role(*allowed_roles):
    """
    Decorator para proteger endpoints com RBAC.
    
    Uso:
        @require_role('manager')
        def my_endpoint():
            # Apenas managers podem acessar
            pass
        
        @require_role('manager', 'operator')
        def my_endpoint():
            # Managers e operators podem acessar
            pass
    
    O decorator extrai o token JWT do header Authorization,
    valida o token, e verifica se o role do usuário está
    na lista de roles permitidos.
    
    Se o acesso for negado, retorna 403 Forbidden.
    Se o token for inválido, retorna 401 Unauthorized.
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Extrair token do header Authorization
            auth_header = request.headers.get('Authorization')
            
            if not auth_header:
                return api_response(
                    wrap_in_fail_result('Authorization header is required'),
                    HTTPStatus.UNAUTHORIZED,
                )
            
            # Formato esperado: "Bearer <token>"
            parts = auth_header.split()
            if len(parts) != 2 or parts[0].lower() != 'bearer':
                return api_response(
                    wrap_in_fail_result('Invalid Authorization header format. Expected: Bearer <token>'),
                    HTTPStatus.UNAUTHORIZED,
                )
            
            token = parts[1]
            
            # Verificar token e obter informações do staff
            staff_info = get_staff_from_token(token)
            
            if not staff_info:
                return api_response(
                    wrap_in_fail_result('Invalid or expired token'),
                    HTTPStatus.UNAUTHORIZED,
                )
            
            # Verificar role
            user_role = staff_info.get('role')
            
            if user_role not in allowed_roles:
                return api_response(
                    wrap_in_fail_result(f'Access denied. Required roles: {", ".join(allowed_roles)}'),
                    HTTPStatus.FORBIDDEN,
                )
            
            # Armazenar informações do usuário no contexto Flask
            g.current_user = staff_info
            g.user_id = staff_info.get('id')
            g.user_role = user_role
            
            return f(*args, **kwargs)
        
        return decorated_function
    return decorator


def get_current_user():
    """
    Retorna o usuário atual autenticado.
    
    Deve ser chamado dentro de um endpoint protegido por @require_role.
    """
    return getattr(g, 'current_user', None)


def get_current_user_id():
    """
    Retorna o ID do usuário atual autenticado.
    """
    return getattr(g, 'user_id', None)


def get_current_user_role():
    """
    Retorna o role do usuário atual autenticado.
    """
    return getattr(g, 'user_role', None)
