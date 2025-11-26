"""
API endpoints para expor o motor fiscal brasileiro ao frontend.
Estes endpoints permitem que o frontend Vue.js acesse os cálculos fiscais.
"""
import json
from flask import Blueprint, request, jsonify
from rotkehlchen.accounting.cost_basis.brazil import BrazilianTaxEngine
from rotkehlchen.data_import.importers.brazil.csv_parser import (
    MercadoBitcoinParser,
    BinanceParser,
)
from rotkehlchen.data_import.importers.brazil.mercadobitcoin_real_parser import (
    MercadoBitcoinRealParser,
)
from rotkehlchen.api.v1.auth import require_role, get_current_user_role

fiscal_bp = Blueprint('fiscal', __name__, url_prefix='/api/fiscal')


@fiscal_bp.route('/calculate-tax', methods=['POST'])
@require_role('manager', 'operator')
def calculate_tax():
    """
    Calcula impostos para uma lista de transações.
    
    Request body:
    {
        "transactions": [
            {
                "timestamp": "2024-01-15T10:30:00",
                "type": "BUY",
                "asset": "BTC",
                "amount": 0.5,
                "price_brl": 250000.0,
                "fee_brl": 50.0
            },
            ...
        ]
    }
    
    Response:
    {
        "monthly_reports": [...],
        "annual_reports": [...],
        "cost_basis": {...}
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'transactions' not in data:
            return jsonify({'error': 'Missing transactions in request body'}), 400
        
        transactions = data['transactions']
        
        # Inicializar engine
        engine = BrazilianTaxEngine()
        
        # Processar transações
        from datetime import datetime
        for tx in transactions:
            timestamp = datetime.fromisoformat(tx['timestamp'].replace('Z', '+00:00')).timestamp()
            timestamp_int = int(timestamp)
            
            # Aceitar tanto 'amount' quanto 'quantity' para compatibilidade
            quantity = float(tx.get('amount') or tx.get('quantity', 0))
            
            if tx['type'] == 'BUY':
                engine.process_buy(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int
                )
            elif tx['type'] == 'SELL':
                dt = datetime.fromtimestamp(timestamp)
                engine.process_sell(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int,
                    year=dt.year,
                    month=dt.month
                )
            elif tx['type'] == 'SWAP':
                # Swap é tratado como sell + buy
                dt = datetime.fromtimestamp(timestamp)
                engine.process_sell(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int,
                    year=dt.year,
                    month=dt.month
                )
        
        # Gerar relatórios
        monthly_reports = engine.generate_monthly_reports()
        annual_reports = engine.generate_annual_reports()
        
        return jsonify({
            'success': True,
            'monthly_reports': monthly_reports,
            'annual_reports': annual_reports,
            'cost_basis': engine.get_cost_basis()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fiscal_bp.route('/import-csv', methods=['POST'])
@require_role('manager')
def import_csv():
    """
    Importa CSV de exchange brasileira e retorna transações parseadas.
    
    Request:
    - Multipart form data com arquivo CSV
    - Field 'exchange': 'mercado_bitcoin' ou 'binance'
    
    Response:
    {
        "success": true,
        "transactions": [...],
        "count": 10
    }
    """
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        exchange = request.form.get('exchange', 'mercado_bitcoin')
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Ler conteúdo do CSV
        csv_content = file.read().decode('utf-8')
        
        # Selecionar parser apropriado
        if exchange == 'mercado_bitcoin':
            # Usar parser real do Mercado Bitcoin
            parser = MercadoBitcoinRealParser()
        elif exchange == 'mercado_bitcoin_old':
            # Parser antigo (formato legável)
            parser = MercadoBitcoinParser()
        elif exchange == 'binance':
            parser = BinanceParser()
        else:
            return jsonify({'error': f'Unknown exchange: {exchange}'}), 400
        
        # Parse CSV - salvar temporariamente e usar parse_file
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as tmp:
            tmp.write(csv_content)
            tmp_path = tmp.name
        
        try:
            transactions = parser.parse_file(tmp_path)
        finally:
            os.unlink(tmp_path)
        
        return jsonify({
            'success': True,
            'transactions': transactions,
            'count': len(transactions),
            'exchange': exchange
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fiscal_bp.route('/generate-monthly-report', methods=['POST'])
@require_role('manager', 'operator')
def generate_monthly_report():
    """
    Gera relatório mensal para um cliente específico.
    
    Request body:
    {
        "client_id": 1,
        "month": 11,
        "year": 2024,
        "transactions": [...]
    }
    
    Response:
    {
        "month": 11,
        "year": 2024,
        "total_profit": 5000.0,
        "total_loss": 0,
        "taxable_amount": 5000.0,
        "tax_due": 750.0,
        "exempt": false,
        "details": {...}
    }
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Missing request body'}), 400
        
        month = data.get('month')
        year = data.get('year')
        transactions = data.get('transactions', [])
        
        if not month or not year:
            return jsonify({'error': 'Missing month or year'}), 400
        
        # Inicializar engine
        engine = BrazilianTaxEngine()
        
        # Processar transações
        from datetime import datetime
        for tx in transactions:
            timestamp = datetime.fromisoformat(tx['timestamp'].replace('Z', '+00:00')).timestamp()
            timestamp_int = int(timestamp)
            
            # Aceitar tanto 'amount' quanto 'quantity' para compatibilidade
            quantity = float(tx.get('amount') or tx.get('quantity', 0))
            
            if tx['type'] == 'BUY':
                engine.process_buy(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int
                )
            elif tx['type'] == 'SELL':
                dt = datetime.fromtimestamp(timestamp)
                engine.process_sell(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int,
                    year=dt.year,
                    month=dt.month
                )
            elif tx['type'] == 'SWAP':
                # Swap é tratado como sell + buy
                dt = datetime.fromtimestamp(timestamp)
                engine.process_sell(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int,
                    year=dt.year,
                    month=dt.month
                )
        
        # Gerar relatórios mensais
        monthly_reports = engine.generate_monthly_reports()
        
        # Encontrar relatório do mês solicitado
        target_report = None
        for report in monthly_reports:
            if report['month'] == month and report['year'] == year:
                target_report = report
                break
        
        if not target_report:
            return jsonify({
                'error': f'No transactions found for {month}/{year}'
            }), 404
        
        return jsonify(target_report)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fiscal_bp.route('/generate-annual-report', methods=['POST'])
@require_role('manager', 'operator')
def generate_annual_report():
    """
    Gera relatório anual (IRPF) para um cliente específico.
    
    Request body:
    {
        "client_id": 1,
        "year": 2024,
        "transactions": [...]
    }
    
    Response:
    {
        "year": 2024,
        "total_profit": 50000.0,
        "total_loss": 5000.0,
        "net_profit": 45000.0,
        "total_tax_due": 6750.0,
        "monthly_breakdown": [...]
    }
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Missing request body'}), 400
        
        year = data.get('year')
        transactions = data.get('transactions', [])
        
        if not year:
            return jsonify({'error': 'Missing year'}), 400
        
        # Inicializar engine
        engine = BrazilianTaxEngine()
        
        # Processar transações
        from datetime import datetime
        for tx in transactions:
            timestamp = datetime.fromisoformat(tx['timestamp'].replace('Z', '+00:00')).timestamp()
            timestamp_int = int(timestamp)
            
            # Aceitar tanto 'amount' quanto 'quantity' para compatibilidade
            quantity = float(tx.get('amount') or tx.get('quantity', 0))
            
            if tx['type'] == 'BUY':
                engine.process_buy(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int
                )
            elif tx['type'] == 'SELL':
                dt = datetime.fromtimestamp(timestamp)
                engine.process_sell(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int,
                    year=dt.year,
                    month=dt.month
                )
            elif tx['type'] == 'SWAP':
                # Swap é tratado como sell + buy
                dt = datetime.fromtimestamp(timestamp)
                engine.process_sell(
                    asset_symbol=tx['asset'],
                    quantity=quantity,
                    price_brl=float(tx['price_brl']),
                    timestamp=timestamp_int,
                    year=dt.year,
                    month=dt.month
                )
        
        # Gerar relatórios anuais
        annual_reports = engine.generate_annual_reports()
        
        # Encontrar relatório do ano solicitado
        target_report = None
        for report in annual_reports:
            if report['year'] == year:
                target_report = report
                break
        
        if not target_report:
            return jsonify({
                'error': f'No transactions found for year {year}'
            }), 404
        
        return jsonify(target_report)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fiscal_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint para verificar se a API está funcionando."""
    return jsonify({
        'status': 'ok',
        'service': 'Rotki Fiscal API',
        'version': '1.0.0'
    })
