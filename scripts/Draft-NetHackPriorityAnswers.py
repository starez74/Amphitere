#!/usr/bin/env python3
"""Attach reviewed-by-NOBODY draft answers and focused exact wiki excerpts to four cases.

Never sets reviewed=true; does not alter train/eval split. Requires the
existing locally built wiki FTS database and review-queue.jsonl.
"""
import argparse,json,sqlite3
from pathlib import Path

DRAFTS={
 "nh-001":("food ration",
  "Carry food rations and monitor hunger when exploring. A food ration provides "
  "800 nutrition and takes several actions to eat, so avoid starting a meal "
  "while enemies are surrounding you. Dungeon depth alone does not reveal "
  "your actual food inventory.",
  ["800 nutrition"]),
 "nh-004":("prayer",
  "Prayer is not a dependable primary food strategy. There is a prayer timeout, "
  "so repeated prayers may be unsafe. Do not assume that prayer will solve "
  "hunger, particularly when the current timeout and other prayer conditions "
  "are unknown.",
  ["prayer timeout"]),
 "nh-005":("monk",
  "In standard NetHack, a Monk wearing a suit of body armor in normal form "
  "suffers a -20 melee to-hit penalty and a spellcasting penalty. "
  "Weigh the extra protection against weaker melee accuracy and casting. "
  "The current AC does not reveal which armor is worn.",
  ["-20","armor"]),
 "nh-008":("wand",
  "An unidentified wand has an unknown effect. It is not safe to assume "
  "that an unknown wand will restore HP; identify the item before relying "
  "on it in an emergency. Actual inventory and wand identity are unknown.",
  ["effect is not known before"])
}
def normalize(s):return s.casefold()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--wiki",required=True,type=Path)
 p.add_argument("--queue",required=True,type=Path)
 a=p.parse_args()
 if not a.wiki.is_file() or not a.queue.is_file():p.error("Missing wiki index or queue")
 rows=[json.loads(x) for x in a.queue.read_text(encoding="utf-8").splitlines() if x.strip()]
 updated=0
 with sqlite3.connect(f"file:{a.wiki.resolve().as_posix()}?mode=ro",uri=True) as db:
  for row in rows:
   if row.get("id") not in DRAFTS:continue
   if row.get("reviewed") is True:p.error(f"{row['id']} already approved; refusing overwrite")
   topic,answer,needles=DRAFTS[row["id"]]
   found=db.execute("SELECT body FROM wiki_fts WHERE title=?",(row["source_title"],)).fetchone()
   if found is None:p.error(f"Missing wiki page: {row['source_title']}")
   body=found[0]
   at=-1
   for needle in needles:
    at=normalize(body).find(normalize(needle))
    if at>=0:break
   if at<0:p.error(f"{row['id']} missing crucial evidence in local wiki article")
   start=max(0,at-180);end=min(len(body),at+850)
   # Ensure an exact contiguous substring; validator requires verbatim text.
   excerpt=body[start:end]
   if len(excerpt)<100:p.error(f"{row['id']}: excerpt too short")
   row["evidence"]=excerpt
   row["answer"]=answer
   row["reviewed"]=False
   row["review_notes"]=("UNAPPROVED DRAFT. Check game version and full "
     "NetHackWiki article, especially the effect of nonstandard variants.")
   updated+=1
 if updated!=4:p.error(f"Expected 4 priority cases, found {updated}; no file written")
 temp=a.queue.with_suffix(".draft.tmp")
 temp.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),
  encoding="utf-8")
 temp.replace(a.queue)
 print(f"Drafted {updated} priority cases; all remain reviewed=false.")
 print("Evaluation cases remain held out. Review before training.")
if __name__=="__main__":main()
