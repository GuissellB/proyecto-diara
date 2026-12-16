"""Períodos guardados: lectura literal, vigencia, métricas y cero consultas al navegar."""
import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from backend.storage import ROOT,read
from backend.period_analysis import plan,cached,overlay,validate
from pipeline.period_analysis import Analyzer, prepare_request
from pipeline.period_analysis import publish_comparison
from backend.comparisons import comparison_result


class PeriodAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        for folder in ('schemas','prompts','data/entrada'):
            shutil.copytree(ROOT/folder,self.root/folder)
        cfg=read(ROOT/'config.json');cfg['data_source']['type']='prepared'
        (self.root/'config.json').write_text(json.dumps(cfg),encoding='utf-8')
        self.snapshot=read(self.root/'data/entrada/snapshot.json')['snapshot']
        # Galería de entrada sin inferencias; la calidad de la muestra ya está aprobada.
        days={}
        for key,row in self.snapshot['images'].items():days.setdefault(row['reference_date'],[]).append(key)
        self.snapshot['gallery']={'days':days,'months':{m:[k for d,ids in days.items() if d.startswith(m) for k in ids] for m in self.snapshot['months']}}
        self.job=plan(self.snapshot,'day','2026-04-18','CAM_01',self.root);self.job['root']=str(self.root)
    def test_explicit_sample_requires_same_gallery_and_current_prompt(self):
        from backend.period_analysis import _sequence_job, sample_scope, available
        from backend.storage import write
        args = (self.snapshot, 'day', '2026-04-18', 'CAM_01')
        rows = sorted(available(self.snapshot, args[2], args[3], 'day', all_ready=True),
                      key=lambda pair: (pair[1]['reference_datetime'], pair[0]))
        chosen = rows[:2]
        job = _sequence_job(*args, chosen, self.root)
        self.assertNotEqual(job['input_key'], self.job['input_key'])
        scope = sample_scope(self.snapshot['project']['proyecto_id'], *args[1:],
                             {'day': 6, 'month': 8}, [i for i, _ in rows])
        write(self.root/'data/analysis/periods.json', {'records': {job['input_key']: {
            'job': job, 'status': 'accepted', 'sample_scope': scope}}})
        self.assertEqual(plan(*args, self.root)['input_key'], job['input_key'])
        path = self.root/'prompts/diario.txt'
        original = path.read_bytes()
        path.write_bytes(original + b' Nueva instruccion')
        self.assertNotEqual(plan(*args, self.root)['input_key'], job['input_key'])
        path.write_bytes(original)
        self.snapshot['gallery']['days'][args[2]].remove(chosen[0][0])
        self.assertNotIn(chosen[0][0], [x['imagen_id'] for x in plan(*args, self.root)['inputs']])

    def test_evicted_period_photo_is_restored_and_verified(self):
        from backend import period_analysis
        from backend.storage import write
        path=self.root/'data/cache'/'frame.jpg'
        body=b'prepared image'
        write(self.root/'data/manifest.json',{'images':[{'imagen_id':'cam','derivative':{
            'file':path.name,'sha256':hashlib.sha256(body).hexdigest()}}]})
        def restore(row,cfg):
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(body)
            return path
        with patch.object(period_analysis,'ROOT',self.root), patch('backend.dataset.source',return_value={'type':'pipeline'}), \
             patch('pipeline.quality.restore_derivative',side_effect=restore) as recover:
            self.assertEqual(period_analysis.media_input({},'cam',self.root),path)
            path.write_bytes(b'wrong')
            self.assertIsNone(period_analysis.media_input({},'cam',self.root))
            recover.assert_called_once()

    def test_daily_and_monthly_summaries_are_original_and_metrics_are_per_photo(self):
        day=cached(self.job,self.root)
        self.assertIsNotNone(day)
        self.assertEqual(json.loads(day['response_text']),day['result'])
        with patch('pipeline.period_analysis.Analyzer.send',side_effect=AssertionError('No network')):
            snapshot=overlay(copy.deepcopy(self.snapshot),self.root)
        self.assertEqual(snapshot['days']['2026-04-18']['summary'],day['result']['summary'])
        self.assertTrue(snapshot['months']['2026-04'].get('period_analysis'))
        for item in day['job']['inputs']:
            expected=next(p for p in day['result']['photo_observations'] if p['photo_id']==item['photo_id'])
            self.assertEqual(snapshot['images'][item['imagen_id']]['observations'],expected)
    def test_progress_evidence_keeps_summary_and_separates_photos_from_context(self):
        snapshot = overlay(copy.deepcopy(self.snapshot), self.root)
        for kind, date in [('day', '2026-04-18'), ('month', '2026-04')]:
            job = plan(self.snapshot, kind, date, 'CAM_01', self.root)
            original = cached(job, self.root)
            period = snapshot[kind+'s'][date]
            self.assertEqual(period['summary'], original['result']['summary'])
            info = period['progress']
            self.assertEqual(info['status'], 'no_identifiable_construction_change')
            self.assertEqual(info['daily_summaries'], 1 if kind == 'month' else 0)
            self.assertEqual(list(info['photos'].values()), period['summary_image_ids'])
            self.assertEqual(info['unchanged'], original['result']['unchanged_visible_elements'])
        self.assertNotIn('progress', snapshot['days']['2026-04-17'])

    def test_only_visible_permanent_work_can_indicate_progress(self):
        from backend.period_analysis import progress_evidence
        record = copy.deepcopy(cached(self.job, self.root))
        change = dict(change_kind='permanent_work', certainty='visible',
                      interpretation='compatible_with_construction_progress')
        record['result'].update(changes=[change], comparison_status='visible_construction_change')
        self.assertEqual(progress_evidence(record)['status'], 'visible_progress')
        for field, value in [('change_kind','temporary_setup'), ('certainty','possible'),
                             ('interpretation','visual_change_without_confirmed_progress')]:
            with patch.dict(change, {field:value}):
                self.assertEqual(progress_evidence(record)['status'], 'visible_construction_change')
        record['result']['comparison_status'] = 'insufficient_comparison'
        self.assertEqual(progress_evidence(record)['status'], 'insufficient_comparison')

    def test_may_pilot_dates_evidence_and_scope(self):
        from backend.period_analysis import priority_dates, sampling, period_schema
        cfg = read(self.root/'config.json')
        self.assertEqual(sampling(cfg, 'limoncito', 'CAM_01','2026-05'), {'day':6,'month':8})
        for project, camera, month in [('limoncito','CAM_01','2026-04'), ('limoncito','CAM_02','2026-05'), ('otro','CAM_01','2026-05')]:
            self.assertIsNone(sampling(cfg, project, camera, month))
        for count in (6,8):
            self.assertEqual(period_schema(self.root,count)['properties']['photo_observations']['maxItems'],count)
        dates = [f'2026-05-{i:02}' for i in range(1,32)]
        for progress in ([], dates[6:10], dates[7:19]):
            chosen = priority_dates(dates, progress, 8)
            self.assertEqual(chosen, sorted(set(chosen)))
            self.assertEqual(len(chosen),8)
            if len(progress) < 8:
                self.assertTrue(set(progress + [dates[0],dates[-1]]).issubset(chosen))
            else:
                self.assertTrue(set(chosen).issubset(progress))

    def test_sample_covers_the_afternoon_even_when_selection_is_an_early_burst(self):
        from backend.period_analysis import time_sample
        times = ('06:19','06:41','06:57','07:19','09:14','11:02','12:56','14:45','16:39')
        rows = [(t, {'reference_datetime':'2025-11-04T'+t}) for t in times]
        self.assertEqual([i for i,_ in time_sample(rows,6)],
                         ['06:19','09:14','11:02','12:56','14:45','16:39'])
        self.assertEqual(time_sample(rows[:2],6), rows[:2])

    def test_month_retains_both_ends_progress_and_activity(self):
        from backend.period_analysis import activity_dates
        dates = [f'2025-11-{i:02}' for i in range(1,31)]
        chosen = activity_dates(dates, dates[3:5], dates[13:15], 8)
        self.assertEqual(chosen, sorted(set(chosen)))
        self.assertEqual(len(chosen), 8)
        self.assertTrue(set(dates[3:5]+dates[13:15]+[dates[0],dates[-1]]).issubset(chosen))
        self.assertEqual(activity_dates(dates, dates[2:25], [], 2), [dates[0], dates[-1]])

    def test_new_sample_uses_ready_photos_and_skips_blank_without_modifying_gallery(self):
        date = '2026-04-18'
        images = self.snapshot['images']
        ids = self.snapshot['gallery']['days'][date]
        for key in ids:
            images[key]['selected'] = False
        images[ids[1]]['quality'] = {'metrics':{'luminance_std':0}}
        before = copy.deepcopy(self.snapshot)
        job = plan(self.snapshot,'day',date,'CAM_01',self.root)
        self.assertEqual(len(job['inputs']), min(6,len(ids)-1))
        self.assertNotIn(ids[1], [i['imagen_id'] for i in job['inputs']])
        self.assertEqual(self.snapshot, before)

    def test_activity_reaches_all_modes_without_altering_progress_labels(self):
        for kind, period in [('day','2026-04-18'),('month','2026-04'),('comparison','2026-04-17..2026-04-30')]:
            job = plan(self.snapshot,kind,period,'CAM_01',self.root)
            payload = prepare_request(self.snapshot, job, self.root)
            cfg = payload['generationConfig']
            self.assertEqual(cfg['thinkingConfig']['thinkingLevel'],'medium')
            schema = cfg['responseJsonSchema']['properties']['photo_observations']['items']
            self.assertIn('activity',schema['required'])
            self.assertIn('null',schema['properties']['activity']['type'])
            self.assertIn('actividad temporal',job['prompt'])
            self.assertIn('visible_construction_change',job['prompt'])

    def test_each_view_asks_its_own_question_and_keeps_its_priority(self):
        from backend.period_analysis import narrative_prompt
        inputs = [{'date': '2026-04-17T06:40:00'}, {'date': '2026-04-17T14:04:00'}]
        day, month, pair = [narrative_prompt(kind, inputs, self.root)
                            for kind in ('day', 'month', 'comparison')]
        self.assertTrue(day.startswith('¿Qué ocurrió en la obra durante esta jornada?'))
        self.assertIn('brazo cambia de posición', day)
        self.assertIn('Reserva el balance de avance', day)
        self.assertIn('relacionar las actividades con el resultado visible', month)
        self.assertIn('transformación física entre la foto inicial C01 y la posterior C02', pair)
        self.assertIn('pasamos de', pair)
        for prompt in (day, month, pair):
            self.assertEqual(prompt.count('La prioridad del '), 1)
            self.assertIn('Si solo varían los objetos móviles, deja changes vacío', prompt)

    def test_daily_context_does_not_add_photos_to_month_or_authorize_physical_change(self):
        job = plan(self.snapshot, 'month', '2026-04', 'CAM_01', self.root)
        context = job['daily_context'][0]
        self.assertEqual(context['input_key'], cached(self.job, self.root)['job']['input_key'])
        day = next(f'2026-04-{n:02}' for n in range(18,30)
                   if all(not i['date'].startswith(f'2026-04-{n:02}') for i in job['inputs']))
        job['daily_context'] = [dict(context, date=day, summary='Se observa una cuadrilla junto al borde.')]
        parts = prepare_request(self.snapshot, job, self.root)['contents'][0]['parts']
        self.assertIn(day, parts[2]['text'])
        self.assertIn('cuadrilla junto al borde', parts[2]['text'])
        self.assertIn('Conserva la fecha del diario', parts[0]['text'])
        self.assertIn('no la cuentes como avance', parts[0]['text'])
        self.assertEqual(sum('inlineData' in p for p in parts), len(job['inputs']))

    def test_project_requests_are_spaced_without_waiting_for_cached_results(self):
        from pipeline import period_analysis as engine
        with patch.object(engine, '_next_request', 0), patch.object(engine.time, 'monotonic', return_value=12), patch.object(engine.time, 'sleep') as sleep:
            engine.wait_for_slot()
            sleep.assert_not_called()
            engine.wait_for_slot()
            sleep.assert_called_once_with(5)

    def test_may_summary_cannot_use_example_date(self):
        result = copy.deepcopy(cached(self.job,self.root)['result'])
        inputs = [{'photo_id':f'D0{i}', 'date':f'2026-05-10T1{i}:00:00'} for i in range(6)]
        photos = [dict(result['photo_observations'][0], photo_id=i['photo_id']) for i in inputs]
        result.update(photo_observations=photos, summary='El 2 de julio de 2026, permanecen los muros.', changes=[])
        job = dict(self.job, inputs=inputs)
        with self.assertRaisesRegex(ValueError, 'fecha'):
            validate(result,job)
        result['summary']='El 10 de mayo de 2026, permanecen los muros.'
        validate(result,job)

    def test_batch_closes_month_once_and_respects_budget(self):
        from pipeline.period_analysis import next_batch, coverage
        value = overlay(copy.deepcopy(self.snapshot), self.root)
        value['gallery']['days'] = {d: ids for d,ids in value['gallery']['days'].items() if d.startswith('2026-04-')}
        row = coverage(value, 'CAM_01')['2026-04']
        self.assertEqual(len(row['days']) - len(row['pending']), 1)
        self.assertEqual(value['months']['2026-04']['coverage']['analyzed_days'], 1)
        with patch('pipeline.period_analysis.ROOT', self.root):
            limited, _ = next_batch(value, 'CAM_01', 7, 2)
            self.assertEqual(limited, [('day', d) for d in sorted(row['pending'], reverse=True)[:2]])
            jobs, blocked = next_batch(value, 'CAM_01', 31, 32)
            self.assertFalse(blocked)
            self.assertEqual(jobs[-1], ('month','2026-04'))
            self.assertNotIn(('day','2026-04-18'), jobs)
            self.assertEqual(len(jobs), len(row['pending']) + 1)

    def test_status_and_plan_do_not_prepare_or_send(self):
        from pipeline.period_analysis import main
        from contextlib import redirect_stdout
        from io import StringIO
        value = overlay(copy.deepcopy(self.snapshot), self.root)
        value['gallery']['source'] = 'Prueba local'
        buf = StringIO()
        with patch('backend.server.snapshot', return_value=value), patch('backend.dataset.prepare_on_open', side_effect=AssertionError), patch('pipeline.period_analysis.Analyzer.send', side_effect=AssertionError), patch('pipeline.period_analysis.ROOT', self.root), redirect_stdout(buf):
            main(['--prepare', '--status'])
            main(['--prepare', '--plan', '--day','2026-04-18', '--day','2026-04-17', '--month', '2026-04'])
        self.assertIn('diarios 1/', buf.getvalue())
        items = [json.loads(line) for line in buf.getvalue().splitlines() if line.startswith('{')]
        self.assertEqual([i['cached'] for i in items], [True,False,False])

    def test_changed_input_or_prompt_invalidates_saved_result(self):
        item=self.job['inputs'][0];path=self.root/'data/entrada/media'/(item['imagen_id']+'.jpg')
        original=path.read_bytes();path.write_bytes(original+b'changed')
        self.assertIsNone(cached(plan(self.snapshot,'day','2026-04-18','CAM_01',self.root),self.root))
        path.write_bytes(original)
        prompt=self.root/'prompts/diario.txt';prompt.write_text(prompt.read_text(encoding='utf-8')+' Nuevo criterio.',encoding='utf-8')
        self.assertIsNone(cached(plan(self.snapshot,'day','2026-04-18','CAM_01',self.root),self.root))
    def test_fields_and_photo_references_checked_without_editorial_semantic_filters(self):
        result=copy.deepcopy(cached(self.job,self.root)['result'])
        result['summary']='La máquina está operando.'
        self.assertEqual(validate(result,self.job)['summary'],result['summary'])
        result['photo_observations'][0]['photo_id']='foreign-photo'
        with self.assertRaises(ValueError):validate(result,self.job)
    def test_progress_instructions_and_evidence_are_sent_in_all_modes(self):
        common = (self.root/'prompts/avance.txt').read_text(encoding='utf8').strip()
        for kind, period in [('day','2026-04-18'), ('month','2026-04'), ('comparison','2026-04-17..2026-04-30')]:
            with self.subTest(kind=kind):
                job = plan(self.snapshot, kind, period, 'CAM_01', self.root)
                request = prepare_request(self.snapshot, job, self.root)
                parts = request['contents'][0]['parts']
                properties = request['generationConfig']['responseJsonSchema']['properties']
                labels = [item['photo_id'] for item in job['inputs']]
                for group, field in [('photo_observations','photo_id'), ('changes','from_photo'), ('changes','to_photo')]:
                    self.assertEqual(properties[group]['items']['properties'][field]['enum'], labels)
                self.assertTrue(parts[0]['text'].endswith(common))
                self.assertIn('Omite el tránsito habitual', parts[0]['text'])
                self.assertIn('No cuentes los vehículos de paso como maquinaria', parts[0]['text'])
                self.assertNotIn('daily_status', parts[0]['text'])
                self.assertEqual(sum('inlineData' in part for part in parts), len(job['inputs']))
                if kind == 'month':
                    self.assertEqual([d['date'] for d in job['daily_context']], ['2026-04-18'])
                if kind == 'comparison':
                    self.assertEqual([i['photo_id'] for i in job['inputs']], ['C01','C02'])
                    self.assertIn('C01', parts[0]['text'])
                else:
                    old = cached(job, self.root)
                    self.assertEqual(old['job']['input_key'], job['previous_key'])
                    self.assertNotEqual(old['job']['prompt_sha256'], job['prompt_sha256'])
        (self.root/'prompts/avance.txt').write_text(common + ' Revisión posterior.', encoding='utf8')
        for kind, period in [('day','2026-04-18'), ('month','2026-04')]:
            self.assertIsNone(cached(plan(self.snapshot, kind, period, 'CAM_01', self.root), self.root))

    def test_editorial_rules_and_actual_dates_reach_each_mode_once(self):
        from backend.period_analysis import narrative_prompt
        context = (self.root/'prompts/materiales.txt').read_text(encoding='utf8').strip()
        for kind, count in [('day', 4), ('day', 6), ('month', 4), ('month', 8), ('comparison', 2)]:
            with self.subTest(kind=kind, count=count):
                dates = ['2026-05-01' if kind == 'day' else f'2026-05-{n:02}' for n in range(1,count+1)]
                prompt = narrative_prompt(kind, [{'date': d} for d in dates], self.root)
                self.assertEqual(prompt.count(context), 1)
                self.assertEqual(prompt.count('1 de mayo de 2026'), 1)
                self.assertNotIn('julio', prompt)
                if kind != 'day':
                    self.assertIn(f'{count} de mayo de 2026', prompt)
                self.assertIn('non_construction_differences', prompt)
                self.assertIn('insufficient_comparison', prompt)

    def test_new_context_instruction_invalidates_only_the_compatible_version(self):
        self.assertIsNotNone(cached(self.job, self.root))
        path = self.root/'prompts/materiales.txt'
        path.write_text(path.read_text(encoding='utf8')+' Cambio posterior.', encoding='utf8')
        revised = plan(self.snapshot, 'day', '2026-04-18', 'CAM_01', self.root)
        self.assertIsNone(cached(revised, self.root))
        self.assertIsNotNone(cached(self.job, self.root))

    def test_period_counts_distinguish_unknown_and_zero_and_exclude_percentages(self):
        result = copy.deepcopy(cached(self.job, self.root)['result'])
        photo = result['photo_observations'][0]
        for count in (None, 0):
            photo['people_visible'] = count
            self.assertIs(validate(result, self.job)['photo_observations'][0]['people_visible'], count)
        result['physical_progress'] = 50
        with self.assertRaises(ValueError):
            validate(result, self.job)

    def test_change_requires_two_ordered_photos_from_same_selection(self):
        result = copy.deepcopy(cached(self.job, self.root)['result'])
        change = {'element':'Muro', 'location':'Fondo', 'before_evidence':'Dos hiladas',
                  'after_evidence':'Cuatro hiladas', 'from_photo':'D01', 'to_photo':'D03',
                  'certainty':'visible', 'change_kind':'permanent_work', 'limitations':[],
                  'interpretation':'compatible_with_construction_progress'}
        result.update(comparison_status='visible_construction_change', changes=[change],
                      summary='Ejemplo sintético de cambio del muro.')
        validate(result, self.job)
        for end in ('D01','D00','D05'):
            change['to_photo'] = end
            with self.assertRaises(ValueError):
                validate(result, self.job)
        change.update(from_photo='D03', to_photo='D01')
        with self.assertRaises(ValueError):
            validate(result, self.job)

    def test_model_failure_is_preserved_without_an_extra_correction_request(self):
        prompt=self.root/'prompts/diario.txt';prompt.write_text(prompt.read_text(encoding='utf-8')+' Prueba de fallo.',encoding='utf-8')
        key='test-not-a-key'
        confirmation={'tier':'free','confirmed_at':datetime.now(timezone.utc).isoformat(),'key_fingerprint':hashlib.sha256(key.encode()).hexdigest()}
        calls=[]
        def transport(payload,model):
            calls.append(model)
            return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{}'}]}}],'usageMetadata':{'promptTokenCount':10,'candidatesTokenCount':2,'totalTokenCount':12}}
        analyzer=Analyzer(key,confirmation,root=self.root,transport=transport)
        with self.assertRaises(RuntimeError):analyzer.analyze(self.snapshot,'day','2026-04-18','CAM_01')
        self.assertEqual(len(calls),1)
        records=read(self.root/'data/analysis/periods.json')['records']
        saved=next(iter(records.values()))
        self.assertEqual(saved['status'],'pending')
        self.assertEqual(saved['attempts'][0]['response_text'],'{}')
        self.assertEqual(saved['attempts'][0]['usage_metadata']['totalTokenCount'],12)

    def test_scene_filter_respects_project_and_visibility(self):
        from backend.scene_quality import low_detail
        metrics = {'luminance_std':14.06, 'laplacian_variance':5.63}
        profile = {'contrast':25, 'edges':15}
        self.assertTrue(low_detail(metrics,profile))
        self.assertFalse(low_detail(metrics,None))
        self.assertFalse(low_detail(dict(metrics, luminance_std=53),profile))
        self.assertFalse(low_detail(dict(metrics, laplacian_variance=80),profile))
        self.assertTrue(low_detail({'luminance_std':0},None))

    def scene_engine(self, states):
        result = cached(self.job, self.root)['result']
        self.snapshot['images'] = copy.deepcopy(self.snapshot['images'])
        def send(payload, model):
            photos = payload['generationConfig']['responseJsonSchema']['properties']['photo_observations']['items']
            self.assertIn('scene',photos['required'])
            labels = photos['properties']['photo_id']['enum']
            data = copy.deepcopy(result)
            data.update(summary='Durante el 18 de abril de 2026, se observa la obra.',changes=[])
            state = states.pop(0)
            data['photo_observations'] = [dict(result['photo_observations'][0],photo_id=label,
                scene=state if i==0 else 'visible') for i,label in enumerate(labels)]
            return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(data)}]}}]}
        key='test-only'
        confirmation=dict(tier='free',confirmed_at=datetime.now(timezone.utc).isoformat(),
                          key_fingerprint=hashlib.sha256(key.encode()).hexdigest())
        # Forzar una nueva solicitud sin reutilizar la muestra histórica.
        path=self.root/'prompts/avance.txt'
        path.write_text(path.read_text(encoding='utf8')+' Ensayo.',encoding='utf8')
        return Analyzer(key,confirmation,root=self.root,transport=send)

    def test_scene_replacement_uses_gallery_and_persists_only_for_same_photo(self):
        from backend.scene_quality import apply_filters
        engine=self.scene_engine(['fuera_de_obra','dudosa'])
        s=self.snapshot
        first=plan(s,'day','2026-04-18','CAM_01',self.root)
        bad=first['inputs'][0]['imagen_id']
        before=copy.deepcopy(s)
        record=engine.analyze_job(s,first)
        self.assertEqual(len(engine.run_attempts),2)
        self.assertEqual(engine.ledger['records'][first['input_key']]['status'],'quality_review')
        self.assertNotIn(bad,s['gallery']['days']['2026-04-18'])
        self.assertNotIn(bad,s['gallery']['months']['2026-04'])
        items=record['job']['inputs']
        self.assertTrue(all(i['imagen_id']!=bad and i['camera_id']=='CAM_01' and
                            i['date'].startswith('2026-04-18') for i in items))
        self.assertEqual(len(items),min(6,len(s['gallery']['days']['2026-04-18'])))
        row=before['images'][bad]
        row['quality']={'status':'approved'}
        row['prepared_sha256']=first['inputs'][0]['sha256']
        apply_filters(before,self.root)
        self.assertEqual(row['quality']['status'],'review')
        row['quality']={'status':'approved'}
        row['prepared_sha256']='other'
        apply_filters(before,self.root)
        self.assertEqual(row['quality']['status'],'approved')

    def test_no_retry_for_pair_or_empty_day(self):
        from pipeline.period_analysis import SceneReviewNeeded
        engine=self.scene_engine(['fuera_de_obra','fuera_de_obra'])
        with self.assertRaises(SceneReviewNeeded):
            engine.analyze(self.snapshot,'comparison','2026-04-17..2026-04-30','CAM_01')
        self.assertEqual(len(engine.run_attempts),1)
        ids=self.snapshot['gallery']['days']['2026-04-18']
        ids[:]=ids[:1]
        with self.assertRaises(SceneReviewNeeded):
            engine.analyze(self.snapshot,'day','2026-04-18','CAM_01')
        self.assertEqual(len(engine.run_attempts),2)

    def test_month_replaces_excluded_photo_and_limits_bad_batches(self):
        from pipeline.period_analysis import SceneReviewNeeded
        engine=self.scene_engine(['fuera_de_obra','fuera_de_obra'])
        with self.assertRaises(SceneReviewNeeded):
            engine.analyze(self.snapshot,'month','2026-04','CAM_01')
        self.assertEqual(len(engine.run_attempts),2)
        a,b=[engine.ledger['records'][t['input_key']]['job']['inputs'] for t in engine.run_attempts]
        self.assertNotIn(a[0]['imagen_id'],[item['imagen_id'] for item in b])
        self.assertTrue(all(item['date'].startswith('2026-04') for item in b))

    def test_exact_pair_uses_full_gallery_and_reuses_after_reload(self):
        from pipeline.period_analysis import analyze_pair
        from backend.period_analysis import exact_pair_job
        from backend.storage import write
        import os
        snapshot = overlay(copy.deepcopy(self.snapshot), self.root)
        ids = sorted(snapshot['gallery']['days']['2026-04-18'],
                     key=lambda key: snapshot['images'][key]['reference_datetime'])
        first, last = ids[1], ids[-2]
        for key in (first, last):
            snapshot['images'][key]['selected'] = False
        job = exact_pair_job(snapshot, first, last, self.root)
        self.assertEqual([i['imagen_id'] for i in job['inputs']], [first, last])
        result = copy.deepcopy(cached(self.job,self.root)['result'])
        result.update(summary='Comparación de dos tomas.', changes=[])
        result['photo_observations'] = result['photo_observations'][:2]
        for photo, item in zip(result['photo_observations'],job['inputs']):
            photo['photo_id'] = item['photo_id']
        key='test-only'
        write(self.root/'data/period-authorization.json', dict(tier='free',
            confirmed_at=datetime.now(timezone.utc).isoformat(),key_fingerprint=hashlib.sha256(key.encode()).hexdigest()))
        answer = dict(result,photo_observations=[dict(p,scene='visible') for p in result['photo_observations']])
        response = {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(answer)}]}}]}
        with patch.dict(os.environ, GEMINI_API_KEY=key), patch.object(Analyzer,'send',return_value=response) as send:
            with self.assertRaises(ValueError):
                analyze_pair(snapshot, last, first, self.root)
            send.assert_not_called()
            new = analyze_pair(snapshot, first, last, self.root)
            self.assertEqual(new['provenance']['new_requests'], 1)
            self.assertEqual(new['comparison'],result)
            again = analyze_pair(snapshot, first, last, self.root)
            self.assertEqual(again['provenance']['new_requests'], 0)
            send.assert_called_once()
            parts = send.call_args.args[0]['contents'][0]['parts']
            self.assertEqual(sum('inlineData' in part for part in parts), 2)

    def test_comparison_generation_publishes_exact_selected_photos_and_reuses_result(self):
        job=plan(self.snapshot,'comparison','2026-04-17..2026-04-30','CAM_01',self.root)
        result=copy.deepcopy(cached(self.job,self.root)['result'])
        result.update(summary='Comparación sintética para comprobar el flujo.',changes=[])
        result['photo_observations']=result['photo_observations'][:2]
        for photo,item in zip(result['photo_observations'],job['inputs']):photo['photo_id']=item['photo_id']
        calls=[]
        def transport(payload,model):
            calls.append(model)
            return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(result)}]}}],'usageMetadata':{'promptTokenCount':10,'candidatesTokenCount':2,'totalTokenCount':12}}
        key='test-not-a-key';confirmation={'tier':'free','confirmed_at':datetime.now(timezone.utc).isoformat(),'key_fingerprint':hashlib.sha256(key.encode()).hexdigest()}
        analyzer=Analyzer(key,confirmation,root=self.root,transport=transport)
        for photo in result['photo_observations']:photo['scene']='visible'
        record=analyzer.analyze(self.snapshot,'comparison',job['period'],'CAM_01');publish_comparison(record,self.root)
        updated=overlay(copy.deepcopy(self.snapshot),self.root)
        api=comparison_result(updated,job['inputs'][0]['imagen_id'],job['inputs'][1]['imagen_id'],self.root/'data')
        self.assertEqual(api['summary'],result['summary'])
        self.assertEqual(api['provenance']['new_requests'],0)
        analyzer.analyze(self.snapshot,'comparison',job['period'],'CAM_01')
        self.assertEqual(len(calls),1)


if __name__=='__main__':unittest.main()
