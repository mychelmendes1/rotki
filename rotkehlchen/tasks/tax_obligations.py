"""
Tax Obligations Task Generator for Rotki Office Edition.

This module implements the automatic generation of tax obligations
for active clients according to Brazilian tax calendar.
"""
from datetime import datetime, timedelta
from typing import Any

from rotkehlchen.db.postgres.models import SysClient, SysTaxObligation, get_session


class TaxObligationGenerator:
    """
    Generates tax obligations automatically for active clients.
    
    Should be run on the 1st day of each month via cron job.
    """
    
    def __init__(self):
        """Initialize the generator."""
        self.session = get_session()
    
    def _get_last_business_day(self, year: int, month: int) -> datetime:
        """
        Get the last business day of a given month.
        
        Args:
            year: Year
            month: Month (1-12)
        
        Returns:
            Datetime of last business day
        """
        # Get last day of month
        if month == 12:
            next_month = datetime(year + 1, 1, 1)
        else:
            next_month = datetime(year, month + 1, 1)
        
        last_day = next_month - timedelta(days=1)
        
        # If weekend, go back to Friday
        while last_day.weekday() >= 5:  # 5=Saturday, 6=Sunday
            last_day -= timedelta(days=1)
        
        return last_day
    
    def generate_monthly_obligations(self, year: int, month: int) -> dict[str, Any]:
        """
        Generate tax obligations for all active clients for a given month.
        
        This should be called on the 1st day of each month.
        
        Args:
            year: Year
            month: Month (1-12)
        
        Returns:
            Dictionary with generation statistics
        """
        stats = {
            'total_clients': 0,
            'obligations_created': 0,
            'errors': [],
        }
        
        try:
            # Get all active clients
            active_clients = self.session.query(SysClient).filter_by(
                status='ACTIVE'
            ).all()
            
            stats['total_clients'] = len(active_clients)
            
            for client in active_clients:
                try:
                    # Generate IN1888 obligation (monthly crypto report)
                    # Due: Last business day of current month (for previous month)
                    in1888_due = self._get_last_business_day(year, month)
                    
                    # Check if obligation already exists
                    existing_in1888 = self.session.query(SysTaxObligation).filter_by(
                        client_id=client.id,
                        type='IN1888',
                        ref_month=month - 1 if month > 1 else 12,
                        ref_year=year if month > 1 else year - 1,
                    ).first()
                    
                    if not existing_in1888:
                        in1888 = SysTaxObligation(
                            client_id=client.id,
                            type='IN1888',
                            ref_month=month - 1 if month > 1 else 12,
                            ref_year=year if month > 1 else year - 1,
                            due_date=in1888_due,
                            status='OPEN',
                            risk_level='NONE',
                        )
                        self.session.add(in1888)
                        stats['obligations_created'] += 1
                    
                    # Generate GCAP obligation (capital gains report)
                    # Due: Last business day of next month (for current month)
                    if month == 12:
                        gcap_due = self._get_last_business_day(year + 1, 1)
                    else:
                        gcap_due = self._get_last_business_day(year, month + 1)
                    
                    existing_gcap = self.session.query(SysTaxObligation).filter_by(
                        client_id=client.id,
                        type='GCAP_MENSAL',
                        ref_month=month,
                        ref_year=year,
                    ).first()
                    
                    if not existing_gcap:
                        gcap = SysTaxObligation(
                            client_id=client.id,
                            type='GCAP_MENSAL',
                            ref_month=month,
                            ref_year=year,
                            due_date=gcap_due,
                            status='OPEN',
                            risk_level='NONE',
                        )
                        self.session.add(gcap)
                        stats['obligations_created'] += 1
                    
                except Exception as e:
                    stats['errors'].append({
                        'client_id': client.id,
                        'client_name': client.name,
                        'error': str(e),
                    })
            
            # Commit all changes
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            stats['errors'].append({
                'error': f'Global error: {e!s}',
            })
        
        return stats
    
    def check_overdue_obligations(self) -> dict[str, Any]:
        """
        Check for overdue obligations and update their status.
        
        Should be run daily.
        
        Returns:
            Dictionary with check statistics
        """
        stats = {
            'total_checked': 0,
            'marked_late': 0,
            'marked_at_risk': 0,
        }
        
        try:
            today = datetime.now()
            
            # Get all open obligations
            open_obligations = self.session.query(SysTaxObligation).filter_by(
                status='OPEN'
            ).all()
            
            stats['total_checked'] = len(open_obligations)
            
            for obligation in open_obligations:
                # Check if overdue
                if obligation.due_date < today:
                    obligation.status = 'LATE'
                    obligation.risk_level = 'FINE_RISK'
                    stats['marked_late'] += 1
                    stats['marked_at_risk'] += 1
                
                # Check if approaching due date (within 3 days)
                elif (obligation.due_date - today).days <= 3:
                    if obligation.risk_level == 'NONE':
                        obligation.risk_level = 'WARNING'
            
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            stats['error'] = str(e)
        
        return stats
    
    def generate_annual_irpf_obligation(self, year: int) -> dict[str, Any]:
        """
        Generate annual IRPF obligations for all active clients.
        
        Should be called in January for the previous year.
        
        Args:
            year: Tax year (previous year)
        
        Returns:
            Dictionary with generation statistics
        """
        stats = {
            'total_clients': 0,
            'obligations_created': 0,
            'errors': [],
        }
        
        try:
            # IRPF due date is typically April 30th
            irpf_due = datetime(year + 1, 4, 30)
            
            # Get all active clients
            active_clients = self.session.query(SysClient).filter_by(
                status='ACTIVE'
            ).all()
            
            stats['total_clients'] = len(active_clients)
            
            for client in active_clients:
                try:
                    # Check if obligation already exists
                    existing = self.session.query(SysTaxObligation).filter_by(
                        client_id=client.id,
                        type='IRPF_ANUAL',
                        ref_year=year,
                    ).first()
                    
                    if not existing:
                        irpf = SysTaxObligation(
                            client_id=client.id,
                            type='IRPF_ANUAL',
                            ref_month=12,  # Full year
                            ref_year=year,
                            due_date=irpf_due,
                            status='OPEN',
                            risk_level='NONE',
                        )
                        self.session.add(irpf)
                        stats['obligations_created'] += 1
                
                except Exception as e:
                    stats['errors'].append({
                        'client_id': client.id,
                        'client_name': client.name,
                        'error': str(e),
                    })
            
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            stats['errors'].append({
                'error': f'Global error: {e!s}',
            })
        
        return stats
    
    def close(self):
        """Close database session."""
        if self.session:
            self.session.close()


def run_monthly_task():
    """
    Main function to be called by cron job on the 1st of each month.
    
    Usage in crontab:
    0 0 1 * * cd /path/to/rotki && python -m rotkehlchen.tasks.tax_obligations
    """
    now = datetime.now()
    year = now.year
    month = now.month
    
    print(f"Running monthly tax obligation generation for {year}-{month:02d}")
    
    generator = TaxObligationGenerator()
    
    try:
        # Generate monthly obligations
        stats = generator.generate_monthly_obligations(year, month)
        
        print(f"✅ Monthly obligations generated:")
        print(f"   - Active clients: {stats['total_clients']}")
        print(f"   - Obligations created: {stats['obligations_created']}")
        
        if stats['errors']:
            print(f"⚠️  Errors encountered: {len(stats['errors'])}")
            for error in stats['errors']:
                print(f"   - {error}")
        
        # If January, generate annual IRPF obligations
        if month == 1:
            print(f"\nGenerating annual IRPF obligations for {year - 1}")
            irpf_stats = generator.generate_annual_irpf_obligation(year - 1)
            
            print(f"✅ IRPF obligations generated:")
            print(f"   - Active clients: {irpf_stats['total_clients']}")
            print(f"   - Obligations created: {irpf_stats['obligations_created']}")
        
    finally:
        generator.close()


def run_daily_check():
    """
    Check for overdue obligations daily.
    
    Usage in crontab:
    0 8 * * * cd /path/to/rotki && python -m rotkehlchen.tasks.tax_obligations --daily
    """
    print("Running daily overdue check")
    
    generator = TaxObligationGenerator()
    
    try:
        stats = generator.check_overdue_obligations()
        
        print(f"✅ Daily check completed:")
        print(f"   - Obligations checked: {stats['total_checked']}")
        print(f"   - Marked as late: {stats['marked_late']}")
        print(f"   - Marked at risk: {stats['marked_at_risk']}")
        
    finally:
        generator.close()


if __name__ == '__main__':
    import sys
    
    if '--daily' in sys.argv:
        run_daily_check()
    else:
        run_monthly_task()
