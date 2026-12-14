#!/usr/bin/env python3
"""Pearl 矿工百科静态站生成器。只用 Python 标准库。

用法:  python3 build.py            生成到 dist/
内容:  content/<lang>.html         每种语言一个文件，里面是若干 <article class="pg" id=...>
       content/<lang>.ui.json      该语言的界面文字
数据:  data/data.json              每天由 scripts/update_data.py 更新
       data/gpus.json              显卡算力表
配置:  config.json                 域名、站名、赞助方、验证码、统计代码
"""
import re, json, html, os, shutil, posixpath, datetime, glob

ROOT = os.path.dirname(os.path.abspath(__file__))
J = lambda *p: os.path.join(ROOT, *p)
rd = lambda p: open(p, encoding='utf-8').read()
def wr(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(s)

cfg = json.loads(rd(J('config.json')))
data = json.loads(rd(J('data', 'data.json')))
gpus = json.loads(rd(J('data', 'gpus.json')))
SITE = cfg['site_url'].rstrip('/')
TODAY = datetime.date.today().isoformat()
esc = lambda s: html.escape(str(s), quote=True)

# ---------- 由数据推导的数字 ----------
CAP, HALF = 2.1e9, 650226
net_th = data['net_hashrate'] / 1e12
blocks_day = 86400 / data['block_time']
reward = data['block_reward']
price = data['price_usd']
yield_th = reward * blocks_day / net_th            # 每 TH/s 每天挖到的 PEARL
height = data['height']
def gpu_row(g, elec=0.10):
    prl = g['th'] * yield_th; rev = prl * price; pw = g['w'] * 24 / 1000 * elec
    return dict(g, prl=prl, rev=rev, pw=pw, profit=rev - pw, eff=g['th'] / g['w'])
rows = [gpu_row(g) for g in gpus]
byname = {r['name']: r for r in rows}
def solo_days(n): return 1 / (n * 330 / net_th * blocks_day)
def pct(x):
    v = x * 100
    return ('%g' % round(v, 2))
TOK = {
    'date': data['date'], 'price': '%.2f' % price, 'yield': '%.5f' % yield_th,
    'usd_per_th': '%.3f' % (yield_th * price), 'nethash_eh': '%.1f' % (data['net_hashrate'] / 1e18),
    'height': '{:,}'.format(height), 'reward': '{:,}'.format(round(reward)),
    'reward_usd': '{:,}'.format(int(round(reward * price, -2))), 'blocks_day': '%d' % round(blocks_day),
    'emission_wan': '%.1f' % (reward * blocks_day / 1e4), 'emission': '{:,}'.format(int(round(reward * blocks_day, -3))),
    'solo1': '{:,}'.format(round(solo_days(1))), 'solo100': '%d' % round(solo_days(100)),
    'd5090': '%.1f' % byname['RTX 5090']['prl'], 'd4090': '%.1f' % byname['RTX 4090']['prl'],
    'd3080': '%.1f' % byname['RTX 3080']['prl'],
    'kfee_pps': pct(data['kryptex_fee_pps']), 'kfee_solo': pct(data['kryptex_fee_solo']),
}
import hashlib
VER = hashlib.md5((rd(J('static', 'site.js')) + rd(J('static', 'site.css'))).encode('utf-8')).hexdigest()[:8]
def lp(k, text, d=2, o=0, r=0):
    # 随 BigONE 实时价格变动的数字：显示值 = k * 价格 - o。页面加载后由 site.js 刷新
    return '<span class="lp" data-k="%.8g" data-d="%d"%s%s>%s</span>' % (k, d, ' data-o="%.6g"' % o if o else '', ' data-r="%d"' % r if r else '', text)
TOK['price'] = lp(1, TOK['price'])
TOK['usd_per_th'] = lp(yield_th, TOK['usd_per_th'], 3)
TOK['reward_usd'] = lp(reward, TOK['reward_usd'], 0, r=100)
TOK['bigone_url'] = cfg['sponsor']['url']
TOK['bigone_pearl_url'] = cfg['sponsor'].get('pearl_url', cfg['sponsor']['url'])

def table(cols, body, num_from=1):
    th = ''.join('<th%s>%s</th>' % (' class="n"' if i >= num_from else '', esc(c)) for i, c in enumerate(cols))
    trs = ''.join('<tr>' + ''.join('<td%s>%s</td>' % (' class="n"' if i >= num_from else '', c) for i, c in enumerate(r)) + '</tr>\n' for r in body)
    return '<div class="tw wide"><table>\n<tr>%s</tr>\n%s</table></div>' % (th, trs)

def markers(ui):
    c = ui['gpu_cols']
    profit = table([c[0], c[1], c[2], c[4], c[5], c[6], c[7]],
                   [[esc(r['name']), r['th'], r['w'], '%.2f' % r['prl'], lp(r['prl'], '%.2f' % r['rev']), '%.2f' % r['pw'], lp(r['prl'], '%.2f' % r['profit'], o=r['pw'])] for r in rows])
    rank = table([c[0], c[1], c[2], c[3], c[4], c[7]],
                 [[esc(r['name']), r['th'], r['w'], '%.2f' % r['eff'], '%.2f' % r['prl'], lp(r['prl'], '%.2f' % r['profit'], o=r['pw'])] for r in rows])
    solo = table(ui['solo_cols'], [[ui['solo_rows'][i], ('%d TH/s' % (n * 330)) if n == 1 else ('%g PH/s' % (n * 330 / 1000)),
                                    '%.5f%%' % (n * 330 / net_th * 100), '%s %s' % ('{:,}'.format(round(solo_days(n))), ui['days'])]
                                   for i, n in enumerate([1, 10, 100])])
    return {'<!--GPU_PROFIT-->': profit, '<!--GPU_RANK-->': rank, '<!--SOLO-->': solo}

# ---------- 读入各语言内容 ----------
strip_tags = lambda h: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'</?span[^>]*>', '', h)))).strip()

def load_lang(lang):
    ui = json.loads(rd(J('content', lang + '.ui.json')))
    src = rd(J('content', lang + '.html'))
    for k, v in TOK.items(): src = src.replace('{{%s}}' % k, v)
    for k, v in markers(ui).items(): src = src.replace(k, v)
    left = set(re.findall(r'\{\{(\w+)\}\}', src)) - {'root'}
    assert not left, 'unknown tokens: %s' % left
    pages, qn = [], 0
    for m in re.finditer(r'<article class="pg" id="([^"]+)"([^>]*)>(.*?)</article>', src, re.S):
        pid, attrs, body = m.group(1), dict(re.findall(r'data-(\w+)="([^"]*)"', m.group(2))), m.group(3).strip()
        h1 = re.search(r'<h1>(.*?)</h1>', body, re.S).group(1)
        title = strip_tags(h1)
        p = {'id': pid, 'sec': attrs.get('s'), 'cat': attrs.get('c'), 'hot': 'hot' in attrs, 'h1': title, 'body': body}
        if pid.startswith('faq-'):
            qn += 1
            p.update(path='/faq/' + pid[4:], nav=title, title='%s | %s' % (title, cfg['site_name'][lang]), qn=qn)
        else:
            p.update(path=attrs['u'], nav=attrs.get('n', title), title=html.unescape(attrs.get('t', title)))
        lead = re.search(r'<p class="lead">(.*?)</p>', body, re.S)
        p['desc'] = strip_tags(lead.group(1)) if lead else title
        p['dir'] = (lang + p['path']).strip('/') + '/'          # 相对站点根的目录，如 zh/mining/start/
        pages.append(p)
    return {'lang': lang, 'ui': ui, 'pages': pages, 'by': {p['id']: p for p in pages}}

LANGS = {}
for f in sorted(glob.glob(J('content', '*.ui.json'))):
    lg = os.path.basename(f)[:-8]
    LANGS[lg] = load_lang(lg)
DEF = cfg['default_lang']

# ---------- 报告：每日快照、周报、月报 ----------
# 数据来自 data/history/<日期>.json，每天一份，写入后不再改动。页面文字是按数据套用的固定句式，见 content/reports.json。
REP = json.loads(rd(J('content', 'reports.json')))
def load_history():
    out = []
    for f in sorted(glob.glob(J('data', 'history', '*.json'))):
        r = json.loads(rd(f))
        nt = r['net_hashrate'] / 1e12; bd = 86400 / r['block_time']
        r['y'] = r['block_reward'] * bd / nt; r['usd'] = r['y'] * r['price_usd']; r['eh'] = r['net_hashrate'] / 1e18
        r['emis'] = r['block_reward'] * bd; r['sup'] = CAP * r['height'] / (r['height'] + HALF)
        r['d'] = datetime.date.fromisoformat(r['date'])
        r['g'] = []
        for g in r['gpus']:
            prl = g['th'] * r['y']; rev = prl * r['price_usd']; kwh = g['w'] * 24 / 1000
            r['g'].append(dict(g, prl=prl, rev=rev, pw=kwh * 0.10, profit=rev - kwh * 0.10, be=rev / kwh))
        r['gb'] = {g['name']: g for g in r['g']}
        out.append(r)
    return out
HIST = load_history()
chg = lambda a, b: '%+.1f%%' % ((b / a - 1) * 100)
def near7(i):
    t = HIST[i]['d'] - datetime.timedelta(days=7)
    c = [r for r in HIST[:i] if abs((r['d'] - t).days) <= 2]
    return min(c, key=lambda r: abs((r['d'] - t).days)) if c else None
def find_events(i):
    r, ev = HIST[i], []
    if i == 0: return ev
    pv = HIST[i - 1]
    if abs(r['price_usd'] / pv['price_usd'] - 1) >= 0.10:
        ev.append(('e_price', dict(pct=chg(pv['price_usd'], r['price_usd']), prev=pv['date'], a='%.2f' % pv['price_usd'], b='%.2f' % r['price_usd'])))
    w = near7(i)
    if w and abs(r['eh'] / w['eh'] - 1) >= 0.10:
        ev.append(('e_hash7', dict(pct=chg(w['eh'], r['eh']), a='%.1f' % w['eh'], b='%.1f' % r['eh'])))
    if i >= 2 and r['eh'] > max(x['eh'] for x in HIST[:i]): ev.append(('e_hash_ath', dict(eh='%.1f' % r['eh'])))
    if i >= 2 and r['y'] < min(x['y'] for x in HIST[:i]): ev.append(('e_yield_low', dict(y='%.5f' % r['y'])))
    if r['height'] // 10000 > pv['height'] // 10000: ev.append(('e_height', dict(n='{:,}'.format(r['height'] // 10000 * 10000))))
    pa, pb = int(pv['sup'] / CAP * 100), int(r['sup'] / CAP * 100)
    if pb > pa: ev.append(('e_supply', dict(p=pb)))
    for g in r['g']:
        o = pv['gb'].get(g['name'])
        if o and (o['profit'] > 0) != (g['profit'] > 0): ev.append(('e_neg' if g['profit'] <= 0 else 'e_pos', dict(gpu=g['name'])))
    return ev
EVENTS = [find_events(i) for i in range(len(HIST))]
# 持续上涨或下跌时，同一类提示一周内只出现一次，避免天天重复
for _i in range(len(EVENTS)):
    _recent = {k for ev in EVENTS[max(0, _i - 6):_i] for k, _ in ev}
    EVENTS[_i] = [(k, a) for k, a in EVENTS[_i] if not (k in ('e_hash7', 'e_hash_ath', 'e_yield_low') and k in _recent)]

def add_reports(L):
    lang, ui = L['lang'], L['ui']
    T = REP.get(lang) or REP['en']
    name = cfg['site_name'][lang]
    if not any(k == 'reports' for k, _ in ui['sections']):
        at = next((i for i, (k, _) in enumerate(ui['sections']) if k == 'network'), len(ui['sections']) - 1) + 1
        ui['sections'].insert(at, ['reports', T['sec']])
    if not HIST: return
    evtext = lambda ev: [T[k].format(**a) for k, a in ev]
    def mk(pid, path, nav, title, h1, lead, rest, date, seq):
        body = '<h1>%s</h1>\n<p class="lead">%s</p>\n%s' % (esc(h1), esc(lead), rest)
        p = dict(id=pid, sec='reports', cat=None, hot=False, h1=h1, body=body, path=path, nav=nav, title='%s | %s' % (title, name),
                 desc=lead, dir=(lang + path).strip('/') + '/', date=date, hide=True, seq=seq)
        seq.append(p); return p
    def hist_table(recs):
        return table(T['cols_hist'], [['<a href="#report-d-%s">%s</a>' % (r['date'], r['date']), '%.4f' % r['price_usd'], '%.1f' % r['eh'], '%.5f' % r['y'], '%.4f' % r['usd'],
                                       '%.2f' % r['gb']['RTX 4090']['profit'] if 'RTX 4090' in r['gb'] else ''] for r in recs])
    ul = lambda items: '<ul>%s</ul>' % ''.join('<li>%s</li>' % x for x in items)
    calc = '<p><a href="#mining-calculator">%s</a> · <a href="#report-index">%s</a></p>' % (esc(T['calc_link']), esc(T['idx_nav']))
    # 每日
    days = []
    for i, r in enumerate(HIST):
        d = r['date']; g4 = r['gb'].get('RTX 4090') or r['g'][0]
        lead = T['d_lead'].format(date=d, **{'yield': '%.5f' % r['y']}, usd='%.4f' % r['usd'], prl='%.2f' % g4['prl'], rev='%.2f' % g4['rev'],
                                  profit='%.2f' % g4['profit'], eh='%.1f' % r['eh'], price='%.4f' % r['price_usd'])
        pv = HIST[i - 1] if i else None; w = near7(i)
        ch = lambda k: [('%s (%s)' % (chg(x[k], r[k]), x['date'])) if x else '' for x in (pv, w)]
        net = table(T['cols_net'], [
            [esc(T['r_price']), '%.4f' % r['price_usd']] + ch('price_usd'),
            [esc(T['r_hash']), '%.1f' % r['eh']] + ch('eh'),
            [esc(T['r_height']), '{:,}'.format(r['height']), ('+{:,}'.format(r['height'] - pv['height']) + ' (%s)' % pv['date']) if pv else '', ('+{:,}'.format(r['height'] - w['height']) + ' (%s)' % w['date']) if w else ''],
            [esc(T['r_reward']), '{:,.2f}'.format(r['block_reward'])] + ch('block_reward'),
            [esc(T['r_yield']), '%.5f' % r['y']] + ch('y'),
            [esc(T['r_usd']), '%.4f' % r['usd']] + ch('usd'),
            [esc(T['r_emis']), '{:,}'.format(int(round(r['emis'], -3))), '', ''],
            [esc(T['r_supply']), '{:,} ({:.2f}%)'.format(int(round(r['sup'], -5)), r['sup'] / CAP * 100), '', '']])
        c = ui['gpu_cols']
        gt = table([c[0], c[1], c[2], c[4], c[5], c[6], c[7], T['col_be']],
                   [[esc(g['name']), g['th'], g['w'], '%.2f' % g['prl'], '%.2f' % g['rev'], '%.2f' % g['pw'], '%.2f' % g['profit'], '%.2f' % g['be']] for g in r['g']])
        notes = ul(map(esc, evtext(EVENTS[i]))) if EVENTS[i] else '<p>%s</p>' % esc(T['first'] if i == 0 else T['notes_none'])
        rest = '<h2>%s</h2>\n%s\n<h2>%s</h2>\n%s\n<p class="note">%s</p>\n<h2>%s</h2>\n%s\n<h2>%s</h2>\n<p>%s</p>\n%s' % (
            esc(T['h_net']), net, esc(T['h_gpu']), gt, esc(T['gpu_note']), esc(T['h_notes']), notes, esc(T['h_about']), esc(T['about'].format(date=d)), calc)
        mk('report-d-' + d, '/reports/daily/' + d, T['d_nav'].format(date=d), T['d_title'].format(date=d), T['d_h1'].format(date=d), lead, rest, d, days)
    # 周报、月报
    def period(pid, path, nav, title, h1, recs, idxs, seq):
        a, b = recs[0], recs[-1]; n = len(recs)
        avg = lambda k: sum(r[k] for r in recs) / n
        names = [g['name'] for g in b['g']]
        ga = lambda nm, k: sum(r['gb'][nm][k] for r in recs if nm in r['gb']) / max(1, sum(1 for r in recs if nm in r['gb']))
        ref = 'RTX 4090' if 'RTX 4090' in names else names[0]
        lead = T['p_lead'].format(a=a['date'], b=b['date'], avgp='%.4f' % avg('price_usd'), lo='%.4f' % min(r['price_usd'] for r in recs), hi='%.4f' % max(r['price_usd'] for r in recs),
                                  eh0='%.1f' % a['eh'], eh1='%.1f' % b['eh'], pct=chg(a['eh'], b['eh']), y='%.5f' % avg('y'), profit='%.2f' % ga(ref, 'profit'), n=n)
        row = lambda lab, k, f: [esc(T[lab]), f % a[k], f % b[k], chg(a[k], b[k]), f % avg(k)]
        net = table([x.format(a=a['date'], b=b['date']) for x in T['cols_pnet']], [row('r_price', 'price_usd', '%.4f'), row('r_hash', 'eh', '%.1f'), row('r_yield', 'y', '%.5f'), row('r_usd', 'usd', '%.4f')])
        gt = table(T['cols_pgpu'], [[esc(nm), '%.2f' % ga(nm, 'prl'), '%.2f' % ga(nm, 'rev'), '%.2f' % ga(nm, 'pw'), '%.2f' % ga(nm, 'profit')] for nm in names])
        evs = ['%s: %s' % (HIST[i]['date'], esc(t)) for i in idxs for t in evtext(EVENTS[i])]
        rest = '<h2>%s</h2>\n%s\n<h2>%s</h2>\n%s\n<p class="note">%s</p>\n<h2>%s</h2>\n%s\n' % (esc(T['h_pnet']), net, esc(T['h_pgpu']), gt, esc(T['gpu_note']), esc(T['h_pdays']), hist_table(recs))
        if evs: rest += '<h2>%s</h2>\n%s\n' % (esc(T['h_pevents']), ul(evs))
        rest += '<h2>%s</h2>\n<p>%s</p>\n%s' % (esc(T['h_about']), esc(T['p_about'].format(n=n)), calc)
        mk(pid, path, nav, title, h1, lead, rest, b['date'], seq)
    last = HIST[-1]['d']; weeks, months = [], []
    groups = {}
    for i, r in enumerate(HIST): groups.setdefault(('w',) + tuple(r['d'].isocalendar()[:2]), []).append(i); groups.setdefault(('m', r['d'].year, r['d'].month), []).append(i)
    for key in sorted(groups):
        idxs = groups[key]; recs = [HIST[i] for i in idxs]
        if key[0] == 'w':
            mon = datetime.date.fromisocalendar(key[1], key[2], 1); sun = mon + datetime.timedelta(days=6)
            if last > sun and len(recs) >= 3:
                f = dict(a=mon.isoformat(), b=sun.isoformat())
                period('report-w-%d-w%02d' % key[1:], '/reports/weekly/%d-w%02d' % key[1:], T['w_nav'].format(**f), T['w_title'].format(**f), T['w_h1'].format(**f), recs, idxs, weeks)
        else:
            if (last.year, last.month) > key[1:] and len(recs) >= 10:
                ym = '%d-%02d' % key[1:]
                period('report-m-' + ym, '/reports/monthly/' + ym, T['m_nav'].format(ym=ym), T['m_title'].format(ym=ym), T['m_h1'].format(ym=ym), recs, idxs, months)
    # 索引页
    r = HIST[-1]; g4 = r['gb'].get('RTX 4090') or r['g'][0]
    lead = T['idx_lead'].format(date=r['date'], **{'yield': '%.5f' % r['y']}, usd='%.4f' % r['usd'], profit='%.2f' % g4['profit'])
    lst = lambda seq, none: ul('<a href="#%s">%s</a>' % (p['id'], esc(p['nav'])) for p in reversed(seq)) if seq else '<p>%s</p>' % esc(none)
    evs = ['<a href="#report-d-%s">%s</a>: %s' % (HIST[i]['date'], HIST[i]['date'], esc(t)) for i in range(len(HIST) - 1, -1, -1) for t in evtext(EVENTS[i])][:40]
    rest = '<h2>%s</h2>\n%s\n<h2>%s</h2>\n%s\n<h2>%s</h2>\n%s\n<h2>%s</h2>\n%s\n<p class="note">%s</p>' % (
        esc(T['h_days']), hist_table(HIST[::-1]), esc(T['h_weeks']), lst(weeks, T['weeks_none']), esc(T['h_months']), lst(months, T['months_none']),
        esc(T['h_events']), ul(evs) if evs else '<p>%s</p>' % esc(T['events_none']), esc(T['idx_note'].format(first=HIST[0]['date'])))
    idx = mk('report-index', '/reports/', T['idx_nav'], T['idx_title'], T['idx_h1'], lead, rest, r['date'], [])
    idx['seq'] = None
    # 侧栏只列索引页和最近的几份，其余从索引页进入
    show = [idx] + days[-7:][::-1] + weeks[-4:][::-1] + months[-6:][::-1]
    for p in show: p['hide'] = False
    new = show + [p for p in days + weeks + months if p['hide']]
    at = max(i for i, p in enumerate(L['pages']) if p['sec'] == 'network') + 1
    L['pages'][at:at] = new
    L['by'].update({p['id']: p for p in new})

for _L in LANGS.values(): add_reports(_L)

def rel(from_dir, to_dir):
    r = posixpath.relpath('/' + to_dir, '/' + from_dir)
    return ('' if r == '.' else r + '/')

def cut(s, n):
    return s if len(s) <= n else s[:n - 1].rstrip() + '…'

# ---------- 结构化数据 ----------
def jsonld(L, p):
    lang, ui = L['lang'], L['ui']
    url = '%s/%s' % (SITE, p['dir'])
    name = cfg['site_name'][lang]
    out = []
    secname = dict(map(tuple, ui['sections'])).get(p['sec'], '')
    crumbs = [(ui['breadcrumb_home'], '%s/%s/' % (SITE, lang))]
    if p['id'] != 'home':
        first = next((x for x in L['pages'] if x['sec'] == p['sec'] and not x['id'].startswith('faq-') and not x.get('hide')), None)
        if first and first['id'] != p['id'] and secname: crumbs.append((secname, '%s/%s' % (SITE, first['dir'])))
        crumbs.append((p['h1'], url))
    out.append({'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': u} for i, (n, u) in enumerate(crumbs)]})
    text = strip_tags(re.sub(r'<h1>.*?</h1>', '', p['body'], flags=re.S))
    if p['id'] == 'home':
        out.append({'@context': 'https://schema.org', '@type': 'WebSite', 'name': name, 'url': '%s/%s/' % (SITE, lang), 'inLanguage': ui['hreflang'], 'description': p['desc']})
    elif p['id'].startswith('faq-'):
        out.append({'@context': 'https://schema.org', '@type': 'FAQPage', 'inLanguage': ui['hreflang'], 'mainEntity': [
            {'@type': 'Question', 'name': p['h1'], 'acceptedAnswer': {'@type': 'Answer', 'text': cut(text, 1800)}}]})
    else:
        steps = re.findall(r'<h3>([^<]*?)</h3>(.*?)(?=<h3>|<h2>|$)', p['body'], re.S)
        steps = [(strip_tags(a), strip_tags(b)) for a, b in steps if re.match(r'\s*(第\s*\d+\s*步|Step\s*\d+|Шаг\s*\d+|Paso\s*\d+|Passo\s*\d+|Bước\s*\d+|Adım\s*\d+|\d+\s*단계|ステップ\s*\d+|\d+\.)', a)]
        if len(steps) >= 3:
            out.append({'@context': 'https://schema.org', '@type': 'HowTo', 'name': p['h1'], 'description': p['desc'], 'inLanguage': ui['hreflang'],
                        'step': [{'@type': 'HowToStep', 'position': i + 1, 'name': a, 'text': cut(b, 900) or a} for i, (a, b) in enumerate(steps)]})
        out.append({'@context': 'https://schema.org', '@type': 'TechArticle', 'headline': cut(p['h1'], 110), 'description': p['desc'],
                    'inLanguage': ui['hreflang'], 'dateModified': p.get('date', TODAY), 'mainEntityOfPage': url,
                    'author': {'@type': 'Organization', 'name': name}, 'publisher': {'@type': 'Organization', 'name': name}})
    return '\n'.join('<script type="application/ld+json">%s</script>' % json.dumps(o, ensure_ascii=False) for o in out)

# ---------- 页面 ----------
def render(L, p):
    lang, ui, pages, by = L['lang'], L['ui'], L['pages'], L['by']
    here = p['dir']; root = rel(here, '')
    link = lambda q: rel(here, q['dir']) or './'
    sec_pages = lambda k: [x for x in pages if x['sec'] == k and not x['id'].startswith('faq-') and not x.get('hide')]
    faqs = [x for x in pages if x['id'].startswith('faq-')]
    cats = []
    for x in faqs:
        if x['cat'] not in cats: cats.append(x['cat'])
    a = lambda q, cls='': '<a%s href="%s">%s</a>' % (cls, link(q), esc(q['nav']))
    body = p['body']
    # 站内链接 #id -> 真实路径
    def fix(m):
        t = by.get(m.group(1))
        assert t, 'broken link #%s on %s' % (m.group(1), p['id'])
        return 'href="%s"' % link(t)
    body = re.sub(r'href="#([a-z0-9-]+)"', fix, body)
    body = body.replace('{{root}}', root)
    # 首页和问答索引的动态区块
    if p['id'] == 'home':
        body = body.replace('<ul class="ql" id="hot"></ul>', '<ul class="ql">%s</ul>' % ''.join('<li>%s</li>' % a(x) for x in faqs if x['hot']))
        d = ''
        for k, nm in ui['sections']:
            if k == 'home': continue
            items = ''.join(a(x) for x in sec_pages(k))
            if k == 'faq': items += ''.join('<a href="%s">%s%s</a>' % (link(by['faq']), esc(c), esc(ui['faq_cat_suffix'])) for c in cats)
            if items: d += '<div><h3>%s</h3>%s</div>' % (esc(nm), items)
        body = body.replace('<div id="dir" class="dir wide"></div>', '<div class="dir wide">%s</div>' % d)
    if p['id'] == 'faq':
        idx = ''.join('<h2>%s</h2><ul class="ql">%s</ul>' % (esc(c), ''.join('<li>%s</li>' % a(x) for x in faqs if x['cat'] == c)) for c in cats)
        body = body.replace('<div id="faqidx" class="wide"></div>', '<div class="wide">%s</div>' % idx)
    # 计算器默认值来自每日数据
    extra_js = ''
    if 'id="c-gpu"' in body:
        body = re.sub(r'(id="c-p" type="number" value=")[^"]*', r'\g<1>%.2f' % price, body)
        body = re.sub(r'(id="c-y" type="number" value=")[^"]*', r'\g<1>%.5f' % yield_th, body)
        body = re.sub(r'(id="c-f" type="number" value=")[^"]*', r'\g<1>%s' % TOK['kfee_pps'], body)
        body = body.replace('<select id="c-gpu">', '<select id="c-gpu" data-custom="%s">' % esc(ui['custom']))
        ct = dict(ui['calc'], days=ui['days'])
        extra_js = '<script>window.GPUS=%s;window.CALC_T=%s;</script>' % (json.dumps(gpus, ensure_ascii=False), json.dumps(ct, ensure_ascii=False))
    if 'id="e-t"' in body:
        body = re.sub(r'(id="e-t" type="number" value=")[^"]*"', r'\g<1>%d" data-yi="%s"' % (height, esc(ui.get('yi', ''))), body)
    # 问答编号
    if p.get('qn'): body = body.replace('<h1>', '<h1><span class="qn">Q%02d</span>' % p['qn'], 1)
    # 页内目录
    h2s = re.findall(r'<h2>(.*?)</h2>', body, re.S)
    if len(h2s) >= 4:
        n = [0]
        def addid(m):
            n[0] += 1; return '<h2 id="s%d">%s</h2>' % (n[0], m.group(1))
        body = re.sub(r'<h2>(.*?)</h2>', addid, body, flags=re.S)
        toc = '<nav class="toc"><b>%s</b><ol>%s</ol></nav>' % (esc(ui['toc']), ''.join('<li><a href="#s%d">%s</a></li>' % (i + 1, esc(strip_tags(h))) for i, h in enumerate(h2s)))
        body = re.sub(r'(<p class="lead">.*?</p>)', lambda m: m.group(1) + '\n' + toc, body, count=1, flags=re.S)
    # 面包屑、更新日期、上一篇下一篇
    secname = dict(map(tuple, ui['sections'])).get(p['sec'], '')
    crumb = ''
    if p['id'] != 'home':
        first = (sec_pages(p['sec']) or [p])[0]
        crumb = '<p class="crumb"><a href="%s">%s</a> › %s%s</p>' % (link(by['home']), esc(ui['breadcrumb_home']),
                 ('<a href="%s">%s</a> › ' % (link(first), esc(secname))) if first['id'] != p['id'] and secname else '', esc(p['h1']))
    seq = faqs if p['id'].startswith('faq-') else (p['seq'] if p.get('seq') else sec_pages(p['sec']))
    pn = ''
    if p in seq and len(seq) > 1:
        i = seq.index(p)
        pv = '<a href="%s"><span>%s</span>%s</a>' % (link(seq[i - 1]), esc(ui['prev']), esc(seq[i - 1]['nav'])) if i > 0 else ''
        nx = '<a class="nx" href="%s"><span>%s</span>%s</a>' % (link(seq[i + 1]), esc(ui['next']), esc(seq[i + 1]['nav'])) if i < len(seq) - 1 else ''
        pn = '<nav class="pn">%s%s</nav>' % (pv, nx)
    body = re.sub(r'(</h1>)', r'\1\n<p class="upd">%s %s</p>' % (esc(ui['updated']), p.get('date', TODAY)), body, count=1)
    body = body.replace('<p class="lead">', '<p class="lead" data-lead="%s">' % esc(ui['lead_label']))
    # 导航
    tabs = ''
    for k, nm in ui['sections']:
        sp = sec_pages(k)
        if sp: tabs += '<a%s href="%s">%s</a>' % (' class="on"' if k == p['sec'] else '', link(sp[0]), esc(nm))
    side = ''
    if p['sec'] not in ('home',):
        side = '<h4>%s</h4>' % esc(secname) + ''.join(a(x, ' class="on"' if x is p else '') for x in sec_pages(p['sec']))
        if p['sec'] == 'faq':
            for c in cats:
                side += '<h5>%s</h5>' % esc(c) + ''.join(a(x, ' class="on"' if x is p else '') for x in faqs if x['cat'] == c)
    t = ui['tape']
    tape = ''.join('<span><i>%s</i><b>%s</b></span>' % (esc(k), v) for k, v in [
        (t['nethash'], TOK['nethash_eh'] + ' EH/s'), (t['height'], TOK['height']), (t['reward'], TOK['reward'] + ' PEARL'),
        (t['yield'], TOK['yield'] + ' PEARL'), (t['price'], '$' + lp(1, '%.4f' % price, 4))]) + '<span><i>%s</i>%s</span>' % (esc(t['date']), TOK['date'])
    sp = cfg['sponsor']
    if sp.get('logo'):
        dark = '<source srcset="%s%s" media="(prefers-color-scheme: dark)">' % (root, esc(sp['logo_dark'])) if sp.get('logo_dark') else ''
        logo = '<picture>%s<img src="%s%s" alt="%s" width="75" height="29"></picture>' % (dark, root, esc(sp['logo']), esc(sp['name']))
        if sp.get('logo_suffix'): logo += '<span class="sfx">%s</span>' % esc(sp['logo_suffix'])
    else:
        logo = '<span class="logo">%s</span>' % esc(sp['name'])
    spo = lambda label: '<a class="spo" href="%s" rel="sponsored noopener">%s %s</a>' % (esc(sp['url']), esc(label), logo)
    # 多语言
    alts = [(lg, LL['ui'], LL['by'][p['id']]) for lg, LL in LANGS.items() if p['id'] in LL['by']]
    hreflang = ''.join('<link rel="alternate" hreflang="%s" href="%s/%s">\n' % (u['hreflang'], SITE, q['dir']) for lg, u, q in alts)
    xd = next((q for lg, u, q in alts if lg == 'en'), None) or next((q for lg, u, q in alts if lg == DEF), None)
    if xd: hreflang += '<link rel="alternate" hreflang="x-default" href="%s/%s">\n' % (SITE, xd['dir'])
    langsw = ''
    if len(alts) > 1:
        langsw = '<details class="lang"><summary>%s</summary><div>' % esc(ui['name']) + ''.join('<a href="%s" hreflang="%s"%s>%s</a>' % (rel(here, q['dir']) or './', u['hreflang'], ' aria-current="true"' if lg == lang else '', esc(u['name'])) for lg, u, q in alts) + '</div></details>'
    v = cfg.get('verification', {}); an = cfg.get('analytics', {})
    ver = ''.join('<meta name="%s" content="%s">\n' % (n, esc(v[k])) for k, n in [('google', 'google-site-verification'), ('bing', 'msvalidate.01'), ('yandex', 'yandex-verification')] if v.get(k))
    track = ''
    if an.get('cloudflare_token'):
        track += '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token": "%s"}\'></script>\n' % esc(an['cloudflare_token'])
    if an.get('ga4_id'):
        g = esc(an['ga4_id'])
        track += '<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script>\n<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());gtag("config","%s");</script>\n' % (g, g)
    url = '%s/%s' % (SITE, here)
    desc = cut(p['desc'], 155)
    name = cfg['site_name'][lang]
    return '''<!DOCTYPE html>
<html lang="{hl}" data-root="{root}" data-lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
{hreflang}<meta property="og:type" content="{ogtype}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="{name}">
<meta property="og:locale" content="{ogl}">
<meta name="twitter:card" content="summary">
<meta name="robots" content="index,follow,max-snippet:-1">
{ver}<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}assets/site.css?v={av}">
{ld}
</head>
<body>
<div class="tape">{tape}</div>
<header class="mast">
<a class="brand" href="{home}">{name}</a>
<span class="sub">{tagline}</span>
{spo_top}
{langsw}
<input id="q" type="search" placeholder="{ph}" aria-label="{ph}" data-none="{none}" autocomplete="off">
</header>
<nav id="tabs">{tabs}</nav>
<div id="sr" hidden></div>
<div class="wrap{solo}">
<aside><button id="tog" type="button">{thissec}</button><nav id="nav">{side}</nav></aside>
<main>
{crumb}
<article class="pg" id="{pid}">
{body}
</article>
{pn}
</main>
</div>
<p class="foot">{spo_foot}<br>{name} · {foot} · {upd} {today}{contact}</p>
{extra_js}<script src="{root}assets/site.js?v={av}" defer></script>
{track}</body>
</html>
'''.format(av=VER, hl=ui['htmllang'], root=root, lang=lang, title=esc(p['title']), desc=esc(desc), url=url, hreflang=hreflang,
           ogtype='website' if p['id'] == 'home' else 'article', name=esc(name), ogl=ui['oglocale'], ver=ver, ld=jsonld(L, p), tape=tape,
           home=link(by['home']), tagline=esc(cfg['tagline'].get(lang, '')), spo_top=spo(ui['sponsor']), langsw=langsw,
           ph=esc(ui['search_ph']), none=esc(ui['search_none']), tabs=tabs, solo=' solo' if not side else '', thissec=esc(ui['this_section']),
           side=side, crumb=crumb, pid=p['id'], body=body, pn=pn, spo_foot=spo(ui['sponsor_foot']), foot=esc(ui['foot']),
           upd=esc(ui['updated']), today=TODAY, contact=(' · <a href="mailto:%s">%s</a>' % (esc(cfg['contact_email']), esc(cfg['contact_email']))) if cfg.get('contact_email') else '',
           extra_js=extra_js, track=track)

def to_text(body):
    """把页面正文转成给 AI 读的纯文本 Markdown。"""
    b = body
    b = re.sub(r'<pre>(.*?)</pre>', lambda m: '\n```\n' + html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip('\n') + '\n```\n', b, flags=re.S)
    b = re.sub(r'<h1>(.*?)</h1>', lambda m: '\n# ' + strip_tags(m.group(1)) + '\n', b, flags=re.S)
    b = re.sub(r'<h2[^>]*>(.*?)</h2>', lambda m: '\n## ' + strip_tags(m.group(1)) + '\n', b, flags=re.S)
    b = re.sub(r'<h3[^>]*>(.*?)</h3>', lambda m: '\n### ' + strip_tags(m.group(1)) + '\n', b, flags=re.S)
    b = re.sub(r'<tr>(.*?)</tr>', lambda m: '| ' + ' | '.join(strip_tags(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', m.group(1), re.S)) + ' |\n', b, flags=re.S)
    b = re.sub(r'<li[^>]*>', '\n- ', b)
    b = re.sub(r'</(p|div|ul|ol|table|nav)>', '\n', b)
    b = re.sub(r'<(script|select|label|input)[^>]*>.*?</\1>|<input[^>]*>', '', b, flags=re.S)
    parts = re.split(r'(```.*?```)', b, flags=re.S)
    parts = [x if x.startswith('```') else html.unescape(re.sub(r'<[^>]+>', '', x)) for x in parts]
    t = ''.join(parts)
    t = '\n'.join(l.rstrip() for l in t.split('\n'))
    return re.sub(r'\n{3,}', '\n\n', t).strip()

# ---------- 生成 ----------
DIST = J('dist')
shutil.rmtree(DIST, ignore_errors=True)
os.makedirs(J('dist', 'assets'))
for f in os.listdir(J('static')):
    src = J('static', f)
    (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, J('dist', 'assets', f))
wr(J('dist', 'assets', 'favicon.svg'), '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="#0c0c0c"/><circle cx="16" cy="16" r="9" fill="#f5b301"/><circle cx="13" cy="13" r="3" fill="#fff" opacity=".55"/></svg>')
wr(J('dist', 'assets', 'data.json'), json.dumps(dict(data, yield_per_th=yield_th), ensure_ascii=False, indent=1))

sm, count = [], 0
for lang, L in LANGS.items():
    ui = L['ui']
    for p in L['pages']:
        wr(J('dist', p['dir'], 'index.html'), render(L, p)); count += 1
        alts = ''.join('<xhtml:link rel="alternate" hreflang="%s" href="%s/%s"/>' % (LL['ui']['hreflang'], SITE, LL['by'][p['id']]['dir']) for LL in LANGS.values() if p['id'] in LL['by'])
        pr = '1.0' if p['id'] == 'home' else ('0.9' if p['sec'] in ('mining', 'trade') else '0.7')
        sm.append('<url><loc>%s/%s</loc><lastmod>%s</lastmod><changefreq>%s</changefreq><priority>%s</priority>%s</url>' % (SITE, p['dir'], p.get('date', TODAY), 'daily' if p['sec'] in ('home', 'mining', 'hardware', 'network') or p['id'] == 'report-index' else ('yearly' if p.get('date') else 'weekly'), pr, alts))
    # 搜索索引
    wr(J('dist', 'assets', 'search-%s.json' % lang), json.dumps([{'u': p['dir'], 't': p['h1'], 'x': cut(strip_tags(p['body']), 1200)} for p in L['pages'] if not p.get('hide')], ensure_ascii=False))
    # 给 AI 搜索的文本
    name = cfg['site_name'][lang]; home = L['by']['home']
    idx = ['# %s' % name, '', '> %s' % home['desc'], '', ui['llms_intro'].format(date=data['date'], url='%s/%s/llms-full.txt' % (SITE, lang)), '']
    for k, nm in ui['sections']:
        sp = [x for x in L['pages'] if x['sec'] == k and not x.get('hide')]
        if not sp: continue
        idx += ['## %s' % nm, ''] + ['- [%s](%s/%s): %s' % (x['h1'], SITE, x['dir'], cut(x['desc'], 110)) for x in sp] + ['']
    wr(J('dist', lang, 'llms.txt'), '\n'.join(idx))
    full = ['# %s' % name, '', ui['llms_full_intro'].format(url='%s/%s/' % (SITE, lang), date=data['date'], today=TODAY), '']
    for p in L['pages']:
        if p.get('hide'): continue
        full += ['---', 'URL: %s/%s' % (SITE, p['dir']), '', to_text(L['by'][p['id']]['body'].replace('{{root}}', '')), '']
    wr(J('dist', lang, 'llms-full.txt'), '\n'.join(full))

D = LANGS[DEF]
shutil.copy(J('dist', DEF, 'llms.txt'), J('dist', 'llms.txt'))
shutil.copy(J('dist', DEF, 'llms-full.txt'), J('dist', 'llms-full.txt'))
wr(J('dist', 'sitemap.xml'), '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n%s\n</urlset>\n' % '\n'.join(sm))
bots = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-SearchBot', 'PerplexityBot', 'Google-Extended', 'Applebot-Extended', 'Bingbot', 'YandexBot', 'Baiduspider']
wr(J('dist', 'robots.txt'), 'User-agent: *\nAllow: /\n\n' + ''.join('User-agent: %s\nAllow: /\n\n' % b for b in bots) + 'Sitemap: %s/sitemap.xml\n' % SITE)
langs_js = json.dumps({LL['ui']['hreflang'].lower().split('-')[0]: lg for lg, LL in LANGS.items()})
wr(J('dist', 'index.html'), '''<!DOCTYPE html>
<html lang="%s"><head><meta charset="utf-8"><title>%s</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="canonical" href="%s/%s/">
<meta http-equiv="refresh" content="0;url=%s/">
<script>var m=%s,l=(navigator.language||"").toLowerCase().split("-")[0];location.replace((m[l]||"%s")+"/");</script>
</head><body><p>%s</p></body></html>
''' % (D['ui']['htmllang'], esc(cfg['site_name'][DEF]), SITE, DEF, DEF, langs_js, DEF,
       ' · '.join('<a href="%s/">%s</a>' % (lg, esc(LL['ui']['name'])) for lg, LL in LANGS.items())))
home = D['by']['home']
nf = dict(home, id='notfound', sec='home', h1=D['ui']['notfound_h'], title=D['ui']['notfound_h'], desc=D['ui']['notfound_p'], dir=DEF + '/',
          body='<h1>%s</h1>\n<p class="lead">%s</p>\n<p><a href="./">%s</a></p>' % (esc(D['ui']['notfound_h']), esc(D['ui']['notfound_p']), esc(D['ui']['breadcrumb_home'])))
page404 = render(D, nf).replace('data-root="../"', 'data-root="/"').replace('="../assets/', '="/assets/').replace('href="./"', 'href="/%s/"' % DEF)
page404 = re.sub(r'href="(?!https?:|/|#|mailto:)([^"]*)"', lambda m: 'href="/%s/%s"' % (DEF, m.group(1)), page404).replace('<meta name="robots" content="index,follow,max-snippet:-1">', '<meta name="robots" content="noindex">')
wr(J('dist', '404.html'), page404)
wr(J('dist', '_headers'), '/assets/*\n  Cache-Control: public, max-age=86400\n/*.txt\n  Content-Type: text/plain; charset=utf-8\n')
print('built %d pages, %d languages, data %s -> %s' % (count, len(LANGS), data['date'], DIST))
