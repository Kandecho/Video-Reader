# 视频资料库和媒体工具

同一个助手可以只做一步。已有结果直接保存，临时取材不用入库。资料库命令只访问本机，打开远端来源才需要平台访问。下面的 `video-reader` 是安装后的命令，Windows 源码安装也可以换成 `./run.ps1`。

## 只保存，也能跨宿主接续

例如，原生视频助手已经读完本地录像。让它将观察写入库中，保留作者和原片时间。另一宿主使用同一个配置即可查回。

```sh
video-reader library save --source lesson.mp4 --author "editor" --kind observation --start 3.25 --end 4.5 --text "旁白停顿后，示意图才出现。"
video-reader library search --query 示意图
video-reader library show --video-id lib_…
video-reader library read --entry-id entry_…
```

MCP 调用 `video_library`，参数名把 CLI 连字符换成下划线。首次保存只需要来源和内容。以下是外部文字输入的示例，时间由提交者提供。

```json
{"action":"save","source":"lesson.mp4","author":"editor","kind":"observation","start":3.25,"end":4.5,"text":"旁白停顿后，示意图才出现。"}
```

跨进程请使用绝对路径。整篇 Markdown 可用 CLI 的 `--text-file report.md` 作为 UTF-8 正文保存，最大 200 万字符。也可用 `--artifact` 重复关联最多 20 个已有文件，MCP 用 `artifacts` 数组。附件只登记路径和 SHA-256，读回时检查是否变更或缺失。移动前请保留原件。正文的分页偏移按字符计，每页最多 8,000 字符。

| 操作 | 用途与返回 |
|---|---|
| `register` | 只登记 `source` 和可选 `title`，返回 `video_id`。支持 BV、B 站链接及分 P、YouTube、普通 HTTP(S) 链接和存在的本地文件。可用 `video_id` 和 `title` 改标题。短链在离线登记时保持独立。请使用稳定公开链接，避免登记临时签名参数。 |
| `save` | 指定 `source`、已有 `video_id` 或 `session_id` 之一。可用 `related` 关联其他来源或资料库 ID，CLI 重复 `--related`。多片共用一个成果，具体时间记录只绑定单片。建议写明 `author` 和 `kind`，如作者、模型名以及译稿、观察或调查。 |
| `search` | 无查询时列出在库视频。带 `query` 时查标题、来源、当前正文、作者、类型和附件名，忽略大小写和标点。用 `example.entry_id` 读命中的成果，只有标题或来源命中可用 `latest_entry_id` 读最新成果。未存成果时该值为空。 |
| `show` | 按 `video_id` 列出当前成果和当前账号可用的本地媒体会话，支持 `query` 过滤成果。 |
| `read` | 按 `entry_id` 取正文、来源、附件及前后版本。用 `save(previous=原条目 ID)` 提交完整替代稿，须保持同一组视频。旧稿可按 ID 回查，冲突时读最新稿再决定。相同内容和出处重复保存复用同一 ID。 |
| `locate` | 通过 `query` 在已登记视频的本地默认语音轨上查找字幕和已有校对，给出会话、段 ID、原片时间与修订。只读已取得的文字，逐片扫描，不新做转写。缺失、无权限或没有可读语音的来源计入跳过数。 |
| `archive` / `restore` | 按 `video_id` 收起或恢复，未删除原片、缓存和成果。归档后用 `search(archived=true)` 查找。关联到其他在库视频的成果仍可从那里访问。 |
| `export` | 指定 `video_id` 和新的 `destination` JSON 路径。保留全部版本、关联来源和文件引用，不复制媒体或附件。快照可能含私人路径和正文，分享前检查。 |

列表按 `next_offset` 继续，其他参数不变。写入或归档后重新查询。旧任务的结果仍在 [任务历史](tasks.md)，用 `video_tasks(action="queue-search")` 查找，不自动搬移或重复登记。

## 在原片上留下依据

用 `video_open` 取得 `session_id`。保存观察时同时传该 ID 和 `video_read` 返回的 `frame_id`（画面对象的 `id`），或默认语音轨上的 `segment_id`。Reader 从材料回填时间，拒绝同时手填时间。B 站和 YouTube 记录提供原片秒级定位链接，子秒时间保留在数据中。用 `video_frame` 或 `video_transcript` 可以回看原材料。

```sh
video-reader library locate --query 示意图
video-reader library save --session-id v_… --segment-id … --author editor --text "作者对这一步的解释"
video-reader library export --video-id lib_… --destination lesson.json
```

读回时 `evidence_state` 检查媒体身份、画面哈希或语音修订。变更或无法访问时保留旧记录。记录可证明引用的材料存在过，观察归属和语义判断仍由作者负责。外部提交的时间点会标明未经核实。保存观察不会修改字幕，正式校对继续使用 `video_review`。

## 只取所需的媒体

| 当前宿主 | 推荐操作 |
|---|---|
| 纯文字 | `video_open(text_only=true)` 返回已有字幕或语音页，不附图、不启动新 ASR。缺少语音时可显式 `video_transcript`，或查已有观察。 |
| 图文 | 常规 `video_open`、`video_read` 按需取帧，`video_frame` 看局部。静态样本不能证明连续动作。 |
| 能接收声音 | `video_media(mode="audio", inline_audio=true)` 返回 WAV 音频块。若仅有文字或路径，不能声称听到。原声片段、`video_sound` 电平测量和 `video_relisten` 重新转写分开使用。 |
| 能读取本地视频 | `video_open(media_only=true)` 获取原片路径、编码、时长和会话，不启动初读。宿主可直接选用原生视频工具。需要时再取兼容副本或局部片段。 |

```sh
video-reader open lesson.mp4 --media-only --wait 10
video-reader media v_… original
video-reader media v_… audio --range 2 4 --range 9 12
video-reader media v_… clip --range 00:10 00:18
video-reader open lesson.mp4 --text-only
```

`video_media` 传 `session_id`、`mode` 和可选 `ranges`，如 `[{"start":2,"end":4},{"start":9,"end":12}]`。按原片时间提供 1–16 个区间，省略区间表示全片。`original` 仅返回路径。`clip` 用 FFmpeg 输出 H.264 MP4，有音轨时转为 AAC。`audio` 提取首条音轨为 24 kHz 单声道 WAV，内联总时长上限 60 秒。精细声学测量应使用原件。相同转换复用校验通过的文件。用片段的 `source_start` 加上片内时间定位原片，压缩和帧边界有误差，逐帧核对回到原件。

`open` 和 `media` 可能返回运行中的 `job_id`。用 `video_job(action="result", job_id=…)` 或 `video-reader job result j_… --wait 10` 继续，等待单次上限 30 秒。`media_only` 与 `text_only` 互斥，均不附弹幕。只取原片后要补平台字幕，使用同一来源再次普通打开或指定 `text_only`。媒体沿用相同会话，远端会复核元数据。

### 把片段交给原生工具

在 Antigravity 等可直接读文件的宿主里，把路径、实际时长和原片区间一起交给模型。例如从原片第 2 至 4 秒截出 WAV，告诉它“这段音频长 2 秒，请按从 0 开始的片内时间报告变化”。片内第 1 秒约为原片第 3 秒。若返回的片内时间超过 2 秒，先复核，避免把越界数字当作引用。若模型已使用原片时间，无须再次加偏移。保存到原片时用原来源或原会话 ID。

可以先将另一工具的观察保存，再用 `video-reader library show --video-id lib_…` 比较不同作者的记录。时间或内容互相冲突时保留出处并核看原片。

## 媒体与授权

本地路径要求宿主能访问同一文件系统。取得原片后，助手应主动查找可用的文件读取、视频和声音工具，按问题选择输入。研究一段动作时优先查看对应片段，核对字样时可直接放大静帧。取样可能漏掉短暂动作，字幕和转写也可能出错。工具返回路径只说明材料可用。

Reader 默认在本机保存和处理资料。当前助手可在来源、用户和宿主权限允许的范围内上传阅读所需的材料。已有授权无需 Reader 再次确认，宿主的审批和数据政策仍适用。Reader 自身的额外云服务须显式启用，失败不自动切换。阅读授权不涵盖登录凭据、无关私信或对外投递。

若只允许上传片段，先在本机裁切，再将片段交给宿主。即使只查询几秒，向某些工具提供原片路径也会上传整片。若要求“所有内容仅限本机”，原片、帧、声音、转写等都不得送入远端模型。可使用符合限制的本地处理工具，将结果留在本机，缺少本机理解能力时说明尚未观察的范围。

## 数据位置

`video-reader doctor` 返回资料库位置。默认在配置目录下的 `data/library/videos.sqlite3`，可设置 `library_dir`。本地文件按路径、大小和修改时间区分版本，重新登记替换后的文件会得到新 ID。资料库正文独立于媒体缓存和登录，切换账号不会隐藏已主动保存的内容。需要隔离的用户应使用不同的运行目录。备份时停止写入并保留资料库、外部附件和需要继续回看的原材料。
