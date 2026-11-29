#!/usr/bin/env python3
"""Held-out answer regression screen; never treat string matching as verified truth."""
import argparse,json
from pathlib import Path
def load(path):
 records={}
 for n,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
  if not line.strip():continue
  item=json.loads(line)
  if item["id"] in records:raise ValueError(f"Duplicate id at {path}:{n}")
  records[item["id"]]=item
 return records
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--eval",type=Path,required=True)
 p.add_argument("--predictions",type=Path,required=True)
 p.add_argument("--output",type=Path)
 a=p.parse_args()
 gold=load(a.eval); predictions=load(a.predictions);results=[]
 for case_id,case in gold.items():
  answer=predictions.get(case_id,{}).get("answer","")
  text=answer.casefold()
  missing=[s for s in case.get("must_include",[]) if s.casefold() not in text]
  forbidden=[s for s in case.get("must_not_include",[]) if s.casefold() in text]
  results.append(dict(id=case_id,answered=bool(answer.strip()),
   missing=missing,forbidden=forbidden,
   passed_heuristic=bool(answer.strip()) and not missing and not forbidden,
   answer=answer))
 report=dict(summary=dict(total=len(gold),
  answered=sum(r["answered"] for r in results),
  passed_heuristic=sum(r["passed_heuristic"] for r in results),
  unexpected_ids=sorted(set(predictions)-set(gold)),
  warning="Phrase checks are NOT a factuality verifier. Human evaluation is mandatory."),
  cases=results)
 output=json.dumps(report,indent=2,ensure_ascii=False)+"\n"
 if a.output:
  a.output.parent.mkdir(parents=True,exist_ok=True)
  a.output.write_text(output,encoding="utf-8")
 print(output)
if __name__=="__main__":main()
