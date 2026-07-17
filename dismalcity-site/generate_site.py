#!/usr/bin/env python3
"""
dismalCity site generator
--------------------------
Regenerates index.html and notes/index.html from:
  - data/machines.json   (rebuilt from the Machine DB CSV — see rebuild_machine_data.py)
  - notes/*.md            (synced from dsm-notes-01:~/obsidian-vault by sync-obsidian-notes.sh)

Run this after:
  1. The Machine DB CSV changes (re-run rebuild_machine_data.py first, then this script)
  2. Every obsidian vault sync (sync-obsidian-notes.sh calls this automatically)

Usage:
  python3 generate_site.py --root /var/www/dismalcity
"""
import argparse
import datetime
import html
import json
import re
from pathlib import Path

try:
    import markdown
except ImportError:
    markdown = None


STATUS_CLASS = {
    "active": "active",
    "recommended": "recommended",
}

def status_pill(status: str) -> str:
    s = (status or "").lower()
    if "down" in s or "degraded" in s:
        cls = "down"
    elif "removed" in s or "decommission" in s:
        cls = "removed"
    elif "recommended" in s:
        cls = "recommended"
    elif "active" in s:
        cls = "active"
    else:
        cls = "removed"
    return f'<span class="pill {cls}">{html.escape(status or "unknown")}</span>'


TORII_SVG = '''<svg viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
<path d="M3 9.5H29" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
<path d="M2 6.5C8 6.5 24 6.5 30 6.5" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>
<path d="M9 6.5V27M23 6.5V27" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
<path d="M9 13H23" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
<path d="M16 2.5V6.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
</svg>'''


def nav(active: str) -> str:
    pages = [("index.html", "Directory"), ("network-topology.html", "Network Topology"),
             ("service-topology.html", "Service Topology")]
    links = []
    for href, label in pages:
        cur = ' aria-current="page"' if href == active else ""
        links.append(f'<a href="{href}"{cur}>{label}</a>')
    return f'''<header class="topnav">
  <div class="mark">{TORII_SVG}<span>dismalCity</span></div>
  <nav>{''.join(links)}<a href="/notes/">Vault Notes</a><a href="/data/machines.json">machines.json</a></nav>
</header>'''


def hero(eyebrow: str, title: str, lede: str) -> str:
    return f'''<div class="hero">
  <img class="banner" src="/assets/banner.png" alt="dismalCity" onerror="this.replaceWith(Object.assign(document.createElement('div'),{{className:'banner-fallback'}}))">
  <div class="hero-copy">
    <p class="eyebrow">{html.escape(eyebrow)}</p>
    <h1>{html.escape(title)}</h1>
    <p class="lede">{lede}</p>
  </div>
</div>'''


def footer(extra: str = "") -> str:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    return f'''<footer>
  <div class="foot-inner">
    <span>dismalCity homelab &middot; dismalcity.local &middot; flat network 192.168.1.0/24</span>
    <span>Generated {now} &middot; <a href="/llms.txt">llms.txt</a> &middot; <a href="/robots.txt">robots.txt</a>{extra}</span>
  </div>
</footer>'''


def page(title: str, active: str, body: str) -> str:
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} — dismalCity</title>
<link rel="stylesheet" href="/style.css">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<meta name="description" content="dismalCity homelab infrastructure directory — machine inventory, network topology, and service dependency maps.">
</head>
<body>
{nav(active)}
{body}
{footer()}
</body>
</html>'''


def group_key(m: dict) -> str:
    host = m["current_physical_host"]
    dtype = m["device_type"]
    if dtype.startswith("Physical - ProxMox Node"):
        return f"__node__{m['name']}"
    if "Physical" in dtype or dtype in ("Cloud Service DNS",):
        return "Physical Hosts & Edge Devices"
    return f"Hosted on {host}"


def build_index(machines: list, out_root: Path):
    # group machines: physical nodes get their own header, VMs grouped under current physical host
    node_names = [m["name"] for m in machines if m["device_type"].startswith("Physical - ProxMox Node")]
    physical_other = [m for m in machines if "Physical" in m["device_type"] and not m["device_type"].startswith("Physical - ProxMox Node")]
    cloud = [m for m in machines if m["device_type"] not in () and "Cloud Service" in m["device_type"]]

    active = sum(1 for m in machines if "active" in m["status"].lower())
    down = sum(1 for m in machines if "down" in m["status"].lower() or "degraded" in m["status"].lower())
    rehosted = sum(1 for m in machines if m.get("rehosted"))

    stat_strip = f'''<div class="stat-strip">
  <div class="stat"><div class="n">{len(machines)}</div><div class="l">Machines Tracked</div></div>
  <div class="stat"><div class="n">{active}</div><div class="l">Active</div></div>
  <div class="stat"><div class="n">6</div><div class="l">ProxMox Nodes</div></div>
  <div class="stat"><div class="n">{down}</div><div class="l">Down / Degraded</div></div>
  <div class="stat"><div class="n">{rehosted}</div><div class="l">Currently Rehosted</div></div>
</div>'''

    def card(m):
        rehost_note = ""
        if m.get("rehosted"):
            rehost_note = f'<div class="meta"><span class="pill rehosted">rehosted from {html.escape(m["planned_physical_host"])}</span></div>'
        gpu = f'<div>gpu: {html.escape(m["gpu"])}</div>' if m.get("gpu") else ""
        return f'''<div class="card">
  <div class="card-top"><h3>{html.escape(m['name'])}</h3>{status_pill(m['status'])}</div>
  <p class="role">{html.escape(m['role'])}</p>
  <div class="meta">
    <div class="ip">{html.escape(m['ip_address'] or '—')}</div>
    <div>{html.escape(m['device_type'])}</div>
    <div>ports: {html.escape(m['ports'] or '—')}</div>
    {gpu}
  </div>
  {rehost_note}
  <div class="services">{html.escape(m['services'] or '')}</div>
</div>'''

    body_parts = [hero("Homelab Directory", "dismalCity Infrastructure",
                        "Machine-readable and human-readable directory of every node, VM, and edge device on the flat 192.168.1.0/24 network. Structured data lives at "
                        '<a href="/data/machines.json">/data/machines.json</a> and '
                        '<a href="/data/services.json">/data/services.json</a> for anything that wants to ingest it directly.')]
    body_parts.append('<main>')
    body_parts.append(stat_strip)

    body_parts.append('<section><div class="section-head"><span class="torii">' + TORII_SVG.replace('viewBox="0 0 32 32"', 'viewBox="0 0 32 32" width="18" height="18"') + '</span><h2>ProxMox Cluster Nodes</h2><span class="count">6 physical hosts</span></div><hr class="rule"><div class="grid">')
    for n in node_names:
        m = next(x for x in machines if x["name"] == n)
        body_parts.append(card(m))
    body_parts.append('</div></section>')

    body_parts.append('<section><div class="section-head"><h2>Physical Workstations &amp; Edge Devices</h2><span class="count">' + str(len(physical_other)) + '</span></div><hr class="rule"><div class="grid">')
    for m in physical_other:
        body_parts.append(card(m))
    body_parts.append('</div></section>')

    for n in node_names:
        vms = [m for m in machines if m["current_physical_host"] == n and m["name"] != n and m["device_type"] == "VM"]
        if not vms:
            continue
        body_parts.append(f'<section><div class="section-head"><h2>VMs on {html.escape(n)}</h2><span class="count">{len(vms)}</span></div><hr class="rule"><div class="grid">')
        for m in vms:
            body_parts.append(card(m))
        body_parts.append('</div></section>')

    if cloud:
        body_parts.append('<section><div class="section-head"><h2>Cloud / Overlay Services</h2></div><hr class="rule"><div class="grid">')
        for m in cloud:
            body_parts.append(card(m))
        body_parts.append('</div></section>')

    # notes section — list synced vault docs
    notes_dir = out_root / "notes"
    md_files = sorted(notes_dir.glob("*.md")) if notes_dir.exists() else []
    body_parts.append('<section><div class="section-head"><h2>Obsidian Vault Notes</h2><span class="count">' + str(len(md_files)) + ' synced</span></div><hr class="rule">')
    if md_files:
        items = []
        for f in md_files[:12]:
            items.append(f'<li><a href="/notes/{f.stem}.html"><span>{html.escape(f.stem)}</span><span class="path">notes/{f.name}</span></a></li>')
        body_parts.append(f'<ul class="notes-list">{"".join(items)}</ul>')
        body_parts.append(f'<p style="margin-top:0.8rem"><a href="/notes/">Browse all {len(md_files)} notes →</a></p>')
    else:
        body_parts.append('<div class="empty-state">No notes synced yet. Run sync-obsidian-notes.sh on this host once DSM-NOTES-01 is reachable at its configured IP/hostname.</div>')
    body_parts.append('</section>')
    body_parts.append('</main>')

    (out_root / "index.html").write_text(page("Infrastructure Directory", "index.html", "".join(body_parts)), encoding="utf-8")


def build_notes_index(out_root: Path):
    notes_dir = out_root / "notes"
    notes_dir.mkdir(parents=True, exist_ok=True)
    md_files = sorted(notes_dir.glob("*.md"))

    if markdown:
        md = markdown.Markdown(extensions=["extra", "toc", "tables"])
    for f in md_files:
        text = f.read_text(encoding="utf-8", errors="replace")
        title = f.stem
        m = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
        if m:
            title = m.group(1).strip()
        if markdown:
            md.reset()
            body_html = md.convert(text)
        else:
            body_html = f"<pre>{html.escape(text)}</pre>"
        out = page(title, "notes", f'<main><article><h1>{html.escape(title)}</h1>{body_html}</article>'
                                    f'<p><a href="/notes/">← All notes</a></p></main>')
        (notes_dir / f"{f.stem}.html").write_text(out, encoding="utf-8")

    items = []
    for f in md_files:
        stem = f.stem
        title = stem
        text = f.read_text(encoding="utf-8", errors="replace")
        m = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
        if m:
            title = m.group(1).strip()
        mtime = datetime.datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d")
        items.append(f'<li><a href="/notes/{stem}.html"><span>{html.escape(title)}</span><span class="path">{mtime}</span></a></li>')

    if items:
        list_html = f'<ul class="notes-list">{"".join(items)}</ul>'
    else:
        list_html = '<div class="empty-state">No notes synced yet. See /mnt (or run sync-obsidian-notes.sh) once DSM-NOTES-01 is reachable.</div>'

    body = (hero("Knowledge Base", "Obsidian Vault Notes",
                 "Markdown notes mirrored from DSM-NOTES-01 (~/obsidian-vault) by sync-obsidian-notes.sh. "
                 "Rendered to plain HTML on each sync so both people and language models can read them without needing Obsidian itself.")
            + f'<main>{list_html}</main>')
    (notes_dir / "index.html").write_text(page("Vault Notes", "notes", body), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".", help="Site root (e.g. /var/www/dismalcity)")
    args = ap.parse_args()
    root = Path(args.root)

    data_path = root / "data" / "machines.json"
    machines = json.loads(data_path.read_text())["machines"]

    build_index(machines, root)
    build_notes_index(root)
    print(f"Generated index.html and notes/ pages under {root}")


if __name__ == "__main__":
    main()
