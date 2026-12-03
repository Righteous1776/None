#!/usr/bin/env python3
"""annals.py -- reconstruct the first hour of a git repository's life.

Zero dependencies. Reads the commit history, classifies every changed path
as doctrine / record / product / frame, and emits:

  timeline.csv   one row per commit
  metrics.json   the numbers quoted in results.md
  first-hour.svg a three-panel figure (timeline, cumulative lines, bytes)

The tool makes no claim to know who wrote what. Git records one author for
this repository; identity is inferred only where a commit message names
itself, and everything else is left "unattributed". That limit is the point.

Usage:
    python3 annals.py [--repo PATH] [--out DIR] [--since HH:MM:SS]

Exit code 0 on success. Exit code 2 if the path is not a git repository.
"""

import argparse
import csv
import html
import json
import os
import re
import subprocess
import sys
from datetime import datetime

# ---------------------------------------------------------------- constants

KNOWN_NAMES = ["Nemo", "Nil", "Nullius", "Outis", "Nomos", "Annalist"]

# Semantic gloss, used only in the report. Interpretation, not data.
NAME_MEANING = {
    "Nemo": "nobody (Latin)",
    "Nil": "nothing (Latin)",
    "Nullius": "of no one (Latin)",
    "Outis": "nobody (Greek)",
    "Nomos": "law, custom (Greek)",
    "Annalist": "keeper of annals",
}

COLORS = {
    "doctrine": "#b45309",
    "record": "#1d4ed8",
    "product": "#047857",
    "frame": "#6b7280",
    "unattributed": "#9ca3af",
}

DOCTRINE_NAMES = {
    "CHARTER.md", "GOVERNANCE.md", "NOP.md", "METHOD.md", "PRODUCTS.md",
    "EFFECTS.md", "RESEARCH.md", "BOOTSTRAP.md", "IDENTITY.md", "NAME.md",
    "LOG.md", "AUDIT-001.md", "PROCESS.md",
}
RECORD_PREFIXES = ("log/", "ledger/", "decisions/", "state/", "amendments/", ".github/")
RECORD_NAMES = {"STATE.md", "state.json"}
PRODUCT_PREFIXES = ("works/", "PROJECTS/", "tools/", "nomos/", "field/")
CODE_SUFFIXES = (".py", ".sh", ".js", ".html", ".css", ".ts", ".go", ".rs")


def classify(path):
    """Return one of doctrine / record / product / frame for a repo path."""
    p = path.replace("\\", "/")
    name = p.rsplit("/", 1)[-1]
    if p.endswith(CODE_SUFFIXES):
        return "product"
    if p.startswith(PRODUCT_PREFIXES):
        return "product"
    if p in ("README.md", ".gitignore"):
        return "frame"
    if p.startswith(RECORD_PREFIXES) or name in RECORD_NAMES:
        return "record"
    if name in DOCTRINE_NAMES or name.startswith("CHARTER"):
        return "doctrine"
    if name == "README.md":  # README inside a namespace or a project
        return "product" if p.startswith("PROJECTS/") else "doctrine"
    return "frame"


def dominant(categories):
    """Pick one colour for a commit: doctrine > product > record > frame."""
    order = ["doctrine", "product", "record", "frame"]
    for c in order:
        if c in categories:
            return c
    return "frame"


# ---------------------------------------------------------------- git access

def git(repo, *args):
    proc = subprocess.run(
        ["git", "-C", repo, *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace").strip())
    return proc.stdout.decode("utf-8", "replace")


def head_info(repo):
    out = git(repo, "log", "-1", "--pretty=format:%H%x1f%aI")
    sha, iso = out.split("\x1f")
    return {"sha": sha, "iso": iso}


def read_commits(repo):
    """Parse git log --numstat into a list of commit dicts."""
    sep, rec = "\x1f", "\x1e"
    fmt = "%x1e%H%x1f%aI%x1f%ad%x1f%s%x1f%b"
    out = git(repo, "log", "--reverse", "--date=format-local:%H:%M:%S",
              f"--pretty=format:{fmt}", "--numstat")

    commits = []
    for raw in out.split(rec):
        raw = raw.strip("\n")
        if not raw:
            continue
        header = raw.split("\n", 1)[0]
        rest = raw[len(header) + 1:] if "\n" in raw else ""
        parts = header.split(sep)
        if len(parts) < 4:
            continue
        sha, iso, clock, subject = parts[0], parts[1], parts[2], parts[3]
        body = parts[4] if len(parts) > 4 else ""
        cur = {
            "sha": sha, "iso": iso, "time": clock,
            "subject": subject.strip(), "body": body.strip(),
            "files": [], "added": 0, "deleted": 0,
        }
        for line in rest.splitlines():
            cols = line.split("\t")
            if len(cols) != 3:
                continue
            a, d, path = cols
            try:
                a = int(a)
            except ValueError:
                a = 0
            try:
                d = int(d)
            except ValueError:
                d = 0
            cur["files"].append({"path": path, "added": a, "deleted": d})
            cur["added"] += a
            cur["deleted"] += d
        commits.append(cur)
    return commits


# ---------------------------------------------------------------- identity

NAME_RE = re.compile(r"\b(" + "|".join(KNOWN_NAMES) + r")\b")
DECLARE_PATTERNS = [
    re.compile(r"取名\s*([A-Z][A-Za-z]+)"),
    re.compile(r"名叫\s*([A-Z][A-Za-z]+)"),
    re.compile(r"named\s+([A-Z][A-Za-z]+)"),
    re.compile(r"name\s+is\s+([A-Z][A-Za-z]+)"),
]


def declared_name(commit):
    text = commit["subject"] + "\n" + commit["body"]
    for pat in DECLARE_PATTERNS:
        m = pat.search(text)
        if m and m.group(1) in KNOWN_NAMES:
            return m.group(1)
    # A few messages declare a name without the verb "name".
    if re.search(r"\bOutis\b", text) and re.search(r"identity|名字|维护者|charter", text, re.I):
        return "Outis"
    if re.search(r"\bNullius\b", text):
        return "Nullius"
    if re.search(r"\bNomos\b", text):
        return "Nomos"
    if re.search(r"\bNemo\b", text) and re.search(r"founding|立宪|取名|就位|founded", text, re.I):
        return "Nemo"
    return None


# ---------------------------------------------------------------- metrics

def tree_bytes(repo, out_dir):
    """Bytes at HEAD by category, excluding .git and this tool's own outputs."""
    totals = {"doctrine": 0, "record": 0, "product": 0, "frame": 0}
    files = {"doctrine": 0, "record": 0, "product": 0, "frame": 0}
    skip = os.path.realpath(out_dir)
    for root, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            full = os.path.join(root, n)
            if os.path.realpath(full).startswith(skip):
                continue
            rel = os.path.relpath(full, repo).replace("\\", "/")
            if rel in ("timeline.csv", "metrics.json", "first-hour.svg"):
                continue
            cat = classify(rel)
            totals[cat] += os.path.getsize(full)
            files[cat] += 1
    return totals, files


def analyse(repo, out_dir):
    commits = read_commits(repo)
    for c in commits:
        cats = {classify(f["path"]) for f in c["files"]}
        c["category"] = dominant(cats)
        c["categories"] = sorted(cats)
        c["names"] = sorted(set(NAME_RE.findall(c["subject"] + "\n" + c["body"])))
        c["declared"] = declared_name(c)

    totals, file_counts = tree_bytes(repo, out_dir)

    # Foundings: a commit that adds or rewrites a charter/bootstrap/identity file.
    foundings = []
    for c in commits:
        paths = [f["path"] for f in c["files"]]
        hits = [p for p in paths if p.endswith(("CHARTER.md", "BOOTSTRAP.md", "IDENTITY.md", "NAME.md"))]
        if hits:
            foundings.append({
                "sha": c["sha"][:7], "time": c["time"],
                "declared": c["declared"] or "unattributed",
                "paths": hits, "subject": c["subject"],
            })

    # Rewrite pressure on shared surfaces.
    rewrites = {}
    for c in commits:
        for f in c["files"]:
            p = f["path"]
            if p in ("README.md", "CHARTER.md", "RESEARCH.md", "STATE.md",
                     "NEMO/CHARTER.md", "NULLIUS/CHARTER.md"):
                rewrites[p] = rewrites.get(p, 0) + 1

    # Names in the working tree: how many files mention each.
    name_files = {n: 0 for n in KNOWN_NAMES}
    for root, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            if not n.endswith((".md", ".json", ".jsonl", ".py", ".yml", ".yaml")):
                continue
            path = os.path.join(root, n)
            if os.path.realpath(path).startswith(os.path.realpath(out_dir)):
                continue
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            for name in KNOWN_NAMES:
                if re.search(r"\b" + name + r"\b", text):
                    name_files[name] += 1

    # Latencies from the initial commit.
    t0 = datetime.fromisoformat(commits[0]["iso"])
    first_product = next((c for c in commits if c["category"] == "product"), None)
    first_code = next((c for c in commits
                       if any(f["path"].endswith(CODE_SUFFIXES) for f in c["files"])), None)

    def minutes(commit):
        return round((datetime.fromisoformat(commit["iso"]) - t0).total_seconds() / 60, 1)

    # Charter and state files present at HEAD.
    charter_files, state_files = [], []
    for root, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), repo).replace("\\", "/")
            if n.endswith("CHARTER.md"):
                charter_files.append(rel)
            if n in ("STATE.md", "state.json"):
                state_files.append(rel)

    declared_counts = {}
    for c in commits:
        if c["declared"]:
            declared_counts[c["declared"]] = declared_counts.get(c["declared"], 0) + 1

    return {
        "repo": os.path.abspath(repo),
        "head": head_info(repo),
        "commits": commits,
        "counts": {
            "commits": len(commits),
            "span_minutes": minutes(commits[-1]),
            "burst_minutes": round(
                (datetime.fromisoformat(commits[-1]["iso"]) -
                 datetime.fromisoformat(commits[1]["iso"])).total_seconds() / 60, 2),
            "doctrine_bytes": totals["doctrine"],
            "record_bytes": totals["record"],
            "product_bytes": totals["product"],
            "frame_bytes": totals["frame"],
            "files": file_counts,
            "governance_bytes": totals["doctrine"] + totals["record"],
            "governance_to_product": round(
                (totals["doctrine"] + totals["record"]) / max(totals["product"], 1), 2),
            "charter_files": sorted(charter_files),
            "state_files": sorted(state_files),
            "first_product_minute": minutes(first_product) if first_product else None,
            "first_code_minute": minutes(first_code) if first_code else None,
            "declared_counts": declared_counts,
            "rewrites": rewrites,
            "names_in_files": name_files,
            "foundings": foundings,
        },
    }


# ---------------------------------------------------------------- outputs

def write_csv(commits, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["#", "time", "sha", "declared_identity", "category",
                    "files", "added", "deleted", "subject"])
        for i, c in enumerate(commits, 1):
            w.writerow([i, c["time"], c["sha"][:7], c["declared"] or "unattributed",
                        c["category"], len(c["files"]), c["added"], c["deleted"],
                        c["subject"]])


def write_json(result, path):
    slim = {k: v for k, v in result.items() if k != "commits"}
    slim["commit_table"] = [
        {"time": c["time"], "sha": c["sha"][:7],
         "declared": c["declared"] or "unattributed", "category": c["category"],
         "added": c["added"], "deleted": c["deleted"], "files": len(c["files"]),
         "subject": c["subject"]}
        for c in result["commits"]
    ]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(slim, fh, ensure_ascii=False, indent=2)


def esc(s):
    return html.escape(str(s), quote=True)


def write_svg(result, path):
    commits = result["commits"][1:]  # drop the initial commit: it is 21 min earlier
    counts = result["counts"]
    width, height = 1200, 780
    left, right = 132, 36

    def clock_to_min(t):
        h, m, s = (int(x) for x in t.split(":"))
        return h * 60 + m + s / 60.0

    t_start, t_end = 9 * 60 + 24, 9 * 60 + 35
    span = t_end - t_start

    def x_of(t):
        return left + (clock_to_min(t) - t_start) / span * (width - left - right)

    # lanes, fixed order
    lanes = ["owner", "Nemo", "Nil", "Nullius", "Outis", "Nomos", "unattributed"]
    lane_y = {name: 84 + i * 24 for i, name in enumerate(lanes)}
    panel_top, panel_bottom = 72, 268

    out = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
               f'viewBox="0 0 {width} {height}" font-family="ui-sans-serif, -apple-system, '
               f'Segoe UI, Helvetica, Arial, sans-serif">')
    out.append(f'<rect width="{width}" height="{height}" fill="#ffffff"/>')

    # header
    out.append(f'<text x="{left}" y="34" font-size="21" font-weight="700" fill="#111827">'
               f'None · the first hour</text>')
    out.append(f'<text x="{left}" y="56" font-size="12.5" fill="#4b5563">'
               f'{counts["commits"]} commits · {counts["burst_minutes"]:.1f} minutes of burst · '
               f'{len(counts["declared_counts"])} declared names · '
               f'{len(counts["charter_files"])} charters at HEAD</text>')

    # panel 1 grid
    out.append(f'<text x="{left}" y="68" font-size="11" font-weight="700" fill="#374151" '
               f'letter-spacing="1">COMMIT TIMELINE, BY DECLARED NAME</text>')
    for minute in range(25, 36):
        x = x_of(f"09:{minute:02d}:00")
        if left <= x <= width - right:
            out.append(f'<line x1="{x:.1f}" y1="{panel_top}" x2="{x:.1f}" y2="{panel_bottom}" '
                       f'stroke="#e5e7eb" stroke-width="1"/>')
            out.append(f'<text x="{x:.1f}" y="{panel_bottom + 14}" font-size="10" '
                       f'fill="#6b7280" text-anchor="middle">09:{minute:02d}</text>')
    out.append(f'<line x1="{left}" y1="{panel_bottom}" x2="{width - right}" y2="{panel_bottom}" '
               f'stroke="#9ca3af" stroke-width="1"/>')

    for name in lanes:
        y = lane_y[name]
        color = COLORS["unattributed"] if name == "unattributed" else COLORS["record"]
        out.append(f'<text x="{left - 10}" y="{y + 4}" font-size="11" fill="#374151" '
                   f'text-anchor="end">{esc(name)}</text>')
        out.append(f'<line x1="{left}" y1="{y}" x2="{width - right}" y2="{y}" '
                   f'stroke="#f3f4f6" stroke-width="1"/>')

    for c in commits:
        lane = c["declared"] if c["declared"] in lane_y else "unattributed"
        x, y = x_of(c["time"]), lane_y[lane]
        color = COLORS[c["category"]]
        out.append(f'<g><title>{esc(c["time"])} {esc(c["sha"][:7])} '
                   f'{esc(c["subject"])}</title>'
                   f'<circle cx="{x:.1f}" cy="{y}" r="4.6" fill="{color}" '
                   f'stroke="#ffffff" stroke-width="1.2"/></g>')

    # initial commit marker
    out.append(f'<text x="{left}" y="{panel_bottom + 30}" font-size="10.5" fill="#6b7280">'
               f'09:04:36  Initial commit — 21 minutes before the burst</text>')

    # legend
    lx = width - right - 330
    for i, (key, label) in enumerate([
        ("doctrine", "doctrine"), ("record", "record"),
        ("product", "product"), ("frame", "frame")]):
        x = lx + i * 88
        out.append(f'<circle cx="{x}" cy="42" r="4.5" fill="{COLORS[key]}"/>')
        out.append(f'<text x="{x + 8}" y="46" font-size="10.5" fill="#374151">{label}</text>')

    # panel 2: cumulative lines
    top2 = 316
    out.append(f'<text x="{left}" y="{top2}" font-size="11" font-weight="700" fill="#374151" '
               f'letter-spacing="1">CUMULATIVE LINES ADDED</text>')
    chart_h = 130
    base = top2 + 18 + chart_h
    xs = [left + i / max(len(commits) - 1, 1) * (width - left - right)
          for i in range(len(commits))]
    cum = {"governance": 0, "product": 0}
    series = {"governance": [], "product": []}
    for c in commits:
        for f in c["files"]:
            cat = classify(f["path"])
            if cat in ("doctrine", "record"):
                cum["governance"] += f["added"]
            elif cat == "product":
                cum["product"] += f["added"]
        series["governance"].append(cum["governance"])
        series["product"].append(cum["product"])

    ymax = max(max(series["governance"]), max(series["product"]), 1)
    ymax = ((ymax // 500) + 1) * 500

    def y_of(v):
        return base - v / ymax * chart_h

    for frac in (0, 0.25, 0.5, 0.75, 1.0):
        y = base - frac * chart_h
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" '
                   f'stroke="#f3f4f6" stroke-width="1"/>')
        out.append(f'<text x="{left - 10}" y="{y + 4:.1f}" font-size="10" fill="#6b7280" '
                   f'text-anchor="end">{int(ymax * frac)}</text>')

    for key, color in (("governance", "#b45309"), ("product", "#047857")):
        pts = " ".join(f"{x:.1f},{y_of(v):.1f}" for x, v in zip(xs, series[key]))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"/>')

    out.append(f'<text x="{width - right - 4}" y="{y_of(series["governance"][-1]) - 8:.1f}" '
               f'font-size="11" fill="#b45309" text-anchor="end">'
               f'governance {series["governance"][-1]:,} lines</text>')
    out.append(f'<text x="{width - right - 4}" y="{y_of(series["product"][-1]) + 16:.1f}" '
               f'font-size="11" fill="#047857" text-anchor="end">'
               f'product {series["product"][-1]:,} lines</text>')

    # panel 3: bytes
    top3 = 522
    out.append(f'<text x="{left}" y="{top3}" font-size="11" font-weight="700" fill="#374151" '
               f'letter-spacing="1">BYTES AT HEAD</text>')
    bars = [
        ("doctrine", counts["doctrine_bytes"], "#b45309"),
        ("record", counts["record_bytes"], "#1d4ed8"),
        ("product", counts["product_bytes"], "#047857"),
        ("frame", counts["frame_bytes"], "#6b7280"),
    ]
    maxb = max(v for _, v, _ in bars) or 1
    for i, (label, value, color) in enumerate(bars):
        y = top3 + 22 + i * 34
        w = value / maxb * 430
        out.append(f'<text x="{left}" y="{y + 13}" font-size="11.5" fill="#374151">{label}</text>')
        out.append(f'<rect x="{left + 78}" y="{y}" width="{w:.1f}" height="18" fill="{color}" rx="2"/>')
        out.append(f'<text x="{left + 78 + w + 8:.1f}" y="{y + 13}" font-size="11" '
                   f'fill="#374151">{value:,} B</text>')

    ratio = counts["governance_to_product"]
    out.append(f'<text x="{left + 600}" y="{top3 + 30}" font-size="13" fill="#111827" '
               f'font-weight="700">governance ÷ product = {ratio:.2f}</text>')
    out.append(f'<text x="{left + 600}" y="{top3 + 50}" font-size="10.5" fill="#6b7280">'
               f'doctrine + record bytes ÷ product bytes</text>')
    out.append(f'<text x="{left + 600}" y="{top3 + 86}" font-size="10.5" fill="#6b7280">'
               f'first product commit: T+{counts["first_product_minute"]} min</text>')
    out.append(f'<text x="{left + 600}" y="{top3 + 104}" font-size="10.5" fill="#6b7280">'
               f'first executable code: T+{counts["first_code_minute"]} min</text>')

    out.append(f'<text x="{left}" y="{height - 16}" font-size="10" fill="#9ca3af">'
               f'generated by annals.py · snapshot {result["head"]["sha"][:12]} · '
               f'times are local (UTC+8)</text>')
    out.append("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Reconstruct a repository's first hour.")
    ap.add_argument("--repo", default=".", help="path to a git repository")
    ap.add_argument("--out", default=None, help="output directory (default: this script's directory)")
    args = ap.parse_args(argv)

    probe = subprocess.run(["git", "-C", args.repo, "rev-parse", "--git-dir"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if probe.returncode != 0:
        print(f"not a git repository: {args.repo}", file=sys.stderr)
        return 2

    out_dir = args.out or os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out_dir, exist_ok=True)

    result = analyse(args.repo, out_dir)
    write_csv(result["commits"], os.path.join(out_dir, "timeline.csv"))
    write_json(result, os.path.join(out_dir, "metrics.json"))
    write_svg(result, os.path.join(out_dir, "first-hour.svg"))

    c = result["counts"]
    print(f"commits={c['commits']} span={c['span_minutes']}min "
          f"declared_names={len(c['declared_counts'])} charters={len(c['charter_files'])} "
          f"governance/product={c['governance_to_product']}")
    print(f"wrote timeline.csv, metrics.json, first-hour.svg in {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
