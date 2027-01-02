import json
import unittest
from unittest.mock import patch
from scripts.sync_change_analysis_labels import sync

class LabelSyncTests(unittest.TestCase):
 def test_dry_run(self):
  with patch("scripts.sync_change_analysis_labels.run",return_value="[]") as run:
   self.assertEqual(sync("example/repo"),10)
   self.assertEqual(run.call_count,1)
 def test_existing_labels(self):
  with patch("scripts.sync_change_analysis_labels.run",return_value=json.dumps([{"name":"phase:design"}])) as run:
   self.assertEqual(sync("example/repo"),9)
   self.assertEqual(run.call_count,1)
