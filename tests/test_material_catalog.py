from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from video_reader import catalog
from video_reader.common import write_json


class MaterialCatalogTests(unittest.TestCase):
    def test_reuses_unchanged_metadata_and_detects_external_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            media = root / 'source.mp4'
            media.touch()
            source = 'https://www.bilibili.com/video/BV1E1421t7m2?p=1'
            other_part = source[:-1] + '2'
            session = 'v_' + 'a' * 24
            manifest = root / session / 'manifest.json'
            record = {'id': session, 'source': {'canonical': source}, 'media_path': str(media),
                      'authentication': {'account_marker': 'account-a'}}
            write_json(manifest, record)
            write_json(root / ('v_' + 'b' * 24) / 'manifest.json', {'source': {'canonical': other_part}})
            scopes = {source: 'account-a'}

            with patch.object(catalog, 'read_json', wraps=catalog.read_json) as reads:
                first = catalog.lookup(root, [source], scopes=scopes)[source]
                self.assertEqual(first[0]['session_id'], session)
                self.assertTrue(first[0]['media_available'])
                self.assertEqual(reads.call_count, 2)

                media.unlink()
                self.assertFalse(catalog.lookup(root, [source], scopes=scopes)[source][0]['media_available'])
                self.assertEqual(reads.call_count, 2)

                write_json(manifest, {**record, 'authentication': {'account_marker': 'account-b'}})
                self.assertEqual(catalog.lookup(root, [source], scopes=scopes)[source], [])
                other_scopes = {source: 'account-b'}
                self.assertEqual(catalog.lookup(root, [source], scopes=other_scopes)[source][0]['session_id'], session)
                self.assertEqual(reads.call_count, 3)

                manifest.unlink()
                self.assertEqual(catalog.lookup(root, [source], scopes=other_scopes)[source], [])
