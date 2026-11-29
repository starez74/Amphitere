#!/usr/bin/env python3
"""Check version-specific NetHack rules in THIS Android port's source.

Does not mark training examples reviewed. Conservative checks fail closed if
upstream code or the role layout changes; always inspect source manually.
"""
import argparse
import json
import re
from pathlib import Path

def validate(root):
    patch=(root/"include"/"patchlevel.h").read_text(encoding="utf-8")
    def macro(name):
        match=re.search(r"^#define\s+"+re.escape(name)+r"\s+(\d+)\b",patch,re.M)
        if match is None:raise ValueError("Missing version macro "+name)
        return int(match.group(1))
    version=".".join(str(macro(k)) for k in ("VERSION_MAJOR","VERSION_MINOR","PATCHLEVEL"))
    role=(root/"src"/"role.c").read_text(encoding="utf-8")
    start=role.find('{ { "Monk", 0 }')
    end=role.find('{ { "Priest",',start)
    if start<0 or end<0:raise ValueError("Cannot reliably isolate Monk role table")
    section=role[start:end]
    penalty_match=re.search(
        r"\b20\s*,\s*A_WIS\s*,\s*SPE_RESTORE_ABILITY\s*,\s*-4",section)
    # This check is intentionally tied to the role table's literal layout.
    hit=(root/"src"/"uhitm.c").read_text(encoding="utf-8")
    melee=bool(re.search(r"Role_if\(PM_MONK\)\s*&&\s*!Upolyd\s*\)\s*\{\s*if\s*\(uarm\)\s*tmp\s*-=\s*\(\*role_roll_penalty\s*=\s*gu\.urole\.spelarmr\)",hit))
    spell=(root/"src"/"spell.c").read_text(encoding="utf-8")
    casting=("gu.urole.spelarmr" in spell and "is_metallic(uarm)" in spell)
    engraving=(root/"src"/"engrave.c").read_text(encoding="utf-8")
    record={
     "target_game_version":version,
     "monk_role_penalty_20":bool(penalty_match),
     "monk_melee_penalty_applied_on_body_armor":melee,
     "spellcasting_armor_penalty_path":casting,
     "elbereth_engraving_source_present":('"Elbereth"' in engraving),
     "notes":["These checks verify source-code structure, not gameplay behaviour.",
              "Wiki passages may describe other NetHack versions or variants.",
              "No dataset answers were approved."]}
    return record

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    try:result=validate(args.root)
    except (OSError,ValueError) as exc:p.error(str(exc))
    report=json.dumps(result,indent=2)+"\n"
    print(report)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(report,encoding="utf-8")
    if result["target_game_version"]!="5.0.0" or not all([
          result["monk_role_penalty_20"],
          result["monk_melee_penalty_applied_on_body_armor"],
          result["spellcasting_armor_penalty_path"]]):
        p.exit(2,"Engine verification failed; do NOT approve Monk training item.\n")

if __name__=="__main__":main()
