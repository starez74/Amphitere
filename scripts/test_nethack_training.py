#!/usr/bin/env python3
"""Run: py -3 -m unittest discover -s scripts -p test_nethack_training.py"""
import importlib.util
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("Prepare-NetHackTraining.py")
spec = importlib.util.spec_from_file_location("nethack_training_prepare", MODULE)
prepare_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare_mod)

class TrainingTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory()
  self.addCleanup(self.temp.cleanup)
  self.folder=Path(self.temp.name)
  self.db=self.folder/"wiki-index.sqlite"
  with closing(sqlite3.connect(self.db)) as db:
   db.execute("CREATE VIRTUAL TABLE wiki_fts USING fts4(title,body,url)")
   db.execute("INSERT INTO wiki_fts VALUES(?,?,?)",("Food ration",
    "Food rations offer nutrition. Avoid eating them when nearby enemies are attacking. "
    "Hunger needs safe food management, not invented shops or spells.",
    "https://nethackwiki.com/wiki/Food_ration"))
   db.commit()
  self.record=dict(id="nh-01",
   question="What food strategy should I use?",
   answer="Carry appropriate food and eat in safety rather than in combat.",
   evidence="Food rations offer nutrition. Avoid eating them when nearby enemies are attacking.",
   source_title="Food ration",source_url="https://nethackwiki.com/wiki/Food_ration",
   split="train",reviewed=True)
  self.review=self.folder/"review.jsonl"
 def save(self,rows):
  self.review.write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf-8")
 def test_accepts_reviewed_source(self):
  self.save([self.record])
  prepare_mod.prepare(self.db,self.review,self.folder/"out")
  self.assertEqual(len((self.folder/"out"/"train.jsonl").read_text().splitlines()),1)
  self.assertTrue((self.folder/"out"/"eval.jsonl").exists())
 def test_rejects_unapproved(self):
  self.record["reviewed"]=False
  self.save([self.record])
  with self.assertRaisesRegex(ValueError,"NOT REVIEWED"):
   prepare_mod.prepare(self.db,self.review,self.folder/"out")
 def test_rejects_invented_evidence(self):
  self.record["evidence"]="Invented sentence pretending to be wiki evidence. This is not in the real article."
  self.save([self.record])
  with self.assertRaisesRegex(ValueError,"evidence not verbatim"):
   prepare_mod.prepare(self.db,self.review,self.folder/"out")
 def test_blocks_train_eval_question_leak(self):
  other=dict(self.record,id="nh-02",split="eval")
  self.save([self.record,other])
  with self.assertRaisesRegex(ValueError,"leakage"):
   prepare_mod.prepare(self.db,self.review,self.folder/"out")

if __name__=="__main__":
 unittest.main()
