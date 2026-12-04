"""Standalone, offline dashboard for exploring a scan's CBOM inventory."""
import json
import os
from dataclasses import asdict
from pathlib import Path
from urllib.parse import quote

from .html_reporting import _classify_cbom_vendor_source, _pqc_signal_status, _pqc_status_short_label


def write_pqc_dashboard(report, output_path: Path, detailed_report_path: Path | None = None) -> None:
    contexts = {os.path.normcase(os.path.normpath(f.path)): f.classification.context for f in report.file_reports}
    components = []
    for component in report.cbom_components:
        item = asdict(component)
        item["vendor_family"] = _classify_cbom_vendor_source(component.name)
        item["file_contexts"] = sorted({contexts.get(os.path.normcase(os.path.normpath(path)), "unknown") or "unknown" for path in component.source_files} or {"unknown"})
        components.append(item)
    detailed_link = None
    if detailed_report_path:
        try:
            detailed_link = quote(Path(os.path.relpath(detailed_report_path, output_path.parent)).as_posix(), safe="/")
        except ValueError:
            detailed_link = detailed_report_path.resolve().as_uri()
    data = {
        "root": report.root_path,
        "files": report.files_scanned,
        "findings": report.total_pqc_findings,
        "targets": report.pqc_likely_change_target_total,
        "categories": report.pqc_totals_by_category,
        "components": components,
        "detailed_report": detailed_link,
        "pqc_status_files": [
            {"path": f.path, "status": status, "label": _pqc_status_short_label(status)}
            for f in report.file_reports
            if (status := _pqc_signal_status(f)) is not None
        ],
    }
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    html = TEMPLATE.replace("__DATA__", payload)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")


TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PQC Inventory Dashboard</title><style>
:root{--navy:#102b46;--blue:#236c96;--ink:#24384a;--muted:#5c7080;--line:#d4e2ea;--paper:#f2f7fa}*{box-sizing:border-box}body{margin:0;background:linear-gradient(135deg,#e6f2f6,#f8fbfc 55%,#eaf1f5);font:15px 'Segoe UI',sans-serif;color:var(--ink)}main{max-width:1400px;margin:auto;padding:32px}h1,h2{color:var(--navy)}h1{font-size:36px;margin:4px 0}h2{font-size:18px;margin:0 0 16px}.sub{color:var(--muted)}.eyebrow{color:var(--blue);text-transform:uppercase;letter-spacing:.12em;font-weight:700;font-size:12px}.metrics,.filters{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:20px 0}.card,.metric{background:#fff;border:1px solid var(--line);border-radius:14px;padding:20px;box-shadow:0 8px 24px #102b460c}.metric strong{display:block;font-size:30px;color:var(--navy);margin-top:7px}.metric span,label{color:var(--muted);font-size:12px;font-weight:700}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}label{display:grid;gap:6px}select,input{width:100%;padding:10px;border:1px solid var(--line);border-radius:8px;background:white;font:inherit;color:var(--ink)}.barrow{display:grid;grid-template-columns:140px 1fr 36px;gap:10px;align-items:center;margin:10px 0;font-size:13px}.track{height:12px;background:#e9f1f5;border-radius:8px;overflow:hidden}.bar{height:100%;background:linear-gradient(90deg,#236c96,#56a9ad)}.tablewrap{overflow:auto;max-height:520px}table{width:100%;border-collapse:collapse;font-size:13px}th{position:sticky;top:0;background:var(--navy);color:white;text-align:left}td,th{padding:11px;border-bottom:1px solid var(--line);vertical-align:top}td{overflow-wrap:anywhere}details{max-width:400px}summary{cursor:pointer;color:var(--blue)}.pager{display:flex;align-items:center;gap:14px;margin-top:15px}button{border:1px solid var(--line);border-radius:7px;background:white;padding:8px 14px;cursor:pointer}button:disabled{opacity:.4}#count{margin-left:auto;color:var(--muted)}@media(max-width:760px){main{padding:18px}.metrics,.filters,.grid{grid-template-columns:1fr 1fr}}@media(max-width:480px){.metrics,.filters,.grid{grid-template-columns:1fr}}
</style></head><body><main><div class="eyebrow">Source code assessment</div><h1>PQC Inventory Dashboard</h1><p class="sub" id="scope"></p><p id="reportLink" hidden><a id="reportAnchor">Open detailed report</a></p>
<section class="metrics"><div class="metric"><span>Files scanned</span><strong id="files"></strong></div><div class="metric"><span>PQC findings</span><strong id="findings"></strong></div><div class="metric"><span>Likely change target files</span><strong id="targets"></strong></div><div class="metric"><span>Unique CBOM components</span><strong id="total"></strong></div></section>
<section class="grid"><div class="card"><h2>Components by ecosystem</h2><div id="ecosystemChart"></div></div><div class="card"><h2>Findings by category</h2><div id="categoryChart"></div></div></section>
<section class="card" style="margin-top:16px"><h2>PQC-capable status</h2><p class="sub">Files with explicit PQC or hybrid algorithm signals, grouped using the detailed report's file-level status. A signal does not establish that the application or runtime is protected. Documentation and test files are excluded by the report's classification.</p><div id="pqcStatus"></div></section>
<section class="card" style="margin-top:16px"><h2>Explore CBOM components</h2><p class="sub">Filters apply to components; file context matches any associated source file. Unknown includes components without matched source context. Vendor families are heuristic; the detailed report counts raw references, while this table counts unique components. Charts show the full scan.</p><div class="filters"><label>Ecosystem<select id="ecosystem"><option value="">All ecosystems</option></select></label><label>File context<select id="context"><option value="">All file contexts</option></select></label><label>Vendor / source family<select id="vendor"><option value="">All vendor families</option></select></label><label>Related category<select id="category"><option value="">All categories</option></select></label><label>Search<input id="search" type="search" placeholder="Component, version, source file"></label></div><div class="tablewrap"><table><thead><tr><th>Component</th><th>Ecosystem</th><th>Version</th><th>Vendor / source family</th><th>Related categories</th><th>Source files</th></tr></thead><tbody id="rows"></tbody></table></div><div class="pager"><button id="prev">Previous</button><button id="next">Next</button><span id="count" aria-live="polite"></span></div></section></main>
<script>const data=__DATA__;const $=id=>document.getElementById(id);const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
$('scope').textContent='Scan root: '+data.root;['files','findings','targets'].forEach(k=>$(k).textContent=data[k].toLocaleString());$('total').textContent=data.components.length.toLocaleString();if(data.detailed_report){$('reportAnchor').href=data.detailed_report;$('reportLink').hidden=false}
function options(id,values){[...new Set(values.filter(Boolean))].sort().forEach(v=>{const o=document.createElement('option');o.value=v;o.textContent=v;$(id).appendChild(o)})}options('ecosystem',data.components.map(c=>c.ecosystem));options('context',data.components.flatMap(c=>c.file_contexts));options('vendor',data.components.map(c=>c.vendor_family));options('category',data.components.flatMap(c=>c.related_categories||[]));
function chart(id,counts){const entries=Object.entries(counts).sort((a,b)=>b[1]-a[1]);const max=Math.max(1,...entries.map(e=>e[1]));$(id).innerHTML=entries.length?entries.map(([name,n])=>`<div class="barrow"><span>${esc(name)}</span><div class="track"><div class="bar" style="width:${n/max*100}%"></div></div><strong>${n}</strong></div>`).join(''):'<p class="sub">No data available.</p>'}const eco={};data.components.forEach(c=>{let k=c.ecosystem||'Unknown';eco[k]=(eco[k]||0)+1});chart('ecosystemChart',eco);chart('categoryChart',data.categories);
const statuses={};data.pqc_status_files.forEach(f=>{(statuses[f.label]??=[]).push(f.path)});$('pqcStatus').innerHTML=Object.keys(statuses).length?Object.entries(statuses).sort((a,b)=>b[1].length-a[1].length).map(([label,paths])=>`<details><summary><strong>${esc(label)}</strong> · ${paths.length} files</summary>${paths.map(p=>`<div>${esc(p)}</div>`).join('')}</details>`).join(''):'<p class="sub">No explicit PQC-capable signals were detected.</p>';
let page=0;const size=25;function render(){const q=$('search').value.toLowerCase();const rows=data.components.filter(c=>(!$('ecosystem').value||c.ecosystem===$('ecosystem').value)&&(!$('context').value||c.file_contexts.includes($('context').value))&&(!$('vendor').value||c.vendor_family===$('vendor').value)&&(!$('category').value||(c.related_categories||[]).includes($('category').value))&&JSON.stringify(c).toLowerCase().includes(q));page=Math.min(page,Math.max(0,Math.ceil(rows.length/size)-1));$('rows').innerHTML=rows.slice(page*size,(page+1)*size).map(c=>`<tr><td><strong>${esc(c.name)}</strong></td><td>${esc(c.ecosystem)}</td><td>${esc(c.version||'—')}</td><td>${esc(c.vendor_family)}</td><td>${esc((c.related_categories||[]).join(', '))}</td><td><details><summary>${(c.source_files||[]).length} source files</summary>${(c.source_files||[]).map(s=>`<div>${esc(s)}</div>`).join('')}</details></td></tr>`).join('')||'<tr><td colspan="6">No components match these filters.</td></tr>';$('count').textContent=rows.length?`${page*size+1}–${Math.min((page+1)*size,rows.length)} of ${rows.length} components`:'0 components';$('prev').disabled=page===0;$('next').disabled=(page+1)*size>=rows.length}['ecosystem','context','vendor','category','search'].forEach(id=>$(id).addEventListener('input',()=>{page=0;render()}));$('prev').onclick=()=>{page--;render()};$('next').onclick=()=>{page++;render()};render();</script></body></html>'''
