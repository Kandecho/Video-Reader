# Video Reader

**GPT-6.3 Astra uses `video_read`.**

**But every agent can be a *Video Reader*.**

A local-first video library and toolkit for AI agents. Save results from any host, find them again, or request only the media you need.

把视频、时间点和成果留在本地，换个助手也能继续用。能直接读视频的助手可以只取原片，图文助手可以补看源帧，纯文字助手可以查字幕和已有观察。已经读完了？直接保存结果，不用重新处理。

**[下载 0.11.0](https://github.com/Kandecho/Video-Reader/releases/tag/v0.11.0) · [首次使用](docs/getting-started.md) · [资料库与工具](docs/library.md) · [完整文档](docs/README.md)**

## 从任意一步开始

| 需求 | MCP 入口 |
|---|---|
| 留下一个链接，或把别处写好的成果存进来 | `video_library` 的 `register`、`save` |
| 换个模型找回正文、时间点和关联原片 | `search`、`show`、`read`，查已缓存字幕用 `locate` |
| 交给宿主原生视频工具 | `video_open(media_only=true)` 取本地路径，`video_media` 取兼容 MP4 或 WAV |
| 只读字幕 | `video_open(text_only=true)`，需要时再转写 |
| 核实画面和原话 | `video_read`、`video_frame`、`video_transcript`，支持声音的宿主可按区间取原声 |

支持 Bilibili、YouTube 和本地文件。普通使用不需要 API Key、自动化任务或云端分析服务。可以只用 Python CLI，也可通过 MCP 接入已有助手。原生视频理解由宿主提供。

## 快速试用

在解压后的源码目录使用 Python 3.12，Windows 也可按[安装指南](docs/installation.md)一键生成薄插件。以下示例只操作本地资料库，不需要平台登录或下载视频。

```sh
python -m pip install ".[mcp]"
video-reader library save --source "BV1Eb411u7Fw?p=2" --author editor --text "第二部分需要回看" --start 12
video-reader library search --query 回看
```

处理媒体需准备 FFmpeg 和 ffprobe。YouTube 下载还需要 Node.js。OCR、语音转写和个人自动化都可按需配置。[通用任务与历史](docs/tasks.md)和 [Scroll 个人工作流](docs/scroll-reference.md)继续独立使用。

## 先了解这些边界

- **处理默认在本地进行。** Gemini 云端读取默认关闭，不会在失败后自动切换到云端。交给助手的材料由你选择的宿主和模型处理。
- **字幕和机器识别可能出错。** 重要细节可以回到原话、原图核对；取样画面不能保证覆盖每个短暂动作。
- **平台访问需要相应权限。** B 站使用组件自己的扫码登录；YouTube 可导入你手动导出的短期 Cookie。登录和平台限制仍可能影响读取。

本版的已知限制和验证范围见 [发布说明](RELEASE_NOTES.md)。

## 常用文档

- [安装、模型和平台登录](docs/installation.md)
- [CLI 与 MCP 参考](docs/reader-reference.md)
- [通用队列与历史](docs/tasks.md)
- [Scroll 个人工作流](docs/scroll-reference.md)

DSH、MCPB、任务目录和开发维护入口见[完整文档](docs/README.md)。

## 许可

项目原创代码采用 [MIT](LICENSE)。第三方代码、依赖和模型保留各自许可，见 [第三方声明](THIRD_PARTY_NOTICES.md)。源码包不含用户视频、私信、凭据或模型。
