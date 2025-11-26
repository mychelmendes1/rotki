#!/usr/bin/env python3
"""
Test script for complete PostgreSQL setup with all Brazilian tax tables.

This script:
1. Creates all tables (sys_staff, sys_clients, sys_tax_obligations, br_*)
2. Inserts test data
3. Verifies the complete database structure
"""
import sys
from datetime import datetime, timedelta

import bcrypt

# Add rotki to path
sys.path.insert(0, '/home/ubuntu/rotki')

from rotkehlchen.db.postgres.models import (
    BrMonthlyReport,
    BrTaxMetadata,
    BrTaxSnapshot,
    SysClient,
    SysStaff,
    SysTaxObligation,
    get_session,
    init_db,
)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def main():
    print("=" * 80)
    print("ROTKI OFFICE EDITION - COMPLETE DATABASE SETUP TEST")
    print("=" * 80)
    print()
    
    # Step 1: Create all tables
    print("📦 Step 1: Creating all database tables...")
    try:
        init_db()
        print("✅ All tables created successfully!\n")
    except Exception as e:
        print(f"❌ Error creating tables: {e}\n")
        return False
    
    session = get_session()
    
    try:
        # Step 2: Insert test staff
        print("👤 Step 2: Inserting test staff members...")
        
        # Check if staff already exists
        existing_staff = session.query(SysStaff).filter_by(email='gestor@rotki.com').first()
        if not existing_staff:
            staff_manager = SysStaff(
                email='gestor@rotki.com',
                password_hash=hash_password('gestor123'),
                full_name='João Gestor',
                role='admin',
                is_active=True
            )
            session.add(staff_manager)
            session.commit()
            print(f"✅ Manager created: {staff_manager}")
        else:
            staff_manager = existing_staff
            print(f"⚠️  Manager already exists: {staff_manager}")
        
        existing_operator = session.query(SysStaff).filter_by(email='operador@rotki.com').first()
        if not existing_operator:
            staff_operator = SysStaff(
                email='operador@rotki.com',
                password_hash=hash_password('operador123'),
                full_name='Maria Operadora',
                role='operator',
                is_active=True
            )
            session.add(staff_operator)
            session.commit()
            print(f"✅ Operator created: {staff_operator}\n")
        else:
            staff_operator = existing_operator
            print(f"⚠️  Operator already exists: {staff_operator}\n")
        
        # Step 3: Insert test clients
        print("🏢 Step 3: Inserting test clients...")
        
        existing_client = session.query(SysClient).filter_by(cpf_cnpj='123.456.789-00').first()
        if not existing_client:
            client = SysClient(
                name='Ana Investidora',
                cpf_cnpj='123.456.789-00',
                assigned_operator_id=staff_operator.id,
                status='ACTIVE',
                tax_regime='PF_GERAL'
            )
            session.add(client)
            session.commit()
            print(f"✅ Client created: {client}\n")
        else:
            client = existing_client
            print(f"⚠️  Client already exists: {client}\n")
        
        # Step 4: Insert tax metadata
        print("📋 Step 4: Inserting Brazilian tax metadata...")
        
        tax_codes = [
            ('BTC', '01', 'Bitcoin'),
            ('ETH', '02', 'Ethereum'),
            ('USDT', '03', 'Tether'),
            ('BNB', '04', 'Binance Coin'),
        ]
        
        for symbol, code, name in tax_codes:
            existing = session.query(BrTaxMetadata).filter_by(asset_symbol=symbol).first()
            if not existing:
                metadata = BrTaxMetadata(
                    asset_symbol=symbol,
                    receita_code=code,
                    asset_name=name
                )
                session.add(metadata)
        
        session.commit()
        print(f"✅ Tax metadata inserted for {len(tax_codes)} assets\n")
        
        # Step 5: Insert tax obligation
        print("📅 Step 5: Creating test tax obligation...")
        
        next_month = datetime.now() + timedelta(days=30)
        
        existing_obligation = session.query(SysTaxObligation).filter_by(
            client_id=client.id,
            type='GCAP_MENSAL',
            ref_month=datetime.now().month
        ).first()
        
        if not existing_obligation:
            obligation = SysTaxObligation(
                client_id=client.id,
                type='GCAP_MENSAL',
                ref_month=datetime.now().month,
                ref_year=datetime.now().year,
                due_date=next_month,
                status='OPEN',
                risk_level='NONE'
            )
            session.add(obligation)
            session.commit()
            print(f"✅ Tax obligation created: {obligation}\n")
        else:
            print(f"⚠️  Tax obligation already exists: {existing_obligation}\n")
        
        # Step 6: Insert tax snapshot
        print("📊 Step 6: Creating test tax snapshot...")
        
        snapshot = BrTaxSnapshot(
            client_id=client.id,
            asset_symbol='BTC',
            quantity='0.5',
            average_cost_brl='150000.00',
            total_cost_brl='75000.00'
        )
        session.add(snapshot)
        session.commit()
        print(f"✅ Tax snapshot created: {snapshot}\n")
        
        # Step 7: Insert monthly report
        print("📈 Step 7: Creating test monthly report...")
        
        existing_report = session.query(BrMonthlyReport).filter_by(
            client_id=client.id,
            ref_month=datetime.now().month,
            ref_year=datetime.now().year
        ).first()
        
        if not existing_report:
            report = BrMonthlyReport(
                client_id=client.id,
                ref_month=datetime.now().month,
                ref_year=datetime.now().year,
                total_sales_brl='100000.00',
                total_cost_brl='75000.00',
                gross_profit_brl='25000.00',
                tax_due_brl='3750.00',  # 15% of profit
                is_exempt=False
            )
            session.add(report)
            session.commit()
            print(f"✅ Monthly report created: {report}\n")
        else:
            print(f"⚠️  Monthly report already exists: {existing_report}\n")
        
        # Step 8: Verify all data
        print("🔍 Step 8: Verifying complete database structure...")
        
        staff_count = session.query(SysStaff).count()
        client_count = session.query(SysClient).count()
        obligation_count = session.query(SysTaxObligation).count()
        metadata_count = session.query(BrTaxMetadata).count()
        snapshot_count = session.query(BrTaxSnapshot).count()
        report_count = session.query(BrMonthlyReport).count()
        
        print(f"\n📊 Database Statistics:")
        print(f"   - Staff members: {staff_count}")
        print(f"   - Clients: {client_count}")
        print(f"   - Tax obligations: {obligation_count}")
        print(f"   - Tax metadata entries: {metadata_count}")
        print(f"   - Tax snapshots: {snapshot_count}")
        print(f"   - Monthly reports: {report_count}")
        print()
        
    except Exception as e:
        print(f"❌ Error during data insertion: {e}\n")
        session.rollback()
        return False
    finally:
        session.close()
    
    print("=" * 80)
    print("✅ COMPLETE DATABASE SETUP SUCCESSFUL!")
    print("=" * 80)
    print("\nRotki Office Edition database is ready for Sprint 2 development.")
    return True


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
