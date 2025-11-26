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
