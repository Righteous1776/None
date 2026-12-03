#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""strata.py — 把 git 历史渲染成一张自包含的地层图。

按时间间隔把提交切成「层」，输出一个没有任何外部请求的单文件 HTML。
零第三方依赖，只读 git，不写仓库。

    python3 strata.py [REPO] [--out strata.html] [--gap 300] [--max-commits 500] [--since SHA] [--json]

退出码：0 成功；2 不是 git 仓库、没有提交或参数错误。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone

VERSION = "1.0"
DEFAULT_GAP = 300       # 秒：两次提交间隔超过它，就另起一层
DEFAULT_MAX = 500       # 只取最近 N 条，防止大仓库把 HTML 撑爆
FILE_PREVIEW = 5        # 每张卡片先显示几个文件


@dataclass
class Commit:
    sha: str
    ts: int
    author: str
    subject: str
    files: list[tuple[str, str]] = field(default_factory=list)  # (status, path)

    @property
    def dt(self) -> datetime:
        return datetime.fromtimestamp(self.ts).astimezone()

    @property
    def short(self) -> str:
        return self.sha[:8]


@dataclass
class Layer:
    index: int
    commits: list[Commit]

    @property
    def start(self) -> datetime:
        return self.commits[0].dt

    @property
    def end(self) -> datetime:
        return self.commits[-1].dt

    @property
    def files(self) -> list[str]:
        seen, out = set(), []
        for commit in self.commits:
            for _, path in commit.files:
                if path not in seen:
                    seen.add(path)
                    out.append(path)
        return out

    @property
    def changes(self) -> int:
        return sum(len(c.files) for c in self.commits)


@dataclass
class Model:
    repo: str
    generated_at: datetime
    gap: int
    commits: list[Commit]
    layers: list[Layer]
    since: str = ""

    @property
    def authors(self) -> list[str]:
        return sorted({c.author for c in self.commits})

    @property
    def files(self) -> list[str]:
        seen, out = set(), []
        for commit in self.commits:
            for _, path in commit.files:
                if path not in seen:
                    seen.add(path)
                    out.append(path)
        return out


# ------------------------------------------------------------------ git
def git(repo: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", repo, "-c", "core.quotepath=false", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def repo_name(repo: str) -> str:
    top = git(repo, "rev-parse", "--show-toplevel")
    if top.returncode == 0 and top.stdout.strip():
        return os.path.basename(top.stdout.strip())
    remote = git(repo, "config", "--get", "remote.origin.url")
    if remote.returncode == 0 and remote.stdout.strip():
        name = remote.stdout.strip().rstrip("/").split("/")[-1]
        return name[:-4] if name.endswith(".git") else name
    return os.path.basename(os.path.abspath(repo))


def read_commits(repo: str, max_commits: int, since: str = "") -> list[Commit]:
    fmt = "%x1e%H%x1f%at%x1f%an%x1f%s"
    args = ["log", f"--max-count={max_commits}", f"--format={fmt}", "--name-status"]
    if since:
        args.append(f"{since}..HEAD")
    done = git(repo, *args)
    if done.returncode != 0:
        message = done.stderr.strip().splitlines()[0] if done.stderr.strip() else "git log 失败"
        raise RuntimeError(message)
    commits: list[Commit] = []
    for record in done.stdout.split("\x1e"):
        lines = [line for line in record.splitlines() if line.strip()]
        if not lines:
            continue
        header = lines[0].split("\x1f")
        if len(header) != 4:
            continue
        sha, ts, author, subject = header
        files: list[tuple[str, str]] = []
        for line in lines[1:]:
            parts = line.split("\t")
            if len(parts) >= 2:
                files.append((parts[0].strip(), parts[-1].strip()))
        commits.append(Commit(sha, int(ts), author, subject, files))
    commits.sort(key=lambda c: c.ts)
    return commits


def group_layers(commits: list[Commit], gap: int) -> list[Layer]:
    layers: list[Layer] = []
    for commit in commits:
        if not layers or commit.ts - layers[-1].commits[-1].ts > gap:
            layers.append(Layer(len(layers) + 1, [commit]))
        else:
            layers[-1].commits.append(commit)
    return layers


def build(repo: str, gap: int = DEFAULT_GAP, max_commits: int = DEFAULT_MAX, since: str = "") -> Model:
    inside = git(repo, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        raise RuntimeError(f"不是 git 仓库：{repo}")
    commits = read_commits(repo, max_commits, since)
    if not commits:
        raise RuntimeError(f"该范围没有提交：{since}..HEAD" if since else "仓库里没有提交")
    return Model(
        repo=repo_name(repo),
        generated_at=datetime.now(timezone.utc).astimezone(),
        gap=gap,
        commits=commits,
        layers=group_layers(commits, gap),
        since=since,
    )


# ------------------------------------------------------------------ HTML
def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def fmt_time(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def fmt_span(layer: Layer) -> str:
    if layer.start.date() == layer.end.date():
        return f"{layer.start:%H:%M}–{layer.end:%H:%M}"
    return f"{layer.start:%m-%d %H:%M} – {layer.end:%m-%d %H:%M}"


def status_class(status: str) -> str:
    return {"A": "add", "M": "mod", "D": "del", "R": "ren"}.get(status[:1], "mod")


def file_badge(status: str, path: str) -> str:
    return (
        f'<li><span class="badge {status_class(status)}" title="{esc(status)}">'
        f'{esc(status[:1])}</span><span class="path">{esc(path)}</span></li>'
    )


def render_commit(commit: Commit) -> str:
    files = commit.files
    preview = "".join(file_badge(s, p) for s, p in files[:FILE_PREVIEW])
    rest = files[FILE_PREVIEW:]
    more = ""
    if rest:
        more = (
            f'<details><summary>+{len(rest)} 个文件</summary><ul>'
            + "".join(file_badge(s, p) for s, p in rest)
            + "</ul></details>"
        )
    return f"""
      <article class="commit">
        <h3>{esc(commit.subject)}</h3>
        <p class="meta"><code title="{esc(commit.sha)}">{esc(commit.short)}</code>
          · {esc(commit.author)} · {fmt_time(commit.dt)}</p>
        <ul class="files">{preview}</ul>{more}
      </article>"""


def render_layer(layer: Layer, total: int) -> str:
    density = max(2, round(len(layer.commits) / max(1, total) * 10))
    cards = "".join(render_commit(c) for c in layer.commits)
    return f"""
    <section class="layer" style="--density:{density}px">
      <div class="rail">
        <div class="index">L{layer.index:02d}</div>
        <div class="span">{esc(fmt_span(layer))}</div>
        <div class="count">{len(layer.commits)} commits · {layer.changes} changes</div>
      </div>
      <div class="band">
        <div class="cards">{cards}</div>
      </div>
    </section>"""


def render_html(model: Model) -> str:
    first, last = model.commits[0].dt, model.commits[-1].dt
    layers_html = "".join(render_layer(layer, len(model.commits)) for layer in model.layers)
    range_note = f" · 自 <code>{esc(model.since[:8])}</code> 起" if model.since else ""
    return f"""<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Strata · {esc(model.repo)}</title>
<style>
:root {{
  --ink: #1d1d1b; --muted: #6b6a66; --paper: #faf9f5; --line: #dedbd2;
  --add: #2f7d4f; --mod: #8a6d1f; --del: #a33a2f; --ren: #3a5f8a;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 40px 24px 64px; background: var(--paper); color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans SC", "PingFang SC", sans-serif;
  line-height: 1.55;
}}
main {{ max-width: 1080px; margin: 0 auto; }}
header {{ border-bottom: 2px solid var(--ink); padding-bottom: 16px; margin-bottom: 28px; }}
h1 {{ margin: 0; font-size: 34px; letter-spacing: .04em; font-weight: 600; }}
h1 small {{ font-size: 15px; color: var(--muted); font-weight: 400; margin-left: 10px; }}
.sub {{ margin: 8px 0 0; color: var(--muted); }}
.stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 24px 0 36px; }}
.stat {{ border: 1px solid var(--line); background: #fff; padding: 12px 14px; border-radius: 4px; }}
.stat b {{ display: block; font-size: 24px; font-weight: 600; }}
.stat span {{ color: var(--muted); font-size: 13px; }}
.layer {{ display: grid; grid-template-columns: 150px 1fr; gap: 18px; margin: 0 0 14px; }}
.rail {{ padding-top: 10px; text-align: right; }}
.index {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; color: var(--muted); }}
.span {{ font-weight: 600; font-size: 14px; }}
.count {{ color: var(--muted); font-size: 12px; }}
.band {{ border-left: var(--density) solid #cfc9ba; background: #fff; border-radius: 0 4px 4px 0; padding: 14px; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; }}
.commit {{ border: 1px solid var(--line); border-radius: 4px; padding: 10px 12px; background: #fdfcf9; }}
.commit h3 {{ margin: 0 0 4px; font-size: 14px; font-weight: 600; }}
.meta {{ margin: 0 0 8px; color: var(--muted); font-size: 12px; }}
code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
.files {{ list-style: none; margin: 0; padding: 0; font-size: 12px; }}
.files li {{ display: flex; gap: 6px; align-items: baseline; margin: 2px 0; }}
.badge {{ flex: none; width: 16px; text-align: center; border-radius: 3px; color: #fff; font-size: 10px; line-height: 16px; }}
.add {{ background: var(--add); }} .mod {{ background: var(--mod); }}
.del {{ background: var(--del); }} .ren {{ background: var(--ren); }}
.path {{ overflow-wrap: anywhere; }}
details {{ margin-top: 4px; font-size: 12px; color: var(--muted); }}
summary {{ cursor: pointer; }}
footer {{ margin-top: 40px; border-top: 1px solid var(--line); padding-top: 14px; color: var(--muted); font-size: 12px; }}
.legend {{ display: flex; gap: 14px; flex-wrap: wrap; margin: 10px 0 0; }}
.legend span {{ display: inline-flex; gap: 5px; align-items: center; }}
@media (max-width: 640px) {{
  .layer {{ grid-template-columns: 1fr; }}
  .rail {{ text-align: left; padding-top: 0; display: flex; gap: 10px; align-items: baseline; }}
}}
</style>
</head>
<body>
<main>
<header>
  <h1>Strata <small>{esc(model.repo)}</small></h1>
  <p class="sub">{esc(fmt_time(first))} → {esc(fmt_time(last))} · 按停顿切层，间隔阈值 {model.gap} 秒{range_note}</p>
  <div class="legend">
    <span><b class="badge add">A</b> 新增</span>
    <span><b class="badge mod">M</b> 修改</span>
    <span><b class="badge del">D</b> 删除</span>
    <span><b class="badge ren">R</b> 重命名</span>
  </div>
</header>
<section class="stats">
  <div class="stat"><b>{len(model.commits)}</b><span>commits</span></div>
  <div class="stat"><b>{len(model.layers)}</b><span>layers</span></div>
  <div class="stat"><b>{len(model.files)}</b><span>files touched</span></div>
  <div class="stat"><b>{len(model.authors)}</b><span>authors</span></div>
</section>
{layers_html}
<footer>
  由 <code>strata.py v{VERSION}</code> 生成于 {esc(fmt_time(model.generated_at))}。
  单文件、无外部请求、无脚本；直接打开或离线发送即可。
</footer>
</main>
</body>
</html>
"""


# ------------------------------------------------------------------ 输出
def to_json(model: Model) -> dict:
    return {
        "version": VERSION,
        "repo": model.repo,
        "generated_at": model.generated_at.isoformat(),
        "gap": model.gap,
        "since": model.since,
        "totals": {
            "commits": len(model.commits),
            "layers": len(model.layers),
            "files": len(model.files),
            "authors": model.authors,
        },
        "layers": [
            {
                "index": layer.index,
                "start": layer.start.isoformat(),
                "end": layer.end.isoformat(),
                "commits": [
                    {
                        "sha": c.sha,
                        "time": c.dt.isoformat(),
                        "author": c.author,
                        "subject": c.subject,
                        "files": [{"status": s, "path": p} for s, p in c.files],
                    }
                    for c in layer.commits
                ],
            }
            for layer in model.layers
        ],
    }


def summary(model: Model) -> str:
    first, last = model.commits[0].dt, model.commits[-1].dt
    lines = [
        f"strata: {len(model.commits)} commits · {len(model.layers)} layers · "
        f"{len(model.files)} files · {len(model.authors)} author(s) · "
        f"{fmt_time(first)} → {fmt_time(last)}",
    ]
    for layer in model.layers:
        subjects = " / ".join(c.subject for c in layer.commits[:2])
        if len(layer.commits) > 2:
            subjects += f" / … (+{len(layer.commits) - 2})"
        lines.append(
            f"  L{layer.index:02d}  {fmt_span(layer):<20} "
            f"{len(layer.commits):>3} commits  {subjects}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strata", description="git 地层图")
    parser.add_argument("repo", nargs="?", default=".", help="仓库路径（默认当前目录）")
    parser.add_argument("--out", default="strata.html", help="输出 HTML 路径")
    parser.add_argument("--gap", type=int, default=DEFAULT_GAP, help="切层间隔，秒（默认 300）")
    parser.add_argument("--max-commits", type=int, default=DEFAULT_MAX, help="最多读取多少条提交")
    parser.add_argument("--since", default="", help="只看这个提交之后的新层（SHA..HEAD）")
    parser.add_argument("--json", action="store_true", help="输出 JSON 模型，不写 HTML")
    parser.add_argument("--version", action="version", version=f"strata {VERSION}")
    args = parser.parse_args(argv)

    if args.gap < 0 or args.max_commits < 1:
        print("gap 必须 ≥ 0，max-commits 必须 ≥ 1", file=sys.stderr)
        return 2
    try:
        model = build(args.repo, gap=args.gap, max_commits=args.max_commits, since=args.since)
    except RuntimeError as exc:
        print(f"strata: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(to_json(model), ensure_ascii=False, indent=2))
        return 0

    out = os.path.abspath(args.out)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(render_html(model))
    print(summary(model))
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
