"""Build an offline PQC portfolio dashboard from saved scanner exports."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scanner.html_reporting import _pqc_signal_status, _pqc_status_short_label


def choose_file(folder: Path, exact: str, pattern: str) -> Path:
    candidates = ([folder / exact] if (folder / exact).is_file() else []) + sorted(folder.glob(pattern))
    candidates = list(dict.fromkeys(candidates))
    if len(candidates) != 1:
        raise ValueError(f"expected exactly one {exact} (found {len(candidates)})")
    return candidates[0]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def report_link(folder: Path, output: Path) -> tuple[str | None, str]:
    dashboards = [p for p in folder.glob("*.html") if p.name.lower().endswith("_dashboard.html") and folder.name in p.name]
    reports = [p for p in folder.glob("*.html") if "dashboard" not in p.name.lower() and (folder.name in p.name or p.name.lower() == "report.html")]
    # Prefer the matching per-run dashboard; legacy runs may only have a report.
    chosen = dashboards if dashboards else reports
    if len(chosen) != 1:
        return None, ""
    try:
        return quote(Path(os.path.relpath(chosen[0], output.parent)).as_posix(), safe="/."), "Open dashboard" if dashboards else "Open detailed report"
    except ValueError:
        return chosen[0].resolve().as_uri(), "Open dashboard" if dashboards else "Open detailed report"


def load_run(folder: Path, output: Path) -> dict:
    try:
        date = datetime.strptime(folder.name, "%Y%m%d_%H%M%S")
    except ValueError as exc:
        raise ValueError("run folder must use YYYYMMDD_HHMMSS") from exc
    summary_path = choose_file(folder, "impact-summary.json", "*_pqc_impact-summary_*.json")
    files_path = choose_file(folder, "file-reports.json", "*_pqc_file-reports_*.json")
    cbom_path = choose_file(folder, "cbom.json", "*_pqc_cbom_*.json")
    # Timestamped scanner outputs must come from the same named run.
    stamped = [re.search(r"_(\d{8}_\d{6})\.json$", p.name) for p in (summary_path, files_path, cbom_path)]
    stamps = [m.group(1) for m in stamped if m]
    if stamps and (len(stamps) != 3 or len(set(stamps)) != 1 or stamps[0] != folder.name):
        raise ValueError("export timestamps do not match the run folder")
    summary, files, cbom = map(read_json, (summary_path, files_path, cbom_path))
    if not isinstance(summary, dict) or not isinstance(files, list) or not isinstance(cbom, dict):
        raise ValueError("unexpected JSON structure")
    if "pqc" not in summary.get("scan_domains", []):
        raise ValueError("summary is not a PQC scan")
    root = summary.get("root_path")
    cbom_root = cbom.get("metadata", {}).get("root_path")
    if not root or not cbom_root or root.replace("/", "\\").casefold().rstrip("\\") != cbom_root.replace("/", "\\").casefold().rstrip("\\"):
        raise ValueError("summary and CBOM source roots do not match")
    components = cbom.get("components")
    expected = summary.get("executive_summary", {}).get("dependencies", {}).get("cbom_component_total")
    if not isinstance(components, list) or expected != len(components):
        raise ValueError("CBOM component count does not match summary")
    pqc_files = [f for f in files if f.get("pqc_findings")]
    if len(pqc_files) != summary.get("files_with_pqc"):
        raise ValueError("file report count does not match PQC summary")
    statuses: Counter[str] = Counter()
    for item in pqc_files:
        file = SimpleNamespace(classification=SimpleNamespace(context=item.get("classification", {}).get("context", "unknown")),
                               pqc_findings=[SimpleNamespace(matched_text=f.get("matched_text", "")) for f in item["pqc_findings"]],
                               pqc_summary_by_category=item.get("pqc_summary", {}).get("categories", {}))
        status = _pqc_signal_status(file)
        if status:
            statuses[_pqc_status_short_label(status)] += 1
    link, link_label = report_link(folder, output)
    return {"repository": folder.parent.name, "run": folder.name, "date": date.isoformat(timespec="seconds"),
            "root": root, "files": summary["files_scanned"], "findings": summary["total_pqc_findings"],
            "targets": summary["pqc_likely_change_target_total"], "components": len(components),
            "pqc_capable_files": sum(statuses.values()), "pqc_statuses": dict(statuses),
            "categories": summary.get("pqc_totals_by_category", {}),
            "report": link, "report_label": link_label}


def collect_runs(inputs: Path, output: Path) -> tuple[list[dict], list[str]]:
    runs, warnings = [], []
    if not inputs.is_dir():
        raise ValueError(f"Input directory does not exist: {inputs}")
    for repo in sorted(p for p in inputs.iterdir() if p.is_dir()):
        for folder in sorted(p for p in repo.iterdir() if p.is_dir()):
            # PII-only runs share this tree and are not incomplete PQC runs.
            has_pqc = (folder / "impact-summary.json").exists() or (folder / "file-reports.json").exists() or (folder / "cbom.json").exists() or any(folder.glob("*_pqc_*.json"))
            has_pii = (folder / "pii-impact-summary.json").exists() or (folder / "pii-file-reports.json").exists() or any(folder.glob("*_pii_*.json"))
            if has_pii and not has_pqc:
                continue
            try:
                runs.append(load_run(folder, output))
            except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError) as exc:
                warnings.append(f"{repo.name}/{folder.name}: {exc}")
    return runs, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("reports/portfolio/inputs"))
    parser.add_argument("--output", type=Path, default=Path("reports/portfolio/consolidated-dashboard.html"))
    args = parser.parse_args()
    output = args.output.resolve()
    try:
        runs, warnings = collect_runs(args.input_dir.resolve(), output)
    except ValueError as exc:
        parser.error(str(exc))
    data = json.dumps({"runs": runs, "warnings": warnings}, ensure_ascii=True).replace("<", "\\u003c")
    output.parent.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE.replace("Open report</a>", "${esc(r.report_label)}</a>").replace("__DATA__", data)
    output.write_text(html, encoding="utf-8")
    print(f"Created {output}: {len(runs)} complete runs, {len(warnings)} skipped runs")
    return 0


TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>PQC Portfolio Dashboard</title>
<style>
:root{--ink:#17364b;--muted:#587181;--accent:#007b84;--border:#cfdee3;--paper:#f5f9f9}*{box-sizing:border-box}body{margin:0;color:var(--ink);background:linear-gradient(135deg,#e3f1ef,#f8fbfb 56%,#e6eef5);font:15px 'Segoe UI',sans-serif}main{max-width:1450px;margin:auto;padding:34px}h1{font-size:clamp(30px,4vw,44px);margin:4px 0}h2{font-size:19px;margin:0 0 12px}p{color:var(--muted);line-height:1.5}.eyebrow{text-transform:uppercase;letter-spacing:.14em;color:var(--accent);font-size:12px;font-weight:700}.toolbar,.metrics,.grid{display:grid;gap:14px;margin:18px 0}.toolbar{grid-template-columns:2fr 2fr 1fr}.metrics{grid-template-columns:repeat(5,1fr)}.grid{grid-template-columns:1fr 1fr}.card,.metric{background:white;border:1px solid var(--border);border-radius:14px;padding:18px;box-shadow:0 8px 24px #17364b0b}.metric span,label{font-size:12px;color:var(--muted);font-weight:700}.metric strong{display:block;font-size:30px;margin-top:8px}label{display:grid;gap:6px}select{font:inherit;border:1px solid var(--border);border-radius:7px;padding:9px;background:white;color:var(--ink)}.scroll{overflow:auto;max-height:480px}table{width:100%;border-collapse:collapse;font-size:13px}th{position:sticky;top:0;background:#17364b;color:white;text-align:left}td,th{padding:10px;border-bottom:1px solid var(--border);vertical-align:top}td{overflow-wrap:anywhere}a{color:#006c80}details{margin-top:14px}summary{cursor:pointer;color:var(--accent);font-weight:700}.warning{background:#fff7e8;border-left:4px solid #ca8020;padding:12px}.barrow{display:grid;grid-template-columns:minmax(110px,180px) 1fr 45px;gap:9px;align-items:center;margin:8px 0;font-size:13px}.track{background:#e8f1f1;border-radius:8px;height:11px}.bar{height:11px;background:linear-gradient(90deg,#007b84,#50b7a5);border-radius:8px}.small{font-size:12px;color:var(--muted)}@media(max-width:850px){.metrics{grid-template-columns:repeat(2,1fr)}.grid,.toolbar{grid-template-columns:1fr}}@media(max-width:500px){main{padding:18px}.metrics{grid-template-columns:1fr 1fr}}
#pqc-status .barrow{grid-template-columns:minmax(110px,180px) 1fr 80px}#pqc-status .barrow strong{white-space:nowrap}
</style></head><body><main><div class="eyebrow">PQC assessment · portfolio view</div><h1>Repository Scan Dashboard</h1><p>Compare the latest complete scan for each repository, or select a historical run. Counts are scanner indicators for review, not proof of deployed protection or vulnerability.</p>
<div class="toolbar card"><label>Repository<select id="repo"><option value="">All repositories</option></select></label><label>Scan run<select id="run"><option value="">Latest complete scan per repository</option></select></label><label>View<select id="view"><option value="latest">Selected scans</option><option value="history">All scan history</option></select></label></div>
<section class="metrics"><div class="metric"><span>Repositories</span><strong id="repos">0</strong></div><div class="metric"><span>Files scanned</span><strong id="files">0</strong></div><div class="metric"><span>PQC findings</span><strong id="findings">0</strong></div><div class="metric"><span>Likely change targets</span><strong id="targets">0</strong></div><div class="metric"><span>CBOM components</span><strong id="components">0</strong><span>Sum across selected repositories</span></div></section>
<div id="notice" class="warning" hidden></div><section class="card"><h2>Repository results</h2><p class="small">PQC-capable status counts files with observed algorithm signals. Repeated scans are not included in totals unless history is selected. Open a run's dashboard to access its detailed report.</p><div class="scroll"><table><thead><tr><th>Repository</th><th>Scan date</th><th>Files</th><th>PQC findings</th><th>Change targets</th><th>CBOM components</th><th>PQC-capable files</th><th>Run dashboard / report</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<div class="grid"><section class="card"><h2>Findings by category</h2><div id="categories"></div></section><section class="card"><h2>PQC-capable status</h2><p class="small">Files with explicit PQC or hybrid algorithm signals, grouped using the detailed report's file-level status. A signal does not establish that the application or runtime is protected. Documentation and test files are excluded by the report's classification.</p><div id="pqc-status"></div></section></div>
<section class="card"><h2>Repository history</h2><p class="small">Select a repository above to review its runs. Differences can reflect changes in scan scope, scanner version, or detection rules as well as code changes.</p><div id="history"></div></section></main>
<script>
const data=__DATA__, $=id=>document.getElementById(id);const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const repos=[...new Set(data.runs.map(r=>r.repository))].sort();repos.forEach(v=>{let o=document.createElement('option');o.value=v;o.textContent=v;$('repo').appendChild(o)});
function dates(){let old=$('run').value;$('run').innerHTML='<option value="">Latest complete scan per repository</option>';[...new Set(data.runs.filter(r=>!$('repo').value||r.repository===$('repo').value).map(r=>r.run))].sort().reverse().forEach(v=>{let o=document.createElement('option');o.value=v;o.textContent=v;$('run').appendChild(o)});if([...$('run').options].some(o=>o.value===old))$('run').value=old}
function selected(){let list=data.runs.filter(r=>!$('repo').value||r.repository===$('repo').value);if($('run').value)return list.filter(r=>r.run===$('run').value);if($('view').value==='history')return list;let latest={};list.forEach(r=>{if(!latest[r.repository]||r.run>latest[r.repository].run)latest[r.repository]=r});return Object.values(latest)}
function render(){const rows=selected().sort((a,b)=>a.repository.localeCompare(b.repository)||b.run.localeCompare(a.run));$('repos').textContent=new Set(rows.map(r=>r.repository)).size;['files','findings','targets','components'].forEach(k=>$(k).textContent=rows.reduce((n,r)=>n+r[k],0).toLocaleString());$('rows').innerHTML=rows.map(r=>`<tr><td><strong>${esc(r.repository)}</strong><div class="small">${esc(r.root)}</div></td><td>${esc(r.date.replace('T',' '))}</td><td>${r.files}</td><td>${r.findings}</td><td>${r.targets}</td><td>${r.components}</td><td>${r.pqc_capable_files}</td><td>${r.report?`<a href="${esc(r.report)}">Open report</a>`:'Not supplied'}</td></tr>`).join('')||'<tr><td colspan="8">No complete runs match this selection.</td></tr>';let cats={};rows.forEach(r=>Object.entries(r.categories).forEach(([k,v])=>cats[k]=(cats[k]||0)+v));let entries=Object.entries(cats).sort((a,b)=>b[1]-a[1]), max=Math.max(1,...entries.map(e=>e[1]));$('categories').innerHTML=entries.map(([k,v])=>`<div class="barrow"><span>${esc(k)}</span><div class="track"><div class="bar" style="width:${100*v/max}%"></div></div><strong>${v}</strong></div>`).join('')||'<p>No category data.</p>';let statusCounts={};rows.forEach(r=>Object.entries(r.pqc_statuses).forEach(([k,v])=>statusCounts[k]=(statusCounts[k]||0)+v));let statusEntries=Object.entries(statusCounts).sort((a,b)=>b[1]-a[1]), statusMax=Math.max(1,...statusEntries.map(e=>e[1]));$('pqc-status').innerHTML=statusEntries.map(([k,v])=>`<div class="barrow"><span>${esc(k)}</span><div class="track"><div class="bar" style="width:${100*v/statusMax}%"></div></div><strong>${v} ${v===1?'file':'files'}</strong></div>`).join('')||'<p>No explicit PQC-capable signals in selected runs.</p>';let hist=data.runs.filter(r=>!$('repo').value||r.repository===$('repo').value).sort((a,b)=>b.run.localeCompare(a.run));$('history').innerHTML=hist.length?hist.map(r=>`<p><strong>${esc(r.repository)}</strong> · ${esc(r.date.replace('T',' '))} · ${r.findings} findings · ${r.targets} change targets · ${r.pqc_capable_files} PQC-capable files</p>`).join(''):'<p>No complete runs found.</p>';let warnings=data.warnings;$('notice').hidden=!warnings.length&&$('view').value!=='history';$('notice').innerHTML=($('view').value==='history'?'<strong>History view:</strong> totals include multiple runs and must not be interpreted as current portfolio totals. ':'')+(warnings.length?`<details><summary>${warnings.length} incomplete or invalid runs skipped</summary>${warnings.map(w=>`<p>${esc(w)}</p>`).join('')}</details>`:'')}
$('repo').onchange=()=>{dates();render()};$('run').onchange=render;$('view').onchange=render;dates();render();
</script></body></html>'''


if __name__ == "__main__":
    raise SystemExit(main())
