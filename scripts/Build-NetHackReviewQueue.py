#!/usr/bin/env python3
"""Generate UNAPPROVED Q/A review candidates from existing offline wiki SQLite."""
import argparse, json, sqlite3
from pathlib import Path

TOPICS = [
 ("Food ration","How should I safely manage food while exploring?"),
 ("Nutrition","What causes nutrition to run low?"),
 ("Hunger","What should I do if weak from hunger?"),
 ("Prayer","Can I rely on prayer as my primary food source?"),
 ("Monk","What changes if a Monk puts on body armor?"),
 ("Armor class","What does lower AC mean?"),
 ("Hit points","What should I consider when HP is low?"),
 ("Wand","Can any unknown wand restore low HP?"),
 ("Identification","How should I identify unknown equipment?"),
 ("Ring","How do worn rings affect nutrition?"),
 ("Cockatrice","Why is a cockatrice corpse dangerous?"),
 ("Encumbrance","Why is carrying too much dangerous?"),
 ("Elbereth","When does Elbereth help and when can it fail?")
]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--wiki",type=Path,required=True)
 p.add_argument("--output",type=Path,required=True)
 a=p.parse_args()
 if not a.wiki.is_file(): p.error("Wiki index missing")
 a.output.parent.mkdir(parents=True,exist_ok=True)
 n=0
 with sqlite3.connect(f"file:{a.wiki.resolve().as_posix()}?mode=ro",uri=True) as db, a.output.open("w",encoding="utf-8") as f:
  for i,(title,question) in enumerate(TOPICS,1):
   result=db.execute("SELECT title,body,url FROM wiki_fts WHERE title=? LIMIT 1",(title,)).fetchone()
   if result is None:
    print(f"Skipped missing exact title: {title}")
    continue
   name,body,url=result
   row=dict(id=f"nh-{i:03d}",question=question,answer="",evidence=body[:1100],
    source_title=name,source_url=url,reviewed=False,split="eval" if i%4==0 else "train",
    must_include=[],must_not_include=[],
    review_notes="Check the relevant NetHack VERSION; write a supported answer and then approve.")
   f.write(json.dumps(row,ensure_ascii=False)+"\n")
   n+=1
 print(f"Created {n} unapproved candidates at {a.output}. No training was performed.")
if __name__=="__main__": main()
