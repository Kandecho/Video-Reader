"""Progressive guidance keeps common ownership, role isolation and frozen runs."""
import copy
import json
import unittest
from unittest.mock import patch

import test_task_consume as fixtures
from reading_tasks.api import execute, from_namespace
from reading_tasks.cli import parser
from reading_tasks import workflows
from video_reader.common import ReaderError
from video_reader import reading_policy


def payload(prompt):
    return json.loads(prompt.split('\n', 1)[1])


def legacy_workflow():
    return {
        'id': 'trial', 'version': 1, 'scope': '旧运行约定范围',
        'consumer_focus': 'LEGACY_CONTENT_SENTINEL', 'output': ['旧运行产物'],
        'acceptance': ['旧运行完成条件'], 'handoff': '旧运行接续边界',
        'steps': ['LEGACY_MAIN_HOST_STEP_SENTINEL'],
        'common_steps': ['LEGACY_MAIN_COMMON_STEP_SENTINEL'],
    }


class WorkflowGuideTests(unittest.TestCase):
    def test_guides_need_no_reader_configuration_queue_or_material(self):
        with patch('reading_tasks.api.Queue.from_settings',
                   side_effect=AssertionError('Guide lookup must not open a task store')):
            listing = execute(object(), 'workflow-list')
            entries = listing['workflows']
            ids = [item['id'] for item in entries]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual({item['id'] for item in entries if item['kind'] == 'compatibility'}, {
                'question', 'learning', 'verification', 'trial', 'translation', 'ideas', 'case'})
            self.assertEqual({item['id'] for item in entries if item['kind'] == 'scenario'}, {
                'notes', 'argument', 'visual-guide', 'tool-evaluation'})
            common_ids = [item['id'] for item in listing['common_guides']]
            self.assertEqual(set(common_ids), {'common', 'records', 'review'})
            self.assertNotIn('method', entries[0])
            self.assertNotIn('common', entries[0])
            for identity in ids + common_ids:
                by_value = execute(object(), 'workflow-show', identity)
                by_option = execute(object(), 'workflow-show', workflow_id=identity)
                self.assertEqual(by_value, by_option)
                self.assertEqual(by_value['id'], identity)
                self.assertTrue(by_value['common']['topics'])
            with self.assertRaises(ReaderError):
                execute(object(), 'workflow-show', 'unknown')

    def test_additional_scene_and_late_topics_are_disclosed_only_on_request(self):
        selected = 'SELECTED_ARGUMENT_METHOD_SENTINEL'
        unselected = 'UNSELECTED_VISUAL_METHOD_SENTINEL'
        with patch.dict(workflows.RECIPES['argument'], {'method': [selected]}), \
             patch.dict(workflows.RECIPES['visual-guide'], {'method': [unselected]}):
            first = execute(object(), 'workflow-show', 'argument')
            extra = execute(object(), 'workflow-show', 'argument', include_common=False)
        self.assertEqual([topic['id'] for topic in first['common']['topics']],
                         ['task', 'material', 'delivery'])
        self.assertEqual(first['method'], [selected])
        self.assertNotIn(unselected, json.dumps(first, ensure_ascii=False))
        self.assertEqual(extra['method'], first['method'])
        self.assertNotIn('common', extra)
        self.assertEqual(extra['common_topics'], first['common_topics'])
        for identity in ('records', 'review'):
            guide = execute(object(), 'workflow-show', identity)
            self.assertEqual([topic['id'] for topic in guide['common']['topics']], [identity])
        with self.assertRaises(ReaderError):
            workflows.workflow_show('argument', include_common='false')

    def test_guide_values_are_independent_of_callers(self):
        original = workflows.workflow_show('learning')
        changed = workflows.workflow_show('learning')
        changed['method'].append('caller-only method')
        changed['routes'][0]['workflow_id'] = 'caller-only route'
        changed['common']['topics'][0]['rules'].clear()
        changed['output'][0] = 'caller-only output'
        self.assertEqual(workflows.workflow_show('learning'), original)

    def test_explicit_common_guide_keeps_its_body_when_shared_background_is_omitted(self):
        for identity, topic_ids in (
                ('common', list(reading_policy.DEFAULT_TOPICS)),
                ('records', ['records']), ('review', ['review'])):
            with self.subTest(identity=identity):
                full = execute(object(), 'workflow-show', identity)
                additional = execute(object(), 'workflow-show', identity, include_common=False)
                self.assertEqual(additional['common'], full['common'])
                self.assertEqual([topic['id'] for topic in additional['common']['topics']], topic_ids)
                self.assertTrue(all(topic['rules'] for topic in additional['common']['topics']))
        scene = execute(object(), 'workflow-show', 'argument', include_common=False)
        self.assertTrue(scene['method'])
        self.assertNotIn('common', scene)

    def test_cli_forwards_scene_and_common_disclosure_without_needing_a_task(self):
        arguments = parser().parse_args(['workflow-show', 'argument', '--no-common'])
        guide = from_namespace(object(), arguments)
        self.assertEqual(guide['id'], 'argument')
        self.assertNotIn('common', guide)
        arguments = parser().parse_args(['workflow-show', '--workflow-id', 'question'])
        self.assertEqual(from_namespace(object(), arguments)['id'], 'question')
        arguments = parser().parse_args(['run-start', 'task-id', '--workflow-id', 'visual-guide'])
        with patch('reading_tasks.api.execute', return_value={'status': 'fixture'}) as call:
            self.assertEqual(from_namespace(object(), arguments), {'status': 'fixture'})
        self.assertEqual(call.call_args.args[1:3], ('run-start', 'task-id'))
        self.assertEqual(call.call_args.kwargs['workflow_id'], 'visual-guide')

    def test_content_contract_keeps_v1_snapshot_and_filters_host_metadata(self):
        legacy = legacy_workflow()
        expected = {key: value for key, value in legacy.items()
                    if key not in ('steps', 'common_steps')}
        legacy['method'] = ['NEW_METHOD_MUST_NOT_UPGRADE_OLD_CARD']
        legacy['routes'] = [{'workflow_id': 'tool-evaluation'}]
        legacy['common'] = {'rules': ['HOST_COMMON_SENTINEL']}
        content = workflows.consumer_contract(legacy)
        self.assertEqual(content, expected)
        content['output'].append('caller change')
        self.assertEqual(legacy['output'], ['旧运行产物'])
        current = workflows.consumer_contract(workflows.workflow_show('argument'))
        self.assertTrue(current['method'])
        self.assertFalse({'steps', 'routes', 'common', 'common_topics', 'kind'} & set(current))

    def test_consumer_common_excludes_host_only_topics_and_actions(self):
        with patch.dict(reading_policy.COMMON_TOPICS['task'], {'host': ['HOST_ACTION_SENTINEL']}):
            host = reading_policy.common_contract(('task', 'records', 'review'), audience='host')
            consumer = reading_policy.common_contract(('task', 'records', 'review'), audience='consumer')
        self.assertEqual([topic['id'] for topic in host['topics']], ['task', 'records', 'review'])
        self.assertEqual([topic['id'] for topic in consumer['topics']], ['task'])
        self.assertIn('HOST_ACTION_SENTINEL', json.dumps(host))
        self.assertNotIn('HOST_ACTION_SENTINEL', json.dumps(consumer))


class WorkflowRunTests(unittest.TestCase):
    # Reuse fixture construction only; the original tests are not run twice.
    setUp = fixtures.TaskConsumeTests.setUp
    response = fixtures.TaskConsumeTests.response

    def _packet(self, state):
        return {
            'source': state['canonical'], 'index_id': self.index['index_id'],
            'ranges': [[0, 120]], 'segments': self.index['blocks'][0]['segments'],
            'frames': [], 'gaps': [],
        }

    def test_unknown_or_common_only_guide_is_rejected_before_claim(self):
        for identity in ('unknown', 'common', 'records', 'review'):
            with self.subTest(identity=identity), self.assertRaises(ReaderError):
                self.consumer.start(self.item['id'], workflow_id=identity)
        with self.consumer.store.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM task_runs').fetchone()[0], 0)
        self.assertNotIn('run_claimed', [
            event['kind'] for event in self.consumer.queue.history(item_id=self.item['id'])['events']])
        self.reader.job.assert_not_called()

    def test_replay_keeps_frozen_scene_and_common_after_definitions_change(self):
        started = self.consumer.start(self.item['id'], workflow_id='argument')
        run_id = started['run_id']
        state = self.consumer.load(run_id)
        frozen_scene = copy.deepcopy(state['workflow'])
        frozen_common = copy.deepcopy(state['common_contract'])
        self.assertEqual(started['workflow'], {
            'id': frozen_scene['id'], 'version': frozen_scene['version']})
        self.index['blocks'] = self.index['blocks'][:1]
        prompts = []

        def host(prompt, *args, **kwargs):
            prompts.append(prompt)
            return {**self.response(prompt, *args, **kwargs), 'task_satisfied': True}

        with patch.dict(workflows.RECIPES['argument'], {'method': ['CHANGED_SCENE_SENTINEL']}), \
             patch.dict(reading_policy.COMMON_TOPICS['task'], {'rules': ['CHANGED_COMMON_SENTINEL']}):
            self.assertEqual(self.consumer.start(self.item['id'])['run_id'], run_id)
            self.assertEqual(self.consumer.start(self.item['id'], workflow_id='argument')['run_id'], run_id)
            with self.assertRaises(ReaderError):
                self.consumer.start(self.item['id'], workflow_id='visual-guide')
            with patch('reading_tasks.consume.invoke', side_effect=host):
                result = self.consumer.execute(run_id)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(payload(prompts[0])['task_workflow'], workflows.consumer_contract(frozen_scene))
        self.assertEqual(payload(prompts[0])['common_contract'], frozen_common)
        self.assertNotIn('CHANGED_SCENE_SENTINEL', prompts[0])
        self.assertNotIn('CHANGED_COMMON_SENTINEL', prompts[0])
        self.assertEqual(self.consumer.load(run_id)['workflow'], frozen_scene)
        self.assertEqual(self.consumer.load(run_id)['common_contract'], frozen_common)
        self.assertEqual(self.consumer.queue.show(self.item['id'])['task_type'], self.item['task_type'])
        with self.consumer.store.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM task_runs').fetchone()[0], 1)

    def test_new_run_without_scene_also_freezes_common(self):
        run_id = self.consumer.start(self.item['id'])['run_id']
        state = self.consumer.load(run_id)
        frozen = copy.deepcopy(state['common_contract'])
        prompts = []

        def host(prompt, *args, **kwargs):
            prompts.append(prompt)
            return self.response(prompt, *args, **kwargs)

        with patch.dict(reading_policy.COMMON_TOPICS['material'], {'rules': ['CHANGED_AFTER_START']}):
            self.assertEqual(self.consumer.start(self.item['id'])['run_id'], run_id)
            with patch('reading_tasks.consume.invoke', side_effect=host):
                self.consumer._host(state, self._packet(state))
        self.assertEqual(payload(prompts[0])['common_contract'], frozen)
        self.assertNotIn('task_workflow', payload(prompts[0]))

    def test_legacy_run_without_scene_or_common_can_be_replayed_and_consumed(self):
        run_id = self.consumer.start(self.item['id'])['run_id']
        state = self.consumer.load(run_id)
        state.pop('workflow', None)
        state.pop('common_contract', None)
        self.consumer.save(state)
        self.assertEqual(self.consumer.start(self.item['id'])['run_id'], run_id)
        self.assertIsNone(self.consumer.status(run_id)['workflow'])
        self.index['blocks'] = self.index['blocks'][:1]
        payloads = []

        def host(prompt, *args, **kwargs):
            payloads.append(payload(prompt))
            return self.response(prompt, *args, **kwargs)

        with patch('reading_tasks.consume.invoke', side_effect=host):
            result = self.consumer.execute(run_id)
        self.assertEqual(result['status'], 'completed')
        self.assertIsNone(payloads[0].get('task_workflow'))
        self.assertIsNone(result['task']['latest_result']['coverage'].get('workflow'))

    def test_v1_frozen_scene_is_not_mapped_to_current_scene(self):
        run_id = self.consumer.start(self.item['id'])['run_id']
        state = self.consumer.load(run_id)
        legacy = legacy_workflow()
        state['workflow'] = copy.deepcopy(legacy)
        state.pop('common_contract', None)
        self.consumer.save(state)
        self.index['blocks'] = self.index['blocks'][:1]
        prompts = []

        def host(prompt, *args, **kwargs):
            prompts.append(prompt)
            return {**self.response(prompt, *args, **kwargs), 'task_satisfied': True}

        with patch.dict(workflows.RECIPES['tool-evaluation'], {'method': ['CURRENT_METHOD_SENTINEL']}):
            self.assertEqual(self.consumer.start(self.item['id'], workflow_id='trial')['run_id'], run_id)
            with patch('reading_tasks.consume.invoke', side_effect=host):
                self.consumer.execute(run_id)
        self.assertEqual(payload(prompts[0])['task_workflow'], workflows.consumer_contract(legacy))
        self.assertEqual(self.consumer.load(run_id)['workflow'], legacy)
        self.assertNotIn('CURRENT_METHOD_SENTINEL', prompts[0])
        self.assertNotIn('LEGACY_MAIN_HOST_STEP_SENTINEL', prompts[0])
        self.assertNotIn('LEGACY_MAIN_COMMON_STEP_SENTINEL', prompts[0])

    def test_selected_content_reaches_consumer_without_host_or_other_scene_rules(self):
        main_step = 'MAIN_HOST_TOOL_STEP_SENTINEL'
        common_step = 'MAIN_HOST_COMMON_STEP_SENTINEL'
        unselected = 'UNSELECTED_SCENE_SENTINEL'
        selected = 'SELECTED_SCENE_METHOD_SENTINEL'
        with patch.dict(workflows.RECIPES['argument'], {'steps': [main_step], 'method': [selected]}), \
             patch.dict(workflows.RECIPES['visual-guide'], {'method': [unselected]}), \
             patch.dict(reading_policy.COMMON_TOPICS['task'], {'host': [common_step]}), \
             patch.dict(reading_policy.COMMON_TOPICS['records'], {'rules': ['RECORDS_ONLY_SENTINEL']}), \
             patch.dict(reading_policy.COMMON_TOPICS['review'], {'rules': ['REVIEW_ONLY_SENTINEL']}):
            run_id = self.consumer.start(self.item['id'], workflow_id='argument')['run_id']
        state = self.consumer.load(run_id)
        self.index['blocks'] = self.index['blocks'][:1]
        prompts = []

        def host(prompt, *args, **kwargs):
            prompts.append(prompt)
            result = self.response(prompt, *args, **kwargs)
            result.update(task_satisfied=True, answer={
                'question': '本次具体问题', 'text': '来自已观察材料的直接答案。',
                'status': 'answered', 'limitations': '', 'basis': '给定原文。'})
            return result

        with patch('reading_tasks.consume.invoke', side_effect=host):
            result = self.consumer.execute(run_id)
        self.assertEqual(len(prompts), 1)
        shown = payload(prompts[0])
        self.assertEqual(shown['task_workflow'], workflows.consumer_contract(state['workflow']))
        self.assertEqual(shown['common_contract'], state['common_contract'])
        self.assertEqual(shown['task_workflow']['method'], [selected])
        self.assertFalse({'steps', 'routes', 'common', 'common_topics', 'kind'} & set(shown['task_workflow']))
        self.assertEqual([topic['id'] for topic in shown['common_contract']['topics']],
                         ['task', 'material', 'delivery'])
        for forbidden in (main_step, common_step, unselected, 'RECORDS_ONLY_SENTINEL', 'REVIEW_ONLY_SENTINEL'):
            self.assertNotIn(forbidden, prompts[0])
        self.assertEqual(result['task']['latest_result']['coverage']['workflow'], {
            'id': state['workflow']['id'], 'version': state['workflow']['version']})
        self.assertEqual(result['task']['latest_result']['answer']['status'], 'answered')
        self.assertEqual(result['task']['latest_result']['artifacts'], [])

    def test_packet_identity_binds_both_frozen_common_and_scene(self):
        run_id = self.consumer.start(self.item['id'], workflow_id='argument')['run_id']
        state = self.consumer.load(run_id)
        changed_scene = copy.deepcopy(state)
        changed_scene['workflow']['method'] = ['Different frozen method']
        changed_common = copy.deepcopy(state)
        changed_common['common_contract']['topics'][0]['rules'].append('Different frozen common rule')

        def host(*args, **kwargs):
            return {**self.response(*args, **kwargs), 'task_satisfied': True}

        with patch('reading_tasks.consume.invoke', side_effect=host):
            first, _ = self.consumer._host(state, self._packet(state))
            second, _ = self.consumer._host(changed_scene, self._packet(state))
            third, _ = self.consumer._host(changed_common, self._packet(state))
        self.assertEqual(len({first['packet_id'], second['packet_id'], third['packet_id']}), 3)

    def test_workflow_run_requires_explicit_sufficiency_before_completing(self):
        run_id = self.consumer.start(self.item['id'], workflow_id='tool-evaluation')['run_id']
        self.index['blocks'] = self.index['blocks'][:1]
        with patch('reading_tasks.consume.invoke', side_effect=self.response):
            with self.assertRaisesRegex(ReaderError, 'task_satisfied'):
                self.consumer.execute(run_id)
        self.assertEqual(self.consumer.queue.show(self.item['id'])['state'], 'pending')
        self.assertIsNone(self.consumer.load(run_id).get('result_id'))


if __name__ == '__main__':
    unittest.main()
