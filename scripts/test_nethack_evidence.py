#!/usr/bin/env python3
"""Offline tests for cautious wiki evidence refinement."""
import importlib.util
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

MOD = Path(__file__).with_name("Refine-NetHackEvidence.py")
spec = importlib.util.spec_from_file_location("refine_nethack_evidence", MOD)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class EvidenceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name)
  self.db=self.root/"wiki-index.sqlite"
  with closing(sqlite3.connect(self.db)) as db:
   db.execute("CREATE VIRTUAL TABLE wiki_fts USING fts4(title,body,url)")
   body="When a corpse touches an unprotected hero, petrification is dangerous. " * 15
   db.execute("INSERT INTO wiki_fts(title,body,url) VALUES(?,?,?)",
     ("Cockatrice",body,"https://nethackwiki.com/wiki/Cockatrice"))
   db.commit()
  self.queue=self.root/"review-queue.jsonl"
  self.report=self.root/"refine.csv"
 def save(self,row):
  self.queue.write_text(json.dumps(row)+"\n",encoding="utf-8")
 def test_refines_but_does_not_approve(self):
  row={"id":"nh-011","split":"train","source_title":"Cockatrice",
       "source_url":"https://nethackwiki.com/wiki/Cockatrice",
       "evidence":"old","answer":"Dangerous corpse","reviewed":False}
  self.save(row)
  module.refine(self.db,self.queue,self.report)
  updated=json.loads(self.queue.read_text())
  self.assertEqual(updated["split"],"train")
  self.assertFalse(updated["reviewed"])
  self.assertIn("corpse",updated["evidence"])
  self.assertIn("petrification",updated["evidence"])
  self.assertTrue(self.queue.with_suffix(".before-evidence-refine.jsonl").exists())
 def test_missing_mechanic_does_not_overwrite(self):
  row={"id":"nh-005","split":"train","source_title":"Monk",
       "source_url":"https://nethackwiki.com/wiki/Monk",
       "evidence":"original","answer":"Unverified","reviewed":False}
  self.save(row)
  module.refine(self.db,self.queue,self.report)
  self.assertEqual(json.loads(self.queue.read_text()),row)
  self.assertIn("NEEDS_REVIEW",self.report.read_text())
 def test_does_not_change_approved(self):
  row={"id":"nh-011","split":"train","source_title":"Cockatrice",
       "source_url":"https://nethackwiki.com/wiki/Cockatrice",
       "evidence":"approved original","answer":"approved answer","reviewed":True}
  self.save(row)
  module.refine(self.db,self.queue,self.report)
  self.assertEqual(json.loads(self.queue.read_text()),row)

if __name__=="__main__": unittest.main()
