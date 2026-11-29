#!/usr/bin/env python3
"""Validate reviewed Q/A against the local wiki index; emit isolated train and held-out eval."""
import argparse,hashlib,json,re,sqlite3
from contextlib import closing
from pathlib import Path

REQUIRED=("id","question","answer","evidence","source_title","source_url","reviewed","split")
def read(path):
 for line_num,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
  if line.strip():
   item=json.loads(line)
   if not isinstance(item,dict): raise ValueError(f"{path}:{line_num}: expected object")
   yield item
def write(path,rows):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text("".join(json.dumps(row,ensure_ascii=False)+"\n" for row in rows),encoding="utf-8")
def prepare(wiki,reviewed,out):
 if not wiki.is_file(): raise ValueError(f"Missing wiki index: {wiki}")
 if not reviewed.is_file(): raise ValueError(f"Missing review file: {reviewed}")
 with closing(sqlite3.connect(f"file:{wiki.resolve().as_posix()}?mode=ro",uri=True)) as db:
  titles={title:(url,body) for title,url,body in db.execute("SELECT title,url,body FROM wiki_fts")}
 rows=list(read(reviewed)); ids=set(); questions={}
 train=[];evaluation=[]
 if not rows: raise ValueError("No reviewed cases")
 for r in rows:
  missing=[key for key in REQUIRED if key not in r]
  if missing: raise ValueError(f"{r.get('id','?')}: missing fields {missing}")
  if r["id"] in ids: raise ValueError(f"Duplicate id {r['id']}")
  ids.add(r["id"])
  if r["reviewed"] is not True: raise ValueError(f"{r['id']}: NOT REVIEWED")
  if r["split"] not in ("train","eval"): raise ValueError(f"{r['id']}: invalid split")
  source=titles.get(r["source_title"])
  if source is None: raise ValueError(f"{r['id']}: missing wiki page {r['source_title']}")
  if r["source_url"] != source[0]: raise ValueError(f"{r['id']}: source URL mismatch")
  if not (12<=len(r["question"])<=400 and 25<=len(r["answer"])<=1600):
   raise ValueError(f"{r['id']}: question/answer length invalid")
  if not (40<=len(r["evidence"])<=1800) or r["evidence"] not in source[1]:
   raise ValueError(f"{r['id']}: evidence not verbatim in indexed article")
  norm=re.sub("[^a-z0-9]","",r["question"].casefold())
  if norm in questions and questions[norm]!=r["split"]:
   raise ValueError(f"{r['id']}: training/eval question leakage")
  questions[norm]=r["split"]
  if r["split"]=="eval": evaluation.append(r)
  else:
   train.append({"id":r["id"],"messages":[
    {"role":"system","content":"Answer NetHack questions using the provided source only. If facts are missing, explain what is unknown. Do not invent mechanics or percentages."},
    {"role":"user","content":f"NetHackWiki [{r['source_title']}]: {r['evidence']}\nQuestion: {r['question']}"},
    {"role":"assistant","content":r["answer"]}]})
 out.mkdir(parents=True,exist_ok=True)
 write(out/"train.jsonl",train);write(out/"eval.jsonl",evaluation)
 manifest={"train":len(train),"eval":len(evaluation),
  "reviewed_sha256":hashlib.sha256(reviewed.read_bytes()).hexdigest(),
  "wiki_sha256":hashlib.sha256(wiki.read_bytes()).hexdigest(),
  "warning":"Wiki presence is not factual review. Only trained on manually approved data."}
 (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(manifest,indent=2))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--wiki",required=True,type=Path)
 p.add_argument("--reviewed",required=True,type=Path)
 p.add_argument("--output",required=True,type=Path)
 a=p.parse_args()
 try: prepare(a.wiki,a.reviewed,a.output)
 except (ValueError,sqlite3.Error) as e: p.error(str(e))
if __name__=="__main__":main()
