#!/usr/bin/env python3
"""Strengthen six NetHackWiki source excerpts without approving any example.

Only accepts exact contiguous substrings of the installed Wiki FTS4 article.
Where no coherent matching passage exists, leave the record untouched and
report NEEDS_REVIEW rather than fabricating support. All splits preserved.
"""
import argparse
import csv
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

# Search for substantive mechanics, not article introductions or navigation.
RULES = {
 "nh-003": {"title": "Nutrition", "terms": [
     ["weak", "hunger"], ["weak", "nutrition"], ["starv", "nutrition"]],
    "required_any": ["weak", "starv"]},
 "nh-005": {"title": "Monk", "terms": [
     ["-20", "body armor"], ["-20", "armor"], ["to-hit", "body armor"]],
    "required_any": ["-20", "to-hit"]},
 "nh-007": {"title": "Hit points", "terms": [
     ["hit points", "die"], ["hit points", "death"], ["instant death", "hit points"]],
    "required_any": ["hit points", "instant death"]},
 "nh-010": {"title": "Ring", "terms": [
     ["nutrition", "ring"], ["hunger", "nutrition"], ["ring hunger", "ring"]],
    "required_any": ["nutrition", "hunger"]},
 "nh-011": {"title": "Cockatrice", "terms": [
     ["corpse", "petrif"], ["corpse", "ston"], ["corpse", "gloves"]],
    "required_any": ["corpse"]},
 "nh-013": {"title": "Elbereth", "terms": [
     ["monster", "attack"], ["elbereth", "monster"], ["respect", "elbereth"]],
    "required_any": ["monster"]}
}

def find_window(body, alternatives, maxlen=1450):
    """Look for a short window covering related terms, not separate remote hits."""
    flat = body.casefold()
    best = None
    for pair in alternatives:
        for match in re.finditer(re.escape(pair[0].casefold()), flat):
            idx = match.start()
            lower = max(0, idx-400)
            upper = min(len(body), idx+950)
            segment = flat[lower:upper]
            second = segment.find(pair[1].casefold())
            if second < 0:continue
            second_at = lower+second
            left = min(idx, second_at)
            right = max(idx+len(pair[0]), second_at+len(pair[1]))
            if right-left > maxlen-150:continue
            start = max(0,left-160)
            end = min(len(body),max(start+450,right+450))
            if end-start>maxlen:end=start+maxlen
            snippet=body[start:end]
            score=(right-left, start)
            if best is None or score<best[0]:
                best=(score,snippet,pair)
    return best

def refine(wiki, queue, report):
    rows = [json.loads(line) for line in queue.read_text(encoding="utf-8").splitlines() if line.strip()]
    changes = 0
    findings = []
    # sqlite3.Connection context manager commits/rolls back but does NOT close.
    # Explicit closure is required on Windows before TemporaryDirectory cleanup.
    with closing(sqlite3.connect(f"file:{wiki.resolve().as_posix()}?mode=ro",uri=True)) as db:
        for record in rows:
            item=RULES.get(record.get("id"))
            if not item:continue
            if record.get("reviewed") is True:
                findings.append((record["id"],"SKIPPED_APPROVED","Do not overwrite approved item",""))
                continue
            oldsplit=record.get("split")
            dbrow=db.execute("SELECT title,body,url FROM wiki_fts WHERE title=? LIMIT 1",
                             (item["title"],)).fetchone()
            if not dbrow:
                findings.append((record["id"],"NEEDS_REVIEW","Wiki source missing",""))
                continue
            title,body,url=dbrow
            best=find_window(body,item["terms"])
            if best is None:
                findings.append((record["id"],"NEEDS_REVIEW",
                    "Could not find related mechanics in a contiguous indexed passage",""))
                continue
            _,excerpt,terms=best
            if not any(t in excerpt.casefold() for t in item["required_any"]):
                findings.append((record["id"],"NEEDS_REVIEW","Missing key mechanic", ""))
                continue
            if excerpt not in body:raise RuntimeError("Nonverbatim excerpt: "+record["id"])
            record.update(source_title=title,source_url=url,evidence=excerpt,
                reviewed=False,review_notes=(
                    "UNAPPROVED: focused passage anchored on "
                    + repr(terms) + ". Verify ALL answer claims against actual NetHack 5.0.0 "
                    "source and full wiki, especially variant-specific restrictions. "
                    "Matching a passage does NOT establish that the answer is true."))
            if record["split"]!=oldsplit:raise RuntimeError("Split unexpectedly changed")
            changes+=1
            findings.append((record["id"],"EXCERPT_UPDATED",
                "Evidence is an exact wiki excerpt; manually check claim support",", ".join(terms)))
    report.parent.mkdir(parents=True,exist_ok=True)
    with report.open("w",encoding="utf-8",newline="") as out:
        wr=csv.writer(out)
        wr.writerow(["id","status","review_required","anchors"])
        wr.writerows(findings)
    if changes:
        backup=queue.with_suffix(".before-evidence-refine.jsonl")
        if backup.exists():
            raise ValueError(f"Refusing to overwrite existing backup: {backup}")
        backup.write_bytes(queue.read_bytes())
        tmp=queue.with_suffix(".refine.tmp")
        tmp.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")
        tmp.replace(queue)
        print("Backup:",backup)
    print(f"Evidence excerpts updated: {changes} of {len(RULES)}; all remain unapproved.")
    for case,status,message,_ in findings:
        print(f"{case}: {status} - {message}")
    print("Report:",report)
    print("No LoRA training or tablet installation performed.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wiki",required=True,type=Path)
    p.add_argument("--queue",required=True,type=Path)
    p.add_argument("--report",required=True,type=Path)
    a=p.parse_args()
    if not a.wiki.is_file() or not a.queue.is_file():p.error("Wiki index and queue must exist")
    try:refine(a.wiki,a.queue,a.report)
    except (ValueError,sqlite3.Error) as exc:p.error(str(exc))
if __name__=="__main__":main()
