"""Fixtures sintéticas para validar incertidumbre y trazabilidad, sin llamadas de IA."""
import copy
import unittest
from jsonschema import ValidationError
from backend.storage import validate
from pipeline.aggregate import summarize,narrative,monthly_construction

def observation():
    return {'observations_schema_version':'1.2','description':'Fixture de prueba.','people_visible':1,'machinery':[],
        'activities':[{'label':'Persona presente','activity_type':'presence_only','certainty':'observed','evidence':['Fixture']}],
        'ppe':{'helmet':'not_determinable','vest':'not_determinable','limitations':['Fixture']},'visible_weather':None,
        'apparent_stage':None,'activity_status':'indeterminada','limitations':['Fixture, campo visual parcial'],
        'uncertain_observations':[],'construction_elements':[],'visible_materials':[],'apparent_processes':[]}

def detail(category,label,certainty):
    return {'category':category,'label':label,'certainty':certainty,'evidence':['Evidencia sintética del test'],
        'visible_location':'centro','limitations':['No confirma ejecución']}

class Tests(unittest.TestCase):
    def test_compact_evidence_boundary(self):
        obs=observation();item=detail('column','Columna','observed')
        item['evidence']=['x'*100];obs['construction_elements']=[item]
        validate('observations',obs)
        item['evidence'][0]+='x'
        with self.assertRaises(ValidationError):validate('observations',obs)
    def test_compact_list_and_description_limits(self):
        obs=observation();obs['description']='x'*650;validate('observations',obs)
        obs['description']+='x'
        with self.assertRaises(ValidationError):validate('observations',obs)
        obs=observation();obs['construction_elements']=[detail('column','Columna','observed') for _ in range(7)]
        with self.assertRaises(ValidationError):validate('observations',obs)
    def test_presence_is_not_activity(self):
        obs=observation();validate('observations',obs)
        obs['activity_status']='actividad_observada'
        with self.assertRaises(ValidationError):validate('observations',obs)
        obs['activities'][0]['activity_type']='visible_action';validate('observations',obs)
    def test_apparent_process_cannot_be_confirmed_fact(self):
        obs=observation();obs['apparent_processes']=[detail('concrete_placement','Posible colocación de concreto','possible')]
        validate('observations',obs)
        obs['apparent_processes'][0]['certainty']='observed'
        with self.assertRaises(ValidationError):validate('observations',obs)
    def test_evidence_is_required(self):
        obs=observation();obs['construction_elements']=[detail('column','Columna','observed')]
        obs['construction_elements'][0]['evidence']=[]
        with self.assertRaises(ValidationError):validate('observations',obs)
    def test_mixed_certainty_is_not_promoted_in_summary(self):
        obs=observation();obs['construction_elements']=[detail('wall','Muro visible','observed'),detail('wall','Posible muro de mampostería','possible')]
        obs['apparent_processes']=[detail('concrete_placement','preparación compatible con colocación de concreto','possible')]
        a={'imagen_id':'TEST1','observations':obs};b={'imagen_id':'TEST2','observations':copy.deepcopy(obs)}
        metrics=summarize([a,b]);text=narrative([a,b])
        self.assertIn('muros',text);self.assertNotIn('Posible muro de mampostería',text)
        self.assertIn('no confirman ejecución',text)
        self.assertEqual({e['imagen_id'] for e in metrics['construction_elements'][0]['evidence']},{'TEST1','TEST2'})
        days=[{'date':'2026-04-17','metrics':metrics},{'date':'2026-04-17','metrics':metrics}]
        monthly=monthly_construction(days)
        self.assertEqual(monthly['apparent_processes'][0]['days'],['2026-04-17'])
        self.assertTrue(all(e['certainty']=='possible' for e in monthly['apparent_processes'][0]['evidence']))
    def test_legacy_data_is_not_filled_with_new_observations(self):
        obs=observation()
        for field in ('observations_schema_version','construction_elements','visible_materials','apparent_processes'):obs.pop(field)
        for act in obs['activities']:
            act.pop('activity_type')
            act['evidence'] = act['evidence'][0]
        original=copy.deepcopy(obs);m=summarize([{'imagen_id':'TEST','observations':obs}])
        self.assertEqual(m['construction_details_coverage']['status'],'not_extracted')
        self.assertEqual(obs,original)
