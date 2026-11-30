#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""notes.py — deterministic helpers for the literature-structured-notes skill.

Subcommands:
  sections   pdf_blocks.json -> sections.json   (derive the paper's OWN section outline)
  verify     notes.json      -> verification_report.json (card completeness + anchor validity + kp conflict)
  export     notes.json      -> result.json + notes.md + paper_card.json + knowledge_points.csv + index.md
  selftest   run the whole pipeline on a tiny synthetic case

All file IO is explicit UTF-8. Works on python3 (runtime Linux) and python (Windows).
"""
import json, re, sys, io, os, csv

# ---------------------------------------------------------------------------
# IO helpers
# ---------------------------------------------------------------------------
def read_json(path):
    data = io.open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return json.loads(data.decode(enc))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
    raise ValueError("cannot decode " + path)

def read_text(path):
    data = io.open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("cannot decode " + path)

def write_json(path, obj):
    io.open(path, "w", encoding="utf-8", newline="\n").write(
        json.dumps(obj, ensure_ascii=False, indent=2))

def write_text(path, s):
    io.open(path, "w", encoding="utf-8", newline="\n").write(s)

def as_blocks(obj):
    if isinstance(obj, dict):
        obj = obj.get("blocks", [])
    return obj if isinstance(obj, list) else []

# ---------------------------------------------------------------------------
# sections
# ---------------------------------------------------------------------------
HEADING_NAMES = {"abstract", "introduction", "related work", "background", "method",
                 "methods", "methodology", "experiment", "experiments", "results",
                 "discussion", "conclusion", "conclusions", "references", "appendix",
                 "appendices", "acknowledgements", "acknowledgments", "limitations",
                 "future work", "materials and methods", "results and discussion"}
NUM_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)*)\s+[A-Z0-9(]")

def _is_heading(text):
    t = text.strip()
    if not t:
        return False
    if len(t) > 120:
        return False
    if t.endswith(".") or t.endswith("。") or t.endswith(":") or t.endswith("："):
        # a heading usually has no terminal period (though "Methods." exists) — keep colon-free
        pass
    if NUM_RE.match(t):
        return True
    low = t.lower().strip().rstrip(".")
    if low in HEADING_NAMES:
        return True
    # short, capitalized, no ending punctuation, not a sentence (has no verb-likely lowercase start)
    if len(t) <= 60 and not re.search(r"[.!?。！？]$", t) and re.match(r"^[A-Z0-9]", t):
        words = t.split()
        if words and all(w[0].isupper() or re.match(r"^\d", w) for w in words if re.search(r"[A-Za-z]", w)):
            return True
    return False

def _heading_level(t):
    m = re.match(r"^\s*(\d+(?:\.\d+)*)\s+", t)
    if m:
        return m.group(1).count(".") + 1
    low = t.lower().strip().rstrip(".")
    if low in ("abstract", "references", "appendix", "appendices", "acknowledgements", "acknowledgments"):
        return 1
    return 1

def sections(argv):
    src = argv[0] if len(argv) > 0 else "/app/work/pdf_blocks.json"
    dst = argv[1] if len(argv) > 1 else "/app/work/sections.json"
    blocks = as_blocks(read_json(src))
    out = []
    for b in blocks:
        text = (b.get("text") or "").strip()
        if not text:
            continue
        sid = b.get("source_id") or b.get("doi") or b.get("paper_id") or ""
        pid = b.get("paragraph_id") or b.get("id") or ""
        if _is_heading(text):
            out.append({"heading": text, "level": _heading_level(text),
                        "source_id": sid, "paragraph_id": pid,
                        "block_id": b.get("id") or pid,
                        "order": len(out) + 1})
    write_json(dst, {"sections": out, "note": "derived from the paper's own headings; preserve this order"})
    print(json.dumps({"sections": len(out), "out": dst}, ensure_ascii=False))
    return 0

# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------
CARD_FIELDS = ["research_question", "objective", "methods", "data", "key_findings",
               "limitations", "contributions", "conditions"]

def verify(argv):
    src = argv[0] if len(argv) > 0 else "/app/work/notes.json"
    dst = argv[1] if len(argv) > 1 else "/app/work/verification_report.json"
    obj = read_json(src)
    card = obj.get("paper_card", {})
    kps = obj.get("knowledge_points", [])
    sections = obj.get("sections", [])
    findings = []
    passed = total = 0

    # card completeness
    for f in CARD_FIELDS:
        v = card.get(f)
        empty = v is None or v == "" or v == [] or v == {}
        if empty:
            findings.append({"check": "card_field", "level": "FAIL", "msg": "paper_card.%s missing" % f})
        else:
            passed += 1
        total += 1

    # sections alignment: every knowledge point / finding should map to a section
    if not sections:
        findings.append({"check": "sections", "level": "WARN", "msg": "no section outline recorded; notes may not align to paper structure"})
    else:
        passed += 1
    total += 1

    # anchor validity
    ids = []
    for kp in kps:
        kpid = kp.get("kp_id", "?")
        if kpid in ids:
            findings.append({"check": "kp_duplicate", "level": "FAIL", "msg": "duplicate kp_id %s" % kpid})
            continue
        ids.append(kpid)
        anchor = kp.get("anchor") or {}
        if not (anchor.get("source_id") and anchor.get("paragraph_id")):
            findings.append({"check": "anchor", "level": "FAIL", "msg": "%s: anchor missing source_id/paragraph_id" % kpid})
        else:
            passed += 1
        total += 1
        if not (anchor.get("quote") or kp.get("statement")):
            findings.append({"check": "anchor", "level": "FAIL", "msg": "%s: no quote / statement to verify against" % kpid})
        if anchor.get("quote") and (kp.get("statement") or "").strip() == (anchor.get("quote") or "").strip():
            findings.append({"check": "anchor", "level": "WARN", "msg": "%s: statement identical to quote (no distillation)" % kpid})
        if kp.get("uncertainty") in (None, ""):
            findings.append({"check": "uncertainty", "level": "WARN", "msg": "%s: no uncertainty/confidence recorded" % kpid})

    # contradiction detection: same concept with conflicting statements
    by_concept = {}
    for kp in kps:
        c = (kp.get("concept") or "").strip().lower()
        if c:
            by_concept.setdefault(c, []).append(kp)
    for c, items in by_concept.items():
        if len(items) > 1:
            stmts = [i.get("statement") for i in items]
            # flag as "needs review" — a human/agent decides if truly conflicting
            findings.append({"check": "kp_review", "level": "CONFIRM", "msg": "concept '%s' has %d entries; confirm no conflict/duplication" % (c, len(stmts))})

    from collections import Counter
    level_cnt = Counter(f["level"] for f in findings)
    report = {
        "checks": findings,
        "summary": {
            "card_fields": len(CARD_FIELDS),
            "sections": len(sections),
            "knowledge_points": len(kps),
            "findings": len(findings),
            "fail": level_cnt.get("FAIL", 0),
            "warn": level_cnt.get("WARN", 0),
            "confirm": level_cnt.get("CONFIRM", 0),
            "passed": passed,
            "total": total,
        }
    }
    write_json(dst, report)
    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0

# ---------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------
def export(argv):
    src = argv[0] if len(argv) > 0 else "/app/work/notes.json"
    outdir = argv[1] if len(argv) > 1 else "/app/output"
    oc_path = argv[2] if len(argv) > 2 else "/app/work/output_contract.json"
    os.makedirs(outdir, exist_ok=True)
    obj = read_json(src)
    card = obj.get("paper_card", {})
    kps = obj.get("knowledge_points", [])
    sections = obj.get("sections", [])
    case_id = obj.get("case_id", "")
    oc = {}
    try:
        oc = read_json(oc_path)
    except Exception:
        oc = {}
    if not isinstance(oc, dict):
        oc = {}

    uncertainty = obj.get("uncertainty", [])
    change_records = obj.get("change_records", [])

    result = dict(oc)
    result.update({
        "case_id": case_id,
        "status": "ok",
        "paper_card": card,
        "knowledge_points": kps,
        "sections": sections,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "summary": {
            "sections": len(sections),
            "knowledge_points": len(kps),
            "card_fields": sum(1 for f in CARD_FIELDS if card.get(f) not in (None, "", [], {})),
        },
    })
    if not sections or not kps:
        result["status"] = "partial"

    write_json(os.path.join(outdir, "result.json"), result)
    write_json(os.path.join(outdir, "paper_card.json"), card)

    # knowledge_points.csv (searchable)
    if kps:
        with io.open(os.path.join(outdir, "knowledge_points.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["kp_id", "concept", "type", "statement", "source_id", "paragraph_id", "quote", "uncertainty"])
            for kp in kps:
                a = kp.get("anchor") or {}
                w.writerow([kp.get("kp_id", ""), kp.get("concept", ""), kp.get("type", ""),
                            kp.get("statement", ""), a.get("source_id", ""), a.get("paragraph_id", ""),
                            (a.get("quote") or "")[:200], kp.get("uncertainty", "")])

    # notes.md
    md = ["# 结构化笔记（case %s）\n" % case_id]
    md.append("## 论文卡片\n")
    for f in CARD_FIELDS:
        md.append("- **%s**：%s" % (f, _fmt(card.get(f))))
    md.append("\n## 章节结构\n")
    for s in sections:
        md.append("- %s%s（%s / %s）" % ("  " * max(0, s.get("level", 1) - 1), s.get("heading"),
                                         s.get("source_id", ""), s.get("paragraph_id", "")))
    md.append("\n## 知识点\n")
    for kp in kps:
        a = kp.get("anchor") or {}
        md.append("### %s — %s（%s）" % (kp.get("kp_id", "?"), kp.get("concept", ""), kp.get("type", "")))
        md.append("- 结论：%s" % (kp.get("statement") or ""))
        md.append("- 出处：%s / %s　引文：%s" % (a.get("source_id", ""), a.get("paragraph_id", ""), (a.get("quote") or "")[:120]))
        if kp.get("uncertainty"):
            md.append("- 不确定：%s" % kp.get("uncertainty"))
        md.append("")

    # index.md (retrievable)
    idx = ["# 笔记索引（case %s）\n" % case_id, ""]
    for kp in kps:
        idx.append("- [%s] %s — %s" % (kp.get("kp_id", "?"), kp.get("concept", ""), (kp.get("statement") or "")[:80]))
    write_text(os.path.join(outdir, "index.md"), "\n".join(idx))
    write_text(os.path.join(outdir, "notes.md"), "\n".join(md))

    print(json.dumps({"ok": True, "outdir": outdir, "sections": len(sections),
                      "knowledge_points": len(kps), "status": result["status"]}, ensure_ascii=False))
    return 0

def _fmt(v):
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)

# ---------------------------------------------------------------------------
# selftest
# ---------------------------------------------------------------------------
def selftest(argv):
    import tempfile, shutil
    tmp = tempfile.mkdtemp(prefix="notes_selftest_")
    try:
        blocks = {"blocks": [
            {"source_id": "10.1000/demo", "paragraph_id": "s1", "section": "", "text": "Abstract"},
            {"source_id": "10.1000/demo", "paragraph_id": "p1", "section": "Abstract", "text": "We study graph neural networks for node classification."},
            {"source_id": "10.1000/demo", "paragraph_id": "s2", "section": "", "text": "1 Introduction"},
            {"source_id": "10.1000/demo", "paragraph_id": "p2", "section": "1 Introduction", "text": "GNNs outperform MLP on the Cora dataset by 3.1%."},
            {"source_id": "10.1000/demo", "paragraph_id": "s3", "section": "", "text": "Conclusion"},
            {"source_id": "10.1000/demo", "paragraph_id": "p3", "section": "Conclusion", "text": "Our method improves accuracy but requires more memory."},
        ]}
        write_json(os.path.join(tmp, "pdf_blocks.json"), blocks)
        sections([os.path.join(tmp, "pdf_blocks.json"), os.path.join(tmp, "sections.json")])
        notes = {
            "case_id": "demo",
            "sections": [{"heading": "Abstract", "level": 1, "source_id": "10.1000/demo", "paragraph_id": "s1", "order": 1},
                         {"heading": "1 Introduction", "level": 1, "source_id": "10.1000/demo", "paragraph_id": "s2", "order": 2},
                         {"heading": "Conclusion", "level": 1, "source_id": "10.1000/demo", "paragraph_id": "s3", "order": 3}],
            "paper_card": {
                "research_question": "Can GNNs improve node classification?",
                "objective": "Study GNN for node classification.",
                "methods": "GNN",
                "data": "Cora",
                "key_findings": [{"statement": "GNNs outperform MLP by 3.1%", "anchor": {"source_id": "10.1000/demo", "paragraph_id": "p2", "quote": "GNNs outperform MLP on the Cora dataset by 3.1%"}}],
                "limitations": "requires more memory",
                "contributions": "empirical gain",
                "conditions": "Cora dataset",
            },
            "knowledge_points": [
                {"kp_id": "kp1", "concept": "graph neural network", "type": "result",
                 "statement": "GNNs outperform MLP on Cora by 3.1%.",
                 "anchor": {"source_id": "10.1000/demo", "paragraph_id": "p2", "quote": "GNNs outperform MLP on the Cora dataset by 3.1%"},
                 "uncertainty": "low"},
                {"kp_id": "kp2", "concept": "limitation", "type": "limitation",
                 "statement": "The method requires more memory.",
                 "anchor": {"source_id": "10.1000/demo", "paragraph_id": "p3", "quote": "Our method improves accuracy but requires more memory"},
                 "uncertainty": "low"},
            ],
            "uncertainty": [],
            "change_records": [],
        }
        write_json(os.path.join(tmp, "notes.json"), notes)
        write_json(os.path.join(tmp, "output_contract.json"), {"summary": "", "target": "structured_notes"})
        verify([os.path.join(tmp, "notes.json"), os.path.join(tmp, "verification_report.json")])
        export([os.path.join(tmp, "notes.json"), os.path.join(tmp, "out"), os.path.join(tmp, "output_contract.json")])
        r = read_json(os.path.join(tmp, "out", "result.json"))
        assert r["summary"]["knowledge_points"] == 2, r
        assert os.path.exists(os.path.join(tmp, "out", "notes.md"))
        assert os.path.exists(os.path.join(tmp, "out", "knowledge_points.csv"))
        print(json.dumps({"ok": True, "sections": r["summary"]["sections"],
                          "knowledge_points": r["summary"]["knowledge_points"], "status": r["status"]}, ensure_ascii=False))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------------------
def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    rest = sys.argv[2:]
    if cmd == "sections":
        return sections(rest)
    if cmd == "verify":
        return verify(rest)
    if cmd == "export":
        return export(rest)
    if cmd == "selftest":
        return selftest(rest)
    print("unknown command:", cmd)
    print(__doc__)
    return 2

if __name__ == "__main__":
    sys.exit(main())
