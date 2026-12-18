"""Smoke tests using the four README port forwards."""
import base64
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def fetch(port, path, data=None, headers=None):
    request = Request(f'http://127.0.0.1:{port}{path}', data=data, headers=headers or {})
    with urlopen(request, timeout=15) as response:
        return response.read().decode()


assert 'app-root' in fetch(8081, '/')
menu = json.loads(fetch(8081, '/api/menu'))
print('Menu', menu)
order = json.loads(fetch(8081, '/api/orders', json.dumps({'items': menu[:1]}).encode(),
                         {'Content-Type': 'application/json'}))
assert order['orderId'] and order['items'] == menu[:1]
print('Order', order)
print('Health', fetch(8080, '/health'))
for _ in range(50):
    fetch(8081, '/api/menu')
    time.sleep(1)
metrics = fetch(8080, '/actuator/prometheus')
print(next(line for line in metrics.splitlines() if line.startswith('http_server_requests_seconds_bucket{')))
targets = json.loads(fetch(9090, '/api/v1/targets'))['data']['activeTargets']
print([(t['scrapeUrl'], t['health']) for t in targets])
assert any(t['health'] == 'up' and t['labels']['job'] == 'food-ordering-spring' for t in targets)
password = dict(line.split('=', 1) for line in Path('credentials.env').read_text().splitlines())['GRAFANA_PASSWORD']
auth = {'Authorization': 'Basic ' + base64.b64encode(('admin:' + password).encode()).decode()}
dashboard = json.loads(fetch(3000, '/api/dashboards/uid/food-performance', headers=auth))['dashboard']
assert len(dashboard['panels']) == 4
for panel in dashboard['panels']:
    query = panel['targets'][0]['expr']
    results = json.loads(fetch(9090, '/api/v1/query?' + urlencode({'query': query})))['data']['result']
    print(panel['title'], results)
    assert results and results[0]['value'][1] != 'NaN'
rule = json.loads(fetch(3000, '/api/v1/provisioning/alert-rules/food-p95', headers=auth))
print(rule['title'], rule['for'])
assert rule['condition'] == 'B'
