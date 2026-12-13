#!/usr/bin/env python3
"""每天运行一次：从 Kryptex 矿池和 BigONE 取数据，写入 data/data.json。
任何一个接口失败时保留上一次的数值，并把 stale 标为 true，不会让构建失败。"""
import json, os, datetime, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, 'data', 'data.json')
KRYPTEX = 'https://pool.kryptex.com/prl/api/v1/pool/info'
BIGONE = 'https://big.one/api/v3/asset_pairs/PEARL-USDT/ticker'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'pearlwiki-data/1.0', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode('utf-8'))

d = json.load(open(PATH, encoding='utf-8'))
ok = True
try:
    k = get(KRYPTEX)
    nh, h, br = float(k['net_hashrate']), int(k['height']), float(k['block_reward'])
    assert nh > 1e15 and h > 100000 and 0 < br < 4000, 'kryptex values out of range'
    d.update(net_hashrate=nh, height=h, block_reward=br, block_time=int(k.get('block_time', 194)),
             kryptex_fee_pps=float(k['commission']['PPS+']), kryptex_fee_solo=float(k['commission']['SOLO']),
             kryptex_minpay=float(k.get('minpay', 1)))
except Exception as e:
    ok = False; print('Kryptex failed:', e)
try:
    t = get(BIGONE)['data']
    p = float(t.get('close') or 0) or (float(t['bid']['price']) + float(t['ask']['price'])) / 2
    assert 0.001 < p < 1000, 'price out of range'
    d.update(price_usd=round(p, 4), price_source='BigONE PEARL/USDT')
except Exception as e:
    ok = False; print('BigONE failed:', e)
d['stale'] = not ok
if ok: d['date'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
json.dump(d, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('data.json', 'updated' if ok else 'partly stale', d['date'], d['price_usd'], '%.1f EH/s' % (d['net_hashrate'] / 1e18))
