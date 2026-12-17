import json, os, sys, time, urllib.request, urllib.error, http.client
from pathlib import Path

env = {}
for line in Path('/Users/han/github/vega/.env').read_text().splitlines():
    if '=' in line and not line.strip().startswith('#'):
        k, v = line.split('=', 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

BASE = 'http://127.0.0.1:8180'
QA = 'http://127.0.0.1:8100'
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def req(method, url, body=None, headers=None, timeout=20):
    data = None
    h = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode()
        h.setdefault('Content-Type', 'application/json')
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    t0 = time.perf_counter()
    try:
        with opener.open(r, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, dict(resp.headers), raw, (time.perf_counter()-t0)*1000
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, dict(e.headers), raw, (time.perf_counter()-t0)*1000

out = {}

status, _, raw, _ = req('POST', BASE+'/api/auth/login', {'username': env['VEGA_ADMIN_USERNAME'], 'password': env['VEGA_ADMIN_PASSWORD']})
tok = json.loads(raw).get('token') or json.loads(raw).get('access_token')
out['login'] = {'status': status, 'has_token': bool(tok)}
AUTH = {'Authorization': 'Bearer '+tok}

# 1) 500 -> 200 checks
for name, path in [('workbench', '/api/workbench'), ('dev_tasks', '/api/dev-tasks'), ('dev_task_1_detail', '/api/dev-tasks/1/detail'), ('dev_task_1_events', '/api/dev-tasks/1/events'), ('dev_task_7_detail', '/api/dev-tasks/7/detail')]:
    s, h, raw, ms = req('GET', BASE+path, headers=AUTH)
    rec = {'status': s, 'ms': round(ms,1), 'bytes': len(raw), 'ct': h.get('Content-Type')}
    try:
        j = json.loads(raw)
        if isinstance(j, list):
            rec['type'] = 'list'; rec['len'] = len(j); rec['first_keys'] = sorted(j[0].keys()) if j and isinstance(j[0], dict) else None
        elif isinstance(j, dict):
            rec['type'] = 'dict'; rec['keys'] = sorted(j.keys())[:20]
    except Exception:
        rec['body_head'] = raw[:120].decode('utf-8', 'replace')
    out[name] = rec

# 2) 422 validation
s, h, raw, ms = req('POST', BASE+'/api/requirements', {}, headers=AUTH)
try: j = json.loads(raw)
except Exception: j = raw[:200].decode()
out['post_requirements_empty'] = {'status': s, 'body': j}
s, h, raw, ms = req('POST', BASE+'/api/requirements', {'title': 123}, headers=AUTH)
try: j = json.loads(raw)
except Exception: j = raw[:200].decode()
out['post_requirements_bad_type'] = {'status': s, 'body': j}

# 3) plan messages default vs limit vs before_id
s, h, raw, ms = req('GET', BASE+'/api/requirements/6/plan/messages', headers=AUTH)
full = json.loads(raw)
out['plan_messages_default'] = {'status': s, 'len': len(full), 'bytes': len(raw), 'first_id': full[0].get('id') if full else None, 'last_id': full[-1].get('id') if full else None, 'keys': sorted(full[0].keys()) if full else None}
s, h, raw, ms = req('GET', BASE+'/api/requirements/6/plan/messages?limit=20', headers=AUTH)
lim = json.loads(raw)
out['plan_messages_limit20'] = {'status': s, 'len': len(lim), 'first_id': lim[0].get('id') if lim else None, 'last_id': lim[-1].get('id') if lim else None, 'ascending': all(lim[i]['id'] < lim[i+1]['id'] for i in range(len(lim)-1)), 'matches_tail': [m['id'] for m in lim] == [m['id'] for m in full[-len(lim):]]}
if lim:
    s, h, raw, ms = req('GET', BASE+f'/api/requirements/6/plan/messages?limit=20&before_id={lim[0]["id"]}', headers=AUTH)
    page = json.loads(raw)
    out['plan_messages_before'] = {'status': s, 'len': len(page), 'first_id': page[0].get('id') if page else None, 'last_id': page[-1].get('id') if page else None, 'before_first': all(m['id'] < lim[0]['id'] for m in page), 'contiguous': (page[-1]['id'] == lim[0]['id']-1) if page else None}
s, h, raw, ms = req('GET', BASE+'/api/requirements/6/plan/messages?limit=99999', headers=AUTH)
try: b = json.loads(raw)
except Exception: b = raw[:100].decode()
out['plan_messages_limit_oob'] = {'status': s, 'body': b}

# 4) SSE headers (read headers only)
conn = http.client.HTTPConnection('127.0.0.1', 8180, timeout=8)
try:
    conn.request('GET', '/api/requirements/6/plan/stream', headers={'Authorization': 'Bearer '+tok, 'Accept': 'text/event-stream'})
    resp = conn.getresponse()
    out['plan_stream'] = {'status': resp.status, 'cache_control': resp.getheader('Cache-Control'), 'content_type': resp.getheader('Content-Type'), 'x_accel_buffering': resp.getheader('X-Accel-Buffering')}
    resp.close()
except Exception as e:
    out['plan_stream'] = {'error': str(e)}
finally:
    conn.close()

# 5) perf & shape snapshots (3 runs min/avg)
def bench(path, n=3):
    times = []; last = None
    for _ in range(n):
        s, h, raw, ms = req('GET', BASE+path, headers=AUTH)
        times.append(ms); last = (s, raw)
    s, raw = last
    return {'status': s, 'bytes': len(raw), 'min_ms': round(min(times),1), 'avg_ms': round(sum(times)/len(times),1)}
for name, path in [('requirements','/api/requirements'),('people','/api/people'),('systems','/api/systems'),('groups','/api/groups'),('code_stats_30d','/api/code-stats?days=30'),('integrations_events','/api/integrations/events'),('people_full_keys_check','/api/people')]:
    out[name] = bench(path)
# shape checks
s, h, raw, ms = req('GET', BASE+'/api/systems', headers=AUTH); j = json.loads(raw)
out['systems_shape'] = {'status': s, 'len': len(j), 'keys': sorted(j[0].keys()) if j else None}
s, h, raw, ms = req('GET', BASE+'/api/dev-tasks', headers=AUTH); j = json.loads(raw)
out['dev_tasks_fields'] = {'len': len(j), 'keys': sorted(j[0].keys()) if j else None, 'has_title': all('title' in x for x in j), 'has_status': all('status' in x for x in j)}
s, h, raw, ms = req('GET', BASE+'/api/requirements', headers=AUTH); j = json.loads(raw)
out['requirements_fields'] = {'len': len(j), 'keys': sorted(j[0].keys()) if j else None}

# 6) QA API (8100) - no auth or bearer? try without token
for name, path in [('qa_systems','/api/systems'),('qa_features','/api/features'),('qa_runs','/api/runs'),('qa_batches','/api/batches'),('qa_case_counts','/api/systems/feature-case-counts')]:
    s, h, raw, ms = req('GET', QA+path, headers=AUTH)
    rec = {'status': s, 'ms': round(ms,1), 'bytes': len(raw)}
    try:
        j = json.loads(raw)
        if isinstance(j, list):
            rec['len'] = len(j); rec['first_keys'] = sorted(j[0].keys()) if j and isinstance(j[0], dict) else None
        elif isinstance(j, dict):
            rec['keys'] = sorted(j.keys())[:10]; rec['sample'] = j if len(json.dumps(j)) < 400 else {k: j[k] for k in list(j)[:3]}
    except Exception:
        rec['body_head'] = raw[:100].decode('utf-8','replace')
    out[name] = rec

print(json.dumps(out, ensure_ascii=False, indent=1))
