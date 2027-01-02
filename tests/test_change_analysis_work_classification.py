import unittest
from scripts.change_analysis.work_classification import classify

class ClassificationTests(unittest.TestCase):
    def test_development(self):
        self.assertEqual(classify({"labels":["phase:implementation","type:feature"],"target_branch":"Developer"}),{"development_phase":"implementation","work_type":"feature","release_stage":"development"})

    def test_evaluation(self):
        self.assertEqual(classify({"labels":["phase:system-test","type:bugfix"],"target_branch":"Release"}),{"development_phase":"system-test","work_type":"bugfix","release_stage":"evaluation"})

    def test_production(self):
        self.assertEqual(classify({"labels":[],"target_branch":"Main"})["release_stage"],"production")

    def test_conflicting_labels(self):
        self.assertIsNone(classify({"labels":["phase:design","phase:implementation"]})["development_phase"])

    def test_missing_metadata(self):
        self.assertEqual(classify(None),{"development_phase":None,"work_type":None,"release_stage":None})

if __name__ == "__main__":
    unittest.main()
