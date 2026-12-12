# Video Reader 0.11.1

**GPT-6.3 Astra uses `video_read`. But every agent can be a *Video Reader*.**

这次修复让不同安装目录和不同助手使用的配置更容易核对。资料库、媒体缓存、既有校对和任务记录沿用原格式。

## 升级时先确认配置位置

- **使用默认配置**　下载 `video-reader-0.11.1-source.zip`，在解压目录按[安装说明](https://github.com/Kandecho/Video-Reader/blob/v0.11.1/docs/installation.md)准备环境。新目录默认使用自己的 `config.json`。
- **已有资料保存在其他目录**　升级时显式指定原配置文件。Windows 使用 `./bootstrap.ps1 -ConfigPath "配置文件的完整路径"`，直接生成插件使用 `python tools/build_plugins.py --config "配置文件的完整路径"`。核对 `config_path` 和资料库位置后重新安装薄插件并打开新会话。请保留原配置和数据。
- **临时切换**　直接运行 CLI 仍可用 `VIDEO_READER_CONFIG` 和 `VIDEO_READER_HOME`。生成插件和登记 Windows 计划任务时，临时变量不会被固化。外置计划任务使用相同的 `-ConfigPath` 参数。升级不会启动收件、调度或投递。

## 其他变化

- 操作示例从安装目录运行。`doctor` 和插件生成结果均显示实际配置文件路径。
- 源码分发改用明确的文件清单，排除散落在代码、测试及文档目录中的额外本地文件。
- Codex 和 Claude Code 薄插件生成版本为 0.6.1。随附的 DSH 和 MCPB 适配器继续使用 0.2.0。

[首次使用](https://github.com/Kandecho/Video-Reader/blob/v0.11.1/docs/getting-started.md) · [资料库与媒体工具](https://github.com/Kandecho/Video-Reader/blob/v0.11.1/docs/library.md) · [0.11.0 发行记录](https://github.com/Kandecho/Video-Reader/releases/tag/v0.11.0)
