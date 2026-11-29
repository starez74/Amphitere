#!/usr/bin/env python3
"""Create more unapproved, version-tagged NetHackWiki Q/A review candidates.

Writes a NEW JSONL file, never modifies the initial 13 items or installs a model.
Missing/ambiguous wiki titles are skipped, never filled with guessed content.
"""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

# No overlap with held-out seed evaluation topics (Prayer, Wand, Encumbrance).
# Each topic occurs in only ONE of train/eval, to avoid article-level leakage.
TOPICS = [
    ("Search", "How should I search for secret doors or traps?", "train"),
    ("Trap", "What should I consider before entering a suspicious square?", "train"),
    ("Potion", "Is it safe to drink an unidentified potion?", "train"),
    ("Scroll", "Should I read an unidentified scroll during combat?", "train"),
    ("Weapon", "How can I compare weapons without guessing their enchantment?", "train"),
    ("Pet", "How can a pet help explore safely?", "train"),
    ("Curse", "What are the risks of wearing cursed equipment?", "train"),
    ("Altar", "How can I safely use an altar to learn about items?", "train"),
    ("Shop", "What should I check before taking merchandise from a shop?", "train"),
    ("Sokoban", "Why should I plan boulder moves carefully in Sokoban?", "train"),
    ("Polymorph", "Why can polymorphing create unexpected dangers?", "train"),
    ("Teleportation", "What are the limitations of teleporting away from danger?", "train"),
    ("Levitation", "What can levitation help with and what can it prevent?", "train"),
    ("Blindness", "How should I adapt when temporarily blind?", "train"),
    ("Poison", "What dangers should I consider if poisoned?", "train"),
    ("Lizard", "Why might a lizard corpse be worth carrying?", "train"),
    ("Floating eye", "Why is attacking a floating eye in melee risky?", "train"),
    ("Boulder", "How should I approach moving boulders?", "train"),
    ("Unicorn horn", "What can a unicorn horn help cure, and what can it not?", "train"),
    ("Amulet of life saving", "Does an amulet of life saving prevent every death?", "train"),
    ("Door", "What are safe ways to handle a locked or trapped door?", "train"),
    ("Stealth", "How can stealth affect monster encounters?", "train"),
    ("Conflict", "What are the risks and benefits of conflict?", "train"),
    ("Stoning", "What are the important ways petrification can occur?", "train"),
    ("Engraving", "Why might engraving fail as a survival tactic?", "eval"),
    ("Digging", "What are the risks of digging to escape danger?", "eval"),
    ("Magic resistance", "What does magic resistance protect against?", "eval"),
    ("Reflection", "When can reflection protect the player?", "eval"),
    ("Invisibility", "Does invisibility guarantee enemies cannot detect me?", "eval"),
    ("Speed", "How does speed affect survival?", "eval"),
]
def create(wiki, output):
    if output.exists():
        raise ValueError(f"Refusing to overwrite existing queue: {output}")
    if not wiki.is_file():
        raise ValueError(f"Missing local wiki index: {wiki}")
    output.parent.mkdir(parents=True, exist_ok=True)
    results=[]
    missing=[]
    with closing(sqlite3.connect(f"file:{wiki.resolve().as_posix()}?mode=ro",uri=True)) as db:
        for i,(title,question,split) in enumerate(TOPICS,14):
            hits=db.execute("SELECT title,body,url FROM wiki_fts WHERE title=?",(title,)).fetchall()
            if len(hits)!=1:
                missing.append((title,len(hits)))
                continue
            name,body,url=hits[0]
            if not body or len(body)<120 or not url:
                missing.append((title,"insufficient article text"))
                continue
            results.append(dict(
                id=f"nh-{i:03d}",question=question,answer="",
                evidence=body[:1100],source_title=name,source_url=url,
                reviewed=False,split=split,game_version="5.0.0",
                must_include=[],must_not_include=[],
                review_notes="UNAPPROVED: Check full NetHackWiki article and 5.0.0 engine. "
                             "Write a cited answer and inspect for variant/version-specific rules. "
                             "Initial excerpt is for navigation, not proof."))
    if not results:raise ValueError("None of the expansion topics matched the wiki. No file written.")
    output.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in results),
                      encoding="utf-8")
    counts={s:sum(r["split"]==s for r in results) for s in ("train","eval")}
    print(f"Created {len(results)} NEW unapproved examples: "
          f"train={counts['train']}, held-out eval={counts['eval']}")
    for title,count in missing:print(f"Skipped source {title!r}: {count} matches")
    print(f"New queue: {output}")
    print("Existing 13 examples and their splits unchanged. No approvals or training.")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--wiki",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    try:create(args.wiki,args.output)
    except (ValueError,sqlite3.Error) as e:ap.error(str(e))
if __name__=="__main__":main()
