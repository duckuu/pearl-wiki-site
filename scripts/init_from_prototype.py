# 一次性脚本：把单页样板拆成内容源文件 content/zh.html 和 static/site.css
import re,sys
src=open(sys.argv[1],encoding='utf-8').read()
s=src
warn=[]
def rep(a,b):
    global s
    if a not in s: warn.append(a[:40])
    s=s.replace(a,b)
def setlead(i,text):
    global s
    s,n=re.subn(r'(<article class="pg" id="%s"[^>]*>\s*<h1>.*?</h1>\s*<p class="lead">).*?(</p>)'%i,lambda m:m.group(1)+text+m.group(2),s,count=1,flags=re.S)
    if not n: warn.append('lead '+i)
def settable(i,head,marker):
    global s
    a=s.index('<article class="pg" id="%s"'%i); e=s.index('</article>',a)
    seg=s[a:e]; seg2,n=re.subn(r'<div class="tw wide"><table>\s*<tr><th>%s</th>.*?</table></div>'%head,marker,seg,count=1,flags=re.S)
    if not n: warn.append('table '+i)
    s=s[:a]+seg2+s[e:]
# 数据来源改为 Kryptex + BigONE
s=re.sub(r'<p class="note">页面顶部黑底一行是.*?</p>','<p class="note">页面顶部黑底一行的全网数据来自 Kryptex 矿池公开接口，币价来自 BigONE，每天更新一次。当前数据日期 {{date}}。</p>',s,count=1,flags=re.S)
s=re.sub(r'<p class="note">默认币价和产出是.*?</p>','<p class="note">默认币价取自 BigONE，每 TH/s 日产出按 Kryptex 矿池接口的全网算力和区块奖励计算，数据日期 {{date}}，都可以自己改。显卡算力预设取自 WhatToMine。静态回本假设币价和难度不变，实际难度一直在涨，只能当上限参考。</p>',s,count=1,flags=re.S)
rep('<td>hashrate.no（10 月 27 日）</td>','<td>第三方榜单（10 月 27 日）</td>')
rep('<td>hashrate.no、WhatToMine 等矿业数据站</td>','<td>WhatToMine 等矿业数据站</td>')
rep('用 WhatToMine 或 hashrate.no 按你的显卡型号看当天排名最直接。','用 WhatToMine 这类收益对比网站，按你的显卡型号看当天排名最直接。')
s=re.sub(r'<li>网络数据和产出：.*?</li>','<li>网络数据（全网算力、区块高度、区块奖励、矿池费率）：<a href="https://pool.kryptex.com/prl">Kryptex 矿池</a>公开接口，每天更新</li>\n<li>币价：<a href="https://big.one">BigONE</a> PEARL/USDT，每天更新</li>',s,count=1,flags=re.S)
# Kryptex 费率（接口 2026-12-12 返回 PPS+ 3%）
rep('<td>PPS+ 2%，SOLO 1%（2026-09-27 矿池接口实测）；矿池文章自述 1%</td>','<td>PPS+ {{kfee_pps}}%，SOLO {{kfee_solo}}%（矿池接口，{{date}}）；2026 年 9 月为 PPS+ 2%</td>')
rep('它的 PPS+ 模式实测费率是 2%，比一些小矿池高，换来的是每天收益平稳。','它的 PPS+ 模式费率目前是 {{kfee_pps}}%，比一些小矿池高，换来的是每天收益平稳。')
rep('各矿池费率（Kryptex 已按实测改为 PPS+ 2%，其余仍主要来自一家矿池的对比文章）','各矿池费率（Kryptex 的费率每天从矿池接口读取，其余仍主要来自一家矿池的对比文章）')
# BigONE 现货手续费
rep('<tr><td>提现手续费</td><td>0.02 PEARL</td></tr>','<tr><td>提现手续费</td><td>0.02 PEARL</td></tr>\n<tr><td>现货手续费</td><td>0.2%，VIP 4 及以上降到 0.1%</td></tr>')
rep('<li><b>充提参数。</b>充值 10 个确认到账，约半小时；最小充值 0.00000001 PEARL；提现手续费 0.02 PEARL。</li>','<li><b>充提参数。</b>充值 10 个确认到账，约半小时；最小充值 0.00000001 PEARL；提现手续费 0.02 PEARL。</li>\n<li><b>现货手续费。</b>0.2%，达到 VIP 4 后降到 0.1%。</li>')
# 数据驱动的段落和表格
setlead('mining-profitability','按 {{date}} 的数据，每 TH/s 每天约产出 {{yield}} PEARL，折合约 {{usd_per_th}} 美元。自有显卡在电价 0.10 美元/度时仍有利润，租卡大多不划算。')
settable('mining-profitability','显卡','<!--GPU_PROFIT-->')
rep('币价 1.54 美元、电价 0.10 美元/度，未扣矿池费和矿工抽水。本站按快照自行计算。','币价 {{price}} 美元、电价 0.10 美元/度，未扣矿池费和矿工抽水。本站按 {{date}} 的数据自动计算。')
settable('hardware-ranking','显卡','<!--GPU_RANK-->')
s=re.sub(r'PEARL/天和利润按 12 月 11 日快照（.*?）计算','PEARL/天和利润按 {{date}} 的数据（{{yield}} PEARL/TH/s、{{price}} 美元、电价 0.10 美元/度）计算',s,count=1)
setlead('mining-solo-vs-pool','几张卡的规模选矿池。按当前全网约 {{nethash_eh}} EH/s、每天约 {{blocks_day}} 个块计算，单张 RTX 4090 solo 平均要 {{solo1}} 天左右才出一个块。')
settable('mining-solo-vs-pool','规模','<!--SOLO-->')
rep('一个块目前奖励约 2,103 PEARL，约合 3,200 美元。','一个块目前奖励约 {{reward}} PEARL，约合 {{reward_usd}} 美元。')
setlead('network-stats','{{date}}：全网算力约 {{nethash_eh}} EH/s，区块高度 {{height}}，区块奖励约 {{reward}} PEARL，目标出块间隔 194 秒，每天新增约 {{emission_wan}} 万枚。数据来自 Kryptex 矿池接口，每天更新。')
setlead('faq-daily-yield','按 {{date}} 的数据：RTX 5090 约 {{d5090}} 枚，RTX 4090 约 {{d4090}} 枚，RTX 3080 约 {{d3080}} 枚。')
rep('算法是算力（TH/s）乘以 0.00994。','算法是算力（TH/s）乘以 {{yield}}。')
setlead('faq-solo','大约 100 张 RTX 4090 的规模才能平均 {{solo100}} 天出一个块。单张 4090 平均要 {{solo1}} 天。')
rep('一个块约 2,103 PEARL。','一个块约 {{reward}} PEARL。')
arts=[m.group(0) for m in re.finditer(r'<article class="pg" id="([^"]+)".*?</article>',s,re.S) if m.group(1)!='results']
open('content/zh.html','w',encoding='utf-8').write('\n\n'.join(arts)+'\n')
css='\n'.join(re.findall(r'<style>(.*?)</style>',src,re.S))
open('static/proto.css','w',encoding='utf-8').write(css)
print(len(arts),'articles; warnings:',warn)
