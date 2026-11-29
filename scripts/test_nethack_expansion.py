#!/usr/bin/env python3
"""Run with: py -3 -m unittest discover -s scripts -p test_nethack_*.py -v"""
import importlib.util
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

script=Path(__file__).with_name("Expand-NetHackReviewQueue.py")
spec=importlib.util.spec_from_file_location("nethack_expand_queue",script)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class ExpansionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  self.base=Path(self.tmp.name)
  self.wiki=self.base/"wiki.sqlite"
  self.output=self.base/"expanded.jsonl"
  with closing(sqlite3.connect(self.wiki)) as db:
   db.execute("CREATE VIRTUAL TABLE wiki_fts USING fts4(title,body,url)")
   for title in ("Search","Reflection"):
    db.execute("INSERT INTO wiki_fts VALUES (?,?,?)",
      (title,("Test reference article. "*20),
       "https://nethackwiki.com/wiki/"+title))
   db.commit()
 def test_creates_unapproved_train_and_held_out_eval(self):
  module.create(self.wiki,self.output)
  records=[json.loads(x) for x in self.output.read_text(encoding="utf-8").splitlines()]
  self.assertEqual(len(records),2)
  self.assertEqual({r["split"] for r in records},{"train","eval"})
  self.assertTrue(all(r["reviewed"] is False for r in records))
  self.assertTrue(all(r["game_version"]=="5.0.0" for r in records))
  self.assertTrue(all(not r["answer"] for r in records))
 def test_refuses_overwrite(self):
  self.output.write_text("existing",encoding="utf-8")
  with self.assertRaisesRegex(ValueError,"overwrite"):
   module.create(self.wiki,self.output)
  self.assertEqual(self.output.read_text(),"existing")

if __name__=="__main__":unittest.main()
