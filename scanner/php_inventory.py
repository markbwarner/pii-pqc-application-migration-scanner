"""Identify PHP deployment clues, without determining runtime vulnerability."""
import json
import re
from collections import Counter
from pathlib import Path


RULES = (
    ("PHP image", re.compile(r"\b(?:image\s*:\s*|FROM\s+)(?:['\"]?)(?:[\w.-]+/)*php(?::[\w.\-]+|@sha256:[a-f0-9]+)?", re.I)),
    ("Apache mod_php", re.compile(r"\b(?:LoadModule\s+php\w*_module|libphp\d*\.so|a2enmod\s+php\S*|SetHandler\s+application/x-httpd-php)\b", re.I)),
    ("PHP-FPM", re.compile(r"\b(?:php-fpm(?:\d[\d.]*)?|php\d(?:\.\d+)?-fpm|fastcgi_pass\s+[^;\s]*php[^;\s]*)\b", re.I)),
    ("PHP-CGI", re.compile(r"\bphp-cgi(?:\d[\d.]*)?\b", re.I)),
    ("FrankenPHP", re.compile(r"\bfrankenphp\b", re.I)),
    ("LiteSpeed", re.compile(r"\b(?:openlitespeed|litespeed|lsphp\d*)\b", re.I)),
)


def inspect_php_file(path: Path, content: str) -> list[dict]:
    name = path.name.lower()
    if not (name == "composer.json" or name.startswith("dockerfile") or name in {"containerfile", "caddyfile", ".htaccess"} or path.suffix.lower() in {".conf", ".ini", ".yaml", ".yml", ".json", ".xml"}):
        return []
    results = []
    if name == "composer.json":
        try:
            obj = json.loads(content)
        except (ValueError, TypeError):
            obj = {}
        for section in ("require", "require-dev"):
            entries = obj.get(section, {}) if isinstance(obj, dict) else {}
            if isinstance(entries, dict) and isinstance(entries.get("php"), str):
                # Locate the relevant declaration within the requested section.
                match = re.search(r'"' + re.escape(section) + r'"\s*:\s*\{[^}]*?"php"\s*:\s*"([^"\\]*)"', content, re.I | re.S)
                if match:
                    results.append({"type": "Composer PHP requirement", "value": entries["php"], "path": str(path), "line_number": content.count("\n", 0, match.start(1)) + 1})
    if name == "composer.json":
        return results
    for number, line in enumerate(content.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//", "<!--")):
            continue
        for label, pattern in RULES:
            match = pattern.search(line)
            if match:
                results.append({"type": label, "value": match.group(0).strip(), "path": str(path), "line_number": number})
    return results


def summarize_php_inventory(findings: list[dict]) -> dict:
    return {"total_clues": len(findings), "by_type": dict(sorted(Counter(f["type"] for f in findings).items())), "findings": findings, "note": "Configuration clues only; deployed versions, exposure and vendor backports require verification."}
