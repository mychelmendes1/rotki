"""
Client Management API endpoints for Rotki Office Edition.

This module provides REST API endpoints for managing clients (portfolios) with RBAC.
"""
from http import HTTPStatus
from typing import Any

from flask import Blueprint, request
from flask.views import MethodView

from rotkehlchen.db.postgres.auth import get_staff_from_token
from rotkehlchen.db.postgres.models import (
    BrMonthlyReport,
    BrTaxSnapshot,
    SysClient,
    SysTaxObligation,
    get_session,
)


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


def get_staff_from_request() -> dict | None:
    """Extract and verify staff from Authorization header."""
    auth_header = request.headers.get('Authorization')
    
    if not auth_header:
        return None
    
    # Expected format: "Bearer <token>"
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != 'bearer':
        return None
    
    token = parts[1]
    return get_staff_from_token(token)


class ClientsResource(MethodView):
    """
    Resource for managing clients.
    
    GET /api/1/clients - List clients (with RBAC)
    POST /api/1/clients - Create new client
    """
    
    def get(self) -> tuple[dict, int]:
        """
        List clients with RBAC.
        
        - Manager: Returns all clients
        - Operator: Returns only assigned clients
        
        Response (200):
        {
            "result": [
                {
                    "id": 1,
                    "name": "Ana Investidora",
                    "cpf_cnpj": "123.456.789-00",
                    "assigned_operator_id": 2,
                    "status": "ACTIVE",
                    "tax_regime": "PF_GERAL",
                    "created_at": "2025-11-26T10:00:00"
                }
            ],
            "message": ""
        }
        """
        # Get staff from token
        staff = get_staff_from_request()
        
        if not staff:
            return api_response(
                wrap_in_fail_result('Authentication required'),
                HTTPStatus.UNAUTHORIZED,
            )
        
        session = get_session()
        
        try:
            # RBAC: Manager sees all, Operator sees only assigned
            if staff['role'] in ['admin', 'MANAGER']:
                clients = session.query(SysClient).all()
            else:
                clients = session.query(SysClient).filter_by(
                    assigned_operator_id=staff['id']
                ).all()
            
            # Convert to dict
            result = []
            for client in clients:
                result.append({
                    'id': client.id,
                    'name': client.name,
                    'cpf_cnpj': client.cpf_cnpj,
                    'assigned_operator_id': client.assigned_operator_id,
                    'status': client.status,
                    'tax_regime': client.tax_regime,
                    'created_at': client.created_at.isoformat() if client.created_at else None,
                })
            
            return api_response(wrap_in_ok_result(result), HTTPStatus.OK)
            
        finally:
            session.close()
    
    def post(self) -> tuple[dict, int]:
        """
        Create a new client.
        
        Request body:
        {
            "name": "João Silva",
            "cpf_cnpj": "987.654.321-00",
            "assigned_operator_id": 2,
            "tax_regime": "PF_GERAL"
        }
        
        Response (201):
        {
            "result": {
                "id": 2,
                "name": "João Silva",
                ...
            },
            "message": ""
        }
        """
        # Get staff from token
        staff = get_staff_from_request()
        
        if not staff:
            return api_response(
                wrap_in_fail_result('Authentication required'),
                HTTPStatus.UNAUTHORIZED,
            )
        
        # Only managers can create clients
        if staff['role'] not in ['admin', 'MANAGER']:
            return api_response(
                wrap_in_fail_result('Only managers can create clients'),
                HTTPStatus.FORBIDDEN,
            )
        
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
        
        # Validate required fields
        name = data.get('name')
        if not name:
            return api_response(
                wrap_in_fail_result('Name is required'),
                HTTPStatus.BAD_REQUEST,
            )
        
        session = get_session()
        
        try:
            # Create new client
            client = SysClient(
                name=name,
                cpf_cnpj=data.get('cpf_cnpj'),
                assigned_operator_id=data.get('assigned_operator_id'),
                status=data.get('status', 'ACTIVE'),
                tax_regime=data.get('tax_regime', 'PF_GERAL'),
            )
            
            session.add(client)
            session.commit()
            
            result = {
                'id': client.id,
                'name': client.name,
                'cpf_cnpj': client.cpf_cnpj,
                'assigned_operator_id': client.assigned_operator_id,
                'status': client.status,
                'tax_regime': client.tax_regime,
                'created_at': client.created_at.isoformat() if client.created_at else None,
            }
            
            return api_response(wrap_in_ok_result(result), HTTPStatus.CREATED)
            
        except Exception as e:
            session.rollback()
            return api_response(
                wrap_in_fail_result(f'Error creating client: {e!s}'),
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )
        finally:
            session.close()


class ClientDetailResource(MethodView):
    """
    Resource for individual client operations.
    
    GET /api/1/clients/<id> - Get client details
    PUT /api/1/clients/<id> - Update client
    DELETE /api/1/clients/<id> - Delete client
    """
    
    def get(self, client_id: int) -> tuple[dict, int]:
        """Get client details by ID."""
        staff = get_staff_from_request()
        
        if not staff:
            return api_response(
                wrap_in_fail_result('Authentication required'),
                HTTPStatus.UNAUTHORIZED,
            )
        
        session = get_session()
        
        try:
            client = session.query(SysClient).filter_by(id=client_id).first()
            
            if not client:
                return api_response(
                    wrap_in_fail_result('Client not found'),
                    HTTPStatus.NOT_FOUND,
                )
            
            # RBAC: Operator can only see assigned clients
            if staff['role'] not in ['admin', 'MANAGER']:
                if client.assigned_operator_id != staff['id']:
                    return api_response(
                        wrap_in_fail_result('Access denied'),
                        HTTPStatus.FORBIDDEN,
                    )
            
            result = {
                'id': client.id,
                'name': client.name,
                'cpf_cnpj': client.cpf_cnpj,
                'assigned_operator_id': client.assigned_operator_id,
                'status': client.status,
                'tax_regime': client.tax_regime,
                'created_at': client.created_at.isoformat() if client.created_at else None,
            }
            
            return api_response(wrap_in_ok_result(result), HTTPStatus.OK)
            
        finally:
            session.close()
    
    def put(self, client_id: int) -> tuple[dict, int]:
        """Update client by ID."""
        staff = get_staff_from_request()
        
        if not staff:
            return api_response(
                wrap_in_fail_result('Authentication required'),
                HTTPStatus.UNAUTHORIZED,
            )
        
        # Only managers can update clients
        if staff['role'] not in ['admin', 'MANAGER']:
            return api_response(
                wrap_in_fail_result('Only managers can update clients'),
                HTTPStatus.FORBIDDEN,
            )
        
        try:
            data = request.get_json(force=True)
        except Exception as e:
            return api_response(
                wrap_in_fail_result(f'Invalid JSON: {e!s}'),
                HTTPStatus.BAD_REQUEST,
            )
        
        session = get_session()
        
        try:
            client = session.query(SysClient).filter_by(id=client_id).first()
            
            if not client:
                return api_response(
                    wrap_in_fail_result('Client not found'),
                    HTTPStatus.NOT_FOUND,
                )
            
            # Update fields
            if 'name' in data:
                client.name = data['name']
            if 'cpf_cnpj' in data:
                client.cpf_cnpj = data['cpf_cnpj']
            if 'assigned_operator_id' in data:
                client.assigned_operator_id = data['assigned_operator_id']
            if 'status' in data:
                client.status = data['status']
            if 'tax_regime' in data:
                client.tax_regime = data['tax_regime']
            
            session.commit()
            
            result = {
                'id': client.id,
                'name': client.name,
                'cpf_cnpj': client.cpf_cnpj,
                'assigned_operator_id': client.assigned_operator_id,
                'status': client.status,
                'tax_regime': client.tax_regime,
                'created_at': client.created_at.isoformat() if client.created_at else None,
            }
            
            return api_response(wrap_in_ok_result(result), HTTPStatus.OK)
            
        except Exception as e:
            session.rollback()
            return api_response(
                wrap_in_fail_result(f'Error updating client: {e!s}'),
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )
        finally:
            session.close()

    def delete(self, client_id: int) -> tuple[dict, int]:
        """
        Delete client by ID.

        If client has associated tax obligations, they will also be deleted.
        Only managers can delete clients.

        Response (200):
        {
            "result": {"deleted": true, "client_id": 1, "obligations_deleted": 5},
            "message": ""
        }
        """
        staff = get_staff_from_request()

        if not staff:
            return api_response(
                wrap_in_fail_result('Authentication required'),
                HTTPStatus.UNAUTHORIZED,
            )

        # Only managers can delete clients
        if staff['role'] not in ['admin', 'MANAGER']:
            return api_response(
                wrap_in_fail_result('Only managers can delete clients'),
                HTTPStatus.FORBIDDEN,
            )

        session = get_session()

        try:
            client = session.query(SysClient).filter_by(id=client_id).first()

            if not client:
                return api_response(
                    wrap_in_fail_result('Client not found'),
                    HTTPStatus.NOT_FOUND,
                )

            # Delete all associated data first (cascade delete)
            obligations_deleted = session.query(SysTaxObligation).filter_by(
                client_id=client_id
            ).delete()

            snapshots_deleted = session.query(BrTaxSnapshot).filter_by(
                client_id=client_id
            ).delete()

            reports_deleted = session.query(BrMonthlyReport).filter_by(
                client_id=client_id
            ).delete()

            # Delete the client
            session.delete(client)
            session.commit()

            result = {
                'deleted': True,
                'client_id': client_id,
                'obligations_deleted': obligations_deleted,
                'snapshots_deleted': snapshots_deleted,
                'reports_deleted': reports_deleted,
            }

            return api_response(wrap_in_ok_result(result), HTTPStatus.OK)

        except Exception as e:
            session.rollback()
            return api_response(
                wrap_in_fail_result(f'Error deleting client: {e!s}'),
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )
        finally:
            session.close()


# Create Blueprint for client routes
clients_blueprint = Blueprint('clients', __name__)

# Register routes
clients_blueprint.add_url_rule(
    '/api/1/clients',
    view_func=ClientsResource.as_view('clients_list'),
    methods=['GET', 'POST'],
)

clients_blueprint.add_url_rule(
    '/api/1/clients/<int:client_id>',
    view_func=ClientDetailResource.as_view('client_detail'),
    methods=['GET', 'PUT', 'DELETE'],
)
