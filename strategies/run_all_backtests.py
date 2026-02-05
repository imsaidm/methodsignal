"""
══════════════════════════════════════════════════════════════════════════════════
UNIFIED BACKTEST RUNNER - Professional Trading Strategies
══════════════════════════════════════════════════════════════════════════════════

Runs backtests for all 3 strategies via QuantConnect API:
1. ETH | Spot | Binance
2. BTC | Spot | Bybit
3. ETH | Spot | Bybit

TARGET KPIs:
┌─────────────────┬───────────┐
│ Metric          │ Target    │
├─────────────────┼───────────┤
│ CAGR            │ ≥50%      │
│ Max Drawdown    │ ≤20%      │
│ Sharpe Ratio    │ ≥1.4      │
│ Sortino Ratio   │ ≥2.5      │
│ Win Rate        │ ≥60%      │
└─────────────────┴───────────┘

Usage:
    python run_all_backtests.py                    # Run all strategies
    python run_all_backtests.py --strategy eth_bin # Run specific strategy
    python run_all_backtests.py --parallel         # Run in parallel

══════════════════════════════════════════════════════════════════════════════════
"""

import os
import sys
import time
import json
import hashlib
import argparse
import requests
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# ══════════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════════

# QC Credentials (set via environment variables for security)
QC_USER_ID = os.environ.get('QC_USER_ID', '')
QC_API_TOKEN = os.environ.get('QC_API_TOKEN', '')

# Strategy configurations
STRATEGIES = {
    'eth_binance': {
        'name': 'ETH Binance Spot',
        'file': 'qc_eth_binance_spot.py',
        'class_name': 'ETHBinanceSpot',
        'symbol': 'ETHUSDT',
        'exchange': 'Binance',
        'project_id': None
    },
    'btc_bybit': {
        'name': 'BTC Bybit Spot',
        'file': 'qc_btc_bybit_spot.py',
        'class_name': 'BTCBybitSpot',
        'symbol': 'BTCUSDT',
        'exchange': 'Bybit',
        'project_id': None
    },
    'eth_bybit': {
        'name': 'ETH Bybit Spot',
        'file': 'qc_eth_bybit_spot.py',
        'class_name': 'ETHBybitSpot',
        'symbol': 'ETHUSDT',
        'exchange': 'Bybit',
        'project_id': None
    }
}

# KPI Targets
KPI_TARGETS = {
    'cagr': 0.50,
    'max_drawdown': 0.20,
    'sharpe': 1.4,
    'sortino': 2.5,
    'win_rate': 0.60
}

# ══════════════════════════════════════════════════════════════════════════════════
# QC API FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════════

def get_auth():
    """Generate QC API authentication."""
    timestamp = str(int(time.time()))
    to_hash = f'{QC_API_TOKEN}:{timestamp}'.encode('utf-8')
    hash_hex = hashlib.sha256(to_hash).hexdigest()
    return timestamp, hash_hex


def api_request(method, endpoint, data=None):
    """Make authenticated QC API request."""
    timestamp, hash_hex = get_auth()
    headers = {'Timestamp': timestamp}
    url = f'https://www.quantconnect.com/api/v2{endpoint}'
    
    try:
        if method == 'GET':
            resp = requests.get(url, params=data, auth=(QC_USER_ID, hash_hex), 
                              headers=headers, timeout=30)
        else:
            headers['Content-Type'] = 'application/json'
            resp = requests.post(url, json=data, auth=(QC_USER_ID, hash_hex), 
                               headers=headers, timeout=30)
        return resp.json()
    except requests.exceptions.RequestException as e:
        return {'success': False, 'errors': [str(e)]}


def create_project(name):
    """Create a new QC project."""
    resp = api_request('POST', '/projects/create', {
        'name': name,
        'language': 'Py'
    })
    if resp.get('success'):
        return resp.get('projects', [{}])[0].get('projectId')
    return None


def update_file(project_id, filename, content):
    """Update or create file in QC project."""
    # Try update first
    resp = api_request('POST', '/files/update', {
        'projectId': project_id,
        'name': filename,
        'content': content
    })
    
    if not resp.get('success'):
        # Try create
        resp = api_request('POST', '/files/create', {
            'projectId': project_id,
            'name': filename,
            'content': content
        })
    
    return resp.get('success', False)


def compile_project(project_id):
    """Compile QC project."""
    resp = api_request('POST', '/compile/create', {'projectId': project_id})
    if resp.get('success'):
        return resp.get('compileId')
    print(f"  Compile error: {resp.get('errors')}")
    return None


def run_backtest(project_id, compile_id, name):
    """Create and run backtest."""
    resp = api_request('POST', '/backtests/create', {
        'projectId': project_id,
        'compileId': compile_id,
        'backtestName': name
    })
    
    if resp.get('success'):
        return resp.get('backtest', {}).get('backtestId')
    print(f"  Backtest creation error: {resp.get('errors')}")
    return None


def wait_for_backtest(project_id, backtest_id, max_wait=600):
    """Wait for backtest completion and return results."""
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        resp = api_request('GET', '/backtests/read', {
            'projectId': project_id,
            'backtestId': backtest_id
        })
        
        if resp.get('success'):
            bt = resp.get('backtest', {})
            progress = bt.get('progress', 0)
            completed = bt.get('completed', False)
            
            print(f"  Progress: {progress:.1%}", end='\r')
            
            if completed:
                return bt
        
        time.sleep(5)
    
    return None


# ══════════════════════════════════════════════════════════════════════════════════
# RESULTS ANALYSIS
# ══════════════════════════════════════════════════════════════════════════════════

def parse_results(backtest_data):
    """Parse backtest results into standardized format."""
    stats = backtest_data.get('statistics', {})
    
    # Extract key metrics
    results = {
        'net_profit': float(stats.get('Net Profit', '0').replace('%', '').replace(',', '')) / 100,
        'cagr': float(stats.get('Compounding Annual Return', '0').replace('%', '').replace(',', '')) / 100,
        'max_drawdown': abs(float(stats.get('Drawdown', '0').replace('%', '').replace(',', ''))) / 100,
        'sharpe': float(stats.get('Sharpe Ratio', '0').replace(',', '')),
        'sortino': float(stats.get('Sortino Ratio', '0').replace(',', '')),
        'win_rate': float(stats.get('Win Rate', '0').replace('%', '').replace(',', '')) / 100,
        'total_trades': int(stats.get('Total Orders', '0').replace(',', '')),
        'profit_loss_ratio': float(stats.get('Profit-Loss Ratio', '0').replace(',', '')),
        'avg_win': float(stats.get('Average Win', '0').replace('%', '').replace(',', '')) / 100,
        'avg_loss': float(stats.get('Average Loss', '0').replace('%', '').replace(',', '')) / 100,
    }
    
    return results


def evaluate_kpis(results):
    """Evaluate results against KPI targets."""
    evaluation = {}
    
    # CAGR (higher is better)
    evaluation['cagr'] = {
        'value': results['cagr'],
        'target': KPI_TARGETS['cagr'],
        'passed': results['cagr'] >= KPI_TARGETS['cagr'],
        'emoji': '✅' if results['cagr'] >= KPI_TARGETS['cagr'] else '❌'
    }
    
    # Max Drawdown (lower is better)
    evaluation['max_drawdown'] = {
        'value': results['max_drawdown'],
        'target': KPI_TARGETS['max_drawdown'],
        'passed': results['max_drawdown'] <= KPI_TARGETS['max_drawdown'],
        'emoji': '✅' if results['max_drawdown'] <= KPI_TARGETS['max_drawdown'] else '❌'
    }
    
    # Sharpe (higher is better)
    evaluation['sharpe'] = {
        'value': results['sharpe'],
        'target': KPI_TARGETS['sharpe'],
        'passed': results['sharpe'] >= KPI_TARGETS['sharpe'],
        'emoji': '✅' if results['sharpe'] >= KPI_TARGETS['sharpe'] else '❌'
    }
    
    # Sortino (higher is better)
    evaluation['sortino'] = {
        'value': results['sortino'],
        'target': KPI_TARGETS['sortino'],
        'passed': results['sortino'] >= KPI_TARGETS['sortino'],
        'emoji': '✅' if results['sortino'] >= KPI_TARGETS['sortino'] else '❌'
    }
    
    # Win Rate (higher is better)
    evaluation['win_rate'] = {
        'value': results['win_rate'],
        'target': KPI_TARGETS['win_rate'],
        'passed': results['win_rate'] >= KPI_TARGETS['win_rate'],
        'emoji': '✅' if results['win_rate'] >= KPI_TARGETS['win_rate'] else '❌'
    }
    
    # Overall score
    passed_count = sum(1 for k, v in evaluation.items() if v['passed'])
    evaluation['overall_score'] = passed_count / len(KPI_TARGETS)
    evaluation['targets_hit'] = passed_count
    evaluation['total_targets'] = len(KPI_TARGETS)
    
    return evaluation


def print_results(strategy_name, results, evaluation):
    """Print formatted results."""
    print("\n" + "═" * 70)
    print(f"  {strategy_name} - BACKTEST RESULTS")
    print("═" * 70)
    
    print(f"\n  Net Profit:     {results['net_profit']*100:>8.2f}%")
    print(f"  Total Trades:   {results['total_trades']:>8}")
    print(f"  Profit Factor:  {results['profit_loss_ratio']:>8.2f}")
    
    print("\n  KPI EVALUATION:")
    print("  " + "─" * 50)
    
    print(f"  {evaluation['cagr']['emoji']} CAGR:          {evaluation['cagr']['value']*100:>6.1f}%  "
          f"(Target: ≥{evaluation['cagr']['target']*100:.0f}%)")
    
    print(f"  {evaluation['max_drawdown']['emoji']} Max Drawdown:  {evaluation['max_drawdown']['value']*100:>6.1f}%  "
          f"(Target: ≤{evaluation['max_drawdown']['target']*100:.0f}%)")
    
    print(f"  {evaluation['sharpe']['emoji']} Sharpe Ratio:  {evaluation['sharpe']['value']:>6.2f}   "
          f"(Target: ≥{evaluation['sharpe']['target']:.1f})")
    
    print(f"  {evaluation['sortino']['emoji']} Sortino Ratio: {evaluation['sortino']['value']:>6.2f}   "
          f"(Target: ≥{evaluation['sortino']['target']:.1f})")
    
    print(f"  {evaluation['win_rate']['emoji']} Win Rate:      {evaluation['win_rate']['value']*100:>6.1f}%  "
          f"(Target: ≥{evaluation['win_rate']['target']*100:.0f}%)")
    
    print("  " + "─" * 50)
    print(f"  SCORE: {evaluation['targets_hit']}/{evaluation['total_targets']} targets hit "
          f"({evaluation['overall_score']*100:.0f}%)")
    print("═" * 70)


# ══════════════════════════════════════════════════════════════════════════════════
# MAIN RUNNER
# ══════════════════════════════════════════════════════════════════════════════════

def run_strategy_backtest(strategy_key, strategy_config):
    """Run backtest for a single strategy."""
    print(f"\n{'─' * 60}")
    print(f"Running: {strategy_config['name']}")
    print(f"{'─' * 60}")
    
    # Read strategy code
    strategy_path = Path(__file__).parent / strategy_config['file']
    if not strategy_path.exists():
        print(f"  ERROR: Strategy file not found: {strategy_path}")
        return None
    
    with open(strategy_path, 'r', encoding='utf-8') as f:
        strategy_code = f.read()
    
    # Create or use existing project
    project_name = f"Strategy_{strategy_config['class_name']}_{datetime.now().strftime('%Y%m%d')}"
    
    print(f"  Creating project: {project_name}")
    project_id = create_project(project_name)
    
    if not project_id:
        print("  ERROR: Failed to create project")
        return None
    
    print(f"  Project ID: {project_id}")
    
    # Upload code
    print("  Uploading strategy code...")
    if not update_file(project_id, 'main.py', strategy_code):
        print("  ERROR: Failed to upload code")
        return None
    
    # Compile
    print("  Compiling...")
    compile_id = compile_project(project_id)
    
    if not compile_id:
        return None
    
    print(f"  Compile ID: {compile_id}")
    
    # Wait for compile
    time.sleep(3)
    
    # Run backtest
    backtest_name = f"{strategy_config['class_name']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    print(f"  Starting backtest: {backtest_name}")
    
    backtest_id = run_backtest(project_id, compile_id, backtest_name)
    
    if not backtest_id:
        return None
    
    print(f"  Backtest ID: {backtest_id}")
    
    # Wait for completion
    print("  Waiting for completion...")
    backtest_data = wait_for_backtest(project_id, backtest_id)
    
    if not backtest_data:
        print("  ERROR: Backtest timed out")
        return None
    
    print("  ✓ Backtest completed!")
    
    # Parse and evaluate results
    results = parse_results(backtest_data)
    evaluation = evaluate_kpis(results)
    
    return {
        'strategy': strategy_key,
        'name': strategy_config['name'],
        'project_id': project_id,
        'backtest_id': backtest_id,
        'results': results,
        'evaluation': evaluation
    }


def run_all_strategies(strategy_keys=None, parallel=False):
    """Run backtests for all or selected strategies."""
    if strategy_keys is None:
        strategy_keys = list(STRATEGIES.keys())
    
    print("\n" + "═" * 70)
    print("  UNIFIED BACKTEST RUNNER")
    print("  Professional Trading Strategies")
    print("═" * 70)
    print(f"\n  Strategies to run: {', '.join(strategy_keys)}")
    print(f"  Mode: {'Parallel' if parallel else 'Sequential'}")
    print(f"  Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    all_results = []
    
    if parallel:
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {
                executor.submit(run_strategy_backtest, key, STRATEGIES[key]): key
                for key in strategy_keys
            }
            
            for future in as_completed(futures):
                result = future.result()
                if result:
                    all_results.append(result)
    else:
        for key in strategy_keys:
            result = run_strategy_backtest(key, STRATEGIES[key])
            if result:
                all_results.append(result)
    
    # Print all results
    print("\n\n" + "═" * 70)
    print("  SUMMARY - ALL STRATEGIES")
    print("═" * 70)
    
    for result in all_results:
        print_results(result['name'], result['results'], result['evaluation'])
    
    # Save results to JSON
    output_file = Path(__file__).parent / f"backtest_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    serializable_results = []
    for r in all_results:
        serializable_results.append({
            'strategy': r['strategy'],
            'name': r['name'],
            'project_id': r['project_id'],
            'backtest_id': r['backtest_id'],
            'results': r['results'],
            'evaluation': {
                k: v if not isinstance(v, dict) else {
                    'value': v['value'],
                    'target': v['target'],
                    'passed': v['passed']
                }
                for k, v in r['evaluation'].items()
            }
        })
    
    with open(output_file, 'w') as f:
        json.dump(serializable_results, f, indent=2)
    
    print(f"\n  Results saved to: {output_file}")
    
    # Overall summary
    print("\n" + "═" * 70)
    print("  OVERALL PERFORMANCE")
    print("═" * 70)
    
    total_targets = 0
    total_hit = 0
    
    for result in all_results:
        eval_data = result['evaluation']
        total_targets += eval_data['total_targets']
        total_hit += eval_data['targets_hit']
        status = "PASSED" if eval_data['targets_hit'] >= 3 else "NEEDS WORK"
        print(f"  {result['name']:20} : {eval_data['targets_hit']}/{eval_data['total_targets']} KPIs ({status})")
    
    print("─" * 70)
    print(f"  Total KPI Achievement: {total_hit}/{total_targets} ({total_hit/total_targets*100:.0f}%)")
    print("═" * 70)
    
    return all_results


# ══════════════════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description='Run backtests for professional trading strategies',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_all_backtests.py                       # Run all strategies
  python run_all_backtests.py --strategy eth_binance  # Run ETH Binance only
  python run_all_backtests.py --strategy btc_bybit eth_bybit  # Run Bybit strategies
  python run_all_backtests.py --parallel            # Run all in parallel
        """
    )
    
    parser.add_argument(
        '--strategy', '-s',
        nargs='+',
        choices=list(STRATEGIES.keys()),
        help='Specific strategies to run (default: all)'
    )
    
    parser.add_argument(
        '--parallel', '-p',
        action='store_true',
        help='Run strategies in parallel'
    )
    
    parser.add_argument(
        '--list', '-l',
        action='store_true',
        help='List available strategies'
    )
    
    args = parser.parse_args()
    
    if args.list:
        print("\nAvailable Strategies:")
        print("─" * 40)
        for key, config in STRATEGIES.items():
            print(f"  {key:15} : {config['name']}")
            print(f"                   Symbol: {config['symbol']}, Exchange: {config['exchange']}")
        return
    
    # Validate credentials
    if not QC_USER_ID or not QC_API_TOKEN:
        print("ERROR: QC credentials not set!")
        print("Please set QC_USER_ID and QC_API_TOKEN environment variables.")
        print("\nExample (PowerShell):")
        print('  $env:QC_USER_ID = "your_user_id"')
        print('  $env:QC_API_TOKEN = "your_api_token"')
        sys.exit(1)
    
    # Run backtests
    strategies = args.strategy if args.strategy else None
    run_all_strategies(strategies, args.parallel)


if __name__ == '__main__':
    main()
