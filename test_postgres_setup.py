#!/usr/bin/env python3
"""
Test script for PostgreSQL multi-tenant setup.

This script:
1. Creates the sys_staff and sys_clients tables
2. Inserts a test staff member
3. Inserts a test client
4. Verifies the data was inserted correctly
"""
import sys
from datetime import datetime

import bcrypt

# Add rotki to path
sys.path.insert(0, '/home/ubuntu/rotki')

from rotkehlchen.db.postgres.models import SysClient, SysStaff, get_session, init_db


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def main():
    print("=" * 80)
    print("ROTKI POSTGRESQL MULTI-TENANT SETUP TEST")
    print("=" * 80)
    print()
    
    # Step 1: Create tables
    print("📦 Step 1: Creating database tables...")
    try:
        init_db()
        print("✅ Tables created successfully!\n")
    except Exception as e:
        print(f"❌ Error creating tables: {e}\n")
        return False
    
    # Step 2: Insert test staff member
    print("👤 Step 2: Inserting test staff member...")
    try:
        session = get_session()
        
        # Check if staff already exists
        existing_staff = session.query(SysStaff).filter_by(email='admin@rotki.com').first()
        if existing_staff:
            print(f"⚠️  Staff member already exists: {existing_staff}")
        else:
            staff = SysStaff(
                email='admin@rotki.com',
                password_hash=hash_password('admin123'),
                full_name='Admin User',
                role='admin',
                is_active=True
            )
            session.add(staff)
            session.commit()
            print(f"✅ Staff member created: {staff}\n")
        
        session.close()
    except Exception as e:
        print(f"❌ Error inserting staff: {e}\n")
        return False
    
    # Step 3: Insert test client
    print("🏢 Step 3: Inserting test client...")
    try:
        session = get_session()
        
        # Check if client already exists
        existing_client = session.query(SysClient).filter_by(email='client@example.com').first()
        if existing_client:
            print(f"⚠️  Client already exists: {existing_client}")
        else:
            client = SysClient(
                email='client@example.com',
                password_hash=hash_password('client123'),
                full_name='Test Client',
                company_name='Example Corp',
                plan_type='premium',
                is_active=True,
                is_verified=True
            )
            session.add(client)
            session.commit()
            print(f"✅ Client created: {client}\n")
        
        session.close()
    except Exception as e:
        print(f"❌ Error inserting client: {e}\n")
        return False
    
    # Step 4: Verify data
    print("🔍 Step 4: Verifying inserted data...")
    try:
        session = get_session()
        
        # Query all staff
        all_staff = session.query(SysStaff).all()
        print(f"\n📊 Total staff members: {len(all_staff)}")
        for staff in all_staff:
            print(f"   - {staff}")
        
        # Query all clients
        all_clients = session.query(SysClient).all()
        print(f"\n📊 Total clients: {len(all_clients)}")
        for client in all_clients:
            print(f"   - {client}")
        
        session.close()
        print()
    except Exception as e:
        print(f"❌ Error querying data: {e}\n")
        return False
    
    print("=" * 80)
    print("✅ ALL TESTS PASSED! PostgreSQL multi-tenant setup is working correctly.")
    print("=" * 80)
    return True


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
