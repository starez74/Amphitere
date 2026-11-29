#!/usr/bin/env python3
"""Draft the nine remaining NetHack answers using exact wiki passages.

Drafts are NOT approved. Holds out evaluation split, checks real source excerpts,
backs up the review queue, and never changes a reviewed record.
"""
import argparse
import json
import sqlite3
from pathlib import Path

# Anchors are searched in the local indexed article (not external web snippets).
# Multiple anchors provide resilience to minor wiki wording changes.
DRAFTS = {
 "nh-002": {
  "title": "Nutrition",
  "anchors": ["one point is deducted each turn", "nutrition burn", "starts the game with 900"],
  "answer": "In standard NetHack, nutrition normally decreases as turns pass, and certain equipment or effects can change the rate. Eat suitable food before hunger becomes dangerous. The companion must not assume which rings or food items you own.",
 },
 "nh-003": {
  # The indexed 'Hunger' article is a disambiguation, so use actual nutrition mechanics.
  "title": "Nutrition",
  "anchors": ["starvation", "nutrition burn", "starts the game with 900"],
  "answer": "Weakness from hunger means your nutrition is dangerously low. Seek safe, known food and eat when it is safe to do so; avoid unnecessary actions while weak. The current status alone does not identify your inventory or guarantee that prayer is available.",
 },
 "nh-006": {
  "title": "Armor class",
  "anchors": ["Lower values of AC", "AC 10", "armor class"],
  "answer": "In standard NetHack, lower AC generally means better defence against attacks. AC 10 is an unprotected baseline; armour and other protection can reduce AC. Knowing current AC alone does not reveal which armour is worn or whether wearing different armour is worth a role-specific penalty.",
 },
 "nh-007": {
  "title": "Hit points",
  "anchors": ["hit points reach zero", "life force", "instant death"],
  "answer": "Low HP means little damage can be survived before death. Avoid needless combat, consider retreat and use a known healing resource if available. Some dangers such as stoning can kill regardless of HP. Do not invent an available healing item, escape route or enemy based on HP alone.",
 },
 "nh-009": {
  "title": "Identification",
  "anchors": ["identification is the process", "Straightforward identification", "randomized appearances"],
  "answer": "Identify an item's type before relying on an unknown effect. Beatitude and enchantment can be separate properties, and appearances can vary between games. Prefer reliable identification methods rather than assuming an item's identity from its appearance. Do not guess which tools are in the player's inventory.",
 },
 "nh-010": {
  "title": "Ring",
  "anchors": ["nutrition", "hunger", "worn"],
  "answer": "In standard NetHack, many worn rings increase nutrition consumption, but exact costs and exceptions depend on the ring. Weigh an identified ring's benefits against the extra hunger when supplies are scarce. Do not assume the character is wearing any rings without inventory evidence.",
 },
 "nh-011": {
  "title": "Cockatrice",
  "anchors": ["stoning upon heroes", "instant stoning on skin contact", "cockatrice corpse"],
  "answer": "Cockatrice corpses are dangerous because direct unprotected contact can cause petrification and death. Do not pick one up or wield it bare-handed. Use suitable protection and beware that other stoning risks may remain even when protected.",
 },
 "nh-012": {
  "title": "Encumbrance",
  "anchors": ["burdened and slow down", "six levels of encumbrance", "carrying capacity"],
  "answer": "Excess inventory weight burdens the hero, slowing movement and making escape harder. More severe encumbrance restricts actions, and overloaded heroes can do very little until they drop items. Carrying capacity depends on factors including strength and constitution; do not guess the player's inventory weight.",
 },
 "nh-013": {
  "title": "Elbereth",
  "anchors": ["A monster that respects Elbereth", "prevents most monsters from attacking", "Effects."],
  "answer": "Standing on a valid Elbereth engraving can deter monsters that respect it, but it does not protect against every monster or every type of danger. Its effectiveness also depends on the exact NetHack version and the engraving's state. Do not promise complete safety.",
 },
}

def select_excerpt(body, anchors):
    text = body.casefold()
    for anchor in anchors:
        pos = text.find(anchor.casefold())
        if pos >= 0:
            start = max(0, pos - 100)
            end = min(len(body), pos + 1050)
            return body[start:end], anchor
    return None, None

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--wiki", type=Path, required=True)
    ap.add_argument("--queue", type=Path, required=True)
    args = ap.parse_args()
    if not args.wiki.is_file() or not args.queue.is_file():
        ap.error("Wiki SQLite or review-queue.jsonl missing")
    rows = [json.loads(line) for line in args.queue.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = {r.get("id") for r in rows}
    if len(ids) != len(rows) or not set(DRAFTS).issubset(ids):
        ap.error("Duplicate or missing expected dataset IDs")
    changes = 0
    with sqlite3.connect(f"file:{args.wiki.resolve().as_posix()}?mode=ro", uri=True) as db:
        for r in rows:
            case = DRAFTS.get(r.get("id"))
            if not case:
                continue
            if r.get("reviewed") is True:
                ap.error(f"Already reviewed: {r['id']}; refusing to overwrite")
            result = db.execute("SELECT title, body, url FROM wiki_fts WHERE title=? LIMIT 1",
                                (case["title"],)).fetchone()
            if result is None:
                ap.error(f"No exact NetHackWiki article: {case['title']}")
            title, body, url = result
            excerpt, anchor = select_excerpt(body, case["anchors"])
            if excerpt is None or len(excerpt) < 100:
                ap.error(f"Cannot locate suitable evidence for {r['id']}: {title}")
            r.update({
                "source_title": title,
                "source_url": url,
                "evidence": excerpt,
                "answer": case["answer"],
                "reviewed": False,
                "review_notes": "DRAFT ONLY: Verify this answer against the full wiki passage and the specific NetHack game version. Evidence anchor: " + anchor,
            })
            changes += 1
    if changes != 9:
        ap.error(f"Expected nine drafts; found {changes}")
    backup = args.queue.with_suffix(".before-remaining-drafts.jsonl")
    if backup.exists():
        ap.error(f"Backup already exists, refusing overwrite: {backup}")
    backup.write_bytes(args.queue.read_bytes())
    temp = args.queue.with_suffix(".remaining-drafts.tmp")
    temp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    temp.replace(args.queue)
    print(f"Drafted {changes} additional answers; 13 total dataset entries.")
    print(f"Original queue backed up: {backup}")
    print("All reviewed=false; original train/eval splits preserved. No training run.")
    print("Review evidence and answer accuracy before approving any examples.")

if __name__ == "__main__":
    main()
