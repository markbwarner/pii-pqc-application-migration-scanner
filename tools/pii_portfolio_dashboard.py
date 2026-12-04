"""Build an offline PII portfolio dashboard from saved scanner exports."""
from __future__ import annotations

import argparse
import json
import ntpath
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote


def find_file(folder: Path, exact: str, pattern: str) -> Path:
    candidates = ([folder / exact] if (folder / exact).is_file() else []) + sorted(folder.glob(pattern))
    candidates = list(dict.fromkeys(candidates))
    if len(candidates) != 1:
        raise ValueError(f"expected exactly one {exact} (found {len(candidates)})")
    return candidates[0]


def link_for(paths: list[Path], output: Path) -> str | None:
    if len(paths) != 1:
        return None
    try:
        return quote(Path(os.path.relpath(paths[0], output.parent)).as_posix(), safe="/.")
    except ValueError:
        return paths[0].resolve().as_uri()


def load_run(folder: Path, output: Path) -> dict:
    date = datetime.strptime(folder.name, "%Y%m%d_%H%M%S")
    summary_path = find_file(folder, "pii-impact-summary.json", "*_pii_impact-summary_*.json")
    files_path = find_file(folder, "pii-file-reports.json", "*_pii_file-reports_*.json")
    stamps = [re.search(r"_(\d{8}_\d{6})\.json$", p.name) for p in (summary_path, files_path)]
    if any(stamps) and (not all(stamps) or any(m.group(1) != folder.name for m in stamps)):
        raise ValueError("export timestamps do not match the run folder")
    summary = json.loads(summary_path.read_text(encoding="utf-8-sig"))
    files = json.loads(files_path.read_text(encoding="utf-8-sig"))
    if not isinstance(summary, dict) or not isinstance(files, list) or "pii" not in summary.get("scan_domains", []):
        raise ValueError("invalid PII summary or file reports")
    root = summary.get("root_path")
    if not isinstance(root, str) or not root:
        raise ValueError("missing source root")
    pii_files = [f for f in files if f.get("pii_matches")]
    if len(pii_files) != summary.get("files_with_pii"):
        raise ValueError("file report count does not match PII summary")
    # Paths from Windows scans must be compared as Windows paths even on Linux.
    root_norm = ntpath.normcase(ntpath.normpath(root))
    for item in pii_files:
        path = item.get("path", "")
        try:
            if ntpath.commonpath([root_norm, ntpath.normcase(ntpath.normpath(path))]) != root_norm:
                raise ValueError("file report source path is outside the summary root")
        except ValueError as exc:
            raise ValueError("file report source path is outside the summary root") from exc
    pii = summary.get("executive_summary", {}).get("pii", {})
    owners = pii.get("likely_change_owner_summary", {})
    tables = pii.get("tables_summary", {})
    reports = [p for p in folder.glob("*.html") if "dashboard" not in p.name.lower() and ("pii" in p.name.lower() or p.name.lower() == "report.html")]
    dashboards = [p for p in folder.glob("*.html") if p.name.lower().endswith("_dashboard.html") and "pii" in p.name.lower() and folder.name in p.name]
    dba = [p for p in folder.glob("*.sql") if "dba" in p.name.lower()]
    return {"repository": folder.parent.name, "run": folder.name, "date": date.isoformat(timespec="seconds"), "root": root,
            "files": summary["files_scanned"], "pii_files": summary["files_with_pii"], "matches": summary["total_pii_matches"],
            "jdbc_markers": summary["jdbc_candidate_total"], "change_markers": summary["code_change_candidate_total"],
            "owners": owners, "complexity": pii.get("complexity_distribution", {}), "categories": summary.get("totals_by_category", {}),
            "tables": [{"name": name, "columns": data.get("columns", []), "file_count": data.get("file_count", 0)} for name, data in sorted(tables.items())],
            "report": link_for(dashboards if dashboards else reports, output),
            "report_label": "Open dashboard" if dashboards else "Open detailed report", "dba": link_for(dba, output)}


def collect_runs(inputs: Path, output: Path) -> tuple[list[dict], list[str]]:
    if not inputs.is_dir():
        raise ValueError(f"Input directory does not exist: {inputs}")
    runs, warnings = [], []
    for repo in sorted(p for p in inputs.iterdir() if p.is_dir()):
        for folder in sorted(p for p in repo.iterdir() if p.is_dir()):
            # The same inputs tree also holds PQC runs, which are not PII errors.
            if not ((folder / "pii-impact-summary.json").exists() or (folder / "pii-file-reports.json").exists() or list(folder.glob("*_pii_impact-summary_*.json")) or list(folder.glob("*_pii_file-reports_*.json"))):
                continue
            try:
                runs.append(load_run(folder, output))
            except (ValueError, KeyError, TypeError, OSError) as exc:
                warnings.append(f"{repo.name}/{folder.name}: {exc}")
    return runs, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("reports/portfolio/inputs"))
    parser.add_argument("--output", type=Path, default=Path("reports/portfolio/pii-consolidated-dashboard.html"))
    args = parser.parse_args()
    output = args.output.resolve()
    try:
        runs, warnings = collect_runs(args.input_dir.resolve(), output)
    except ValueError as exc:
        parser.error(str(exc))
    payload = json.dumps({"runs": runs, "warnings": warnings}, ensure_ascii=True).replace("<", "\\u003c")
    output.parent.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE.replace("<th>Detailed report</th>", "<th>Run dashboard / report</th>").replace("Open report</a>", "${esc(r.report_label)}</a>").replace("__DATA__", payload)
    output.write_text(html, encoding="utf-8")
    print(f"Created {output}: {len(runs)} complete PII runs, {len(warnings)} skipped runs")
    return 0


TEMPLATE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>PII Portfolio Dashboard</title><style>
:root{--ink:#17364b;--muted:#587181;--accent:#007b84;--border:#cfdee3}*{box-sizing:border-box}body{margin:0;color:var(--ink);background:linear-gradient(135deg,#e3f1ef,#f8fbfb 56%,#e6eef5);font:15px 'Segoe UI',sans-serif}main{max-width:1450px;margin:auto;padding:34px}h1{font-size:clamp(30px,4vw,44px);margin:4px 0}h2{font-size:19px;margin:0 0 12px}p{color:var(--muted);line-height:1.5}.eyebrow{text-transform:uppercase;letter-spacing:.14em;color:var(--accent);font-size:12px;font-weight:700}.toolbar,.metrics,.grid{display:grid;gap:14px;margin:18px 0}.toolbar{grid-template-columns:2fr 2fr 1fr}.metrics{grid-template-columns:repeat(5,1fr)}.grid{grid-template-columns:1fr 1fr}.card,.metric{background:white;border:1px solid var(--border);border-radius:14px;padding:18px;box-shadow:0 8px 24px #17364b0b}.metric span,label{font-size:12px;color:var(--muted);font-weight:700}.metric strong{display:block;font-size:30px;margin-top:8px}label{display:grid;gap:6px}select{font:inherit;border:1px solid var(--border);border-radius:7px;padding:9px;background:white;color:var(--ink)}.scroll{overflow:auto;max-height:480px}table{width:100%;border-collapse:collapse;font-size:13px}th{position:sticky;top:0;background:#17364b;color:white;text-align:left}td,th{padding:10px;border-bottom:1px solid var(--border);vertical-align:top}td{overflow-wrap:anywhere}a{color:#006c80}details{margin-top:14px}summary{cursor:pointer;color:var(--accent);font-weight:700}.warning{background:#fff7e8;border-left:4px solid #ca8020;padding:12px}.barrow{display:grid;grid-template-columns:minmax(110px,200px) 1fr 45px;gap:9px;align-items:center;margin:8px 0;font-size:13px}.track{background:#e8f1f1;border-radius:8px;height:11px}.bar{height:11px;background:linear-gradient(90deg,#007b84,#50b7a5);border-radius:8px}.small{font-size:12px;color:var(--muted)}@media(max-width:850px){.metrics{grid-template-columns:repeat(2,1fr)}.grid,.toolbar{grid-template-columns:1fr}}@media(max-width:500px){main{padding:18px}}
</style></head><body><main><div class="eyebrow">Sensitive data assessment · portfolio view</div><h1>PII Repository Dashboard</h1><p>Compare the latest complete scan for each repository or review past runs. Counts are scanner indicators requiring human review; matches and markers are not counts of applications or confirmed changes.</p>
<div class="toolbar card"><label>Repository<select id="repo"><option value="">All repositories</option></select></label><label>Scan run<select id="run"><option value="">Latest complete scan per repository</option></select></label><label>View<select id="view"><option value="latest">Selected scans</option><option value="history">All scan history</option></select></label></div>
<section class="metrics"><div class="metric"><span>Repositories</span><strong id="repos">0</strong></div><div class="metric"><span>Files scanned</span><strong id="files">0</strong></div><div class="metric"><span>Files with indicators</span><strong id="pii_files">0</strong></div><div class="metric"><span>PII matches</span><strong id="matches">0</strong></div><div class="metric"><span>JDBC candidate markers</span><strong id="jdbc_markers">0</strong></div></section><div id="notice" class="warning" hidden></div>
<section class="card"><h2>Repository results</h2><p class="small">Owner counts describe files, not applications. JDBC candidate markers are heuristic and require driver compatibility review. Repeated scans are excluded from current totals.</p><div class="scroll"><table><thead><tr><th>Repository</th><th>Scan date</th><th>Files</th><th>PII files</th><th>Matches</th><th>Backend / data-access owner files</th><th>JDBC candidate files</th><th>Frontend reference-only files</th><th>Detailed report</th><th>DBA SQL</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<div class="grid"><section class="card"><h2>Likely change owners</h2><div id="owners"></div></section><section class="card"><h2>Complexity distribution</h2><div id="complexity"></div></section><section class="card"><h2>Sensitive data categories</h2><div id="categories"></div></section><section class="card"><h2>Tables and sensitive columns</h2><p class="small">Heuristic SQL associations for DBA review, not a verified schema inventory.</p><div class="scroll"><table><thead><tr><th>Repository</th><th>Table</th><th>Columns</th><th>Files</th></tr></thead><tbody id="tables"></tbody></table></div></section></div><section class="card"><h2>Repository history</h2><p class="small">Differences may reflect scan scope, scanner rules, custom aliases, or source changes.</p><div id="history"></div></section></main>
<script>const data=__DATA__,$=id=>document.getElementById(id),esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));[...new Set(data.runs.map(r=>r.repository))].sort().forEach(v=>{let o=document.createElement('option');o.value=v;o.textContent=v;$('repo').appendChild(o)});
function dates(){let old=$('run').value;$('run').innerHTML='<option value="">Latest complete scan per repository</option>';[...new Set(data.runs.filter(r=>!$('repo').value||r.repository===$('repo').value).map(r=>r.run))].sort().reverse().forEach(v=>{let o=document.createElement('option');o.value=v;o.textContent=v;$('run').appendChild(o)});if([...$('run').options].some(o=>o.value===old))$('run').value=old}function selected(){let list=data.runs.filter(r=>!$('repo').value||r.repository===$('repo').value);if($('run').value)return list.filter(r=>r.run===$('run').value);if($('view').value==='history')return list;let latest={};list.forEach(r=>{if(!latest[r.repository]||r.run>latest[r.repository].run)latest[r.repository]=r});return Object.values(latest)}
function chart(id,rows,key){let counts={};rows.forEach(r=>Object.entries(r[key]).forEach(([k,v])=>counts[k]=(counts[k]||0)+v));let e=Object.entries(counts).sort((a,b)=>b[1]-a[1]),max=Math.max(1,...e.map(x=>x[1]));$(id).innerHTML=e.map(([k,v])=>`<div class="barrow"><span>${esc(k)}</span><div class="track"><div class="bar" style="width:${100*v/max}%"></div></div><strong>${v}</strong></div>`).join('')||'<p>No data available.</p>'}
function render(){let rows=selected().sort((a,b)=>a.repository.localeCompare(b.repository)||b.run.localeCompare(a.run));$('repos').textContent=new Set(rows.map(r=>r.repository)).size;['files','pii_files','matches','jdbc_markers'].forEach(k=>$(k).textContent=rows.reduce((n,r)=>n+r[k],0).toLocaleString());$('rows').innerHTML=rows.map(r=>`<tr><td><strong>${esc(r.repository)}</strong><div class="small">${esc(r.root)}</div></td><td>${esc(r.date.replace('T',' '))}</td><td>${r.files}</td><td>${r.pii_files}</td><td>${r.matches}</td><td>${(r.owners.backend_logic_owner||0)+(r.owners.data_access_owner||0)}</td><td>${r.owners.jdbc_candidate||0}</td><td>${r.owners.frontend_reference_only||0}</td><td>${r.report?`<a href="${esc(r.report)}">Open report</a>`:'Not supplied'}</td><td>${r.dba?`<a href="${esc(r.dba)}">Open SQL</a>`:'Not supplied'}</td></tr>`).join('')||'<tr><td colspan="10">No complete PII runs match this selection.</td></tr>';chart('owners',rows,'owners');chart('complexity',rows,'complexity');chart('categories',rows,'categories');$('tables').innerHTML=rows.flatMap(r=>r.tables.map(t=>`<tr><td>${esc(r.repository)}</td><td>${esc(t.name)}</td><td>${esc(t.columns.join(', '))}</td><td>${t.file_count}</td></tr>`)).join('')||'<tr><td colspan="4">No table associations found.</td></tr>';let hist=data.runs.filter(r=>!$('repo').value||r.repository===$('repo').value).sort((a,b)=>b.run.localeCompare(a.run));$('history').innerHTML=hist.map(r=>`<p><strong>${esc(r.repository)}</strong> · ${esc(r.date.replace('T',' '))} · ${r.matches} matches · ${r.pii_files} files with indicators · ${r.owners.jdbc_candidate||0} JDBC candidate files</p>`).join('')||'<p>No complete PII runs found.</p>';$('notice').hidden=!data.warnings.length&&$('view').value!=='history';$('notice').innerHTML=($('view').value==='history'?'<strong>History view:</strong> totals include multiple runs and are not current portfolio totals. ':'')+(data.warnings.length?`<details><summary>${data.warnings.length} incomplete or invalid PII runs skipped</summary>${data.warnings.map(w=>`<p>${esc(w)}</p>`).join('')}</details>`:'')}
$('repo').onchange=()=>{dates();render()};$('run').onchange=render;$('view').onchange=render;dates();render();</script></body></html>'''


if __name__ == "__main__":
    raise SystemExit(main())
