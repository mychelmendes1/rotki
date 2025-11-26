"""
Brazilian Tax Engine - Weighted Average Cost Method (Custo Médio Ponderado Móvel).

This module implements the Brazilian tax calculation rules for cryptocurrency transactions:
1. Weighted Average Cost Method (required by RFB)
2. Crypto-to-crypto swaps are taxable events
3. 35k BRL monthly exemption for sales
4. Progressive tax rates (15% up to 5M, 20% above)

Reference: IN RFB 1888/2019, Lei 8.981/1995
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

# Note: This module is designed to be standalone and doesn't depend on
# other Rotki modules for maximum flexibility


class BrazilianTaxEngine:
    """
    Brazilian cryptocurrency tax calculation engine.
    
    Implements Custo Médio Ponderado Móvel (Weighted Average Cost Method)
    as required by Receita Federal do Brasil.
    """
    
    def __init__(self):
        """Initialize the Brazilian tax engine."""
        self.asset_positions: dict[str, dict[str, Any]] = {}
        # asset_symbol -> {
        #     'quantity': Decimal,
        #     'total_cost_brl': Decimal,
        #     'average_cost_brl': Decimal
        # }
        
        self.monthly_sales: dict[tuple[int, int], Decimal] = {}
        # (year, month) -> total_sales_brl
        
        self.transactions: list[dict[str, Any]] = []
        # List of all processed transactions
    
    def _to_decimal(self, value: Decimal | str | float) -> Decimal:
        """Convert various numeric types to Decimal for precision."""
        if isinstance(value, Decimal):
            return value
        return Decimal(str(value))
    
    def process_buy(
        self,
        asset_symbol: str,
        quantity: Decimal | str | float,
        price_brl: Decimal | str | float,
        timestamp: int,
    ) -> dict[str, Any]:
        """
        Process a buy transaction (acquisition).
        
        Updates the weighted average cost for the asset.
        
        Args:
            asset_symbol: Symbol of the asset (e.g., 'BTC', 'ETH')
            quantity: Amount purchased
            price_brl: Price per unit in BRL
            timestamp: Unix timestamp of the transaction
        
        Returns:
            Transaction record with updated average cost
        """
        qty = self._to_decimal(quantity)
        price = self._to_decimal(price_brl)
        total_cost = qty * price
        
        # Get current position or initialize
        if asset_symbol not in self.asset_positions:
            self.asset_positions[asset_symbol] = {
                'quantity': Decimal('0'),
                'total_cost_brl': Decimal('0'),
                'average_cost_brl': Decimal('0'),
            }
        
        position = self.asset_positions[asset_symbol]
        
        # Calculate new weighted average
        old_qty = position['quantity']
        old_total_cost = position['total_cost_brl']
        
        new_qty = old_qty + qty
        new_total_cost = old_total_cost + total_cost
        new_avg_cost = new_total_cost / new_qty if new_qty > 0 else Decimal('0')
        
        # Update position
        position['quantity'] = new_qty
        position['total_cost_brl'] = new_total_cost
        position['average_cost_brl'] = new_avg_cost
        
        transaction = {
            'type': 'BUY',
            'asset': asset_symbol,
            'quantity': qty,
            'price_brl': price,
            'total_cost_brl': total_cost,
            'timestamp': timestamp,
            'new_quantity': new_qty,
            'new_average_cost_brl': new_avg_cost,
        }
        
        self.transactions.append(transaction)
        
        return transaction
    
    def process_sell(
        self,
        asset_symbol: str,
        quantity: Decimal | str | float,
        price_brl: Decimal | str | float,
        timestamp: int,
        year: int,
        month: int,
    ) -> dict[str, Any]:
        """
        Process a sell transaction (disposal).
        
        Calculates profit/loss using weighted average cost and applies
        Brazilian tax rules including 35k exemption.
        
        Args:
            asset_symbol: Symbol of the asset
            quantity: Amount sold
            price_brl: Sale price per unit in BRL
            timestamp: Unix timestamp
            year: Year of transaction
            month: Month of transaction (1-12)
        
        Returns:
            Transaction record with profit/loss and tax calculation
        """
        qty = self._to_decimal(quantity)
        price = self._to_decimal(price_brl)
        total_sale_brl = qty * price
        
        # Check if we have position
        if asset_symbol not in self.asset_positions:
            raise ValueError(f'No position found for {asset_symbol}. Cannot sell.')
        
        position = self.asset_positions[asset_symbol]
        
        if position['quantity'] < qty:
            raise ValueError(
                f'Insufficient quantity for {asset_symbol}. '
                f'Available: {position["quantity"]}, Requested: {qty}'
            )
        
        # Calculate cost basis using average cost
        avg_cost = position['average_cost_brl']
        cost_basis = qty * avg_cost
        
        # Calculate profit/loss
        profit_loss_brl = total_sale_brl - cost_basis
        
        # Update position
        position['quantity'] -= qty
        position['total_cost_brl'] -= cost_basis
        
        # Update monthly sales for 35k exemption check
        period_key = (year, month)
        if period_key not in self.monthly_sales:
            self.monthly_sales[period_key] = Decimal('0')
        self.monthly_sales[period_key] += total_sale_brl
        
        # Check 35k exemption
        total_monthly_sales = self.monthly_sales[period_key]
        is_exempt = total_monthly_sales <= Decimal('35000')
        
        # Calculate tax (15% up to 5M, 20% above)
        if is_exempt or profit_loss_brl <= 0:
            tax_due_brl = Decimal('0')
            tax_rate = Decimal('0')
        else:
            if profit_loss_brl <= Decimal('5000000'):
                tax_rate = Decimal('0.15')
            else:
                tax_rate = Decimal('0.20')
            tax_due_brl = profit_loss_brl * tax_rate
        
        transaction = {
            'type': 'SELL',
            'asset': asset_symbol,
            'quantity': qty,
            'price_brl': price,
            'total_sale_brl': total_sale_brl,
            'average_cost_brl': avg_cost,
            'cost_basis_brl': cost_basis,
            'profit_loss_brl': profit_loss_brl,
            'timestamp': timestamp,
            'year': year,
            'month': month,
            'monthly_sales_total': total_monthly_sales,
            'is_exempt': is_exempt,
            'tax_rate': tax_rate,
            'tax_due_brl': tax_due_brl,
            'remaining_quantity': position['quantity'],
        }
        
        self.transactions.append(transaction)
        
        return transaction
    
    def process_swap(
        self,
        from_asset: str,
        from_quantity: Decimal | str | float,
        to_asset: str,
        to_quantity: Decimal | str | float,
        brl_value_at_swap: Decimal | str | float,
        timestamp: int,
        year: int,
        month: int,
    ) -> dict[str, Any]:
        """
        Process a crypto-to-crypto swap (permuta).
        
        According to Brazilian tax law, swaps are taxable events.
        The system converts the FROM asset value to BRL and treats it as a sale,
        then treats the TO asset as a purchase.
        
        Args:
            from_asset: Asset being sold
            from_quantity: Amount being sold
            to_asset: Asset being acquired
            to_quantity: Amount being acquired
            brl_value_at_swap: BRL value of the FROM asset at swap time
            timestamp: Unix timestamp
            year: Year of transaction
            month: Month of transaction
        
        Returns:
            Transaction record with both sell and buy components
        """
        from_qty = self._to_decimal(from_quantity)
        to_qty = self._to_decimal(to_quantity)
        brl_value = self._to_decimal(brl_value_at_swap)
        
        # Calculate price per unit in BRL
        from_price_brl = brl_value / from_qty
        to_price_brl = brl_value / to_qty
        
        # Process as SELL of from_asset
        sell_tx = self.process_sell(
            asset_symbol=from_asset,
            quantity=from_qty,
            price_brl=from_price_brl,
            timestamp=timestamp,
            year=year,
            month=month,
        )
        
        # Process as BUY of to_asset
        buy_tx = self.process_buy(
            asset_symbol=to_asset,
            quantity=to_qty,
            price_brl=to_price_brl,
            timestamp=timestamp,
        )
        
        swap_transaction = {
            'type': 'SWAP',
            'from_asset': from_asset,
            'from_quantity': from_qty,
            'to_asset': to_asset,
            'to_quantity': to_qty,
            'brl_value_at_swap': brl_value,
            'timestamp': timestamp,
            'year': year,
            'month': month,
            'sell_component': sell_tx,
            'buy_component': buy_tx,
        }
        
        self.transactions.append(swap_transaction)
        
        return swap_transaction
    
    def get_position(self, asset_symbol: str) -> dict[str, Any] | None:
        """Get current position for an asset."""
        return self.asset_positions.get(asset_symbol)
    
    def get_all_positions(self) -> dict[str, dict[str, Any]]:
        """Get all current positions."""
        return self.asset_positions.copy()
    
    def get_monthly_report(self, year: int, month: int) -> dict[str, Any]:
        """
        Generate monthly tax report for a specific period.
        
        Args:
            year: Year
            month: Month (1-12)
        
        Returns:
            Monthly report with sales, costs, profits, and tax due
        """
        period_key = (year, month)
        
        # Filter transactions for this period
        period_transactions = [
            tx for tx in self.transactions
            if tx.get('year') == year and tx.get('month') == month
            and tx['type'] in ['SELL', 'SWAP']
        ]
        
        total_sales_brl = Decimal('0')
        total_cost_brl = Decimal('0')
        total_profit_brl = Decimal('0')
        total_tax_due_brl = Decimal('0')
        
        for tx in period_transactions:
            if tx['type'] == 'SELL':
                total_sales_brl += tx['total_sale_brl']
                total_cost_brl += tx['cost_basis_brl']
                total_profit_brl += tx['profit_loss_brl']
                total_tax_due_brl += tx['tax_due_brl']
            elif tx['type'] == 'SWAP':
                sell_component = tx['sell_component']
                total_sales_brl += sell_component['total_sale_brl']
                total_cost_brl += sell_component['cost_basis_brl']
                total_profit_brl += sell_component['profit_loss_brl']
                total_tax_due_brl += sell_component['tax_due_brl']
        
        monthly_sales_total = self.monthly_sales.get(period_key, Decimal('0'))
        is_exempt = monthly_sales_total <= Decimal('35000')
        
        return {
            'year': year,
            'month': month,
            'total_sales_brl': str(total_sales_brl.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'total_cost_brl': str(total_cost_brl.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'gross_profit_brl': str(total_profit_brl.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'tax_due_brl': str(total_tax_due_brl.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'is_exempt': is_exempt,
            'transaction_count': len(period_transactions),
        }
    
    def get_annual_report(self, year: int) -> dict[str, Any]:
        """
        Generate annual tax report (for IRPF).
        
        Args:
            year: Year
        
        Returns:
            Annual report with all positions and transactions
        """
        monthly_reports = []
        
        for month in range(1, 13):
            report = self.get_monthly_report(year, month)
            if report['transaction_count'] > 0:
                monthly_reports.append(report)
        
        # Calculate annual totals
        annual_sales = sum(
            Decimal(report['total_sales_brl']) for report in monthly_reports
        )
        annual_profit = sum(
            Decimal(report['gross_profit_brl']) for report in monthly_reports
        )
        annual_tax = sum(
            Decimal(report['tax_due_brl']) for report in monthly_reports
        )
        
        return {
            'year': year,
            'monthly_reports': monthly_reports,
            'annual_total_sales_brl': str(annual_sales.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'annual_gross_profit_brl': str(annual_profit.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'annual_tax_due_brl': str(annual_tax.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'positions': {
                asset: {
                    'quantity': str(pos['quantity']),
                    'average_cost_brl': str(pos['average_cost_brl'].quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
                    'total_cost_brl': str(pos['total_cost_brl'].quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
                }
                for asset, pos in self.asset_positions.items()
                if pos['quantity'] > 0
            },
        }

    def get_cost_basis(self) -> dict[str, dict[str, Any]]:
        """
        Get current cost basis (custo médio ponderado) for all assets.
        
        Returns:
            Dictionary mapping asset symbols to their cost basis info
        """
        result = {}
        for asset, pos in self.asset_positions.items():
            if pos['quantity'] > 0:
                result[asset] = {
                    'quantity': float(pos['quantity']),
                    'average_cost': float(pos['average_cost_brl']),
                    'total_cost': float(pos['total_cost_brl']),
                }
        return result
    
    def generate_monthly_reports(self) -> list[dict[str, Any]]:
        """
        Generate monthly reports for all periods with transactions.
        
        Returns:
            List of monthly reports
        """
        reports = []
        periods = set()
        
        # Collect all periods that have transactions
        for tx in self.transactions:
            if tx['type'] in ['SELL', 'SWAP'] and 'year' in tx and 'month' in tx:
                periods.add((tx['year'], tx['month']))
        
        # Generate report for each period
        for year, month in sorted(periods):
            report = self.get_monthly_report(year, month)
            reports.append(report)
        
        return reports
    
    def generate_annual_reports(self) -> list[dict[str, Any]]:
        """
        Generate annual reports for all years with transactions.
        
        Returns:
            List of annual reports
        """
        reports = []
        years = set()
        
        # Collect all years that have transactions
        for tx in self.transactions:
            if 'year' in tx:
                years.add(tx['year'])
        
        # Generate report for each year
        for year in sorted(years):
            report = self.get_annual_report(year)
            reports.append(report)
        
        return reports
