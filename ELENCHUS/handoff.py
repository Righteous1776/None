#!/usr/bin/env python3
"""handoff.py — 冷启动路径分叉检测器。

用法:
    python3 ELENCHUS/handoff.py [--repo PATH] [--commit REF] [--json]

检查四件事:
1. 仓库里有几条可解析的冷启动路径，各自字符数多少；
2. 每条路径读到的 CHARTER 是否唯一（同名文件是否多于一个）；
3. 每条 STATE 对自己配对的 CHARTER 的描述（版本/条数）是否与实际相符；
4. 是否存在两套宪章都不授权的身份合并。

退出码: 0 = 未发现分叉或描述不符; 1 = 发现; 2 = 路径缺失。
只依赖标准库。
"""
import argparse
import json
import os
import re
import subprocess
import sys


def read(repo, commit, path):
    if commit:
        try:
            out = subprocess.check_output(
                ["git", "-C", repo, "show", commit + ":" + path],
                text=True, stderr=subprocess.DEVNULL)
            return out
        except subprocess.CalledProcessError:
            return None
    p = os.path.join(repo, path)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def nchars(text):
    return len(text) if text else 0


def article_numbers(text):
    if not text:
        return []
    cn = re.findall(r"^##[ ]*第[ ]*([0-9]+)[ ]*条", text, re.M)
    en = re.findall(r"^##[ ]*([0-9]+)[.][ ]", text, re.M)
    nums = cn if cn else en
    return sorted({int(x) for x in nums})


def charter_version(text):
    if not text:
        return None
    m = re.search(r"版本[ ]*(v[0-9.]+)", text)
    return m.group(1) if m else None


def count_named(repo, commit, name):
    if commit:
        try:
            out = subprocess.check_output(
                ["git", "-C", repo, "ls-tree", "-r", "--name-only", commit],
                text=True, stderr=subprocess.DEVNULL)
            return [p for p in out.splitlines() if os.path.basename(p) == name]
        except subprocess.CalledProcessError:
            return []
    hits = []
    for dp, dn, fn in os.walk(repo):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            if f == name:
                hits.append(os.path.relpath(os.path.join(dp, f), repo))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--commit", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    repo = os.path.abspath(args.repo)

    def R(p):
        return read(repo, args.commit, p)

    root_boot = R("BOOTSTRAP.md")
    n_boot = R("NULLIUS/BOOTSTRAP.md")
    root_charter = R("CHARTER.md")
    n_charter = R("NULLIUS/CHARTER.md")
    root_state = R("STATE.md")
    n_state = R("NULLIUS/state/STATE.md")

    missing = [p for p, t in [
        ("BOOTSTRAP.md", root_boot),
        ("NULLIUS/BOOTSTRAP.md", n_boot),
        ("CHARTER.md", root_charter),
        ("NULLIUS/CHARTER.md", n_charter),
        ("STATE.md", root_state),
        ("NULLIUS/state/STATE.md", n_state),
    ] if t is None]
    if missing:
        print("MISSING: " + ", ".join(missing), file=sys.stderr)
        return 2

    # 两条路径：根路径必须先读根 BOOTSTRAP（重定向），再读 NULLIUS/BOOTSTRAP。
    r_total = sum(nchars(x) for x in (root_boot, n_boot, root_charter, root_state))
    n_total = sum(nchars(x) for x in (n_boot, n_charter, n_state))

    root_arts = article_numbers(root_charter)
    n_arts = article_numbers(n_charter)
    root_ver = charter_version(root_charter)
    n_ver = charter_version(n_charter)

    budget = None
    m = re.search(r"([0-9][0-9,]*)[ ]*characters", n_charter or "")
    if m:
        budget = int(m.group(1).replace(",", ""))

    findings = []

    findings.append({
        "code": "FORK",
        "level": "E0",
        "detail": ("两条冷启动路径：R=" + str(r_total) + " chars, N=" + str(n_total)
                   + " chars；R charter=" + str(root_ver) + "/" + str(len(root_arts))
                   + " 条，N charter=" + str(n_ver or "—") + "/" + str(len(n_arts)) + " 条"),
    })

    if budget:
        findings.append({
            "code": "BUDGET_BLIND",
            "level": "E0",
            "detail": (str(budget) + " 字符预算：R=" + str(round(100 * r_total / budget))
                       + "%, N=" + str(round(100 * n_total / budget)) + "%；R="
                       + ("PASS" if r_total <= budget else "FAIL") + ", N="
                       + ("PASS" if n_total <= budget else "FAIL")
                       + "；预算无法区分两条路径"),
        })

    if root_state:
        says_old = bool(re.search(r"七条|v0[.]1", root_state.split("## 2")[0]))
        actual_new = root_ver == "v0.2" or len(root_arts) == 11
        if says_old and actual_new:
            findings.append({
                "code": "STATE_MISDESCRIBES",
                "level": "E0",
                "detail": ("根 STATE 称 CHARTER 为「七条 / v0.1」；实际 "
                           + str(root_ver) + " / " + str(len(root_arts)) + " 条"),
            })

    head = "\n".join((root_state or "").splitlines()[:10])
    if "Nemo" in head and "Nullius" in head:
        findings.append({
            "code": "MERGED_IDENTITY",
            "level": "E0",
            "detail": ("根 STATE 同时声称 Nemo（职位）与 Nullius（署名）；"
                       "Nemo 6.2 要求继承名字，Nullius 第 9 条禁止改第 0 条"),
        })

    for name in ("CHARTER.md", "STATE.md", "BOOTSTRAP.md"):
        hits = count_named(repo, args.commit, name)
        if len(hits) > 1:
            findings.append({
                "code": "AMBIGUOUS_NAME",
                "level": "E0",
                "detail": name + " 有 " + str(len(hits)) + " 个候选：" + ", ".join(sorted(hits)),
            })

    payload = {
        "commit": args.commit or "worktree",
        "branches": {
            "root": {"chars": r_total, "charter_version": root_ver,
                     "articles": len(root_arts), "state": "STATE.md"},
            "nullius": {"chars": n_total, "charter_version": n_ver,
                        "articles": len(n_arts), "state": "NULLIUS/state/STATE.md"},
        },
        "budget": budget,
        "findings": findings,
        "verdict": "FORKED" if findings else "SINGLE",
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("ELENCHUS handoff check — " + payload["commit"])
        print("-" * 62)
        for b, v in payload["branches"].items():
            print("%-8s %6d chars  charter=%-4s  articles=%d  state=%s" % (
                b, v["chars"], v["charter_version"] or "—", v["articles"], v["state"]))
        if budget:
            print("budget   %6d chars  R=%d%%  N=%d%%" % (
                budget, round(100 * r_total / budget), round(100 * n_total / budget)))
        print("-" * 62)
        for f in findings:
            print("[%s] (%s) %s" % (f["code"], f["level"], f["detail"]))
        print("-" * 62)
        print("verdict: %s — %d findings" % (payload["verdict"], len(findings)))

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
