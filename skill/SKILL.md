---
name: video-read
description: Use when you need missing source media, precise frames, original audio, captions, video search, comments, danmaku or a local video library. Read available images, audio and video directly with your own abilities first.
---

# Video reading

## Start with what you can see and hear

Use the original attachment, accessible file or existing answer directly when sufficient. Choose the smallest useful input. A screenshot can answer a layout question. Listen to the relevant passage for music or tone. Use moving footage for motion. Check permission before handing a file to a tool that may upload it. Use only modalities the host actually delivers.

- Missing a source such as a Bilibili BV or YouTube URL? Get the original with `video_open(media_only=true)`. Reuse its session. Use `video_media` for an interval, audio, or an incompatible codec. Convert only when necessary.
- Need a still? Use `video_read(timestamps=...)` and inspect the image. Need original sound? Use `video_media(mode="audio", inline_audio=true)` in an audio-capable host, up to 60 seconds per call. A path or missing audio block cannot establish silence.
- Need words? Use existing captions or `video_open(text_only=true)`. Request transcription, OCR or measurements only for a specific gap or requested output.
- Saving or retrieving work? Use `video_library` directly. Preserve the author, source, part and times. For an existing task, check its request and prior results before processing.

Give native tools the clip duration and original interval. Check returned times against the actual duration. For clip-relative times add `source_start` once. Recheck out-of-bounds estimates before citing or saving them.

## Optional guidance

Use `video_tasks(action="workflow-show", item_id=ID)` for a method when needed. CLI: `tasks.ps1 workflow-show ID`. For additional methods use `include_common=false`. Load `records` for task-store changes and `review` for semantic corrections. Personal workflows belong to Scroll Agent.

<!-- GENERATED_WORKFLOW_ENTRY -->

## Operational references

For Reader operations use MCP when connected. For CLI access use `video-reader` or the installation's `run.ps1`. The source root is the parent directory of this `skill` directory.

References below live under the shared core, not the plugin/cache directory. Read the matching section when its operation is needed; tool descriptions provide the current signatures.

| Operation | Tools or entry | Reference relative to shared core |
|---|---|---|
| Find videos or select candidates | `video_search`, `video_discover`, `video_preview` | `docs/reader-reference.md` → 搜索、热门与轻预览 |
| List a creator's works or inspect denser previews | `video_uploader_videos`, `video_preview_batch` | `docs/material-reference.md` → UP 主原生作品分页／独立预览与密度选择 |
| Locate existing text, images and earlier results | `video_content`, `video_tasks` | `docs/content-index.md` |
| Open, read, continue or export source material | `video_open`, `video_read`, `video_transcript`, `video_continue`, `video_frame`, `video_export` | `docs/reader-reference.md` → MCP／阅读流程说明 |
| Continue a running operation | `video_job` | `docs/reader-reference.md` → 共享运行任务 |
| Select speech tracks, inspect OCR or relisten | `video_transcript`, `video_read`, `video_relisten` | `docs/reader-reference.md` → 完整语音与基础校验／返读来源一致与按需 OCR／可选 Qwen |
| Prepare or commit semantic corrections | `workflow-show review`, `video_review` | `docs/reader-reference.md` → 忠实校对与按需披露 |
| Read comments, thread replies or danmaku | `video_comments`, `video_danmaku` | `docs/material-reference.md` → 评论、楼中楼与弹幕 |
| Use task records, isolated runs or visual observations | `video_tasks` | `docs/tasks.md` → 入口／单条宿主消费／局部视觉短会话 |
| Check Bilibili login or supplied YouTube cookies | `bilibili_login`, `video_youtube_status` | `docs/reader-reference.md` → 平台配置与云端选项 |

The generated human view of the shared rules is `docs/workflow-contract.md`. Its maintained source is `video_reader/reading_policy.py`; scenario methods are maintained in `reading_tasks/workflows.py`.
