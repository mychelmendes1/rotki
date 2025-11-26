"""
SQLAlchemy models for multi-tenant SaaS architecture.

This module defines the database models for staff (operators/managers) and clients (portfolios)
in the Rotki SaaS multi-tenant system using PostgreSQL.
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker

Base = declarative_base()


class SysStaff(Base):
    """
    Staff/Operators table for managing system administrators and operators.
    
    This table stores credentials and information about staff members who manage
    the multi-tenant SaaS platform.
    """
    __tablename__ = 'sys_staff'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)  # bcrypt hash
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default='operator')  # operator, admin, superadmin
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_login = Column(DateTime, nullable=True)
    
    def __repr__(self):
        return f"<SysStaff(id={self.id}, email='{self.email}', role='{self.role}')>"


class SysClient(Base):
    """
    Clients/Portfolios table for managing individual client accounts.
    
    This table stores information about clients and their portfolios in the multi-tenant
    system. Each client can have their own isolated data.
    """
    __tablename__ = 'sys_clients'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)  # bcrypt hash
    full_name = Column(String(255), nullable=False)
    company_name = Column(String(255), nullable=True)
    plan_type = Column(String(50), nullable=False, default='free')  # free, basic, premium
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_login = Column(DateTime, nullable=True)
    subscription_expires_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<SysClient(id={self.id}, email='{self.email}', plan='{self.plan_type}')>"


# Database connection configuration
DATABASE_URL = "postgresql://rotki_admin:rotki_dev_password@localhost:5432/rotki_saas"


def get_engine():
    """Create and return SQLAlchemy engine."""
    return create_engine(DATABASE_URL, echo=True)


def get_session() -> Session:
    """Create and return a new database session."""
    engine = get_engine()
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def init_db():
    """Initialize the database by creating all tables."""
    engine = get_engine()
    Base.metadata.create_all(engine)
    print("✅ Database tables created successfully!")


def drop_all_tables():
    """Drop all tables (use with caution!)."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    print("⚠️  All tables dropped!")
