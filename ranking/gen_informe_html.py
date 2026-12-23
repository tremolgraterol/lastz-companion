"""Informe semanal en HTML interactivo: tabla completa + filtros.

Uso: python -u gen_informe_html.py [--fecha 2026-12-20]
Lee historial/<fecha>/baremo.csv -> historial/<fecha>/informe.html
"""
import csv, sys, os, json, datetime, html
import bot

fecha = sys.argv[sys.argv.index('--fecha') + 1] if '--fecha' in sys.argv else datetime.date.today().isoformat()
hdir = os.path.join(bot.BASE_DIR, 'historial', fecha)
rows = list(csv.DictReader(open(os.path.join(hdir, 'baremo.csv'), encoding='utf-8-sig')))

TEMPLATE = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Informe ALLIANCE — __FECHA__</title>
<style>
  :root{--bg:#282c34;--panel:#2c313a;--field:#21252b;--fg:#abb2bf;--dim:#7f848e;
        --acc:#61afef;--ok:#98c379;--alert:#e06c75;--gold:#e5c07b;--chat:#56b6c2;--b:#c678dd;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 "Segoe UI",Arial,sans-serif}
  header{padding:18px 24px;border-bottom:1px solid #3e4451}
  h1{margin:0;font-size:20px;color:var(--gold)}
  header p{margin:4px 0 0;color:var(--dim);font-size:12px}
  .bar{display:flex;gap:10px;flex-wrap:wrap;padding:14px 24px;background:var(--panel);
       position:sticky;top:0;z-index:5;border-bottom:1px solid #3e4451}
  input,select{background:var(--field);color:var(--fg);border:1px solid #3e4451;
       border-radius:6px;padding:7px 10px;font-size:13px;min-width:0}
  input[type=search]{flex:1;min-width:200px}
  select{max-width:170px}
  .count{color:var(--dim);font-size:12px;align-self:center;margin-left:auto}
  table{border-collapse:collapse;width:100%;table-layout:fixed}
  thead th{position:sticky;top:57px;background:var(--panel);color:var(--dim);
       font-size:11px;text-transform:uppercase;letter-spacing:.4px;
       padding:8px 6px;border-bottom:1px solid #3e4451;cursor:pointer;user-select:none;
       overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  thead th:hover{color:var(--fg)}
  thead th .ar{color:var(--acc);font-size:9px}
  td{padding:6px;border-bottom:1px solid #23262e;font-size:13px;
       overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
  tr:hover td{background:#31363f}
  .wrap{overflow-x:auto}
  .miembro{color:var(--fg);font-weight:600}
  .sug-R4{color:var(--gold);font-weight:700}
  .sug-R3{color:var(--ok)}
  .sug-R1\/R2{color:var(--dim)}
  .sug-EXENTA{color:var(--alert);font-style:italic}
  .farm{color:var(--b)}
  .delta-pos{color:var(--ok)} .delta-neg{color:var(--alert)}
  .pts{color:var(--chat);font-size:11px}
  details{margin:14px 24px}
  summary{cursor:pointer;color:var(--acc);font-size:13px}
  .formula{background:var(--panel);border:1px solid #3e4451;border-radius:8px;
       padding:12px 16px;font-size:12px;color:var(--dim);line-height:1.7}
  .formula b{color:var(--fg)}
  footer{padding:16px 24px;color:var(--dim);font-size:12px}
</style>
</head>
<body>
<header>
  <h1>ALLIANCE — Informe semanal</h1>
  <p>__FECHA__ · datos del ranking de alianza · baremo + puntos por parametro</p>
</header>
<div class="bar">
  <input type="search" id="q" placeholder="Buscar jugador..." oninput="filt()">
  <select id="sug" onchange="filt()">
    <option value="">Todos los cargos</option>
    <option>R4</option><option>R3</option><option>R1/R2</option><option>EXENTA</option>
  </select>
  <select id="farm" onchange="filt()">
    <option value="">Farms: todos</option>
    <option value="1">Ocultar farms</option>
    <option value="0">Solo farms</option>
  </select>
  <span class="count" id="count"></span>
</div>
<div class="wrap"><table id="t">
<thead><tr id="h"></tr></thead>
<tbody id="b"></tbody>
</table></div>
<details><summary>Formula del baremo</summary>
<div class="formula">
  <b>score</b> = semanal(25%) + matanzas(20%) + actividad(10%) + contribucion del dia(5%)
  + poder(10%) + VS semanal(30%) — cada parametro por <b>percentil</b> dentro de la alianza.<br>
  <b>R4</b>: score &ge; 70 y poder &ge; 80M · <b>R3</b>: score &ge; 45 · elegible = conexion &lt; 48h y contribuyo.<br>
  2 semanas bajo el nivel = pierde el cargo · cero contribucion semanal = expulsion con reemplazo.
</div></details>
<footer>ALLIANCE — generado por lastz-companion</footer>
<script>
const ROWS = __DATA__;
const COLS = [
  ["#","rk","num",52],["Miembro","miembro","",190],["Score","score","num",64],
  ["Cargo","sugerencia","",86],["Poder","poder","num",92],
  ["Semanal","contrib_sem","num",92],["Hoy","contrib_hoy","num",80],
  ["Matanzas","matanzas","num",90],["Dias off","dias_off","num",66],
  ["VS","rk_vs","num",44],["Farm","farm","",46],["Delta","delta","num",58]
];
let sortK="score", sortD=-1;
const nf=new Intl.NumberFormat('es');
const fnum=v=>v===''||v==null?'':nf.format(+v);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

function cell(r,c){
  const v=r[c];
  if(c==="miembro")return `<td class="miembro">${esc(v)}</td>`;
  if(c==="sugerencia")return `<td class="sug-${esc(v).replace('/','\\/')}">${esc(v)}</td>`;
  if(c==="farm")return `<td class="${v==='si'?'farm':''}">${v==='si'?'si':''}</td>`;
  if(c==="delta"){
    if(v===''||v==null)return '<td class="num dim">—</td>';
    const n=+v, cls=n>0?'delta-pos':n<0?'delta-neg':'';
    return `<td class="num ${cls}">${n>0?'+':''}${n}</td>`;
  }
  return `<td class="num">${fnum(v)}</td>`;
}
function draw(){
  const q=document.getElementById('q').value.toLowerCase();
  const sg=document.getElementById('sug').value;
  const fm=document.getElementById('farm').value;
  let rows=ROWS.filter(r=>{
    if(q && !r.miembro.toLowerCase().includes(q))return false;
    if(sg && r.sugerencia!==sg)return false;
    if(fm==='1' && r.farm==='si')return false;
    if(fm==='0' && r.farm!=='si')return false;
    return true;
  });
  rows.sort((a,b)=>{
    let x=a[sortK],y=b[sortK];
    if(sortK==='miembro'||sortK==='sugerencia'){x=String(x).toLowerCase();y=String(y).toLowerCase();}
    else{x=+x||0;y=+y||0;}
    return (x>y?1:x<y?-1:0)*sortD;
  });
  document.getElementById('b').innerHTML=rows.map((r,i)=>
    '<tr>'+COLS.map(c=>cell(r,c[1])).join('')+'</tr>').join('');
  document.getElementById('count').textContent=rows.length+' / '+ROWS.length+' miembros';
}
const h=document.getElementById('h');
COLS.forEach(c=>{
  const th=document.createElement('th');
  th.style.width=c[3]+'px';th.className=c[2];
  th.innerHTML=esc(c[0])+(sortK===c[1]?` <span class="ar">${sortD<0?'▼':'▲'}</span>`:'');
  th.onclick=()=>{if(sortK===c[1])sortD*=-1;else{sortK=c[1];sortD=c[2]==='num'?-1:1;}draw();hdr();};
  th._c=c;h.appendChild(th);
});
function hdr(){h.innerHTML='';COLS.forEach(c=>{
  const th=document.createElement('th');th.style.width=c[3]+'px';th.className=c[2];
  th.innerHTML=esc(c[0])+(sortK===c[1]?` <span class="ar">${sortD<0?'▼':'▲'}</span>`:'');
  th.onclick=()=>{if(sortK===c[1])sortD*=-1;else{sortK=c[1];sortD=c[2]==='num'?-1:1;}draw();hdr();};
  h.appendChild(th);});}
hdr();draw();
</script>
</body>
</html>
"""

out_rows = []
for r in rows:
    d = dict(r)
    for k in ('score', 'poder', 'contrib_sem', 'contrib_hoy', 'matanzas', 'dias_off',
              'rk_sem', 'rk_kills', 'rk_dia', 'rk_pow', 'rk_vs', 'score_prev', 'delta'):
        v = d.get(k, '')
        d[k] = '' if v in (None, '') else v
    out_rows.append(d)

html_out = (TEMPLATE
            .replace('__FECHA__', fecha)
            .replace('__DATA__', json.dumps(out_rows, ensure_ascii=False)))
out = os.path.join(hdir, 'informe.html')
open(out, 'w', encoding='utf-8').write(html_out)
print(f'ok -> {out} ({len(out_rows)} miembros)')
