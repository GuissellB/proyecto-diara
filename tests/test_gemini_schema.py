import unittest
from pipeline.gemini_schema import transport_schema

class Tests(unittest.TestCase):
    def test_nested_limits_stay_local_and_evidence_count_is_transported(self):
        original={'type':'array','maxItems':6,'items':{'type':'object','properties':{
            'evidence':{'type':'array','maxItems':5,'items':{'type':'string','maxLength':100}},
            'certainty':{'enum':['observed','possible']},
            'location':{'type':['string','null']}}}}
        result=transport_schema(original)
        self.assertNotIn('maxItems',result)
        props=result['items']['properties']
        self.assertEqual(props['evidence']['maxItems'],'5')
        self.assertIn('100',props['evidence']['items']['description'])
        self.assertEqual(props['certainty']['type'],'STRING')
        self.assertTrue(props['location']['nullable'])
        self.assertEqual(original['maxItems'],6)
        self.assertEqual(original['items']['properties']['evidence']['items']['maxLength'],100)
