(function(){
var D=document,$=function(s){return D.querySelector(s)},root=D.documentElement.getAttribute('data-root')||'',lang=D.documentElement.getAttribute('data-lang')||'zh';
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
var lg=$('.lang');if(lg)D.addEventListener('click',function(e){if(!lg.contains(e.target))lg.removeAttribute('open')});var tog=$('#tog'),nav=$('#nav');if(tog&&nav)tog.addEventListener('click',function(){nav.classList.toggle('open')});
// 站内搜索：首次输入时加载索引
var q=$('#q'),sr=$('#sr'),idx=null,loading=false;
function run(){
  var k=q.value.trim().toLowerCase();if(!k||!idx){sr.hidden=true;return}
  var w=k.split(/\s+/),hit=[];
  for(var i=0;i<idx.length;i++){var p=idx[i],t=(p.t+' '+p.x).toLowerCase(),ok=true;for(var j=0;j<w.length;j++)if(t.indexOf(w[j])<0){ok=false;break}
    if(ok){var inT=true;for(j=0;j<w.length;j++)if(p.t.toLowerCase().indexOf(w[j])<0)inT=false;hit.push([inT?0:1,p])}}
  hit.sort(function(a,b){return a[0]-b[0]});
  sr.innerHTML='<ul>'+(hit.length?hit.slice(0,30).map(function(h){return '<li><a href="'+root+h[1].u+'">'+esc(h[1].t)+'</a></li>'}).join(''):'<li>'+esc(q.getAttribute('data-none'))+'</li>')+'</ul>';
  sr.hidden=false;
}
if(q&&sr){q.addEventListener('input',function(){
  if(idx){run();return}if(loading)return;loading=true;
  fetch(root+'assets/search-'+lang+'.json').then(function(r){return r.json()}).then(function(j){idx=j;run()}).catch(function(){loading=false});
});}
// 收益计算器
var sel=$('#c-gpu');
if(sel&&window.GPUS){
  var G=window.GPUS;
  sel.innerHTML=G.map(function(g,i){return '<option value="'+i+'"'+(g.name==='RTX 4090'?' selected':'')+'>'+esc(g.name)+'</option>'}).join('')+'<option value="-1">'+esc(sel.getAttribute('data-custom'))+'</option>';
  var v=function(id){var x=parseFloat($(id).value);return isFinite(x)?x:0},T=window.CALC_T||{};
  var calc=function(){
    var n=Math.max(1,v('#c-n')),h=v('#c-h')*n,w=v('#c-w')*n,fee=(1-v('#c-f')/100)*(1-v('#c-d')/100);
    var prl=h*v('#c-y')*fee,rev=prl*v('#c-p'),kwh=w*24/1000,pow=kwh*v('#c-e'),pro=rev-pow,c=v('#c-c');
    $('#o-prl').textContent=prl.toFixed(2);$('#o-rev').textContent='$'+rev.toFixed(2);$('#o-pow').textContent='$'+pow.toFixed(2);
    $('#o-pro').textContent=(pro<0?'-$':'$')+Math.abs(pro).toFixed(2);$('#o-be').textContent=kwh>0?(rev/kwh).toFixed(3):T.none;
    $('#o-pay').textContent=c>0?(pro>0?Math.ceil(c/pro)+' '+T.days:T.never):T.fill;
  };
  sel.addEventListener('change',function(){var g=G[+sel.value];if(g){$('#c-h').value=g.th;$('#c-w').value=g.w}calc()});
  ['#c-n','#c-h','#c-w','#c-e','#c-f','#c-d','#c-p','#c-y','#c-c'].forEach(function(id){$(id).addEventListener('input',function(){if(id==='#c-h'||id==='#c-w')sel.value='-1';calc()})});
  calc();
}
// 发行曲线
var et=$('#e-t');
if(et){var CAP=2.1e9,H=650226,yi=et.getAttribute('data-yi')||'';
  var emi=function(){var x=parseFloat(et.value),t=Math.max(1,isFinite(x)?x:1),r=CAP*H/Math.pow(t+H,2),s=CAP*t/(t+H);
    $('#e-r').textContent=r.toFixed(1);$('#e-s').textContent=yi?(s/1e8).toFixed(3)+' '+yi:Math.round(s/1e6)+' M';
    $('#e-p').textContent=(s/CAP*100).toFixed(1)+'%';$('#e-d').textContent=Math.round(r*86400/194).toLocaleString('en-US')};
  et.addEventListener('input',emi);emi();}
})();

// BigONE 实时价格：先走本站 /api/price，失败再直连 BigONE，都失败则保留每日数据
(function(){
  var D=document,fmt=function(x,d,r){if(r){x=Math.round(x/r)*r;return x.toLocaleString('en-US')}return x.toFixed(d)};
  var apply=function(p){
    if(!(p>0.001&&p<1000))return;
    [].forEach.call(D.querySelectorAll('.lp'),function(e){
      var v=parseFloat(e.getAttribute('data-k'))*p-(parseFloat(e.getAttribute('data-o'))||0);
      e.textContent=fmt(v,+e.getAttribute('data-d')||0,+e.getAttribute('data-r')||0)});
    var c=D.getElementById('c-p');
    if(c&&!c.getAttribute('data-touched')){c.value=+p.toFixed(4);c.dispatchEvent(new Event('input'))}
    D.documentElement.setAttribute('data-live','1');
  };
  var c=D.getElementById('c-p');if(c)c.addEventListener('input',function(e){if(e.isTrusted)c.setAttribute('data-touched','1')});
  var get=function(u,pick){return fetch(u,{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(pick)};
  var load=function(){
    get('/api/price',function(j){return j.price}).catch(function(){
      return get('https://big.one/api/v3/asset_pairs/PEARL-USDT/ticker',function(j){var t=j.data;return parseFloat(t.close)||(parseFloat(t.bid.price)+parseFloat(t.ask.price))/2})
    }).then(apply).catch(function(){});
  };
  load();setInterval(function(){if(!D.hidden)load()},30000);
})();
