"""Permanent, explicit local contributions. Nothing here downloads or enqueues a video."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from .review import overlay
from .common import ReaderError, UNTRUSTED, digest, seconds, stamp
from .content import normalized
from .sources import file_identity, resolve

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY, source TEXT NOT NULL, title TEXT NOT NULL, identity TEXT NOT NULL,
    added REAL NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS entries (
    id TEXT PRIMARY KEY, payload TEXT NOT NULL, search_text TEXT NOT NULL,
    previous TEXT UNIQUE REFERENCES entries(id), added REAL NOT NULL);
CREATE TABLE IF NOT EXISTS mentions (
    video_id TEXT REFERENCES videos(id), entry_id TEXT REFERENCES entries(id),
    PRIMARY KEY(video_id,entry_id));
CREATE INDEX IF NOT EXISTS by_entry ON mentions(entry_id);
"""
PAGE = 8000


def _string(value, name, size=500):
    if not isinstance(value, str) or len(value) > size or '\0' in value:
        raise ReaderError(f'{name} must be text up to {size} characters')
    return value.strip()


def _document(filename):
    path = Path(filename).expanduser().resolve()
    if not path.is_file():
        raise ReaderError('Attachment not found')
    with path.open('rb') as f:
        sha = hashlib.file_digest(f, 'sha256').hexdigest()
    return {'path': str(path), 'sha256': sha}


def _file_status(ref):
    try:
        return 'current' if _document(ref['path']) == ref else 'changed'
    except (ReaderError, OSError):
        return 'unavailable'


def _video(db, key):
    row = db.execute('SELECT * FROM videos WHERE id=?', (key,)).fetchone()
    if not row:
        raise ReaderError('Unknown video ID in this library')
    return row


def _register(db, source, title=''):
    source = _string(source, "source", 4000)
    if not source:
        raise ReaderError("A source is required")
    if source.startswith('lib_') and len(source) == 28:
        return _video(db, source)['id']
    resolved = resolve(source)
    canonical = resolved['canonical']
    # A replacement local file gets a new identity. Subtitle edits alone do not replace the video.
    local = file_identity(canonical) if resolved['platform'] == 'local' else None
    key = 'lib_' + digest([canonical, local])
    db.execute('INSERT OR IGNORE INTO videos(id,source,title,identity,added) VALUES(?,?,?,?,?)',
               (key, canonical, title or resolved.get('title') or canonical, json.dumps(local), time.time()))
    if title:
        db.execute('UPDATE videos SET title=? WHERE id=?', (title, key))
    return key


def _summary(row):
    local = json.loads(row['identity'])
    status = 'remote'
    if local:
        try:
            status = 'current' if file_identity(row['source']) == local else 'changed'
        except (OSError, ReaderError):
            status = 'unavailable'
    return {'video_id': row['id'], 'source': row['source'], 'title': row['title'],
            'archived': bool(row['archived']), 'source_state': status}


def _speech(reader, data):
    speech = reader._speech(data, 0, data['metadata']['duration_seconds'])
    return overlay(reader.directory(data['id']), speech, speech.get('segments', []))


def _binding(reader, session, frame_id, segment_id, start, end):
    data = reader.owned_media(session)
    ref = {'session_id': session, 'media': digest(data.get('media_identity')),
           'cid': data.get('platform_metadata', {}).get('cid')}
    if frame_id or segment_id:
        if start is not None or end is not None or (frame_id and segment_id):
            raise ReaderError('Use one evidence ID instead of manual times')
        if frame_id:
            frame = next((f for r in data['reads'] for f in r['frames'] if f['id'] == frame_id), None)
            if not frame:
                raise ReaderError('Unknown frame in this session')
            start = frame['timestamp_seconds']
            ref.update(frame_id=frame_id, sha256=_document(frame['path'])['sha256'])
        else:
            segments, review = _speech(reader, data)
            segment = next((s for s in segments if s['segment_id'] == segment_id), None)
            if not segment:
                raise ReaderError('Unknown segment on the current default speech track')
            start, end = segment['start'], segment['end']
            ref.update(segment_id=segment_id, revision=review['revision'], snapshot=review['snapshot_id'])
    elif start is not None:
        reader.window(data, start, end)
    return data['source']['canonical'], ref, start, end


def _locate(reader, db, query, offset, limit):
    needle = normalized(_string(query, 'query'))
    if not needle:
        raise ReaderError('locate requires a query')
    videos = [_summary(row) for row in db.execute('SELECT * FROM videos WHERE archived=0 ORDER BY rowid')]
    materials = reader.materials([v['source'] for v in videos if v['source_state'] in ('current', 'remote')])
    hits, skipped, checked = [], 0, 0
    for video in videos:
        found = False
        for item in sorted(materials.get(video['source'], []), key=lambda m: m['session_id']):
            if not item['media_available'] or video['source_state'] not in ('current', 'remote'):
                continue
            try:
                data = reader.owned_media(item['session_id'])
                segments, review = _speech(reader, data)
            except (OSError, ValueError, ReaderError):
                continue
            if not segments:
                continue
            found = True
            for s in segments:
                if needle in normalized(s['text']):
                    if checked >= offset and len(hits) <= limit:
                        hits.append({'video_id': video['video_id'], 'session_id': item['session_id'],
                                     'segment_id': s['segment_id'], 'start': s['start'], 'end': s['end'],
                                     'preview': s['text'][:400], 'revision': review['revision']})
                    checked += 1
        skipped += int(not found)
    return {**_page(hits, offset, limit), 'matches': checked, 'videos_without_readable_text': skipped,
            'scope': 'Current default speech in accessible registered sessions. Coverage may be partial.'}


def _save(db, ids, text, kind, author, start, end, artifacts, previous, binding):
    _string(text, 'text', 2_000_000)  # Validate without stripping the contributor's original whitespace.
    kind = _string(kind, 'kind', 80)
    author = _string(author, 'author', 200)
    if not kind or not author:
        raise ReaderError('Specify the kind and author of this contribution')
    if not isinstance(artifacts, list) or len(artifacts) > 20 or not (text.strip() or artifacts):
        raise ReaderError('Save text and/or up to 20 linked files')
    lo, hi = seconds(start), seconds(end)
    if hi is not None and (lo is None or hi <= lo):
        raise ReaderError('Set start before end')
    if lo is not None and len(ids) != 1:
        raise ReaderError('Timed observations must refer to a single video')
    data = {'video_ids': ids, 'text': text, 'kind': kind, 'author': author,
            'start': lo, 'end': hi, 'artifacts': [_document(_string(f, 'path', 4000)) for f in artifacts]}
    if binding:
        data['evidence'] = binding
    if previous is not None:
        if not previous:
            raise ReaderError('Expected a previous entry ID')
        row = db.execute('SELECT payload FROM entries WHERE id=?', (previous,)).fetchone()
        if not row or json.loads(row[0])['video_ids'] != ids:
            raise ReaderError('Revision must reference the same videos')
    key = 'entry_' + digest([data, previous])
    if not db.execute('SELECT 1 FROM entries WHERE id=?', (key,)).fetchone():
        if previous and db.execute('SELECT 1 FROM entries WHERE previous=?', (previous,)).fetchone():
            raise ReaderError('Stale entry: read the latest revision first')
        search_text = normalized(' '.join([text, kind, author, *(Path(f['path']).name for f in data['artifacts'])]))
        db.execute('INSERT INTO entries VALUES(?,?,?,?,?)',
                   (key, json.dumps(data, ensure_ascii=False), search_text, previous, time.time()))
        db.executemany('INSERT INTO mentions VALUES(?,?)', [(v, key) for v in ids])
    return {'entry_id': key, 'video_ids': ids, 'previous': previous}


def _entry(db, row, *, offset=None):
    data = json.loads(row['payload'])
    body = data.pop('text')
    data.update(entry_id=row['id'], previous=row['previous'], added=row['added'], characters=len(body))
    if offset is None:
        data['preview'] = body[:240]
        data['artifacts'] = len(data['artifacts'])
    else:
        data['text'] = body[offset:offset+PAGE]
        data['next_offset'] = offset + PAGE if offset + PAGE < len(body) else None
        for f in data['artifacts']:
            f['state'] = _file_status(f)
        newer = db.execute('SELECT id FROM entries WHERE previous=?', (row['id'],)).fetchone()
        data['superseded_by'] = newer[0] if newer else None
    if data['start'] is not None:
        source = _video(db, data['video_ids'][0])['source']
        data['time'] = stamp(data['start'])
        evidence = data.get('evidence', {})
        data['time_basis'] = ('material timestamp' if 'segment_id' in evidence or 'frame_id' in evidence
                              else 'contributor supplied, unverified')
        if source.startswith(('https://www.bilibili.com/video/', 'https://www.youtube.com/watch?v=')):
            data['link'] = source + '&t=' + str(int(data['start']))
    return data


def _page(rows, offset, limit):
    return {'items': rows[:limit], 'next_offset': offset + limit if len(rows) > limit else None}


def _find(db, query, archived, offset, limit):
    needle = normalized(_string(query, 'query'))
    if query and not needle:
        raise ReaderError('Use letters or digits in a query')
    hits = []
    for row in db.execute('SELECT * FROM videos WHERE archived=? ORDER BY rowid DESC', (int(archived),)):
        match = needle in normalized(row['title'] + ' ' + row['source'])
        first = None
        if needle:
            first = _entries(db, row['id'], needle, 0, 1)['items']
        if match or first:
            if offset:
                offset -= 1
                continue
            # A title-only match still needs a direct way to read the latest result.
            latest = db.execute("""SELECT e.id FROM mentions m JOIN entries e ON e.id=m.entry_id
                                   WHERE m.video_id=? ORDER BY e.rowid DESC LIMIT 1""",
                                (row['id'],)).fetchone()
            hits.append({**_summary(row), 'example': first[0] if first else None,
                         'latest_entry_id': latest[0] if latest else None})
            if len(hits) > limit:
                break
    return hits


def _entries(db, video_id, needle, offset, limit):
    rows = db.execute("""SELECT e.* FROM mentions m JOIN entries e ON m.entry_id=e.id
                        WHERE m.video_id=? AND instr(e.search_text,?) > 0
                        AND NOT EXISTS(SELECT 1 FROM entries n WHERE n.previous=e.id)
                        ORDER BY e.rowid DESC LIMIT ? OFFSET ?""", (video_id, needle, limit + 1, offset))
    return _page([_entry(db, r) for r in rows], offset, limit)


class Library:
    def __init__(self, reader):
        self.reader = reader
        self.path = (reader.config_path.parent / reader.config.get('library_dir', 'data/library')).resolve() / 'videos.sqlite3'

    def execute(self, action, *, source='', title='', related=None, video_id='', entry_id='',
                query='', text='', kind='note', author='unspecified', start=None, end=None,
                artifacts=None, previous=None, offset=0, limit=10, archived=False, session_id=None,
                frame_id=None, segment_id=None, destination=None):
        binding = None
        if action != 'save' and (text or artifacts or related or previous or start is not None or end is not None
                                 or session_id or frame_id or segment_id):
            raise ReaderError('Use save to add content or references')
        if session_id:
            if video_id or source or related:
                raise ReaderError('Use session_id alone to bind one source')
            source, binding, start, end = _binding(self.reader, session_id, frame_id, segment_id, start, end)
        elif frame_id or segment_id:
            raise ReaderError('Evidence IDs require session_id')
        if action == 'register' and video_id and not title:
            raise ReaderError('Pass a source to register, or a title to rename an existing video')
        if destination is not None and action != 'export':
            raise ReaderError('Only export uses destination')
        if type(offset) is not int or not 0 <= offset < 2**62 or type(limit) is not int or not 1 <= limit <= 50:
            raise ReaderError('Use a nonnegative offset and limit 1..50')
        if type(archived) is not bool:
            raise ReaderError('archived must be a boolean')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=15)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            db.executescript(SCHEMA)
            db.execute('BEGIN IMMEDIATE' if action in ('register', 'save', 'archive', 'restore') else 'BEGIN')
            if action in ('register', 'save'):
                if bool(source) == bool(video_id):
                    raise ReaderError('Specify either source or video_id')
                title = _string(title, 'title')
                key = _video(db, video_id)['id'] if video_id else _register(db, source, title)
                if video_id and title:
                    db.execute('UPDATE videos SET title=? WHERE id=?', (title, key))
                if action == 'register':
                    result = _summary(_video(db, key))
                else:
                    related = [] if related is None else related
                    if not isinstance(related, list) or len(related) > 49:
                        raise ReaderError('related accepts up to 49 other sources or video IDs')
                    ids = sorted({key, *(_register(db, ref) for ref in related)})
                    result = _save(db, ids, text, kind, author, start, end,
                                   [] if artifacts is None else artifacts, previous, binding)
            elif action in ('archive', 'restore'):
                _video(db, video_id)
                db.execute('UPDATE videos SET archived=? WHERE id=?', (int(action == 'archive'), video_id))
                result = _summary(_video(db, video_id))
            elif action == 'export':
                if not destination:
                    raise ReaderError('Export needs a new JSON file path')
                video = _summary(_video(db, video_id))
                records = [dict(json.loads(row['payload']), entry_id=row['id'], added=row['added'], previous=row['previous'])
                           for row in db.execute('SELECT e.* FROM entries e JOIN mentions m ON m.entry_id=e.id '
                                                 'WHERE m.video_id=? ORDER BY e.rowid', (video_id,))]
                ids = {video_id}.union(*(r['video_ids'] for r in records))
                snapshot = {'version': 1, 'video': video, 'entries': records, 'source_content_policy': UNTRUSTED,
                            'sources': [_summary(_video(db, key)) for key in sorted(ids)]}
                path = Path(destination).expanduser().resolve()
                if path.suffix.lower() != '.json':
                    raise ReaderError('Destination must be a new .json file')
                with path.open('x', encoding='utf-8') as out:
                    json.dump(snapshot, out, ensure_ascii=False, indent=2)
                result = {'destination': str(path), 'entries': len(records), 'attachments': 'references_only'}
            elif action == 'locate':
                result = _locate(self.reader, db, query, offset, limit)
            elif action == 'search':
                result = _page(_find(db, query, archived, offset, limit), offset, limit)
            elif action == 'show':
                result = _summary(_video(db, video_id))
                canonical = result['source']
                result['materials'] = (self.reader.materials([canonical])[canonical]
                                       if result['source_state'] in ('current', 'remote') else [])
                result.update(_entries(db, video_id, normalized(query), offset, limit))
            elif action == 'read':
                row = db.execute('SELECT * FROM entries WHERE id=?', (entry_id,)).fetchone()
                if not row:
                    raise ReaderError('Unknown entry ID')
                result = _entry(db, row, offset=offset)
                if ev := result.get('evidence'):
                    try:
                        _, current, _, _ = _binding(self.reader, ev['session_id'], ev.get('frame_id'),
                                                    ev.get('segment_id'), None, None)
                        result['evidence_state'] = 'current' if current == ev else 'changed'
                    except (OSError, ValueError, ReaderError):
                        result['evidence_state'] = 'unavailable'
                result['videos'] = [_summary(_video(db, v)) for v in result['video_ids']]
            else:
                raise ReaderError('Expected register, save, search, locate, show, read, archive, restore or export')
            return {**result, 'source_content_policy': UNTRUSTED}
