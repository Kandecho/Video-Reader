"""End-to-end library and media use with synthetic sources, no account or hosted model."""
import asyncio
import base64
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

from video_reader.common import ReaderError, read_json, run, write_json
from video_reader.reader import Reader

BV = 'BV1Eb411u7Fw'


class LibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='reader 库 ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.config = self.root / 'config.json'
        self.reader = Reader(self.config)
        self.library = self.reader.library

    def test_save_without_read_then_reopen_by_another_host(self):
        with patch.object(self.reader, 'open', side_effect=AssertionError), \
             patch('video_reader.sources.acquire', side_effect=AssertionError):
            first = self.library('register', source=BV, title='P1')
            args = dict(source=BV + '?p=2', title='测试', text='  TONE 变化\n', author='native',
                        kind='observation', start='1:03.75', end=65)
            result = self.library('save', **args)
            self.assertEqual(self.library('save', **args), result)
        self.assertFalse((self.root / 'data/tasks').exists())
        self.assertFalse(list(self.reader.cache.iterdir()))
        self.assertNotIn(first['video_id'], result['video_ids'])
        other = Reader(self.config)
        title = other.library('search', query='测试')['items'][0]
        self.assertIsNone(title['example'])
        self.assertEqual(title['latest_entry_id'], result['entry_id'])
        self.assertIsNone(other.library('search', query='P1')['items'][0]['latest_entry_id'])
        hit = other.library('search', query='Tone-变化')['items'][0]
        self.assertEqual(hit['example']['link'], 'https://www.bilibili.com/video/BV1Eb411u7Fw?p=2&t=63')
        self.assertEqual(hit['example']['author'], 'native')
        self.assertEqual(other.library('read', entry_id=hit['example']['entry_id'])['text'], args['text'])
        self.assertEqual(len(other.library('show', video_id=hit['video_id'])['items']), 1)

    def test_multi_source_revision_paging_and_export(self):
        file = self.root / '示例.md'
        file.write_text('one')
        args = dict(source=BV, related=['https://youtu.be/jNQXAC9IVRw'], artifacts=[str(file)])
        saved = self.library('save', text='first', **args)
        entry = saved['entry_id']
        self.assertEqual(len(saved['video_ids']), 2)
        second = self.library('save', text='中🙂' * 4300, previous=entry, **args)['entry_id']
        with self.assertRaisesRegex(ReaderError, 'Stale'):
            self.library('save', text='conflict', previous=entry, **args)
        self.assertEqual(self.library('search', query='first')['items'], [])
        file.write_text('two')
        old = self.library('read', entry_id=entry)
        self.assertEqual(old['artifacts'][0]['state'], 'changed')
        self.assertEqual(old['superseded_by'], second)
        file.unlink()
        page = self.library('read', entry_id=second)
        self.assertEqual(page['artifacts'][0]['state'], 'unavailable')
        self.assertEqual(page['text'] + self.library('read', entry_id=second, offset=page['next_offset'])['text'],
                         '中🙂' * 4300)
        vid = saved['video_ids'][0]
        out = self.root / 'result.json'
        self.library('export', video_id=vid, destination=str(out))
        self.assertEqual(len(read_json(out)['entries']), 2)
        with self.assertRaises(FileExistsError):
            self.library('export', video_id=vid, destination=str(out))
        self.library('archive', video_id=vid)
        self.assertEqual(self.library('search', archived=True)['items'][0]['video_id'], vid)
        self.assertEqual(len(self.library('search')['items']), 1)
        self.library('restore', video_id=vid)
        self.assertEqual(self.library('search', limit=1)['next_offset'], 1)
        self.assertIsNone(self.library('search', limit=1, offset=1)['next_offset'])

    def test_invalid_operations_leave_no_bookmarks(self):
        for args in [dict(artifacts=['missing']), dict(start=-1), dict(start='nan'),
                     dict(end=2), dict(start=2, end=2), dict(related=[BV+'?p=3'], start=1),
                     dict(frame_id='none'), dict(previous='missing')]:
            with self.assertRaises(ReaderError):
                self.library('save', source=BV, text='a', **args)
        self.assertEqual(self.library('search')['items'], [])

    def test_changed_local_source_does_not_rebind(self):
        path = self.root / 'video.mp4'
        path.write_bytes(b'old')
        first = self.library('register', source=str(path))
        path.write_bytes(b'other')
        second = self.library('register', source=str(path))
        self.assertNotEqual(first['video_id'], second['video_id'])
        self.assertEqual(self.library('show', video_id=first['video_id'])['source_state'], 'changed')
        path.unlink()
        self.assertEqual(self.library('show', video_id=second['video_id'])['source_state'], 'unavailable')


class MediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix='Reader 媒体 ')
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        cls.video = cls.root / 'tones.mp4'
        run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=blue:s=320x180:d=4',
             '-f', 'lavfi', '-i', 'sine=frequency=440:duration=4', '-c:v', 'libx264', '-c:a', 'aac', str(cls.video)])
        cls.video.with_suffix('.vtt').write_text('WEBVTT\n\n00:01.000 --> 00:03.000\n蓝色 Blue\n', encoding='utf-8')

    def setUp(self):
        self.config = self.root / self._testMethodName / 'config.json'
        write_json(self.config, {'vision': {'enabled': False}})
        self.reader = Reader(self.config)

    def test_acquire_then_text_then_images_same_session(self):
        from video_reader.reading_policy import MEDIA_HANDOFF
        with patch.object(self.reader, 'read', side_effect=AssertionError):
            original = self.reader.open(str(self.video), media_only=True)
            sid = original['session_id']
            self.assertFalse(original['observed'])
            self.assertEqual(original['next_action'], MEDIA_HANDOFF)
            self.assertEqual(self.reader.media(sid, mode='original')['next_action'], MEDIA_HANDOFF)
            self.assertFalse(self.reader.load(sid)['reads'])
            self.assertFalse(self.reader.load(sid)['speech'])
            text = self.reader.open(str(self.video), text_only=True)
            self.assertEqual(text['session_id'], sid)
            self.assertEqual(text['processing']['chunks_processed_this_call'], 0)
            self.assertFalse(self.reader.load(sid)['reads'])
        segment = text['segments'][0]
        lib = self.reader.library
        saved = lib('save', session_id=sid, segment_id=segment['segment_id'], text='in caption')
        self.assertEqual(lib('locate', query='蓝色')['items'][0]['segment_id'], segment['segment_id'])
        item = lib('read', entry_id=saved['entry_id'])
        self.assertEqual((item['start'], item['end'], item['evidence_state']), (1, 3, 'current'))
        frame = self.reader.read(sid, timestamps=[2])['visual']['frames'][0]
        ref = lib('save', session_id=sid, frame_id=frame['id'], text='blue')
        observed = lib('read', entry_id=ref['entry_id'])
        self.assertEqual(observed['start'], frame['timestamp_seconds'])
        Path(frame['path']).write_bytes(b'changed')
        self.assertEqual(lib('read', entry_id=ref['entry_id'])['evidence_state'], 'changed')
        with self.assertRaises(ReaderError):
            lib('save', session_id=sid, frame_id=frame['id'], start=3, text='wrong timestamp')
        with self.assertRaises(ReaderError):
            lib('save', session_id=sid, frame_id='fake', text='wrong frame')

    def test_deferred_online_captions_reuse_download_and_check_part(self):
        from video_reader.sources import acquire, resolve
        source = resolve(BV + '?p=2')
        folder = self.config.parent / 'download'
        pages = [{'cid': 1}, {'cid': 2}]
        def download(*args, **kwargs):
            local = folder / 'part.mp4'
            local.write_bytes(self.video.read_bytes())
            (folder / 'download-path.jsonl').write_text(json.dumps(str(local)), encoding='utf-8')
        with patch('video_reader.sources.request_json', return_value={'code':0, 'data':{'title':'t','pages':pages}}), \
             patch('video_reader.sources.metadata_info', return_value=({'id':BV+'_p2'}, {'retry_count':0})), \
             patch('video_reader.sources.network_run', side_effect=download) as fetch, \
             patch('video_reader.sources.bilibili_captions', return_value={'status':'missing'}) as captions:
            original = acquire(source, folder, {}, media_only=True)
            self.assertFalse(captions.called)
            self.assertEqual(original['subtitle_status'], 'deferred')
            acquire(source, folder, {}, existing=original)
            self.assertEqual(captions.call_count, 1)
            pages[1]['cid'] = 3
            with self.assertRaisesRegex(ReaderError, 'part changed'):
                acquire(source, folder, {}, existing=original)
            self.assertEqual(fetch.call_count, 1)

    def test_cached_clips_integrity_and_scope(self):
        sid = self.reader.open(str(self.video), media_only=True)['session_id']
        ranges = [{'start': 0, 'end': 1}, {'start': 2, 'end': 3.5}]
        clips = self.reader.media(sid, 'clip', ranges)['clips']
        self.assertEqual([c['source_start'] for c in clips], [0, 2])
        self.assertAlmostEqual(clips[1]['duration'], 1.5, delta=.05)
        self.assertEqual({s['codec_name'] for s in clips[0]['streams']}, {'h264', 'aac'})
        Path(clips[0]['path']).write_bytes(b'broken')
        again = self.reader.media(sid, 'clip', ranges)['clips']
        self.assertEqual([c['reused'] for c in again], [False, True])
        with self.assertRaises(ReaderError):
            self.reader.media(sid, 'audio', [{'start': 3, 'end': 6}])
        with self.assertRaises(ReaderError):
            self.reader.media(sid, 'audio', [{'start': 0}] * 16, inline_audio=True)
        with self.assertRaises(ReaderError):
            self.reader.media(sid, 'clip', inline_audio=True)
        with patch('video_reader.catalog.account_scope', return_value='different'):
            with self.assertRaises(ReaderError):
                self.reader.media(sid, 'original')

    def test_stdio_native_media_and_cli_exchange(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        def cli(*args):
            return json.loads(subprocess.check_output([sys.executable, '-I', '-m', 'video_reader.cli',
                              '--config', str(self.config), *args], cwd=self.root, timeout=30).decode())

        async def exercise():
            server = StdioServerParameters(command=sys.executable, args=['-I', '-m', 'video_reader.mcp_server'],
                                          cwd=str(self.root), env={'VIDEO_READER_CONFIG': str(self.config)})
            async with stdio_client(server) as streams, ClientSession(*streams) as client:
                await client.initialize()
                result = await client.call_tool('video_library', {'action':'save', 'source':str(self.video),
                                                'author':'host-a', 'text':'换宿主查回', 'start':1})
                self.assertFalse(result.isError, result.content)
                entry = json.loads(result.content[0].text)['entry_id']
                self.assertEqual(cli('library','read','--entry-id',entry)['text'], '换宿主查回')
                source = cli('open', str(self.video), '--media-only', '--wait', '20')
                self.assertEqual(source['path'], str(self.video))
                response = await client.call_tool('video_media', {'session_id':source['session_id'], 'mode':'audio',
                    'ranges':[{'start':0.25,'end':0.75}, {'start':2,'end':3}], 'inline_audio':True, 'wait_seconds':0})
                self.assertFalse(response.isError, response.content)
                value = json.loads(response.content[0].text)
                if 'job_id' in value:
                    response = await client.call_tool('video_job', {'action':'result', 'job_id':value['job_id'],
                                                                    'wait_seconds':20})
                audio = [block for block in response.content if block.type == 'audio']
                self.assertEqual(len(audio), 2, str(response.content)[:400])
                labels = [b.text for b in response.content if b.type == 'text' and b.text.startswith('Audio clip')]
                self.assertEqual(len(labels), 2)
                self.assertIn('0–0.5s from source 0.25–0.75s', labels[0])
                self.assertIn('0–1.0s from source 2.0–3.0s', labels[1])
                with wave.open(io.BytesIO(base64.b64decode(audio[0].data))) as wav:
                    self.assertEqual(wav.getframerate(), 24000)
                    self.assertEqual(wav.getnframes(), 12000)
                opened = await client.call_tool('video_open', {'source':str(self.video), 'text_only':True,
                                                               'wait_seconds':20})
                self.assertFalse(opened.isError, opened.content)
                self.assertEqual({b.type for b in opened.content}, {'text'})
                self.assertIn('蓝色', opened.content[0].text)
                frames = await client.call_tool('video_read', {'session_id':source['session_id'],
                                                'timestamps':['2'], 'wait_seconds':20})
                self.assertTrue(any(b.type == 'image' for b in frames.content), str(frames.content)[:400])
        asyncio.run(asyncio.wait_for(exercise(), timeout=55))
