"""
Dashboard and Workspace API endpoints for Rotki Office Edition.

Provides:
- Manager Dashboard with task statistics and operator rankings
- Operator Workspace with client-specific data
"""
from collections import Counter
from datetime import datetime
from http import HTTPStatus

from flask import Blueprint, Request, jsonify, request

from rotkehlchen.db.postgres.auth import verify_jwt_token
from rotkehlchen.db.postgres.models import (
    SysClient,
    SysStaff,
    SysTaxObligation,
    get_session,
)

dashboard_blueprint = Blueprint('dashboard', __name__)


@dashboard_blueprint.route('/api/1/dashboard/manager', methods=['GET'])
def get_manager_dashboard():
    """
    Get manager dashboard data.
    
    Returns:
    - Task statistics (donut chart data)
    - Operator performance rankings
    - Recent activity
    
    Requires: Manager role
    """
    # Verify authentication
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'result': None, 'message': 'Missing or invalid token'}), HTTPStatus.UNAUTHORIZED
    
    token = auth_header.split(' ')[1]
    staff_data = verify_jwt_token(token)
    
    if not staff_data:
        return jsonify({'result': None, 'message': 'Invalid token'}), HTTPStatus.UNAUTHORIZED
    
    if staff_data['role'] != 'admin':
        return jsonify({'result': None, 'message': 'Manager role required'}), HTTPStatus.FORBIDDEN
    
    session = get_session()
    
    try:
        # Get task statistics for current month
        now = datetime.now()
        current_month = now.month
        current_year = now.year
        
        # Count tasks by status
        all_tasks = session.query(SysTaxObligation).filter_by(
            ref_year=current_year,
            ref_month=current_month,
        ).all()
        
        task_stats = {
            'total': len(all_tasks),
            'open': 0,
            'done': 0,
            'late': 0,
        }
        
        for task in all_tasks:
            if task.status == 'OPEN':
                task_stats['open'] += 1
            elif task.status == 'DONE':
                task_stats['done'] += 1
            elif task.status == 'LATE':
                task_stats['late'] += 1
        
        # Get operator performance (late tasks count)
        operators = session.query(SysStaff).filter_by(role='operator').all()
        
        operator_rankings = []
        for operator in operators:
            # Get clients assigned to this operator
            clients = session.query(SysClient).filter_by(
                assigned_operator_id=operator.id
            ).all()
            
            client_ids = [c.id for c in clients]
            
            # Count late tasks for these clients
            late_count = session.query(SysTaxObligation).filter(
                SysTaxObligation.client_id.in_(client_ids),
                SysTaxObligation.status == 'LATE',
            ).count()
            
            # Count total tasks
            total_count = session.query(SysTaxObligation).filter(
                SysTaxObligation.client_id.in_(client_ids),
            ).count()
            
            operator_rankings.append({
                'operator_id': operator.id,
                'operator_name': operator.full_name,
                'late_tasks': late_count,
                'total_tasks': total_count,
                'client_count': len(clients),
            })
        
        # Sort by late tasks (descending)
        operator_rankings.sort(key=lambda x: x['late_tasks'], reverse=True)
        
        # Get recent activity (last 10 completed tasks)
        recent_activity = session.query(SysTaxObligation).filter_by(
            status='DONE'
        ).order_by(SysTaxObligation.completed_at.desc()).limit(10).all()
        
        activity_list = []
        for task in recent_activity:
            client = session.query(SysClient).filter_by(id=task.client_id).first()
            completed_by = session.query(SysStaff).filter_by(id=task.completed_by).first()
            
            activity_list.append({
                'task_type': task.type,
                'client_name': client.name if client else 'Unknown',
                'completed_by': completed_by.full_name if completed_by else 'Unknown',
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
            })
        
        result = {
            'task_statistics': task_stats,
            'operator_rankings': operator_rankings,
            'recent_activity': activity_list,
            'period': {
                'month': current_month,
                'year': current_year,
            },
        }
        
        return jsonify({'result': result, 'message': ''}), HTTPStatus.OK
        
    except Exception as e:
        return jsonify({'result': None, 'message': str(e)}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    finally:
        session.close()


@dashboard_blueprint.route('/api/1/workspace/operator', methods=['GET'])
def get_operator_workspace():
    """
    Get operator workspace data.
    
    Returns:
    - Assigned clients
    - Pending tasks
    - Client selector data
    
    Requires: Operator or Manager role
    """
    # Verify authentication
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'result': None, 'message': 'Missing or invalid token'}), HTTPStatus.UNAUTHORIZED
    
    token = auth_header.split(' ')[1]
    staff_data = verify_jwt_token(token)
    
    if not staff_data:
        return jsonify({'result': None, 'message': 'Invalid token'}), HTTPStatus.UNAUTHORIZED
    
    session = get_session()
    
    try:
        staff_id = staff_data['staff_id']
        role = staff_data['role']
        
        # Get assigned clients
        if role == 'admin':
            # Managers see all clients
            clients = session.query(SysClient).filter_by(status='ACTIVE').all()
        else:
            # Operators see only assigned clients
            clients = session.query(SysClient).filter_by(
                assigned_operator_id=staff_id,
                status='ACTIVE',
            ).all()
        
        client_list = []
        for client in clients:
            # Count pending tasks for this client
            pending_tasks = session.query(SysTaxObligation).filter_by(
                client_id=client.id,
                status='OPEN',
            ).count()
            
            late_tasks = session.query(SysTaxObligation).filter_by(
                client_id=client.id,
                status='LATE',
            ).count()
            
            client_list.append({
                'id': client.id,
                'name': client.name,
                'cpf_cnpj': client.cpf_cnpj,
                'tax_regime': client.tax_regime,
                'pending_tasks': pending_tasks,
                'late_tasks': late_tasks,
            })
        
        result = {
            'assigned_clients': client_list,
            'total_clients': len(client_list),
        }
        
        return jsonify({'result': result, 'message': ''}), HTTPStatus.OK
        
    except Exception as e:
        return jsonify({'result': None, 'message': str(e)}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    finally:
        session.close()


@dashboard_blueprint.route('/api/1/workspace/client/<int:client_id>', methods=['GET'])
def get_client_workspace(client_id: int):
    """
    Get detailed workspace data for a specific client.
    
    Returns:
    - Client details
    - All tasks (pending, done, late)
    - Transaction summary
    - Current positions
    
    Requires: Operator or Manager role
    """
    # Verify authentication
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'result': None, 'message': 'Missing or invalid token'}), HTTPStatus.UNAUTHORIZED
    
    token = auth_header.split(' ')[1]
    staff_data = verify_jwt_token(token)
    
    if not staff_data:
        return jsonify({'result': None, 'message': 'Invalid token'}), HTTPStatus.UNAUTHORIZED
    
    session = get_session()
    
    try:
        staff_id = staff_data['staff_id']
        role = staff_data['role']
        
        # Get client
        client = session.query(SysClient).filter_by(id=client_id).first()
        
        if not client:
            return jsonify({'result': None, 'message': 'Client not found'}), HTTPStatus.NOT_FOUND
        
        # Check access permission
        if role == 'operator' and client.assigned_operator_id != staff_id:
            return jsonify({'result': None, 'message': 'Access denied'}), HTTPStatus.FORBIDDEN
        
        # Get all tasks for this client
        tasks = session.query(SysTaxObligation).filter_by(
            client_id=client_id
        ).order_by(SysTaxObligation.due_date.desc()).all()
        
        task_list = []
        for task in tasks:
            completed_by = None
            if task.completed_by:
                staff = session.query(SysStaff).filter_by(id=task.completed_by).first()
                completed_by = staff.full_name if staff else None
            
            task_list.append({
                'id': task.id,
                'type': task.type,
                'ref_month': task.ref_month,
                'ref_year': task.ref_year,
                'due_date': task.due_date.isoformat(),
                'status': task.status,
                'risk_level': task.risk_level,
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                'completed_by': completed_by,
            })
        
        # Get operator info
        operator = None
        if client.assigned_operator_id:
            op = session.query(SysStaff).filter_by(id=client.assigned_operator_id).first()
            if op:
                operator = {
                    'id': op.id,
                    'name': op.full_name,
                    'email': op.email,
                }
        
        result = {
            'client': {
                'id': client.id,
                'name': client.name,
                'cpf_cnpj': client.cpf_cnpj,
                'status': client.status,
                'tax_regime': client.tax_regime,
                'created_at': client.created_at.isoformat(),
                'assigned_operator': operator,
            },
            'tasks': task_list,
            'task_summary': {
                'total': len(task_list),
                'open': len([t for t in tasks if t.status == 'OPEN']),
                'done': len([t for t in tasks if t.status == 'DONE']),
                'late': len([t for t in tasks if t.status == 'LATE']),
            },
        }
        
        return jsonify({'result': result, 'message': ''}), HTTPStatus.OK
        
    except Exception as e:
        return jsonify({'result': None, 'message': str(e)}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    finally:
        session.close()


@dashboard_blueprint.route('/api/1/tasks/<int:task_id>/complete', methods=['POST'])
def complete_task(task_id: int):
    """
    Mark a task as completed.
    
    Requires: Operator or Manager role
    """
    # Verify authentication
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'result': None, 'message': 'Missing or invalid token'}), HTTPStatus.UNAUTHORIZED
    
    token = auth_header.split(' ')[1]
    staff_data = verify_jwt_token(token)
    
    if not staff_data:
        return jsonify({'result': None, 'message': 'Invalid token'}), HTTPStatus.UNAUTHORIZED
    
    session = get_session()
    
    try:
        staff_id = staff_data['staff_id']
        role = staff_data['role']
        
        # Get task
        task = session.query(SysTaxObligation).filter_by(id=task_id).first()
        
        if not task:
            return jsonify({'result': None, 'message': 'Task not found'}), HTTPStatus.NOT_FOUND
        
        # Check access permission
        if role == 'operator':
            client = session.query(SysClient).filter_by(id=task.client_id).first()
            if client.assigned_operator_id != staff_id:
                return jsonify({'result': None, 'message': 'Access denied'}), HTTPStatus.FORBIDDEN
        
        # Mark as completed
        task.status = 'DONE'
        task.completed_at = datetime.now()
        task.completed_by = staff_id
        task.risk_level = 'NONE'
        
        session.commit()
        
        result = {
            'task_id': task.id,
            'status': task.status,
            'completed_at': task.completed_at.isoformat(),
        }
        
        return jsonify({'result': result, 'message': 'Task marked as completed'}), HTTPStatus.OK
        
    except Exception as e:
        session.rollback()
        return jsonify({'result': None, 'message': str(e)}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    finally:
        session.close()
