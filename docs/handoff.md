# Video Reader 接续

开发接手时在本页核对源码、安装与尚待验证的运行范围，再按[知识路由](registry.md)定位。当前方向在[路线源稿](../planning/roadmap-20261021-source.md)维护。

## 当前源码与已发布版本

12 月 12 日在 0.11.0 基础上更新至 0.11.1。升级时特别注意[外置配置绑定](installation.md#持久绑定和临时切换)。原 11 月 4 日预发布资产保留。新版本、可下载的适配器和实测范围见[发布说明](../RELEASE_NOTES.md)。[资料库与媒体工具](library.md)可分别使用，不要求先建任务、转写或生成笔记。

Reader、通用任务 reading_tasks、Scroll 保持三个职责域、两套 MCP。Reader 新进程有 25 个工具，Scroll 有 8 个工具。Codex 与 Claude Code 薄插件生成版本 0.6.1，DSH 与 MCPB 0.2.0。生成文件不自动更新宿主安装。旧宿主需要重新连接，源码安装升级时须重装 Python 包，确保包含 reading_tasks。

0.11.1 在 Windows 运行 669 项回归，668 项通过，1 项 Linux 专用检查按平台跳过。默认与外置配置、包含中文和空格的路径、插件迁移与额外本地文件隔离已复验。计划任务以 Plan 和隔离参数记录程序核对，不注册或投递。本机 Codex 已安装 0.6.1，按安装清单启动的两套服务通过工具发现及 Reader 合成样本验证。

12 月 12 日 [Ubuntu 与 macOS 首轮实测](https://github.com/Kandecho/Video-Reader/actions/runs/48919272819)通过。Antigravity CLI 1.5.27 的 Gemini 4 Neon 用原生 read_file 读取 MP4 和 WAV，顺序正确但片段计时发生越界。已在工具返回和操作说明中区分实际时长、片内偏移与原片时间。

## 11 月 18 日可移植运行与基础设施减负

五个 Python 入口可由 wheel 安装，源码适配器可绑定 POSIX 虚拟环境与外置配置。`VIDEO_READER_HOME` 可为新运行指定独立目录，Windows 既有入口和原目录兼容。独立执行默认沿用 Codex CLI，显式配置可选 Claude CLI，已存在的任务 run 和待评估 Scroll 轮次继续使用原后端。见[安装](installation.md)与[独立执行宿主](tasks.md#独立执行宿主)。

独立 worker 组装作业处理器，原作业名和记录保留。活跃作业首次归集历史，之后检查候选，旧进程仍可通过原去重索引提交作业。材料查询和缓存预览共用发现机制，重复查询只重解析有变化的清单，继续核对账号、分 P 和媒体是否存在。Reader MCP 的两个带类型启动入口及 `video_tasks` 对象参数参见[任务操作](tasks.md#入口)。

Windows 全量回归执行 651 项，650 项通过，1 项原生 Linux 测试按平台跳过。交叉自查发现并修复旧 Scroll 日轮绕过后端绑定、类型启动工具忽略未知字段两处问题，分别通过宿主和真实 MCP 定向复验。Windows 已验证 wheel 打包、独立配置、本地读片与作业续接。原生 Claude CLI 2.1.314 经本机替身完成图片、隔离工具集、JSON Schema 和结构化响应往返。当时尚未验证实际 Claude 模型回合及原生 Linux／macOS。

在 237 份真实历史状态的临时副本上，25 次稳态作业检查的中位数从 35.853 ms 降到 7.130 ms。600 份合成清单的 8 次热查询从 4,800 次 JSON 解析降为零，仍检查目录与文件身份。两项均为本机局部测量。

## 继续维护时的入口

- 改核心、工具或适配器时，从[贡献与复现](../CONTRIBUTING.md)进入测试和源码候选。新 stdio 进程通过后，按[插件参考](reader-reference.md#codex--claude-code-薄插件-061)核对安装、生成文件和宿主重连。
- 接续个人工作流时，先查[日推试用](daily-trial.md)或[后台收件与阅读](background-consumption.md)的现行状态，再用 [任务参考](tasks.md)定位原任务、run 和成果。
- 11 月 16–18 日的回归、方法实验、输入审计及基础设施审查可在完整仓库从[历史索引](history-index.md#2026-11-16-至-11-18-开发证据)回查。

按块消费、语义核对、任务结果与内容目录分别由[工作流契约](workflow-contract.md)、[任务参考](tasks.md)和[内容回查](content-index.md)承接。

## 接续边界

修改源码后，既有MCP进程不会热加载。新进程验收和当前会话重连是不同操作；本轮未强制重载正式连接。日推、收件、发送及后台策略仍按既有授权维护，不为验收触发联网或投递。

个人任务、字幕、账号状态与知识库记录保留在本地任务库和忽略目录。维护前的完整私有接续已保全到本机的data/prepush-20261116/private-before/docs/handoff.md，不随源码发布。接续个人任务先查queue-show、当前目录和实际成果，不从历史批次快照推断当前状态。
