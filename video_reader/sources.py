"""Platform resolution and media acquisition. No LLM summarization in this layer."""
from __future__ import annotations

import http.cookiejar
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

from .common import ReaderError, digest, run, write_json, read_json
from .vendor.transcribe import normalize_segments, parse_vtt
from .bilibili_material import caption_kind as bilibili_caption_kind, captions as bilibili_captions

BV = re.compile(r"BV[a-zA-Z0-9]{10}")


def request_json(url, cookie_path=None):
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"}
    if cookie_path:
        jar = http.cookiejar.MozillaCookieJar(cookie_path)
        jar.load(ignore_discard=True, ignore_expires=False)
        req = Request(url, headers=headers)
        jar.add_cookie_header(req)
    else:
        req = Request(url, headers=headers)
    try:
        with urlopen(req, timeout=25) as response:
            return json.load(response)
    except Exception as exc:
        raise ReaderError(f"Platform request failed: {type(exc).__name__}") from None


def file_identity(path):
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise ReaderError(f"File not found: {path}")
    stat = path.stat()
    return {"path": str(path), "size": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def resolve(source, subtitle_path=None, *, shortlink_resolver=None):
    source = source.strip()
    bare = re.fullmatch(r"(BV[a-zA-Z0-9]{10})(?:\?p=(\d+))?", source)
    if bare:
        source = f"https://www.bilibili.com/video/{bare[1]}?p={bare[2] or 1}"
    if source.startswith(("bilibili.com/", "www.bilibili.com/", "b23.tv/", "youtu.be/", "youtube.com/", "www.youtube.com/")):
        source = "https://" + source
    parsed = urlparse(source)
    if parsed.scheme not in ("http", "https"):
        identity = file_identity(source)
        path = Path(identity["path"])
        sidecar = Path(subtitle_path).expanduser().resolve() if subtitle_path else next(
            (p for ext in (".vtt", ".srt", ".json") if (p := path.with_suffix(ext)).is_file()), None)
        if sidecar:
            identity["subtitles"] = file_identity(sidecar)
        return {"platform": "local", "canonical": str(path), "identity": identity,
                "subtitle_path": str(sidecar) if sidecar else None, "title": path.name}
    if not parsed.hostname or parsed.username or parsed.password:
        raise ReaderError("Expected an HTTP(S) video URL without embedded credentials")
    host = parsed.hostname.lower()
    if host == "b23.tv":
        if parsed.port not in (None, 443) or not re.fullmatch(r'/[A-Za-z0-9]+/?', parsed.path):
            raise ReaderError('Invalid Bilibili short link')
        canonical = 'https://b23.tv/' + parsed.path.strip('/')
        if shortlink_resolver is None:
            return {'platform': 'bilibili', 'canonical': canonical, 'shortlink': True,
                    'identity': {'canonical': canonical}}
        target = shortlink_resolver(canonical)
        if urlparse(target).hostname not in ("www.bilibili.com", "m.bilibili.com", "bilibili.com"):
            raise ReaderError("Bilibili short link did not resolve to bilibili.com")
        return resolve(target, subtitle_path)
    if host in ("www.bilibili.com", "m.bilibili.com", "bilibili.com"):
        match = BV.search(parsed.path)
        if not match:
            raise ReaderError("Expected a Bilibili BV video URL")
        try:
            page = int(parse_qs(parsed.query).get("p", ["1"])[0])
            if page < 1:
                raise ValueError()
        except ValueError:
            raise ReaderError("Bilibili p must be a positive integer") from None
        canonical = f"https://www.bilibili.com/video/{match[0]}?p={page}"
        result = {"platform": "bilibili", "canonical": canonical, "bvid": match[0], "page": page}
    elif host in ("youtu.be", "www.youtube.com", "youtube.com", "m.youtube.com", "music.youtube.com"):
        video_id = (parsed.path.strip("/") if host == "youtu.be" else
                    parsed.path.split("/")[2] if parsed.path.startswith(("/shorts/", "/live/")) else
                    parse_qs(parsed.query).get("v", [""])[0])
        if not re.fullmatch(r"[\w-]{11}", video_id):
            raise ReaderError("Expected a single YouTube video URL")
        result = {"platform": "youtube", "canonical": f"https://www.youtube.com/watch?v={video_id}", "video_id": video_id}
    else:
        result = {"platform": "generic", "canonical": source}
    result["identity"] = {"canonical": result["canonical"]}
    if subtitle_path:
        result["subtitle_path"] = str(Path(subtitle_path).expanduser().resolve())
        result["identity"]["subtitles"] = file_identity(subtitle_path)
    return result


def choose_caption(info, language="auto"):
    """Prefer requested/source language; never override it with another dubbed original."""
    target = language if language != "auto" else info.get("language")
    youtube = str(info.get("extractor_key", "")).lower().startswith("youtube")
    def matches(key):
        base = key.removesuffix("-orig")
        return target and (base == target or base.split("-")[0] == str(target).split("-")[0])
    available = []
    for kind, tracks in (("manual", info.get("subtitles")), ("automatic", info.get("automatic_captions"))):
        for key, entries in (tracks or {}).items():
            if key != "live_chat" and entries:
                available.append((kind, key))
    if target:
        matched = [a for a in available if matches(a[1])]
        if language != "auto" and not matched:
            return None
        if matched:
            available = matched
    if not available:
        return None
    kind, key = min(available, key=lambda a: (
        a[0] != "manual", not (youtube and a[1].endswith("-orig")),
        a[1].removesuffix("-orig") != target, not a[1].startswith("en"), a[1]))
    return {"kind": kind, "key": key, "language": key.removesuffix("-orig"),
            "provenance": "source-language match" if matches(key) else "language unverified"}


def ytdlp_base(profile, directory):
    prefix = str(directory.resolve()).replace("%", "%%")
    args = [sys.executable, "-I", "-m", "yt_dlp", "--ignore-config", "--no-playlist", "--no-simulate",
            "--js-runtimes", "node",
            "--socket-timeout", "25", "--retries", "2", "--extractor-retries", "1",
            "-o", f"{prefix}/media.%(ext)s", "--no-cookies-from-browser"]
    if profile.get('_network_budget'):
        spec = directory / 'acquisition-budget.json'
        write_json(spec, profile['_network_budget'])
        args = [sys.executable, '-I', str(Path(__file__).with_name('downloader_worker.py')), str(spec), *args[4:]]
    if profile.get("cookies_file"):
        args += ["--cookies", profile["cookies_file"]]
    else:
        args += ["--no-cookies"]
    return args


class AcquisitionError(ReaderError):
    def __init__(self, message, *, code='SOURCE_METADATA_FAILED', details=None):
        super().__init__(message)
        self.code, self.details = code, details or {}


def network_protection(error, profile, since=None):
    """Restore typed protection after a downloader process returns bounded stderr."""
    from .acquisition_budget import Budget, cooldown_details
    direct = cooldown_details(error)
    if direct:
        return {'code': 'platform_request_cooldown', 'details': direct}
    spec = profile.get('_network_budget')
    if not spec:
        return None
    budget = Budget(spec)
    blocked = budget.blocked()
    if blocked:
        return blocked
    if 'platform_request_cooldown' in str(error):
        previous = budget.blocked_attempt(since) if since is not None else None
        if previous:
            return previous
        # A legacy worker only reports the code. Use currently active shared
        # protection; an arbitrary external error cannot fabricate a deadline.
        waits = budget.status()['protection']['active_cooldowns']
        if waits:
            return {'code': 'platform_request_cooldown', 'details': max(waits, key=lambda wait: wait['retry_at'])}
    return None


def network_run(command, profile, *, timeout):
    import time
    started = time.time()
    try:
        return run(command, timeout=timeout)
    except ReaderError as error:
        protection = network_protection(error, profile, started)
        if protection and protection['code'] == 'platform_request_cooldown':
            raise AcquisitionError(str(error), details={'stage': 'downloading_media',
                'network_guard': protection['details']}) from error
        raise


def metadata_info(command, profile):
    from .jobs import report
    import time
    attempts = []
    for attempt in range(2):
        report('extracting_source_metadata' if not attempt else 'retrying_source_metadata',
               progress={'attempt': attempt+1, 'max_attempts': 2})
        began = time.monotonic()
        wall_began = time.time()
        try:
            value = json.loads(run(command, timeout=150))
            attempts.append({'attempt': attempt+1, 'status': 'success', 'seconds': round(time.monotonic()-began, 3)})
            return value, {'retry_count': attempt, 'attempts': attempts}
        except ReaderError as error:
            message = str(error)
            transient = ('Unable to download webpage' in message and any(value in message.lower()
                for value in ('timed out', 'timeout', 'remote end closed', 'connection reset', 'connection aborted',
                              'incompleteread')))
            restricted = any(value in message.lower() for value in ('platform_paused', 'budget_exhausted', 'platform_request_cooldown',
                'http error 401', 'http error 403', 'http error 412', 'http error 429', 'rate limit', 'login required'))
            attempts.append({'attempt': attempt+1, 'status': 'failed', 'seconds': round(time.monotonic()-began, 3),
                             'type': type(error).__name__, 'message': message, 'transient_webpage_error': transient})
            blocked, network_guard = None, None
            protection = network_protection(error, profile, wall_began)
            if protection:
                blocked = protection['code']
                network_guard = protection['details']
            if not attempt and transient and not restricted and not blocked:
                continue
            raise AcquisitionError(message, details={'stage': 'source_metadata', 'attempts': attempts,
                'retry_count': attempt, 'recovery_blocked_by': blocked, 'transient_webpage_error': transient,
                **({'network_guard': network_guard} if network_guard else {})}) from error


def acquire(source, directory, profile, *, media_only=False, existing=None):
    directory.mkdir(parents=True, exist_ok=True)
    warnings = []
    def platform_json(url, cookie_path=None, *, fresh=False):
        platform = profile.get('_platform')
        return platform.request(url, ttl=0 if fresh else platform.config['preview']['material_ttl_seconds']) if platform else request_json(url, cookie_path)
    if source["platform"] == "local":
        return {"media_path": source["canonical"], "title": source["title"],
                "subtitle_path": source.get("subtitle_path"), "caption_track": None, "warnings": []}
    bili = {}
    if source["platform"] == "bilibili":
        data = platform_json("https://api.bilibili.com/x/web-interface/view?" + urlencode({"bvid": source["bvid"]}), profile.get("cookies_file"))
        if data.get("code") != 0:
            raise ReaderError(f"Bilibili metadata returned code {data.get('code')}")
        video = data["data"]
        pages = video.get("pages") or []
        index = source["page"] - 1
        if index >= len(pages):
            raise ReaderError(f"Bilibili p={source['page']} is outside 1..{len(pages)}")
        part = pages[index]
        bili = {"cid": part["cid"], "part_title": part.get("part"), "part_count": len(pages), "title": video["title"]}
        owner = video.get('owner') or {}
        bili.update(uploader=owner.get('name'), uploader_id=str(owner['mid']) if owner.get('mid') else None,
                    uploader_url=f"https://space.bilibili.com/{owner['mid']}" if owner.get('mid') else None)
    base = ytdlp_base(profile, directory)
    info, acquisition_diagnostics = metadata_info([*base, "--skip-download", "--dump-single-json", "--", source["canonical"]], profile)
    if info.get("_type") in ("playlist", "multi_video") or "entries" in info:
        raise ReaderError("Expected one video; choose a Bilibili part or a single video URL")
    expected_ids = {str(bili.get("cid")), f"{source.get('bvid')}_p{source.get('page')}"}
    if source.get("page") == 1:
        expected_ids.add(source.get("bvid"))
    if bili and str(info.get("id")) not in expected_ids:
        # Current yt-dlp uses BVID_pN; some versions use the selected CID.
        raise ReaderError("Bilibili part mismatch between platform metadata and yt-dlp; refusing wrong media")
    if bili and acquisition_diagnostics['retry_count']:
        current = platform_json("https://api.bilibili.com/x/web-interface/view?" + urlencode({"bvid": source['bvid']}),
                                profile.get('cookies_file'), fresh=True)
        current_parts = (current.get('data') or {}).get('pages') or []
        if current.get('code') != 0 or index >= len(current_parts) or current_parts[index].get('cid') != bili['cid']:
            raise AcquisitionError('Bilibili selected part changed or could not be revalidated during metadata recovery; reopen the source',
                                   code='SOURCE_PART_CHANGED', details={'stage': 'part_identity_recheck'})
        acquisition_diagnostics['part_identity_rechecked'] = True
    # Signed download URLs are only in this private cache, never returned to the host agent.
    info_path = directory / "download.info.json"
    from .jobs import report
    if existing:
        if bili and bili['cid'] != existing['platform_metadata']['cid']:
            raise ReaderError('Bilibili part changed since media acquisition; refusing mismatched captions')
        media = Path(existing['media_path'])
        write_json(info_path, info)
    else:
        write_json(info_path, info)
        record = directory / "download-path.jsonl"
        record.unlink(missing_ok=True)
        height = profile.get("height", 720)
        if bili and height is None:
            format_selector = 'bv*+ba/b'
        else:
            height = int(height)
            format_selector = f'bv*[height<={height}]+ba/b[height<={height}]/b'
        # Bilibili CDN nodes can reject missing or open-ended Range headers.
        media_options = ['--http-chunk-size', '2M'] if bili else []
        report('downloading_media')
        network_run([*base, *media_options, "--load-info-json", str(info_path), "-f", format_selector,
             "--merge-output-format", "mp4", "--no-write-subs", "--no-write-auto-subs", "--no-write-info-json",
             "--print-to-file", "after_move:%(filepath)j", str(record).replace("%", "%%")], profile, timeout=1800)
        lines = record.read_text(encoding="utf-8").splitlines()
        if len(lines) != 1:
            raise ReaderError("Downloader did not return exactly one media file")
        media = Path(json.loads(lines[0])).resolve()
        if not media.is_relative_to(directory.resolve()) or not media.is_file() or media.stat().st_size == 0:
            raise ReaderError("Downloader returned an invalid media file")
    if media_only and not source.get("subtitle_path"):
        return {"media_path": str(media), "subtitle_path": None, "caption_track": None,
                "title": bili.get("title") or info.get("title"), "platform_metadata": bili,
                "warnings": warnings, "subtitle_status": "deferred",
                "acquisition_diagnostics": acquisition_diagnostics}
    subtitle = source.get("subtitle_path")
    track = None
    subtitle_status = "unknown"
    report('fetching_captions')
    if not subtitle and bili:
        try:
            caption = bilibili_captions(lambda url: platform_json(url, profile.get('cookies_file')),
                                        source['bvid'], bili['cid'], profile.get('subtitle_language', 'auto'), strict=True)
            if caption['status'] == 'login_required' or caption.get('requires_login'):
                subtitle_status = "login_required"
                warnings.append("BILIBILI_LOGIN_REQUIRED: subtitles require login; call bilibili_login(action=start), then reopen after scanning")
            elif caption.get('code') not in (None, 0):
                warnings.append(f"Bilibili subtitle API returned code {caption['code']}")
            if caption['status'] == 'ready':
                subtitle = str(directory / "bilibili-captions.json")
                write_json(subtitle, {'segments': caption['segments']})
                track = caption['track']
                subtitle_status = "ready"
        except (ReaderError, KeyError, ValueError) as exc:
            from .acquisition_budget import cooldown_details
            if cooldown_details(exc):
                raise
            warnings.append(f"Bilibili subtitles unavailable: {type(exc).__name__}")
    if not subtitle:
        track = choose_caption(info, profile.get("subtitle_language", "auto"))
        if track:
            try:
                network_run([*base, "--load-info-json", str(info_path), "--skip-download", "--no-write-info-json",
                     "--write-subs" if track["kind"] == "manual" else "--write-auto-subs",
                     "--sub-langs", "-all,^" + re.escape(track["key"]) + "$", "--sub-format", "vtt/best", "--convert-subs", "vtt"], profile, timeout=150)
                path = directory / f"media.{track['key']}.vtt"
                if not path.is_file():
                    raise ReaderError("Selected caption file was not produced")
                subtitle = str(path)
            except ReaderError as exc:
                from .acquisition_budget import cooldown_details
                if cooldown_details(exc):
                    raise
                warnings.append(str(exc))
                track = None
    return {"media_path": str(media), "subtitle_path": subtitle, "caption_track": track,
            "title": bili.get("title") or info.get("title"), "platform_metadata": bili,
            "warnings": warnings, "subtitle_status": "ready" if subtitle else subtitle_status,
            'acquisition_diagnostics': acquisition_diagnostics}


def load_subtitles(path):
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return list(normalize_segments(data))
    if path.suffix.lower() in (".vtt", ".srt"):
        return parse_vtt(str(path))
    raise ReaderError("Subtitles must be VTT, SRT, or JSON with segments/start/end/text")
