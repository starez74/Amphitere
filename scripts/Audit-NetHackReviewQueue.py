#!/usr/bin/env python3
"""Read-only pre-training audit of the NetHack review queue.

Checks actual wiki provenance, answer completeness, existing approvals,
known fragile topics and split safety. Produces a readable CSV for human
verification; it NEVER approves records or trains a model.
"""
import argparse
import csv
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

# Reviewer should independently check these claims against the *full* wiki
# article and the actual game version, rather than trusting a tiny excerpt.
NEEDS_CHECK = {
    "nh-001": "Food ration nutrition amount, eating time, and situational advice.",
    "nh-002": "Nutrition drain over turns and ring/condition exceptions.",
    "nh-003": "Nutrition article replaces Hunger disambiguation; validate weakness thresholds.",
    "nh-004": "Prayer timeout, hunger emergency conditions, and actual prayer guarantees.",
    "nh-005": "Monk -20 melee to-hit and spellcasting penalty for wearing body armor.",
    "nh-006": "Lower AC is better, but AC alone does not reveal worn armor.",
    "nh-007": "Low HP, healing, and threats independent of HP.",
    "nh-008": "Unknown wands have unknown effects; check vanilla vs variant-specific wands.",
    "nh-009": "Item identification, appearance randomization, beatitude and enchantment.",
    "nh-010": "Ring nutrition effects, exceptions and any unsupported numerical values.",
    "nh-011": "Petrification from handling a cockatrice corpse; protection exceptions.",
    "nh-012": "Encumbrance levels and effect on movement/actions.",
    "nh-013": "Elbereth restrictions, version differences, monsters that ignore it.",
}
def audit(wiki, queue):
    records = [json.loads(line) for line in queue.read_text(encoding="utf-8").splitlines()
               if line.strip()]
    if not records: raise ValueError("Review queue is empty")
    seen = set()
    report = []
    with sqlite3.connect(f"file:{wiki.resolve().as_posix()}?mode=ro", uri=True) as db:
        for record in records:
            key = record.get("id", "")
            if key in seen: raise ValueError(f"Duplicate ID: {key}")
            seen.add(key)
            title = record.get("source_title", "")
            row = db.execute("SELECT url,body FROM wiki_fts WHERE title=? LIMIT 1", (title,)).fetchone()
            failures = []
            if row is None: failures.append("missing source title")
            else:
                url,body = row
                if url != record.get("source_url"): failures.append("wiki URL mismatch")
                excerpt = record.get("evidence", "")
                if not isinstance(excerpt,str) or excerpt not in body: failures.append("excerpt not verbatim")
                if isinstance(excerpt,str) and len(excerpt) < 100: failures.append("excerpt too short")
            answer = record.get("answer", "")
            if not isinstance(answer,str) or len(answer.strip()) < 25:
                failures.append("answer absent or too short")
            if record.get("split") not in ("train","eval"): failures.append("invalid split")
            if record.get("reviewed") is True and failures:
                failures.append("WARNING: approved despite validation failure")
            report.append({
                "id": key,
                "split": record.get("split",""),
                "source_title": title,
                "reviewed": str(record.get("reviewed") is True).lower(),
                "source_valid": str(not failures).lower(),
                "flags": "; ".join(failures) if failures else "",
                "human_check": NEEDS_CHECK.get(key, "Check source, game version, and answer."),
                "question": record.get("question",""),
                "draft_answer": answer
            })
    return report

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wiki",required=True,type=Path)
    p.add_argument("--queue",required=True,type=Path)
    p.add_argument("--csv",type=Path,required=True)
    a = p.parse_args()
    if not a.wiki.is_file() or not a.queue.is_file(): p.error("Wiki database or queue missing")
    try: rows=audit(a.wiki,a.queue)
    except (ValueError,sqlite3.Error,KeyError,TypeError) as exc:p.error(str(exc))
    a.csv.parent.mkdir(parents=True,exist_ok=True)
    with a.csv.open("w",encoding="utf-8-sig",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    splits=Counter(r["split"] for r in rows)
    invalid=[r for r in rows if r["source_valid"]=="false"]
    approved=sum(r["reviewed"]=="true" for r in rows)
    print(f"Cases: {len(rows)} | train={splits['train']} | eval={splits['eval']} | approved={approved}")
    print(f"Source/answer validation flags: {len(invalid)}")
    for r in invalid:print(f"  {r['id']}: {r['flags']}")
    print("Version-sensitive claims require human verification, even if 0 flags.")
    print(f"Review worksheet: {a.csv}")

if __name__=="__main__": main()
