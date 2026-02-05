"""Quick ETH backtest only"""
import os
import sys
import time
import json
import hashlib
import requests
from datetime import datetime
from pathlib import Path

QC_USER_ID = '434912'
QC_API_TOKEN = '85972aa7eaf5dbabf137c2a46eaa862afb2d6b9ddc02c17387bee19f475ebffb'

def get_auth():
    timestamp = str(int(time.time()))
    to_hash = f'{QC_API_TOKEN}:{timestamp}'.encode('utf-8')
    hash_hex = hashlib.sha256(to_hash).hexdigest()
    return timestamp, hash_hex

def api_request(method, endpoint, data=None, timeout=60):
    timestamp, hash_hex = get_auth()
    headers = {'Timestamp': timestamp}
    url = f'https://www.quantconnect.com/api/v2{endpoint}'
    try:
        if method == 'GET':
            resp = requests.get(url, params=data, auth=(QC_USER_ID, hash_hex), headers=headers, timeout=timeout)
        else:
            headers['Content-Type'] = 'application/json'
            resp = requests.post(url, json=data, auth=(QC_USER_ID, hash_hex), headers=headers, timeout=timeout)
        return resp.json()
    except Exception as e:
        return {'success': False, 'errors': [str(e)]}

# Read ETH code
with open('qc_eth_binance_spot.py', 'r', encoding='utf-8') as f:
    code = f.read()

print("Creating project...")
resp = api_request('POST', '/projects/create', {'name': f"ETH_Test_{datetime.now().strftime('%H%M%S')}", 'language': 'Py'})
project_id = resp.get('projects', [{}])[0].get('projectId')
print(f"Project: {project_id}")

print("Uploading...")
api_request('POST', '/files/update', {'projectId': project_id, 'name': 'main.py', 'content': code})

print("Compiling...")
time.sleep(2)
resp = api_request('POST', '/compile/create', {'projectId': project_id})
compile_id = resp.get('compileId')
print(f"Compile: {compile_id}")

time.sleep(3)
print("Running backtest...")
resp = api_request('POST', '/backtests/create', {'projectId': project_id, 'compileId': compile_id, 'backtestName': 'ETH_Test'})
backtest_id = resp.get('backtest', {}).get('backtestId')
print(f"Backtest: {backtest_id}")

print("Waiting...")
for _ in range(60):
    time.sleep(8)
    resp = api_request('GET', '/backtests/read', {'projectId': project_id, 'backtestId': backtest_id})
    if resp.get('success'):
        bt = resp.get('backtest', {})
        if bt.get('completed'):
            stats = bt.get('statistics', {})
            print("\n" + "="*50)
            print("ETH BINANCE RESULTS")
            print("="*50)
            print(f"Net Profit: {stats.get('Net Profit', 'N/A')}")
            print(f"CAGR: {stats.get('Compounding Annual Return', 'N/A')}")
            print(f"Max DD: {stats.get('Drawdown', 'N/A')}")
            print(f"Sharpe: {stats.get('Sharpe Ratio', 'N/A')}")
            print(f"Sortino: {stats.get('Sortino Ratio', 'N/A')}")
            print(f"Win Rate: {stats.get('Win Rate', 'N/A')}")
            print(f"Trades: {stats.get('Total Orders', 'N/A')}")
            print("="*50)
            break
        print(f"Progress: {bt.get('progress', 0):.0%}", end='\r')
