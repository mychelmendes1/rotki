"""
Parser para o formato REAL do extrato do Mercado Bitcoin.

Formato do CSV:
Data,Categoria,Moeda,Quantidade,Saldo
2024-12-17 09:12:19.843481,Criação de ordem,BRL,-2500.00000000,2005.63000000
"""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from collections import defaultdict


class MercadoBitcoinRealParser:
    """
    Parser para extratos reais do Mercado Bitcoin.
    
    Lógica:
    - "Execução de ordem" indica uma transação concluída
    - Agrupa execuções por segundo (timestamp arredondado)
    - Identifica pares cripto+BRL para formar transações
    """
    
    def __init__(self):
        self.transactions: list[dict[str, Any]] = []
    
    def parse_file(self, filepath: str | Path) -> list[dict[str, Any]]:
        """Parse arquivo CSV do Mercado Bitcoin."""
        self.transactions = []
        executions = []
        
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                if row['Categoria'] == 'Execução de ordem':
                    executions.append(row)
        
        # Agrupar por timestamp arredondado (mesmo segundo)
        grouped = defaultdict(list)
        for exec_row in executions:
            timestamp_str = exec_row['Data']
            # Arredondar para segundo (remover microsegundos)
            rounded_ts = timestamp_str.split('.')[0]
            grouped[rounded_ts].append(exec_row)
        
        # Processar cada grupo
        for rounded_ts, group in grouped.items():
            # Separar cripto e BRL
            crypto_rows = []
            brl_rows = []
            
            for row in group:
                moeda = row['Moeda'].upper()
                if moeda == 'BRL':
                    brl_rows.append(row)
                elif moeda != 'VIRTUAL':  # Ignorar VIRTUAL
                    crypto_rows.append(row)
            
            # Tentar formar pares cripto+BRL
            for crypto_row in crypto_rows:
                for brl_row in brl_rows:
                    tx = self._create_transaction(crypto_row, brl_row, rounded_ts)
                    if tx:
                        self.transactions.append(tx)
                        break  # Usar apenas um par BRL por cripto
        
        return self.transactions
    
    def _create_transaction(
        self,
        crypto_row: dict,
        brl_row: dict,
        timestamp_str: str
    ) -> dict[str, Any] | None:
        """Cria transação a partir de um par cripto+BRL."""
        try:
            crypto_qty = Decimal(crypto_row['Quantidade'])
            brl_amount = Decimal(brl_row['Quantidade'])
            asset = crypto_row['Moeda'].upper()
            
            # Determinar tipo
            if crypto_qty > 0:
                # Compra: recebeu cripto, pagou BRL
                tx_type = 'BUY'
                amount = abs(crypto_qty)
                total_brl = abs(brl_amount)
            else:
                # Venda: enviou cripto, recebeu BRL
                tx_type = 'SELL'
                amount = abs(crypto_qty)
                total_brl = abs(brl_amount)
            
            # Calcular preço médio
            price_brl = total_brl / amount if amount > 0 else Decimal('0')
            
            # Parse datetime
            dt = self._parse_datetime(timestamp_str)
            
            return {
                'type': tx_type,
                'asset': asset,
                'amount': float(amount),
                'price_brl': float(price_brl),
                'total_brl': float(total_brl),
                'fee_brl': 0.0,
                'timestamp': dt.isoformat(),
                'exchange': 'mercadobitcoin',
            }
        except Exception as e:
            print(f"⚠️  Erro ao processar transação: {e}")
            return None
    
    def _parse_datetime(self, date_str: str) -> datetime:
        """Parse datetime."""
        try:
            return datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            # Fallback com microsegundos
            return datetime.strptime(date_str.split('.')[0], '%Y-%m-%d %H:%M:%S')


def parse_mercadobitcoin_real(filepath: str | Path) -> list[dict[str, Any]]:
    """Helper function para parsear extrato real do Mercado Bitcoin."""
    parser = MercadoBitcoinRealParser()
    return parser.parse_file(filepath)
