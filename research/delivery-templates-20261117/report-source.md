---
title: BiliNote与VideoToNo怎样约束交付内容
subtitle: 2026-11-17 · 固定源码的模板、提示词与成品处理链
template: doc
theme: inkread
lang: zh
---

有专门的交付提示词，而且部分要求相当具体。但要区分写作规则、可选格式、程序拼装与显示样式。它们并非每种风格都有一份固定章节模板。

本轮重点是静态核查真实调用链，没有安装或运行参考项目，也没有修改Video Reader执行代码。以下骨架均为转述，不是完整提示词原文。

## A BiliNote：基础写作要求加可选格式模块

核对作者master仍为90940fde4d224d0f69ad99674f4af0a1ea52d3c4。活跃链由UniversalGPT调用prompt_builder，不以文件里出现过的旧常量或测试样例推断功能。[消息构造](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/backend/app/gpt/universal_gpt.py#L45)

基础提示要求中文Markdown、保留必要英文术语、事实和例子，去掉无关口播，保留公式并缩短段落。它还专门约束编号标题，避免被误渲染为列表；没有固定“背景—原理—步骤—限制”的章节表。[基础提示](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/backend/app/gpt/prompt.py#L1)

| 可选模块 | 给模型的交付要求 |
|---|---|
| 目录 | 根据二级标题生成目录 |
| 原片跳转 | 在主要章节标题后写时间标记 |
| 截图 | 选择有助理解的位置，写截图标记 |
| AI总结 | 在末尾添加独立总结章节 |

模块使用精确标记`*Content-[mm:ss]`、`*Screenshot-[mm:ss]`，供程序后处理。多数style只是一句密度、语气或用途说明；小红书style才包含较长的标题公式、关键词和写作技巧。教程style仍未细化环境、前提或失败分支。[格式与风格模块](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/backend/app/gpt/prompt_builder.py#L58)

组合后的正文形态可以理解为：

```text
来源链接                       程序补入
目录                           选了目录模块才要求
## 模型划分的主题 + 时间标记
简短段落、事实、例子、结论、公式
截图标记                       放在需要视觉辅助的位置
下一主题
## AI总结                      选了总结模块才要求
```

用户可用extras在提示尾部补充自己的编排要求，表单也会保存这些选项；该快照未发现可命名、管理的用户模板库。[尾部拼接](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/backend/app/gpt/prompt_builder.py#L24)、[表单补充说明](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/BillNote_frontend/src/pages/HomePage/components/NoteForm.tsx#L566)

## B VideoToNo：正文写法、概览、目录和点评分工

本轮取得v1.4.8固定提交4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6的完整源码，补足了前次只能读取main的证据缺口。

| 模式 | 实际内容规则 |
|---|---|
| concise | 短摘要、作者主要观点、少量有用时间点 |
| faithful | 保留脉络、具体例子、观点及依据；不补外部知识或点评 |
| detailed | 先使用与faithful相同的正文提示，再另生成点评 |

正文提示明确允许按内容自然分节。非精简模式要求二三级标题附话题起止时间、覆盖至材料末尾；歧义集中写脚注，避免正文反复打断。这里约束了正文职责与时间格式，而非统一章节名称。[正文提示](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/llm_summarizer.py#L2250)

长材料逐段直接写成正文，段级提示要求保留话题、例子、推导与数字，将碎口播合成连贯段落。程序按序拼接，生成目录，可加短概览；detailed另加针对内容的点评。[段级提示](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/llm_summarizer.py#L1115)、[目录与组装](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/llm_summarizer.py#L1029)

长材料的成品骨架如下：

```text
文档标题与可验证元信息
可选的简短概览
本片目录：时间范围 + 话题标题
按原时序拼接的话题正文与子话题
可选的独立点评
可选截图附录
来源与生成配置
```

点评关心观点、论据、逻辑、适用场景等，不评价笔记文笔；它单独调用后追加，不与原内容混写。[点评提示](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/llm_summarizer.py#L2313)

该版本公开请求提供三种style，没有自定义内容prompt/template字段。代码支持显示代码块，也不等于提示中有“完整操作代码、前提、预期结果与异常分支”的教程规范。[请求模型](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/main.py#L516)

## C 截图进入成品，两者做法差别很大

| 项目 | 谁决定图的位置 | 实际落地 |
|---|---|---|
| BiliNote | 模型输出截图时间标记 | 后端取帧，替换成Markdown图像，图可处于对应正文位置 |
| VideoToNo | 固定间隔抽帧 | 生成完正文后，统一追加截图画廊 |

BiliNote确有截图取帧与标记替换代码。但只有生成消息实际附有网格图时，才能说模型收到图片；启用截图提示本身不证明视觉观察成功。[图片附件条件](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/backend/app/gpt/universal_gpt.py#L56)、[截图后处理](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/backend/app/services/note.py#L624)

VideoToNo的生成函数没有收到抽出的截图；抽帧与正文生成分开，之后统一附图。因此它没有实现模型按正文语义挑图、嵌段的过程。[抽图与追加链](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/main.py#L2675)、[定时抽帧](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/video_processor.py#L975)

时间也要区别：VideoToNo正文的时间戳在已核对的前端只是文本，不是播放器跳转。BiliNote设计上会把标记变成原片链接，但固定源码存在局部变量遮蔽问题，外层会跳过失败的处理；本轮未运行验证，不能把设计意图当成已跑通能力。[VideoToNo渲染链](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/frontend/script.js#L3070)、[BiliNote链接处理](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/backend/app/utils/note_helper.py#L43)

## D 导出格式不等于另一套内容模板

BiliNote正文导出的是选中版本的Markdown。其HTML、SVG、PNG、XMind导出主要属于Markmap导图链，导图预处理还会删除图片；不能据此说它有多套图文笔记交付模板。[正文导出](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/BillNote_frontend/src/pages/HomePage/components/MarkdownViewer.tsx#L406)、[导图预处理](https://github.com/JefferyHcool/BiliNote/blob/90940fde4d224d0f69ad99674f4af0a1ea52d3c4/BillNote_frontend/src/pages/HomePage/components/MarkmapComponent.tsx#L88)

VideoToNo将同一份Markdown转成HTML、DOCX、PNG等。HTML会嵌入图像，DOCX转换标题、列表、表格等；它们没有重新设计正文编排，部分公式和链接信息在导出中会有损失。[HTML导出](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/frontend/script.js#L3248)、[DOCX转换](https://github.com/like-attract/video-to-note/blob/4fa35b87fc003b3a6f55a12976b24fc1cfdb2de6/backend/docx_export.py#L1)

## E 对我们最有用的借鉴

以下是基于源码的取舍判断，并非它们已经验证更优的效果。

交付规范可以分为三部分：内容骨架规定哪些信息先后出现；写作约束规定保留什么、粒度多细、正文与点评如何分开；程序处理负责把图像、来源、目录和链接真正放入成品。

我们此前的任务卡主要列出了要交什么，还没有充分规定这些信息如何分配、怎样变成实际成果。值得借鉴的是这三部分的衔接，而非增加更多风格名称或把所有任务统一成笔记。

两项目都没有现成覆盖本项目问答、核查、实际试用的通用模板库。后续若制定本项目交付模板，应按真实用途设计，并保留Reader的原文、修订和证据边界；不能直接采用“凭语境改原转录”作为校对规则。

公开源码及来源清单留本地data/delivery-reference-20261117。只做读取与静态核查，没有下载模型、读取第三方配置或凭据，也没有执行其应用。
