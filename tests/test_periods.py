import unittest
from backend.periods import range_result

def day(value,ids):
    return {'date':value,'counts':{'analyzed':len(ids),'selected':4},'status':'analyzed' if ids else 'analysis_pending',
            'analysis_ids':ids,'imagenes_visualizador':ids}

class Tests(unittest.TestCase):
    def setUp(self):
        self.snapshot={'preview':True,'days':{'2026-04-30':day('2026-04-30',['a','b']),
            '2026-05-01':day('2026-05-01',['c']),'2026-05-02':day('2026-05-02',[])},
            'images':{key:{'observations':{'description':'Fixture '+key}} for key in ('a','b','c')}}
    def test_inclusive_range_crosses_months_and_counts_days_not_photos(self):
        result=range_result(self.snapshot,'2026-04-30','2026-05-01')
        self.assertEqual(result['coverage']['analyzed_days'],2)
        self.assertEqual(result['coverage']['analyzed_photos'],3)
        self.assertEqual(result['coverage']['calendar_days'],2)
        self.assertEqual(result['image_ids'],['b','c'])
        self.assertEqual(result['analyzed_dates'],['2026-04-30','2026-05-01'])
    def test_missing_dates_are_not_substituted(self):
        result=range_result(self.snapshot,'2026-06-01','2026-06-10')
        self.assertEqual(result['image_ids'],[])
        self.assertEqual(result['coverage']['analyzed_days'],0)
        self.assertEqual(result['coverage']['calendar_days'],10)
        self.assertIn('no demuestra inactividad',result['summary'])
    def test_invalid_and_reversed_dates_fail(self):
        for start,end in [('', '2026-05-01'),('2026-05-02','2026-05-01'),('2026-02-30','2026-05-01'),('20260501','2026-05-02')]:
            with self.assertRaises(ValueError):range_result(self.snapshot,start,end)
    def test_pending_days_are_distinct_from_analyzed_days(self):
        result=range_result(self.snapshot,'2026-05-01','2026-05-02')
        self.assertEqual(result['coverage']['pending_days'],1)
        self.assertEqual(result['coverage']['analyzed_days'],1)
