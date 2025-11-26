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
    Substitui o conceito de "User Account" do Rotki original.
    """
    __tablename__ = 'sys_clients'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    cpf_cnpj = Column(String(20), nullable=True)
    assigned_operator_id = Column(Integer, nullable=True)  # FK to sys_staff
    status = Column(String(20), default='ACTIVE', nullable=False)  # ACTIVE, ARCHIVED, DELINQUENT
    tax_regime = Column(String(20), default='PF_GERAL', nullable=False)  # Pessoa Física Geral
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<SysClient(id={self.id}, name='{self.name}', status='{self.status}')>"


class SysTaxObligation(Base):
    """
    Tax obligations table for managing monthly tasks.
    Alimenta os gráficos de "Tarefas do Mês" e "Atrasos".
    """
    __tablename__ = 'sys_tax_obligations'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(Integer, nullable=False)  # FK to sys_clients
    type = Column(String(50), nullable=False)  # 'GCAP_MENSAL', 'IN1888', 'IRPF_ANUAL'
    ref_month = Column(Integer, nullable=False)  # Mês de referência
    ref_year = Column(Integer, nullable=False)
    due_date = Column(DateTime, nullable=False)  # Data limite para entrega
    status = Column(String(20), default='OPEN', nullable=False)  # OPEN, DONE, LATE
    risk_level = Column(String(20), default='NONE', nullable=False)  # NONE, FINE_RISK
    completed_at = Column(DateTime, nullable=True)
    completed_by = Column(Integer, nullable=True)  # FK to sys_staff
    
    def __repr__(self):
        return f"<SysTaxObligation(id={self.id}, client_id={self.client_id}, type='{self.type}', status='{self.status}')>"


class BrTaxMetadata(Base):
    """
    Brazilian tax metadata for mapping assets to Receita Federal codes.
    Mapeia ativos para códigos da Receita (BTC = 01).
    """
    __tablename__ = 'br_tax_metadata'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_symbol = Column(String(20), unique=True, nullable=False, index=True)  # BTC, ETH, etc
    receita_code = Column(String(10), nullable=False)  # "01", "02", etc
    asset_name = Column(String(100), nullable=True)
    
    def __repr__(self):
        return f"<BrTaxMetadata(asset='{self.asset_symbol}', code='{self.receita_code}')>"


class BrTaxSnapshot(Base):
    """
    Historical snapshots of average cost (custo médio) for each asset per client.
    Histórico de custo médio calculado para cada ativo de cada cliente.
    """
    __tablename__ = 'br_tax_snapshots'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(Integer, nullable=False)  # FK to sys_clients
    asset_symbol = Column(String(20), nullable=False, index=True)
    snapshot_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    quantity = Column(String(50), nullable=False)  # Decimal as string to avoid precision issues
    average_cost_brl = Column(String(50), nullable=False)  # Custo médio em BRL
    total_cost_brl = Column(String(50), nullable=False)  # Custo total em BRL
    
    def __repr__(self):
        return f"<BrTaxSnapshot(client={self.client_id}, asset='{self.asset_symbol}', avg_cost={self.average_cost_brl})>"


class BrMonthlyReport(Base):
    """
    Monthly tax reports with profit/loss and tax due calculations.
    O resultado final do mês (Lucro, Prejuízo, Imposto Devido).
    """
    __tablename__ = 'br_monthly_reports'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(Integer, nullable=False)  # FK to sys_clients
    ref_month = Column(Integer, nullable=False)
    ref_year = Column(Integer, nullable=False)
    total_sales_brl = Column(String(50), default='0', nullable=False)  # Total de vendas
    total_cost_brl = Column(String(50), default='0', nullable=False)  # Custo total
    gross_profit_brl = Column(String(50), default='0', nullable=False)  # Lucro bruto
    tax_due_brl = Column(String(50), default='0', nullable=False)  # Imposto devido (15% ou 20%)
    is_exempt = Column(Boolean, default=False, nullable=False)  # Isenção 35k
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<BrMonthlyReport(client={self.client_id}, period={self.ref_month}/{self.ref_year}, profit={self.gross_profit_brl})>"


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
