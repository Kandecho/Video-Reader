![Video Reader · Every agent can be a Video Reader.](docs/video-reader.svg)

<p align="center">
  <a href="docs/getting-started.md"><strong>上手</strong></a> ·
  <a href="https://github.com/Kandecho/Video-Reader/releases/tag/v0.11.1">下载</a> ·
  <a href="docs/library.md">资料库</a> ·
  <a href="#for-agents">Agents</a> ·
  <a href="docs/README.md">文档</a>
</p>

# Video Reader

**让不同的 AI 助手接着看同一份视频。** 把来源、时间点、画面和笔记保存在本地，下次换一个模型，仍能找到当时的依据。

*Every agent can be a Video Reader.* A local video library for agents that see, hear, or work with text. Bring your own model and keep your sources.

支持 **Bilibili · YouTube · 本地文件**，可通过 MCP 接入助手，也可单独使用命令行。普通本地操作无需模型 API Key。

## 看一次，接着用

> **你**　这段配乐是从哪一个动作开始的？把依据记下来。
>
> 能看视频、听原声的助手可以直接核对。只有链接时，Reader 可以取回原片。保存时带上来源、分 P、时间和观察者。
>
> **过几天，换一个助手**　调出上次的笔记，给我看音乐响起前一秒的画面。
>
> 新助手可以查回记录，只补看那一秒。原片需要仍然可用。文字助手也能引用已有观察，并说明是谁看过的。

| 你想做什么 | 可以从这里开始 |
| --- | --- |
| 已经看完，只想留下结论 | [直接保存笔记或登记链接](docs/library.md)，不用重新处理视频 |
| 只有 BV 号或链接 | [取得原片或一小段声音](docs/library.md)，交给能接收它的助手 |
| 想核对某张图、某句话 | [按时间回看](docs/content-index.md)，有需要再转写、放大或校对 |
| 想管理待办或往期成果 | [任务与历史](docs/tasks.md) 和 [Scroll 个人工作流](docs/scroll-reference.md) 可选用 |

## 试一下本地资料库

在源码目录用 Python 3.12 安装。下面的示例只保存和查找一条手写记录，不会访问视频平台。

```sh
python -m pip install ".[mcp]"
video-reader library save --source "BV1Eb411u7Fw?p=2" --author editor --start 12 --text "第二部分需要回看"
video-reader library search --query 回看
```

要让助手读取视频，请看 [Windows 快速安装与接入](docs/getting-started.md) 或 [Python 安装与配置](docs/installation.md#用-python-启动核心)。媒体处理需要 FFmpeg 和 ffprobe，YouTube 还需 Node.js。平台权限、登录状态和来源可用性会影响获取。

## 换个助手，怎样接着看？

**Reader 让你找回上次的笔记，回到原片的同一时刻。** 它可以按需提供原片、片段、原声或截图。助手能直接看什么、听什么，取决于模型和接入方式。

- **核对配乐或动作**　把相关片段交给能接收声音或视频的助手。已有附件够用时可以直接看、直接听。遇到 AV1 解码问题，可用[媒体工具](docs/library.md#只取所需的媒体)生成 H.264 副本。
- **整理字幕和画面**　[独立任务与后台队列](docs/tasks.md#独立执行宿主)使用文字和采样图片。你可以沿着笔记里的时间点回看原片，核对截图或字幕里看不出的细节。

使用 DSH 的读者可查看[图片与音频接入实测](docs/dsh.md#当前主分支的实际体验)。

**资料库和常规处理默认在本机。** 你使用的助手可能按宿主权限和数据政策，将阅读所需的原片、片段或文字传给模型服务。若有材料不能上传，请说明范围。Reader 的额外云服务需单独启用，本地处理失败时不会自动切换。详见[媒体与授权](docs/library.md#媒体与授权)。

## For agents

Answer directly when the available evidence suffices. Discover and prefer the host’s own media tools, including after Reader obtains a file. Choose per task before extracting frames or transcribing. Use necessary host uploads within source, user and host permissions without extra Reader confirmation. Keep local-only originals and derivatives on device. Claim only what you observed. Sampling can miss brief actions and transcripts can contain errors.

| Need | Smallest useful call |
| --- | --- |
| Reuse or save work | `video_library` → `search`, `read`, `save` with source, author and times |
| Missing original | `video_open(media_only=true)` → reuse the returned path or session |
| One moment | `video_media` for an interval or sound · `video_read` for stills |
| Text | Existing captions or `video_open(text_only=true)` · transcribe only if needed |

[Reading skill](skill/SKILL.md) · [Tool reference](docs/reader-reference.md) · [Contributing](CONTRIBUTING.md)

---

[稳定版 0.11.1 说明](RELEASE_NOTES.md) · 主分支含尚未打包的更新 · [MIT](LICENSE) · [第三方许可](THIRD_PARTY_NOTICES.md)
