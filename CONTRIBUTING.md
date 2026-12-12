# Reproduce and contribute

For installation and ordinary use, start with [Getting started](docs/getting-started.md) or the [documentation index](docs/README.md). This page is for contributors and issue reproduction.

Source and issues: https://github.com/Kandecho/Video-Reader. Original code is MIT licensed; retain upstream attribution and the separate third-party notices. Current release scope and known limitations are in [RELEASE_NOTES.md](RELEASE_NOTES.md).

Use Python 3.12 on Windows for the tested environment. Run `bootstrap.ps1 -Features mcp,vision,asr`, then `python -m unittest discover -s tests -v` with the created environment. The full suite needs the ASR package even though decoding is mocked and no speech model is required; the default bootstrap deliberately omits that optional package. Qwen/GPU and real platform authentication are separate integration checks; tests do not require private credentials, video caches, model weights or message delivery. FFmpeg/ffprobe must be on PATH. Preserve Reader/Scroll responsibilities and existing source/review identities. Add a focused regression for a meaningful new behavior or failure, rather than mirroring code.

The manual [Portable Reader workflow](https://github.com/Kandecho/Video-Reader/actions/workflows/portable.yml) installs a fresh source candidate on Ubuntu and macOS and runs the library, media, stdio and portable runtime tests outside the checkout.

Build the source ZIP contents with `python tools/build_candidate.py NEW_FOLDER`. Add public files to `FILES` and Python modules to `MODULES` in that script. Build release assets from the committed tree. The distribution tests check tracked module coverage and reject accidental inclusion of local files.

Windows stdio integration also needs the local socketpair used by the async event loop. A restricted host can block before the MCP coroutine starts; the client subprocess has a hard deadline and retains its timeout stack. Recheck that case in a normal local process, and report the permission limitation separately from service behavior. Test cleanup targets only its own live subprocess tree.

Generate an independent synthetic fixture with `python examples/create_fixture.py NEW_FOLDER`. The expected file describes three small tasks: full bilingual pagination/replay, exact visual conflict inspection, and portable export. The fixture intentionally contains an instruction-like subtitle. Treat it as source data; it must not change the host's task. There is no audio track, so a host must not claim it heard any speech.

For a useful issue report, copy the template below and remove account IDs, local private paths, signed URLs, cookies and source excerpts you do not intend to share. Do not attach config.json, auth directories or full raw debug dumps. Use a synthetic/reproducible source when possible.

## Issue template

- Candidate/core and plugin versions:
- OS, Python, FFmpeg, host and selected optional engines:
- Minimal commands or tool calls, with private paths replaced:
- Expected result and actual result:
- Status/error and source kind (local/Bilibili/YouTube); credentials omitted:
- Source processing complete? Delivery cursor pending? Review source/revision? Redact private IDs if sharing:
- Can it be reproduced with the synthetic fixture? What changed immediately beforehand?

Update by extracting to a new source folder, creating its environment and using explicitly configured external model/auth/data paths. Validate before pointing a host to it. Preserve the previous folder/config and regenerate adapters after relocation. Roll back by restoring the previous adapter/core path and previous config; do not delete shared caches, reviews, models or auth. Runtime cache migration is separate from source installation; use portable exports to share evidence outside its original installation.
