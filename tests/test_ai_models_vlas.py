"""The model picker lists the models of a vlaserve server by name (its /v1/models rows say `model`, not `name`)."""
import unittest

from robot_agent.core.ai_cards import models

VLASERVE_REPLY = {'models': [{'model': 'sg2-bin-v4', 'path': '/x', 'device': 'cuda'}, {'model': 'sg2-bin', 'path': '/y'}]}


class VlaModelNames(unittest.TestCase):

    def test_vlaserve_rows_are_named_by_model(self):
        self.assertEqual(models._rows('vlas', VLASERVE_REPLY), [{'name': 'sg2-bin-v4'}, {'name': 'sg2-bin'}])

    def test_openai_and_name_rows_still_work(self):
        self.assertEqual(models._rows('vlas', {'data': [{'id': 'a'}]}), [{'name': 'a'}])
        self.assertEqual(models._rows('vlas', {'models': [{'name': 'b'}]}), [{'name': 'b'}])
        self.assertEqual(models._rows('vlas', ['c']), [{'name': 'c'}])


if __name__ == '__main__':
    unittest.main()
