#!/usr/bin/env python3
"""每天运行一次：从 Kryptex 矿池和 BigONE 取数据，写入 data/data.json。
两个接口都成功时，另存一份当天快照到 data/history/<日期>.json，供报告页面使用，写入后不再改动。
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

# 当天快照：只在两个接口都成功时保存，连同当天使用的显卡算力表一起存，历史页面不受日后改表影响
if ok:
    gp = [{'name': g['name'], 'th': g['th'], 'w': g['w']} for g in json.load(open(os.path.join(ROOT, 'data', 'gpus.json'), encoding='utf-8'))]
    snap = {k: d[k] for k in ('date', 'price_usd', 'net_hashrate', 'height', 'block_reward', 'block_time', 'price_source')}
    snap['gpus'] = gp
    hp = os.path.join(ROOT, 'data', 'history', d['date'] + '.json')
    os.makedirs(os.path.dirname(hp), exist_ok=True)
    json.dump(snap, open(hp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('history snapshot', hp)
