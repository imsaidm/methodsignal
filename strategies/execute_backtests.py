"""
==============================================================================
BACKTEST EXECUTOR - Run Until KPI Targets Met
==============================================================================

This script runs backtests for all 3 strategies and outputs results.
Target KPIs:
- CAGR: >=50%
- Max Drawdown: <=20%
- Sharpe Ratio: >=1.4
- Sortino Ratio: >=2.5
- Win Rate: >=60%

==============================================================================
"""

import os
import sys
import time
import json
import hashlib
import requests
from datetime import datetime
from pathlib import Path

# Force UTF-8 output
sys.stdout.reconfigure(encoding='utf-8') if hasattr(sys.stdout, 'reconfigure') else None

# ==============================================================================
# QC CREDENTIALS
# ==============================================================================
QC_USER_ID = '434912'
QC_API_TOKEN = '85972aa7eaf5dbabf137c2a46eaa862afb2d6b9ddc02c17387bee19f475ebffb'

# ==============================================================================
# KPI TARGETS
# ==============================================================================
KPI_TARGETS = {
    'cagr': 0.50,           # >=50%
    'max_drawdown': 0.20,   # <=20%
    'sharpe': 1.4,          # >=1.4
    'sortino': 2.5,         # >=2.5
    'win_rate': 0.60        # >=60%
}

# ==============================================================================
# API FUNCTIONS
# ==============================================================================

def get_auth():
    """Generate QC API authentication."""
    timestamp = str(int(time.time()))
    to_hash = f'{QC_API_TOKEN}:{timestamp}'.encode('utf-8')
    hash_hex = hashlib.sha256(to_hash).hexdigest()
    return timestamp, hash_hex

def api_request(method, endpoint, data=None, timeout=60):
    """Make authenticated QC API request."""
    timestamp, hash_hex = get_auth()
    headers = {'Timestamp': timestamp}
    url = f'https://www.quantconnect.com/api/v2{endpoint}'
    
    try:
        if method == 'GET':
            resp = requests.get(url, params=data, auth=(QC_USER_ID, hash_hex), 
                              headers=headers, timeout=timeout)
        else:
            headers['Content-Type'] = 'application/json'
            resp = requests.post(url, json=data, auth=(QC_USER_ID, hash_hex), 
                               headers=headers, timeout=timeout)
        return resp.json()
    except Exception as e:
        print(f"API Error: {e}")
        return {'success': False, 'errors': [str(e)]}

def create_project(name):
    """Create a new QC project."""
    resp = api_request('POST', '/projects/create', {'name': name, 'language': 'Py'})
    if resp.get('success'):
        projects = resp.get('projects', [])
        if projects:
            return projects[0].get('projectId')
    print(f"  Create project error: {resp}")
    return None

def update_file(project_id, filename, content):
    """Update or create file in QC project."""
    resp = api_request('POST', '/files/update', {
        'projectId': project_id,
        'name': filename,
        'content': content
    })
    if not resp.get('success'):
        print(f"    Update failed: {resp.get('errors')}")
        resp = api_request('POST', '/files/create', {
            'projectId': project_id,
            'name': filename,
            'content': content
        })
    if not resp.get('success'):
        print(f"    Create failed: {resp.get('errors')}")
    return resp.get('success', False)

def compile_project(project_id):
    """Compile QC project."""
    resp = api_request('POST', '/compile/create', {'projectId': project_id})
    if resp.get('success'):
        return resp.get('compileId')
    print(f"  Compile error: {resp.get('errors', resp)}")
    return None

def run_backtest(project_id, compile_id, name):
    """Create backtest."""
    resp = api_request('POST', '/backtests/create', {
        'projectId': project_id,
        'compileId': compile_id,
        'backtestName': name
    })
    if resp.get('success'):
        return resp.get('backtest', {}).get('backtestId')
    print(f"  Backtest error: {resp.get('errors', resp)}")
    return None

def wait_for_backtest(project_id, backtest_id, max_wait=900):
    """Wait for backtest completion."""
    start = time.time()
    last_progress = -1
    
    while time.time() - start < max_wait:
        resp = api_request('GET', '/backtests/read', {
            'projectId': project_id,
            'backtestId': backtest_id
        })
        
        if resp.get('success'):
            bt = resp.get('backtest', {})
            progress = bt.get('progress', 0)
            completed = bt.get('completed', False)
            
            if progress != last_progress:
                pct = int(progress * 100)
                print(f"  Progress: {pct}%", end='\r')
                last_progress = progress
            
            if completed:
                print(f"  Progress: 100% - COMPLETED")
                return bt
        
        time.sleep(8)
    
    print("  TIMEOUT!")
    return None

def parse_results(bt):
    """Parse backtest results."""
    stats = bt.get('statistics', {})
    
    def parse_num(val):
        if val is None:
            return 0
        val = str(val).replace(',', '').replace('%', '').strip()
        try:
            return float(val)
        except:
            return 0
    
    # Parse each metric
    cagr_raw = stats.get('Compounding Annual Return', '0')
    dd_raw = stats.get('Drawdown', '0')
    wr_raw = stats.get('Win Rate', '0')
    np_raw = stats.get('Net Profit', '0')
    
    cagr = parse_num(cagr_raw)
    if '%' in str(cagr_raw) or abs(cagr) > 5:
        cagr = cagr / 100
    
    dd = abs(parse_num(dd_raw))
    if '%' in str(dd_raw) or dd > 5:
        dd = dd / 100
    
    wr = parse_num(wr_raw)
    if '%' in str(wr_raw) or wr > 5:
        wr = wr / 100
    
    np_val = parse_num(np_raw)
    if '%' in str(np_raw) or abs(np_val) > 10:
        np_val = np_val / 100
    
    return {
        'net_profit': np_val,
        'cagr': cagr,
        'max_drawdown': dd,
        'sharpe': parse_num(stats.get('Sharpe Ratio', '0')),
        'sortino': parse_num(stats.get('Sortino Ratio', '0')),
        'win_rate': wr,
        'total_trades': int(parse_num(stats.get('Total Orders', '0')) or parse_num(stats.get('Total Trades', '0'))),
        'raw_stats': stats
    }

def evaluate_kpis(results):
    """Evaluate against KPI targets."""
    evaluation = {
        'cagr': {
            'value': results['cagr'],
            'target': KPI_TARGETS['cagr'],
            'passed': results['cagr'] >= KPI_TARGETS['cagr']
        },
        'max_drawdown': {
            'value': results['max_drawdown'],
            'target': KPI_TARGETS['max_drawdown'],
            'passed': results['max_drawdown'] <= KPI_TARGETS['max_drawdown']
        },
        'sharpe': {
            'value': results['sharpe'],
            'target': KPI_TARGETS['sharpe'],
            'passed': results['sharpe'] >= KPI_TARGETS['sharpe']
        },
        'sortino': {
            'value': results['sortino'],
            'target': KPI_TARGETS['sortino'],
            'passed': results['sortino'] >= KPI_TARGETS['sortino']
        },
        'win_rate': {
            'value': results['win_rate'],
            'target': KPI_TARGETS['win_rate'],
            'passed': results['win_rate'] >= KPI_TARGETS['win_rate']
        }
    }
    
    passed = sum(1 for v in evaluation.values() if isinstance(v, dict) and v.get('passed'))
    evaluation['total_passed'] = passed
    evaluation['total_kpis'] = 5
    
    return evaluation

def print_results(name, results, evaluation):
    """Print formatted results."""
    print("\n" + "=" * 70)
    print(f"  {name}")
    print("=" * 70)
    
    print(f"\n  Net Profit: {results['net_profit']*100:.1f}%")
    print(f"  Total Trades: {results['total_trades']}")
    
    print("\n  KPI Results:")
    print("  " + "-" * 50)
    
    for key in ['cagr', 'max_drawdown', 'sharpe', 'sortino', 'win_rate']:
        ev = evaluation[key]
        emoji = "[PASS]" if ev['passed'] else "[FAIL]"
        
        if key in ['cagr', 'max_drawdown', 'win_rate']:
            val_str = f"{ev['value']*100:.1f}%"
            tgt_str = f"{'<=' if key == 'max_drawdown' else '>='}{ev['target']*100:.0f}%"
        else:
            val_str = f"{ev['value']:.2f}"
            tgt_str = f">={ev['target']:.1f}"
        
        print(f"  {emoji} {key.upper():15} : {val_str:>10}  (Target: {tgt_str})")
    
    print("  " + "-" * 50)
    print(f"  SCORE: {evaluation['total_passed']}/5 KPIs PASSED")
    print("=" * 70)

# ==============================================================================
# MAIN EXECUTION
# ==============================================================================

def run_single_strategy(strategy_file, strategy_name, class_name):
    """Run backtest for a single strategy."""
    print(f"\n{'-'*60}")
    print(f"  RUNNING: {strategy_name}")
    print(f"{'-'*60}")
    
    # Read strategy code
    strategy_path = Path(__file__).parent / strategy_file
    if not strategy_path.exists():
        print(f"  ERROR: File not found: {strategy_path}")
        return None
    
    with open(strategy_path, 'r', encoding='utf-8') as f:
        code = f.read()
    
    # Create project
    project_name = f"{class_name}_{datetime.now().strftime('%m%d_%H%M')}"
    print(f"  Creating project: {project_name}")
    
    project_id = create_project(project_name)
    if not project_id:
        return None
    print(f"  Project ID: {project_id}")
    
    # Upload code
    print("  Uploading code...")
    if not update_file(project_id, 'main.py', code):
        print("  ERROR: Failed to upload")
        return None

    # Upload ML Model (Wrapped in Python)
    model_path = Path(__file__).parent.parent / "backtest/v1/model_data.py"
    if model_path.exists():
        print(f"  Uploading ML model wrapper (size: {model_path.stat().st_size} bytes)...")
        with open(model_path, 'r', encoding='utf-8') as f:
            model_content = f.read()
        if not update_file(project_id, 'model_data.py', model_content):
            print("  WARNING: Failed to upload ML model wrapper")
    else:
        print(f"  WARNING: Model wrapper not found at {model_path}")
    
    # Compile
    print("  Compiling...")
    time.sleep(2)
    compile_id = compile_project(project_id)
    if not compile_id:
        return None
    print(f"  Compile ID: {compile_id}")
    
    # Wait for compile
    time.sleep(5)
    
    # Run backtest
    bt_name = f"{class_name}_{datetime.now().strftime('%H%M%S')}"
    print(f"  Starting backtest: {bt_name}")
    
    backtest_id = run_backtest(project_id, compile_id, bt_name)
    if not backtest_id:
        # Retry after delay
        print("  Retrying after 30s...")
        time.sleep(30)
        backtest_id = run_backtest(project_id, compile_id, bt_name + "_r")
        if not backtest_id:
            return None
    
    print(f"  Backtest ID: {backtest_id}")
    
    # Wait for results
    print("  Waiting for completion...")
    bt_data = wait_for_backtest(project_id, backtest_id)
    if not bt_data:
        return None
    
    # Parse and evaluate
    results = parse_results(bt_data)
    evaluation = evaluate_kpis(results)
    
    return {
        'name': strategy_name,
        'project_id': project_id,
        'backtest_id': backtest_id,
        'results': results,
        'evaluation': evaluation
    }

def main():
    """Main execution."""
    print("\n" + "=" * 70)
    print("  BACKTEST EXECUTOR")
    print("  Running 3 Strategies to Meet KPI Targets")
    print("=" * 70)
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  User ID: {QC_USER_ID}")
    
    # Verify API access
    print("\n  Verifying API access...")
    resp = api_request('GET', '/authenticate')
    if not resp.get('success'):
        print(f"  ERROR: API authentication failed: {resp}")
        return
    print("  [OK] API access confirmed")
    
    # Strategies to run
    strategies = [
        ('qc_eth_binance_spot.py', 'ETH | Spot | Binance', 'ETHBinanceSpot'),
        ('qc_btc_bybit_spot.py', 'BTC | Spot | Bybit', 'BTCBybitSpot'),
        ('qc_eth_bybit_spot.py', 'ETH | Spot | Bybit', 'ETHBybitSpot'),
    ]
    
    all_results = []
    
    for file, name, class_name in strategies:
        result = run_single_strategy(file, name, class_name)
        if result:
            all_results.append(result)
            print_results(result['name'], result['results'], result['evaluation'])
        else:
            print(f"\n  [WARNING] FAILED: {name}")
    
    # Summary
    print("\n\n" + "=" * 70)
    print("  FINAL SUMMARY")
    print("=" * 70)
    
    for r in all_results:
        status = "[PASS]" if r['evaluation']['total_passed'] >= 3 else "[NEEDS WORK]"
        print(f"  {r['name']:25} : {r['evaluation']['total_passed']}/5 KPIs {status}")
    
    # Save results
    output = {
        'timestamp': datetime.now().isoformat(),
        'results': [{
            'name': r['name'],
            'project_id': r['project_id'],
            'backtest_id': r['backtest_id'],
            'metrics': {
                'cagr': r['results']['cagr'],
                'max_drawdown': r['results']['max_drawdown'],
                'sharpe': r['results']['sharpe'],
                'sortino': r['results']['sortino'],
                'win_rate': r['results']['win_rate'],
                'net_profit': r['results']['net_profit'],
                'total_trades': r['results']['total_trades']
            },
            'kpis_passed': r['evaluation']['total_passed']
        } for r in all_results]
    }
    
    output_file = Path(__file__).parent / f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\n  Results saved: {output_file}")
    
    print("\n" + "=" * 70)
    print(f"  Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    return all_results

if __name__ == '__main__':
    main()
