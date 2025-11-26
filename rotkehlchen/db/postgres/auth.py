"""
JWT Authentication module for Rotki SaaS multi-tenant system.

This module provides JWT token generation and validation for staff authentication.
"""
from datetime import datetime, timedelta
from typing import Optional

import bcrypt
import jwt

from rotkehlchen.db.postgres.models import SysStaff, get_session

# JWT Configuration
JWT_SECRET_KEY = "rotki_dev_secret_key_change_in_production"  # TODO: Move to environment variable
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its hash."""
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def generate_jwt_token(staff_id: int, email: str, role: str) -> str:
    """
    Generate a JWT token for authenticated staff.
    
    Args:
        staff_id: Staff member ID
        email: Staff member email
        role: Staff member role
        
    Returns:
        JWT token string
    """
    payload = {
        'staff_id': staff_id,
        'email': email,
        'role': role,
        'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
        'iat': datetime.utcnow(),
    }
    
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token


def verify_jwt_token(token: str) -> Optional[dict]:
    """
    Verify and decode a JWT token.
    
    Args:
        token: JWT token string
        
    Returns:
        Decoded token payload if valid, None otherwise
    """
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def authenticate_staff(email: str, password: str) -> Optional[dict]:
    """
    Authenticate a staff member and return JWT token if successful.
    
    Args:
        email: Staff email
        password: Staff password (plain text)
        
    Returns:
        Dictionary with token and staff info if successful, None otherwise
    """
    session = get_session()
    
    try:
        # Find staff by email
        staff = session.query(SysStaff).filter_by(email=email).first()
        
        if not staff:
            return None
        
        # Check if staff is active
        if not staff.is_active:
            return None
        
        # Verify password
        if not verify_password(password, staff.password_hash):
            return None
        
        # Update last login
        staff.last_login = datetime.utcnow()
        session.commit()
        
        # Generate JWT token
        token = generate_jwt_token(staff.id, staff.email, staff.role)
        
        return {
            'token': token,
            'staff': {
                'id': staff.id,
                'email': staff.email,
                'full_name': staff.full_name,
                'role': staff.role,
            },
        }
        
    finally:
        session.close()


def get_staff_from_token(token: str) -> Optional[dict]:
    """
    Get staff information from a JWT token.
    
    Args:
        token: JWT token string
        
    Returns:
        Staff information if token is valid, None otherwise
    """
    payload = verify_jwt_token(token)
    
    if not payload:
        return None
    
    session = get_session()
    
    try:
        staff = session.query(SysStaff).filter_by(id=payload['staff_id']).first()
        
        if not staff or not staff.is_active:
            return None
        
        return {
            'id': staff.id,
            'email': staff.email,
            'full_name': staff.full_name,
            'role': staff.role,
        }
        
    finally:
        session.close()
