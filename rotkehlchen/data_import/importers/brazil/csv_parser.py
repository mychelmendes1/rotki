"""
CSV parsers for Brazilian cryptocurrency exchanges.

Supports:
- Mercado Bitcoin
- Binance (BRL pairs)
"""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any


class BrazilianExchangeParser:
    """Base class for Brazilian exchange CSV parsers."""
    
    def __init__(self):
        """Initialize parser."""
        self.transactions: list[dict[str, Any]] = []
    
    def parse_file(self, filepath: str | Path) -> list[dict[str, Any]]:
        """
        Parse CSV file and return list of transactions.
        
        Args:
            filepath: Path to CSV file
        
        Returns:
            List of transaction dictionaries
        """
        raise NotImplementedError("Subclasses must implement parse_file")
    
    def _parse_datetime(self, date_str: str, fmt: str = '%Y-%m-%d %H:%M:%S') -> datetime:
        """Parse datetime string."""
        return datetime.strptime(date_str, fmt)
    
    def _parse_decimal(self, value_str: str) -> Decimal:
        """Parse decimal value, handling both Brazilian and international formats."""
        # Check if value uses comma as decimal separator (Brazilian format)
        if ',' in value_str and '.' in value_str:
            # Format: 1.000,00 (Brazilian)
            cleaned = value_str.replace('.', '').replace(',', '.')
        elif ',' in value_str:
            # Format: 1000,00 (Brazilian)
            cleaned = value_str.replace(',', '.')
        else:
            # Format: 1000.00 (International)
            cleaned = value_str
        return Decimal(cleaned)


class MercadoBitcoinParser(BrazilianExchangeParser):
    """
    Parser for Mercado Bitcoin CSV exports.
    
    Expected CSV format:
    Data,Tipo,Moeda,Quantidade,Preço Unitário (BRL),Total (BRL),Taxa (BRL)
    2025-01-15 10:30:00,Compra,BTC,0.01,150000.00,1500.00,7.50
    """
    
    def parse_file(self, filepath: str | Path) -> list[dict[str, Any]]:
        """
        Parse Mercado Bitcoin CSV file.
        
        Returns:
            List of transactions with fields:
            - type: 'BUY' or 'SELL'
            - asset: Asset symbol (e.g., 'BTC')
            - quantity: Amount traded
            - price_brl: Price per unit in BRL
            - total_brl: Total value in BRL
            - fee_brl: Trading fee in BRL
            - timestamp: Unix timestamp
            - datetime: Datetime object
            - exchange: 'mercado_bitcoin'
        """
        self.transactions = []
        
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                # Parse fields
                date_str = row['Data']
                tipo = row['Tipo'].lower()
                moeda = row['Moeda'].upper()
                quantidade = self._parse_decimal(row['Quantidade'])
                preco_unitario = self._parse_decimal(row['Preço Unitário (BRL)'])
                total = self._parse_decimal(row['Total (BRL)'])
                taxa = self._parse_decimal(row['Taxa (BRL)'])
                
                # Parse datetime
                dt = self._parse_datetime(date_str)
                
                # Determine transaction type
                if tipo in ['compra', 'buy']:
                    tx_type = 'BUY'
                elif tipo in ['venda', 'sell']:
                    tx_type = 'SELL'
                else:
                    continue  # Skip unknown types
                
                transaction = {
                    'type': tx_type,
                    'asset': moeda,
                    'quantity': quantidade,
                    'price_brl': preco_unitario,
                    'total_brl': total,
                    'fee_brl': taxa,
                    'timestamp': int(dt.timestamp()),
                    'datetime': dt,
                    'exchange': 'mercado_bitcoin',
                    'raw_data': row,
                }
                
                self.transactions.append(transaction)
        
        return self.transactions


class BinanceParser(BrazilianExchangeParser):
    """
    Parser for Binance CSV exports (BRL pairs).
    
    Expected CSV format:
    Date(UTC),Pair,Type,Order Price,Order Amount,AvgTrading Price,Filled,Total,status
    2025-01-15 10:30:00,BTCBRL,BUY,150000.00,0.01,150000.00,0.01,1500.00,Filled
    """
    
    def parse_file(self, filepath: str | Path) -> list[dict[str, Any]]:
        """
        Parse Binance CSV file.
        
        Returns:
            List of transactions with standardized fields
        """
        self.transactions = []
        
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                # Skip if not filled
                if row.get('status', '').lower() != 'filled':
                    continue
                
                # Parse fields
                date_str = row['Date(UTC)']
                pair = row['Pair'].upper()
                tx_type = row['Type'].upper()
                avg_price = Decimal(row['AvgTrading Price'])
                filled = Decimal(row['Filled'])
                total = Decimal(row['Total'])
                
                # Extract asset from pair (e.g., BTCBRL -> BTC)
                if pair.endswith('BRL'):
                    asset = pair[:-3]
                else:
                    continue  # Skip non-BRL pairs
                
                # Parse datetime
                dt = self._parse_datetime(date_str)
                
                transaction = {
                    'type': tx_type,
                    'asset': asset,
                    'quantity': filled,
                    'price_brl': avg_price,
                    'total_brl': total,
                    'fee_brl': Decimal('0'),  # Binance CSV doesn't include fees separately
                    'timestamp': int(dt.timestamp()),
                    'datetime': dt,
                    'exchange': 'binance',
                    'pair': pair,
                    'raw_data': row,
                }
                
                self.transactions.append(transaction)
        
        return self.transactions


def parse_exchange_csv(filepath: str | Path, exchange: str = 'auto') -> list[dict[str, Any]]:
    """
    Parse exchange CSV file with automatic exchange detection.
    
    Args:
        filepath: Path to CSV file
        exchange: Exchange name ('mercado_bitcoin', 'binance', or 'auto')
    
    Returns:
        List of parsed transactions
    
    Raises:
        ValueError: If exchange type cannot be determined
    """
    filepath = Path(filepath)
    
    if not filepath.exists():
        raise FileNotFoundError(f"File not found: {filepath}")
    
    # Auto-detect exchange if needed
    if exchange == 'auto':
        with open(filepath, 'r', encoding='utf-8') as f:
            first_line = f.readline().strip()
            
            if 'Mercado Bitcoin' in first_line or 'Moeda' in first_line:
                exchange = 'mercado_bitcoin'
            elif 'Pair' in first_line and 'Date(UTC)' in first_line:
                exchange = 'binance'
            else:
                raise ValueError(
                    "Cannot auto-detect exchange type. "
                    "Please specify exchange parameter."
                )
    
    # Parse based on exchange
    if exchange == 'mercado_bitcoin':
        parser = MercadoBitcoinParser()
    elif exchange == 'binance':
        parser = BinanceParser()
    else:
        raise ValueError(f"Unsupported exchange: {exchange}")
    
    return parser.parse_file(filepath)


def process_transactions_with_tax_engine(
    transactions: list[dict[str, Any]],
    tax_engine: Any,
) -> dict[str, Any]:
    """
    Process parsed transactions through the Brazilian tax engine.
    
    Args:
        transactions: List of parsed transactions
        tax_engine: Instance of BrazilianTaxEngine
    
    Returns:
        Dictionary with processing results and tax calculations
    """
    results = {
        'processed_count': 0,
        'buy_count': 0,
        'sell_count': 0,
        'errors': [],
    }
    
    # Sort transactions by timestamp
    sorted_txs = sorted(transactions, key=lambda x: x['timestamp'])
    
    for tx in sorted_txs:
        try:
            dt = tx['datetime']
            year = dt.year
            month = dt.month
            
            if tx['type'] == 'BUY':
                tax_engine.process_buy(
                    asset_symbol=tx['asset'],
                    quantity=tx['quantity'],
                    price_brl=tx['price_brl'],
                    timestamp=tx['timestamp'],
                )
                results['buy_count'] += 1
                
            elif tx['type'] == 'SELL':
                tax_engine.process_sell(
                    asset_symbol=tx['asset'],
                    quantity=tx['quantity'],
                    price_brl=tx['price_brl'],
                    timestamp=tx['timestamp'],
                    year=year,
                    month=month,
                )
                results['sell_count'] += 1
            
            results['processed_count'] += 1
            
        except Exception as e:
            results['errors'].append({
                'transaction': tx,
                'error': str(e),
            })
    
    return results
