// fetch：只处理 /api/price（从 BigONE 取 PEARL/USDT 最新价，边缘缓存 15 秒），其余请求交给静态文件。
// scheduled：每天由 Cloudflare 定时器触发 GitHub 的 daily-data 工作流（GitHub 自带的 schedule 触发率太低）。
const BIGONE = 'https://big.one/api/v3/asset_pairs/PEARL-USDT/ticker';
const DISPATCH = 'https://api.github.com/repos/duckuu/pearl-wiki-site/actions/workflows/daily.yml/dispatches';
const json = (body, status, cache) => new Response(JSON.stringify(body), {
  status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': cache, 'access-control-allow-origin': '*' } });

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname !== '/api/price') return env.ASSETS.fetch(request);
    const key = new Request(url.origin + '/api/price');
    const hit = await caches.default.match(key);
    if (hit) return hit;
    try {
      const r = await fetch(BIGONE, { headers: { accept: 'application/json', 'user-agent': 'pearlwiki/1.0' } });
      const t = (await r.json()).data;
      let p = parseFloat(t.close);
      if (!(p > 0)) p = (parseFloat(t.bid.price) + parseFloat(t.ask.price)) / 2;
      if (!(p > 0.001 && p < 1000)) throw new Error('price out of range');
      const res = json({ price: p, ts: Date.now(), source: 'BigONE PEARL/USDT' }, 200, 'public, max-age=15');
      ctx.waitUntil(caches.default.put(key, res.clone()));
      return res;
    } catch (e) {
      return json({ error: 'upstream' }, 502, 'no-store');
    }
  },

  async scheduled(event, env, ctx) {
    if (!env.GITHUB_TOKEN) { console.log('daily-data: GITHUB_TOKEN is not set, skipping'); return; }
    const r = await fetch(DISPATCH, {
      method: 'POST',
      headers: {
        authorization: 'Bearer ' + env.GITHUB_TOKEN,
        accept: 'application/vnd.github+json',
        'x-github-api-version': '2022-11-28',
        'user-agent': 'pearlwiki-cron/1.0',
        'content-type': 'application/json'
      },
      body: JSON.stringify({ ref: 'main' })
    });
    if (!r.ok) throw new Error('daily-data: GitHub dispatch failed, HTTP ' + r.status + ' ' + (await r.text()).slice(0, 300));
    console.log('daily-data: workflow dispatched, HTTP ' + r.status);
  }
};
