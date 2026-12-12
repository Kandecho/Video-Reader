# Video Reader 0.11.0

**GPT-6.3 Astra uses `video_read`. But every agent can be a *Video Reader*.**

Save an observation from a native video tool. Find it from a different agent. Request a clip, a frame, the original audio or just the transcript when you need another look.

## 从任何一步接入

- **只存结果**　用 `video_library` 或 `video-reader library` 直接登记来源、正文、作者和时间。可关联多条视频、回查旧稿、归档、导出。无需先下载或创建任务。
- **换助手继续**　用同一配置搜索成果和本地字幕，按时间、画面或语音段回看。区分作者提供的时间和材料自身的时间。正文存入本地 SQLite，外部附件以路径和哈希引用。
- **按能力取材**　`video_open` 支持只取原片和只读已有文字。`video_media` 可提取 H.264 片段、WAV 和短音频块。图文模型仍可逐帧核对。宿主决定如何理解材料，Reader 不自动调用云模型。
- **继续使用原有工作流**　保留任务历史、校对和 Scroll。此次更新不会启动调度、收件或投递。修复同一时间内目录手动编辑可能遮盖较新成果的问题。

## 安装与升级

下载 **video-reader-0.11.0-source.zip**，按[首次使用](https://github.com/Kandecho/Video-Reader/blob/v0.11.0/docs/getting-started.md)安装。Python 3.12 用户也可在解压目录运行 `python -m pip install ".[mcp]"`。处理媒体需要 FFmpeg 和 ffprobe。仅使用资料库可从[示例](https://github.com/Kandecho/Video-Reader/blob/v0.11.0/docs/library.md)开始。

Windows 的 DSH 和两个 MCPB 薄包版本为 0.2.0，均需先安装核心。Codex 和 Claude Code 的薄插件由源码生成，版本 0.6.0。保留原配置、登录、资料库、模型和材料，在新目录安装、复验、再切换宿主。重新生成适配器并重连 MCP。回退时恢复原安装路径和配置。凭据、私人材料和模型权重均不随包发布。

## 实测范围

- **Windows** 通过独立目录安装、CLI、MCP 和两份 MCPB 的 stdio 验证。Codex 原生工具读取合成音画后，CLI 保存结果，Codex CLI 与 DeepSeek DSH 跨模型查回。
- **Ubuntu 和 macOS** 通过[干净安装和专项测试](https://github.com/Kandecho/Video-Reader/actions/workflows/portable.yml)，覆盖资料库、合成媒体、stdio 和运行目录。个人自动化仅提供 Windows 脚本。
- **Antigravity** 的 Gemini 4 Neon 通过原生文件读取识别了合成 MP4 中的音画变化顺序。单独读取 WAV 时出现时间越界。工具现在同时标明片段时长和原片范围，引用前请核对。
- 共享路径需宿主可访问，发送给外部模型前请确认授权。音频块的接收能力依宿主而异。OpenCode 本次未建立连接，未运行 Claude Code，未验证第三方安装界面。历史开发证据请在[完整仓库](https://github.com/Kandecho/Video-Reader/tree/v0.11.0)查看。

[安装与平台说明](https://github.com/Kandecho/Video-Reader/blob/v0.11.0/docs/installation.md) · [11 月预发布说明](https://github.com/Kandecho/Video-Reader/blob/65c864c/RELEASE_NOTES.md)
