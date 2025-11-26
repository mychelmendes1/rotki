#!/usr/bin/env python3
"""
Test script for Brazilian Tax Engine.

This script tests the Custo Médio Ponderado Móvel calculation with various scenarios:
1. Simple buy and sell
2. Multiple buys with weighted average
3. Partial sells
4. Crypto-to-crypto swaps
5. 35k exemption rule
"""
import json
import sys
from datetime import datetime
from decimal import Decimal

sys.path.insert(0, '/home/ubuntu/rotki')

# Import directly to avoid dependency issues
import importlib.util
spec = importlib.util.spec_from_file_location(
    'brazil',
    '/home/ubuntu/rotki/rotkehlchen/accounting/cost_basis/brazil.py'
)
brazil_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brazil_module)
BrazilianTaxEngine = brazil_module.BrazilianTaxEngine


def print_section(title):
    """Print a formatted section header."""
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def print_transaction(tx):
    """Print transaction details."""
    print(json.dumps(tx, indent=2, default=str))


def test_simple_buy_sell():
    """Test simple buy and sell scenario."""
    print_section("TEST 1: Simple Buy and Sell")
    
    engine = BrazilianTaxEngine()
    
    # Buy 1 BTC at R$ 100,000
    print("\n📥 BUY: 1 BTC @ R$ 100,000")
    buy_tx = engine.process_buy(
        asset_symbol='BTC',
        quantity=Decimal('1'),
        price_brl=Decimal('100000'),
        timestamp=1640000000,
    )
    print(f"   Average Cost: R$ {buy_tx['new_average_cost_brl']}")
    print(f"   Position: {buy_tx['new_quantity']} BTC")
    
    # Sell 1 BTC at R$ 150,000
    print("\n📤 SELL: 1 BTC @ R$ 150,000")
    sell_tx = engine.process_sell(
        asset_symbol='BTC',
        quantity=Decimal('1'),
        price_brl=Decimal('150000'),
        timestamp=1650000000,
        year=2025,
        month=1,
    )
    print(f"   Sale Value: R$ {sell_tx['total_sale_brl']}")
    print(f"   Cost Basis: R$ {sell_tx['cost_basis_brl']}")
    print(f"   Profit: R$ {sell_tx['profit_loss_brl']}")
    print(f"   Tax Due (15%): R$ {sell_tx['tax_due_brl']}")
    print(f"   Exempt: {sell_tx['is_exempt']}")
    
    # Verify calculation
    expected_profit = Decimal('50000')
    expected_tax = expected_profit * Decimal('0.15')
    
    assert sell_tx['profit_loss_brl'] == expected_profit, "Profit calculation error"
    assert sell_tx['tax_due_brl'] == expected_tax, "Tax calculation error"
    
    print("\n✅ TEST PASSED: Simple buy/sell calculation correct")
    return engine


def test_weighted_average():
    """Test weighted average cost calculation."""
    print_section("TEST 2: Weighted Average Cost (Multiple Buys)")
    
    engine = BrazilianTaxEngine()
    
    # Buy 1 BTC at R$ 100,000
    print("\n📥 BUY 1: 1 BTC @ R$ 100,000")
    buy1 = engine.process_buy('BTC', Decimal('1'), Decimal('100000'), 1640000000)
    print(f"   Average Cost: R$ {buy1['new_average_cost_brl']}")
    
    # Buy 2 BTC at R$ 150,000
    print("\n📥 BUY 2: 2 BTC @ R$ 150,000")
    buy2 = engine.process_buy('BTC', Decimal('2'), Decimal('150000'), 1645000000)
    print(f"   Average Cost: R$ {buy2['new_average_cost_brl']}")
    
    # Expected weighted average: (100,000 + 300,000) / 3 = 133,333.33
    expected_avg = (Decimal('100000') + Decimal('300000')) / Decimal('3')
    
    print(f"\n📊 Expected Average: R$ {expected_avg}")
    print(f"   Actual Average: R$ {buy2['new_average_cost_brl']}")
    
    assert abs(buy2['new_average_cost_brl'] - expected_avg) < Decimal('0.01'), \
        "Weighted average calculation error"
    
    # Sell 1.5 BTC at R$ 180,000
    print("\n📤 SELL: 1.5 BTC @ R$ 180,000")
    sell = engine.process_sell('BTC', Decimal('1.5'), Decimal('180000'), 1650000000, 2025, 1)
    print(f"   Sale Value: R$ {sell['total_sale_brl']}")
    print(f"   Cost Basis: R$ {sell['cost_basis_brl']}")
    print(f"   Profit: R$ {sell['profit_loss_brl']}")
    print(f"   Remaining: {sell['remaining_quantity']} BTC")
    
    # Expected: 1.5 * 133,333.33 = 200,000 cost
    # Sale: 1.5 * 180,000 = 270,000
    # Profit: 70,000
    expected_cost = Decimal('1.5') * expected_avg
    expected_sale = Decimal('1.5') * Decimal('180000')
    expected_profit = expected_sale - expected_cost
    
    assert abs(sell['cost_basis_brl'] - expected_cost) < Decimal('0.01'), \
        "Cost basis calculation error"
    assert abs(sell['profit_loss_brl'] - expected_profit) < Decimal('0.01'), \
        "Profit calculation error"
    
    print("\n✅ TEST PASSED: Weighted average calculation correct")
    return engine


def test_35k_exemption():
    """Test 35k monthly exemption rule."""
    print_section("TEST 3: 35k Monthly Exemption Rule")
    
    engine = BrazilianTaxEngine()
    
    # Buy 1 BTC at R$ 100,000
    print("\n📥 BUY: 1 BTC @ R$ 100,000")
    engine.process_buy('BTC', Decimal('1'), Decimal('100000'), 1640000000)
    
    # Sell 0.3 BTC at R$ 110,000 (total sale = R$ 33,000 < 35k)
    print("\n📤 SELL 1: 0.3 BTC @ R$ 110,000 (Total: R$ 33,000)")
    sell1 = engine.process_sell('BTC', Decimal('0.3'), Decimal('110000'), 1650000000, 2025, 1)
    print(f"   Sale Value: R$ {sell1['total_sale_brl']}")
    print(f"   Monthly Total: R$ {sell1['monthly_sales_total']}")
    print(f"   Profit: R$ {sell1['profit_loss_brl']}")
    print(f"   Tax Due: R$ {sell1['tax_due_brl']}")
    print(f"   Exempt: {sell1['is_exempt']}")
    
    assert sell1['is_exempt'] == True, "Should be exempt (< 35k)"
    assert sell1['tax_due_brl'] == Decimal('0'), "Tax should be zero"
    
    # Sell another 0.1 BTC at R$ 110,000 (total = 33k + 11k = 44k > 35k)
    print("\n📤 SELL 2: 0.1 BTC @ R$ 110,000 (Total: R$ 44,000)")
    sell2 = engine.process_sell('BTC', Decimal('0.1'), Decimal('110000'), 1650100000, 2025, 1)
    print(f"   Sale Value: R$ {sell2['total_sale_brl']}")
    print(f"   Monthly Total: R$ {sell2['monthly_sales_total']}")
    print(f"   Profit: R$ {sell2['profit_loss_brl']}")
    print(f"   Tax Due: R$ {sell2['tax_due_brl']}")
    print(f"   Exempt: {sell2['is_exempt']}")
    
    assert sell2['is_exempt'] == False, "Should NOT be exempt (> 35k)"
    assert sell2['tax_due_brl'] > Decimal('0'), "Tax should be charged"
    
    print("\n✅ TEST PASSED: 35k exemption rule working correctly")
    return engine


def test_crypto_swap():
    """Test crypto-to-crypto swap (permuta)."""
    print_section("TEST 4: Crypto-to-Crypto Swap (Permuta)")
    
    engine = BrazilianTaxEngine()
    
    # Buy 1 BTC at R$ 100,000
    print("\n📥 BUY: 1 BTC @ R$ 100,000")
    engine.process_buy('BTC', Decimal('1'), Decimal('100000'), 1640000000)
    
    # Swap 0.5 BTC for 10 ETH (BTC worth R$ 150,000 at swap time)
    print("\n🔄 SWAP: 0.5 BTC → 10 ETH (BTC value: R$ 75,000)")
    swap = engine.process_swap(
        from_asset='BTC',
        from_quantity=Decimal('0.5'),
        to_asset='ETH',
        to_quantity=Decimal('10'),
        brl_value_at_swap=Decimal('75000'),  # 0.5 BTC worth R$ 75,000
        timestamp=1650000000,
        year=2025,
        month=1,
    )
    
    print(f"\n📤 SELL Component (BTC):")
    sell_comp = swap['sell_component']
    print(f"   Sold: {sell_comp['quantity']} BTC")
    print(f"   Sale Value: R$ {sell_comp['total_sale_brl']}")
    print(f"   Cost Basis: R$ {sell_comp['cost_basis_brl']}")
    print(f"   Profit: R$ {sell_comp['profit_loss_brl']}")
    print(f"   Tax Due: R$ {sell_comp['tax_due_brl']}")
    
    print(f"\n📥 BUY Component (ETH):")
    buy_comp = swap['buy_component']
    print(f"   Acquired: {buy_comp['quantity']} ETH")
    print(f"   Average Cost: R$ {buy_comp['new_average_cost_brl']}")
    
    # Verify BTC profit
    # Cost: 0.5 * 100,000 = 50,000
    # Sale: 75,000
    # Profit: 25,000
    expected_btc_cost = Decimal('0.5') * Decimal('100000')
    expected_btc_profit = Decimal('75000') - expected_btc_cost
    
    assert abs(sell_comp['cost_basis_brl'] - expected_btc_cost) < Decimal('0.01'), \
        "BTC cost basis error"
    assert abs(sell_comp['profit_loss_brl'] - expected_btc_profit) < Decimal('0.01'), \
        "BTC profit calculation error"
    
    # Verify ETH average cost
    # 75,000 / 10 = 7,500 per ETH
    expected_eth_cost = Decimal('75000') / Decimal('10')
    assert abs(buy_comp['new_average_cost_brl'] - expected_eth_cost) < Decimal('0.01'), \
        "ETH average cost error"
    
    print("\n✅ TEST PASSED: Crypto swap calculation correct")
    return engine


def test_monthly_report():
    """Test monthly report generation."""
    print_section("TEST 5: Monthly Report Generation")
    
    engine = BrazilianTaxEngine()
    
    # Multiple transactions in January 2025
    engine.process_buy('BTC', Decimal('2'), Decimal('100000'), 1640000000)
    engine.process_sell('BTC', Decimal('1'), Decimal('150000'), 1650000000, 2025, 1)
    engine.process_sell('BTC', Decimal('0.5'), Decimal('160000'), 1651000000, 2025, 1)
    
    # Generate report
    report = engine.get_monthly_report(2025, 1)
    
    print("\n📊 Monthly Report - January 2025:")
    print(json.dumps(report, indent=2))
    
    # Verify totals
    expected_sales = (Decimal('1') * Decimal('150000')) + (Decimal('0.5') * Decimal('160000'))
    assert Decimal(report['total_sales_brl']) == expected_sales, "Sales total error"
    
    print("\n✅ TEST PASSED: Monthly report generation correct")
    return report


def main():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("BRAZILIAN TAX ENGINE - COMPREHENSIVE TESTS")
    print("=" * 80)
    print("\nTesting Custo Médio Ponderado Móvel (Weighted Average Cost Method)")
    print("According to IN RFB 1888/2019")
    
    try:
        test_simple_buy_sell()
        test_weighted_average()
        test_35k_exemption()
        test_crypto_swap()
        test_monthly_report()
        
        print("\n" + "=" * 80)
        print("✅ ALL TESTS PASSED SUCCESSFULLY!")
        print("=" * 80)
        print("\nBrazilian Tax Engine is working correctly.")
        print("Ready for Sprint 2 integration.")
        
        return True
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        return False
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
