---
name: video-read
description: Discover, shortlist and read videos as a general reusable component. Use for video topics, URLs, Bilibili BV IDs, comments, thread replies, danmaku or local videos. Returns timestamped images, speech and audience discussion; personal feed, memory and delivery belong to Scroll Agent.
---

# Video reading

Use Video Reader MCP tools when connected. Otherwise use the prototype's `run.ps1` CLI. The prototype root is the parent directory of this `skill` directory.

## Load the applicable guide

Use `video_tasks(action="workflow-show", item_id=ID)` for the current task guide. CLI: `tasks.ps1 workflow-show ID`. If reading this source directly, `workflow-list` exposes the common guides and scene IDs; ordinary reading can start with `common`.

The entry and short index below are generated from the shared core. They contain routing only; load the guide and operational reference needed for the task.

<!-- GENERATED_WORKFLOW_ENTRY -->

## Operational references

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
