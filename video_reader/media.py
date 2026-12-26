"""Local native-host handoff. Derivatives never replace source media or prove observation."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from filelock import FileLock

from .common import ReaderError, UNTRUSTED, digest, read_json, run, write_json
from .jobs import report
from .reading_policy import MEDIA_HANDOFF
from .sources import file_identity


def original(data):
    meta = data['metadata']
    return {'session_id': data['id'], 'source': data['source']['canonical'], 'title': data['title'],
            'path': data['media_path'], 'metadata': meta, 'mode': 'original',
            'subtitle_status': data.get('subtitle_status'), 'warnings': data.get('warnings', []),
            'compatibility': 'host_dependent' if meta.get('codec') != 'h264' else 'h264_check_host',
            'source_content_policy': UNTRUSTED, 'observed': False, 'next_action': MEDIA_HANDOFF}


def _hash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def _convert(directory, data, mode, start, end):
    audio = mode == 'audio'
    key = digest([data['media_identity'], mode, start, end, 1])
    path = directory / (key + ('.wav' if audio else '.mp4'))
    manifest = path.with_suffix('.json')
    with FileLock(str(path) + '.lock', timeout=600):
        if path.is_file() and manifest.is_file():
            saved = read_json(manifest)
            if _hash(path) == saved['sha256']:
                return {**saved, 'reused': True}
        fd, name = tempfile.mkstemp(dir=directory, suffix=path.suffix)
        os.close(fd)
        try:
            command = ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', str(start),
                       '-i', data['media_path'], '-t', str(end - start), '-map_metadata', '-1', '-map_chapters', '-1']
            if audio:
                command += ['-map', '0:a:0', '-vn', '-ac', '1', '-ar', '24000', '-c:a', 'pcm_s16le']
            else:
                command += ['-map', '0:v:0', '-map', '0:a:0?', '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2',
                            '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'veryfast',
                            '-crf', '18', '-c:a', 'aac', '-movflags', '+faststart']
            run([*command, name], timeout=1800)
            probe = json.loads(run(['ffprobe', '-v', 'error', '-show_entries',
                                    'format=duration:stream=codec_type,codec_name,start_time', '-of', 'json', name]))
            streams = probe.get('streams', [])
            expected = 'audio' if audio else 'video'
            duration = float(probe.get('format', {}).get('duration', 0))
            if duration <= 0 or not any(s['codec_type'] == expected for s in streams):
                raise ReaderError('No usable samples in this interval. Try a wider interval.')
            if file_identity(data['media_path']) != data['media_identity']:
                raise ReaderError('Source changed during media processing')
            info = {'path': str(path), 'source_start': start, 'source_end': end, 'duration': duration,
                    'streams': streams, 'sha256': _hash(Path(name)), 'bytes': Path(name).stat().st_size}
            os.replace(name, path)
            write_json(manifest, info)
            return {**info, 'reused': False}
        finally:
            Path(name).unlink(missing_ok=True)


def prepare(reader, session, mode, ranges, inline_audio):
    data = reader.owned_media(session)
    source = data['source']['canonical']
    if type(inline_audio) is not bool or (inline_audio and mode != 'audio'):
        raise ReaderError('inline_audio is available only for audio')
    if mode == 'original' and ranges is None:
        return original(data)
    if mode not in ('clip', 'audio'):
        raise ReaderError('Use original without ranges, clip for H.264 MP4, or audio for WAV')
    if not data['metadata'].get('has_audio' if mode == 'audio' else 'has_video'):
        raise ReaderError('Requested stream is missing')
    if ranges is None:
        ranges = [{'start': 0}]
    if not isinstance(ranges, list) or not 1 <= len(ranges) <= 16:
        raise ReaderError('Provide 1 to 16 intervals')
    windows = []
    for pair in ranges:
        if not isinstance(pair, dict) or set(pair) - {'start', 'end'} or pair.get('start') is None:
            raise ReaderError('Each interval needs start and optional end')
        windows.append(reader.window(data, pair['start'], pair.get('end')))
    if inline_audio and sum(end-start for start, end in windows) > 60:
        raise ReaderError('Inline audio is limited to 60 seconds total. Shorten ranges or request files.')
    directory = reader.directory(session) / 'media'
    directory.mkdir(exist_ok=True)
    if not data.get('media_identity'):
        data['media_identity'] = file_identity(data['media_path'])
    clips = []
    for i, (start, end) in enumerate(windows):
        report('preparing_media', progress={'index': i, 'total': len(windows)})
        clips.append(_convert(directory, data, mode, start, end))
    return {'session_id': session, 'source': source, 'mode': mode, 'clips': clips,
            'inline_audio': inline_audio, 'observed': False, 'source_content_policy': UNTRUSTED,
            'timing': 'Each clip starts at 0 and lasts duration seconds. Reject offsets outside that clip. '
                      'Approximate original time = source_start + clip offset. Do not add the offset twice. '
                      'Use original media for exact timing near stream boundaries.'}
