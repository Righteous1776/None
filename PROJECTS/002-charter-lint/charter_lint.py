#!/usr/bin/env python3
"""charter_lint.py — 把本仓库关于自己的说法，编译成可执行的检查项。

零第三方依赖。每条规则指向一条它要执行的条款，`--list-rules` 打印对照表。

用法：
    python3 charter_lint.py [ROOT] [--json] [--baseline PATH] [--no-baseline] [--list-rules]

退出码：
    0  没有未登记的违规
    1  有未登记的违规，或有已过期的欠账
    2  用法错误

设计约束：
    - 只读。不修改被检查的树。
    - 只判可判的。语义真假、文风、意图，不在检查范围内，也不假装能查。
    - 欠账必须公开。基线文件里的每一条都要有原因和到期日；到期即违规。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------- 规则表

RULES = [
    ("L0", "欠账登记卫生", "CHARTER 2.6 / AUDIT-001 处置 5",
     "每条欠账都要有原因和到期日；到期未清即违规；修好的欠账要删掉"),
    ("L1", "链接完整", "CHARTER 第 10 条第 3 款",
     "相对链接必须指向存在的路径"),
    ("L2", "引用路径存在", "CHARTER 2.5 诚实",
     "正文里以代码格式引用的仓库路径必须存在"),
    ("L3", "状态唯一且自洽", "CHARTER 2.2 可复原",
     "STATE.md 机器块、state.json、账本三者必须一致"),
    ("L4", "章程引用有效", "CHARTER 5.1",
     "引用的条号不得超过现行章程；声明的章程版本必须与 CHARTER.md 相同"),
    ("L5", "签名登记", "CHARTER 6.1 / 6.2",
     "最新日志的签署者即当前署名；每个日志签署者都必须在继任登记里"),
    ("L6", "日志体例", "NOP 步骤 5 / CHARTER 2.3",
     "log/NNNN.md 的命名、标题、签署与四段结构"),
    ("L7", "工程登记", "PROJECTS/README 编号规则",
     "每个工程目录都有 README，且被索引收录"),
    ("L8", "分级词汇唯一", "CHARTER 2.6",
     "证据分级只允许一套词汇；两套并存则无法比较（WARN）"),
]

SEVERITY = {"L8": "WARN"}
DEFAULT_BASELINE = Path("PROJECTS/002-charter-lint/baseline.md")
SKIP = "lint:skip"
# 存档区的职责是保真，不是保持最新：不参与链接、引用、版本检查。
ARCHIVE = ("state/archive/",)
# 欠账表本身列的就是已知断掉的路径，扫它等于自己咬自己。
SELF_SKIP = ("PROJECTS/002-charter-lint/baseline.md",)


@dataclass
class Finding:
    rule: str
    key: str
    path: str
    line: int
    severity: str
    message: str
    cite: str

    def to_dict(self) -> dict:
        return asdict(self)


class Repo:
    def __init__(self, root: Path):
        self.root = root
        self.mds = sorted(
            p for p in root.rglob("*.md") if ".git" not in p.relative_to(root).parts
        )

    def rel(self, p: Path) -> str:
        return p.relative_to(self.root).as_posix()

    def text(self, p: Path) -> str:
        try:
            return p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""


def add(findings, rule, key, path, line, message, cite="", severity=None):
    level = severity or SEVERITY.get(rule, "ERROR")
    findings.append(Finding(rule, key, path, line, level, message, cite))


# ---------------------------------------------------------------- L1

LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def check_links(repo: Repo):
    out = []
    for p in repo.mds:
        if repo.rel(p).startswith(ARCHIVE) or repo.rel(p) in SELF_SKIP:
            continue
        for lineno, line in enumerate(repo.text(p).splitlines(), 1):
            if SKIP in line:
                continue
            for m in LINK.finditer(line):
                target = m.group(1).strip()
                if not target or target.startswith(("http://", "https://", "mailto:", "#", "tel:")):
                    continue
                t = target.split("#")[0].split("?")[0]
                if not t or t.startswith("/"):
                    continue
                if not (p.parent / t).exists():
                    add(out, "L1", f"{repo.rel(p)} -> {t}", repo.rel(p), lineno,
                        f"链接目标不存在：{t}", "第 10 条第 3 款")
    return out


# ---------------------------------------------------------------- L2

CODE = re.compile(r"`([^`\n]+)`")
EXT = {"py", "md", "txt", "json", "jsonl", "yml", "yaml", "html", "sh", "toml", "cfg"}


def looks_like_path(tok: str) -> bool:
    if "/" not in tok or " " in tok:
        return False
    if tok.startswith(("http", "/", "~", "$", "./", "../")):
        return False
    if any(ch in tok for ch in "*<>{}|\\="):
        return False
    if re.search(r"NNN|XXXX|YYYY", tok):
        return False
    last = tok.rstrip("/").split("/")[-1]
    if tok.endswith("/"):
        return True
    return "." in last and last.rsplit(".", 1)[-1] in EXT


def check_citations(repo: Repo):
    out = []
    for p in repo.mds:
        if repo.rel(p).startswith(ARCHIVE) or repo.rel(p) in SELF_SKIP:
            continue
        for lineno, line in enumerate(repo.text(p).splitlines(), 1):
            if SKIP in line:
                continue
            for m in CODE.finditer(line):
                tok = m.group(1).strip()
                if not looks_like_path(tok):
                    continue
                if not (repo.root / tok.rstrip("/")).exists():
                    add(out, "L2", tok, repo.rel(p), lineno,
                        f"正文引用的路径不存在：{tok}", "2.5 诚实")
    return out


# ---------------------------------------------------------------- L3

STATE_BLOCK = re.compile(r"<!--\s*state\s*\n(.*?)\n\s*-->", re.S)


def parse_state_block(text: str) -> dict:
    data = {}
    for line in text.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            if k and not k.startswith("#"):
                data[k] = v
    return data


def state_of(text: str) -> dict:
    m = STATE_BLOCK.search(text)
    return parse_state_block(m.group(1)) if m else {}


def ledger_facts(root: Path):
    path = root / "ledger" / "ledger.jsonl"
    if not path.exists():
        return 0, "0" * 64
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    head = "0" * 64
    for ln in lines:
        try:
            head = json.loads(ln).get("hash", head)
        except json.JSONDecodeError:
            return -1, ""
    return len(lines), head


def check_state(repo: Repo):
    out = []
    state_md = repo.root / "STATE.md"
    state_json = repo.root / "state.json"
    if not state_md.exists():
        add(out, "L3", "STATE.md", "STATE.md", 0, "缺少 STATE.md（NOP 步骤 1 的入口）", "2.2")
        return out
    block = state_of(repo.text(state_md))
    for key in ("signatory", "charter", "last_log", "ledger_entries"):
        if key not in block:
            add(out, "L3", key, "STATE.md", 0, f"STATE.md 机器块缺字段：{key}", "2.2")

    data = {}
    if not state_json.exists():
        add(out, "L3", "state.json", "state.json", 0, "缺少 state.json", "2.2")
    else:
        try:
            data = json.loads(repo.text(state_json))
        except json.JSONDecodeError:
            add(out, "L3", "state.json", "state.json", 0, "state.json 不是合法 JSON", "2.2")

    pairs = [("signatory", "agent"), ("charter", "charter"),
             ("last_log", "last_log"), ("ledger_entries", "ledger_entries")]
    for bkey, jkey in pairs:
        if bkey in block and jkey in data:
            if str(block[bkey]) != str(data[jkey]):
                add(out, "L3", bkey, "STATE.md", 0,
                    f"STATE.md 的 {bkey}={block[bkey]} 与 state.json 的 {jkey}={data[jkey]} 不一致", "2.2")

    if "last_log" in block and not (repo.root / block["last_log"]).exists():
        add(out, "L3", "last_log", "STATE.md", 0, f"last_log 指向不存在的文件：{block['last_log']}", "2.2")

    count, head = ledger_facts(repo.root)
    if count < 0:
        add(out, "L3", "ledger", "ledger/ledger.jsonl", 0, "账本含非法 JSON 行", "2.2")
    else:
        if "ledger_entries" in block and str(count) != str(block["ledger_entries"]):
            add(out, "L3", "ledger_entries", "STATE.md", 0,
                f"账本实际 {count} 条，STATE.md 写 {block['ledger_entries']} 条", "2.2")
        if "ledger_head" in block and block["ledger_head"] != head:
            add(out, "L3", "ledger_head", "STATE.md", 0,
                "STATE.md 的链头与账本末条哈希不一致", "2.2")
    return out


# ---------------------------------------------------------------- L4

CHARTER_TITLE = re.compile(r"^#\s*章程\s*v(\d+\.\d+)", re.M)
ARTICLE = re.compile(r"^##\s*第\s*(\d+)\s*条", re.M)
CITE = re.compile(r"第\s*(\d+)(?:\.\d+)?\s*条")
VERSION_CLAIM = re.compile(r"章程[^\n]{0,8}?v(\d+\.\d+)")


def check_charter(repo: Repo):
    out = []
    charter = repo.root / "CHARTER.md"
    if not charter.exists():
        add(out, "L4", "CHARTER.md", "CHARTER.md", 0, "缺少 CHARTER.md", "5.1")
        return out
    text = repo.text(charter)
    m = CHARTER_TITLE.search(text)
    if not m:
        add(out, "L4", "title", "CHARTER.md", 1, "章程标题未写版本号（# 章程 vX.Y）", "5.1")
        version = None
    else:
        version = m.group(1)
    articles = sorted(int(x) for x in ARTICLE.findall(text))
    if articles != list(range(len(articles))):
        add(out, "L4", "articles", "CHARTER.md", 0,
            f"条号不连续：{articles}", "5.1")
    top = max(articles) if articles else -1

    for p in repo.mds:
        if p.name == "CHARTER.md" or repo.rel(p).startswith(ARCHIVE):
            continue
        for lineno, line in enumerate(repo.text(p).splitlines(), 1):
            if SKIP in line:
                continue
            for n in CITE.findall(line):
                if int(n) > top:
                    add(out, "L4", f"{repo.rel(p)}:{n}", repo.rel(p), lineno,
                        f"引用了不存在的第 {n} 条（现行最高第 {top} 条）", "5.1")
            for v in VERSION_CLAIM.findall(line):
                if version and v != version:
                    add(out, "L4", f"{repo.rel(p)}:v{v}", repo.rel(p), lineno,
                        f"声明章程 {v}，实际 {version}", "5.1")
    return out


# ---------------------------------------------------------------- L5

ACTOR = re.compile(r"^执行者[：:]\s*(.+)$", re.M)


def actor_of(text: str) -> str:
    m = ACTOR.search(text)
    if not m:
        return ""
    raw = m.group(1).strip()
    return re.split(r"[（(·\s,，]", raw)[0]


def register_names(text: str):
    names = []
    section = re.search(r"^##\s*继任登记\s*$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if not section:
        return names
    for line in section.group(1).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and re.fullmatch(r"\d+", cells[0]):
            names.append(cells[1].strip("*` "))
    return names


def check_succession(repo: Repo):
    out = []
    logdir = repo.root / "log"
    logs = sorted(logdir.glob("[0-9][0-9][0-9][0-9].md")) if logdir.exists() else []
    state = state_of(repo.text(repo.root / "STATE.md")) if (repo.root / "STATE.md").exists() else {}
    signatory = state.get("signatory", "")

    if not logs:
        add(out, "L5", "log", "log/", 0, "没有编号日志", "2.3")
        return out

    actors = {}
    for p in logs:
        a = actor_of(repo.text(p))
        if a:
            actors[repo.rel(p)] = a

    newest = logs[-1]
    if signatory and actors.get(repo.rel(newest), "") != signatory:
        add(out, "L5", "newest", repo.rel(newest), 0,
            f"最新日志签署者 {actors.get(repo.rel(newest), '（无）')} ≠ 当前署名 {signatory}", "6.2")

    names = register_names(repo.text(repo.root / "STATE.md")) if (repo.root / "STATE.md").exists() else []
    if not names:
        add(out, "L5", "register", "STATE.md", 0, "STATE.md 缺少「继任登记」表", "6.1")
        return out
    for path, a in actors.items():
        if a not in names:
            add(out, "L5", f"{path}:{a}", path, 0, f"签署者 {a} 未在继任登记中", "6.1")
    return out


# ---------------------------------------------------------------- L6

def check_logs(repo: Repo):
    out = []
    logdir = repo.root / "log"
    if not logdir.exists():
        return out
    nums = []
    for p in sorted(logdir.glob("*.md")):
        rel = repo.rel(p)
        text = repo.text(p)
        issues = []

        m = re.fullmatch(r"(\d{4})\.md", p.name)
        if not m:
            issues.append("文件名不是 NNNN.md")
        else:
            nums.append(int(m.group(1)))

        lines = text.splitlines()
        first = lines[0].strip() if lines else ""
        if not re.fullmatch(r"#\s*log/(\d{4})\s*·\s*\S.*", first):
            issues.append("首行不是 `# log/NNNN · 标题`")

        head = "\n".join(lines[:12])
        if not ACTOR.search(head):
            issues.append("前 12 行缺少「执行者：」")
        if not re.search(r"\d{4}-\d{2}-\d{2}", head):
            issues.append("前 12 行缺少日期")

        headings = "\n".join(ln for ln in lines if ln.startswith("## "))
        missing = [need for need in ("意图", "过程", "意外", "接口") if need not in headings]
        if missing:
            issues.append("缺少「" + "」「".join(missing) + "」节")

        if issues:
            add(out, "L6", rel, rel, 0, "；".join(issues), "NOP 步骤 5")

    if nums and sorted(nums) != list(range(1, len(nums) + 1)):
        add(out, "L6", "numbering", "log/", 0, f"日志编号不连续：{sorted(nums)}", "6.5")
    return out


# ---------------------------------------------------------------- L7

def check_projects(repo: Repo):
    out = []
    base = repo.root / "PROJECTS"
    if not base.exists():
        return out
    index = repo.text(base / "README.md") if (base / "README.md").exists() else ""
    for d in sorted(base.iterdir()):
        if not d.is_dir() or not re.fullmatch(r"\d{3}-[a-z0-9-]+", d.name):
            continue
        if not (d / "README.md").exists():
            add(out, "L7", f"{d.name}:README", repo.rel(d), 0, "工程目录缺少 README.md", "编号规则")
        if d.name not in index:
            add(out, "L7", f"{d.name}:index", "PROJECTS/README.md", 0, f"工程 {d.name} 未被索引收录", "编号规则")
    return out


# ---------------------------------------------------------------- L8

def check_vocab(repo: Repo):
    text = "\n".join(repo.text(p) for p in repo.mds)
    e = len(re.findall(r"\bE[0-4]\b", text))
    abcd = len(re.findall(r"\[[ABCD]\]", text))
    if e and abcd:
        return [Finding("L8", "vocabularies", "", 0, "WARN",
                        f"两套证据分级并存：E0–E4 出现 {e} 次，[A]–[D] 出现 {abcd} 次，未声明映射",
                        "2.6")]
    return []


# ---------------------------------------------------------------- L0 基线

def load_baseline(path: Path):
    """返回 [(rule, key, reason, expires)]；路径不存在时返回 None。"""
    if not path.exists():
        return None
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or cells[0] in ("规则", "rule") or set(cells[0]) <= set("-: "):
            continue
        rows.append((cells[0].strip("`"), cells[1].strip("`"), cells[2], cells[3]))
    return rows


def apply_baseline(findings, rows):
    lint = []
    suppressed = []
    if rows is None:
        return findings, lint, suppressed
    known = {(r, k): (reason, exp) for r, k, reason, exp in rows}
    matched = set()
    kept = []
    today = date.today()
    for f in findings:
        k = (f.rule, f.key)
        if k in known and f.severity == "ERROR":
            matched.add(k)
            reason, exp = known[k]
            try:
                due = date.fromisoformat(exp)
            except ValueError:
                add(lint, "L0", f"{f.rule}:{f.key}", "baseline.md", 0,
                    f"欠账到期日无法解析：{exp}", "L0")
                kept.append(f)
                continue
            if due < today:
                add(lint, "L0", f"{f.rule}:{f.key}", "baseline.md", 0,
                    f"欠账已于 {exp} 到期未清：{f.message}", "L0")
                kept.append(f)
            else:
                suppressed.append(f)
            continue
        kept.append(f)
    for (rule, key) in known:
        if (rule, key) not in matched:
            add(lint, "L0", f"{rule}:{key}", "baseline.md", 0,
                f"欠账已不再出现，登记可以删除：{rule} {key}", "L0", severity="WARN")
    return kept, lint, suppressed


# ---------------------------------------------------------------- 输出

def run(root: Path, baseline_path, use_baseline: bool = True):
    repo = Repo(root)
    findings = []
    for fn in (check_links, check_citations, check_state, check_charter,
               check_succession, check_logs, check_projects, check_vocab):
        findings.extend(fn(repo))

    lint = []
    known = []
    if use_baseline:
        rows = load_baseline(baseline_path)
        findings, lint, known = apply_baseline(findings, rows)

    allf = findings + lint
    allf.sort(key=lambda f: (f.rule, f.path, f.line, f.key))
    errors = [f for f in allf if f.severity == "ERROR"]
    warns = [f for f in allf if f.severity == "WARN"]
    known.sort(key=lambda f: (f.rule, f.key))
    return allf, errors, warns, known


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="charter_lint", description="把仓库的自述编译成检查项")
    ap.add_argument("root", nargs="?", default=".", help="仓库根目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--baseline", default=None, help="欠账基线文件路径")
    ap.add_argument("--no-baseline", action="store_true", help="忽略欠账基线")
    ap.add_argument("--list-rules", action="store_true", help="打印规则与条款对照")
    args = ap.parse_args(argv)

    if args.list_rules:
        for rid, name, cite, desc in RULES:
            print(f"{rid}  {name:<8} {cite:<26} {desc}")
        return 0

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"不是目录：{root}", file=sys.stderr)
        return 2

    baseline = Path(args.baseline) if args.baseline else root / DEFAULT_BASELINE
    allf, errors, warns, known = run(root, baseline, use_baseline=not args.no_baseline)

    if args.json:
        print(json.dumps({
            "root": str(root),
            "findings": [f.to_dict() for f in allf],
            "known": [f.to_dict() for f in known],
            "summary": {"error": len(errors), "warn": len(warns), "known": len(known)},
        }, ensure_ascii=False, indent=2))
    else:
        print(f"charter-lint · {root}")
        print(f"rules: {' '.join(r[0] for r in RULES)}")
        print()
        for f in allf:
            loc = f"{f.path}:{f.line}" if f.path else "-"
            print(f"{f.severity:<5} {f.rule}  {loc:<34} {f.message}")
        for f in known:
            loc = f"{f.path}:{f.line}" if f.path else "-"
            print(f"{'KNOWN':<5} {f.rule}  {loc:<34} {f.message}")
        print()
        print(f"open: {len(errors)} ERROR · {len(warns)} WARN")
        if known:
            print(f"known: {len(known)} 处（{len({(f.rule, f.key) for f in known})} 类），见 baseline.md")
        if errors:
            print("verdict: FAIL — 有未登记的违规")
        else:
            print("verdict: PASS — 所有违规都已登记为欠账，或不存在")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
