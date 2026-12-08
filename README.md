<p align="center">
  <strong>中文</strong> · <a href="README_en.md">English</a> · <a href="README_ru.md">Русский</a>
</p>

![Azure Memory：连接偏好、人物、计划与上下文的长期记忆](docs/public/images/livingmemory-cover.svg)

<p align="center">
  <a href="https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/"><strong>使用文档</strong></a> ·
  <a href="https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/webui"><strong>管理界面</strong></a> ·
  <a href="https://github.com/lxfight-s-Astrbot-Plugins/astrbot_plugin_azurememory/releases"><strong>版本下载</strong></a> ·
  <a href="https://github.com/lxfight-s-Astrbot-Plugins/astrbot_plugin_azurememory/issues"><strong>问题反馈</strong></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-52675c?style=flat-square" alt="Python 3.10 或更高">
  <img src="https://img.shields.io/badge/AstrBot-4.24.2%2B-52675c?style=flat-square" alt="插件视图需要 AstrBot 4.24.2 或更高">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL--3.0-52675c?style=flat-square" alt="AGPL-3.0"></a>
</p>


## Azure Memory 2.15.1 Fork

基于 LivingMemory 2.15.1，新增：

- **Astator 第三路**：只读 Astator 历史关系事件/共同记忆，与 document / graph 融合；当前关系状态仍由 Astator 注入。
- **条件召回评审 gate**：仅在候选非空、最高 rerank 分处于模糊区间、查询含关系敏感词时调用一次小模型；失败 fail-open。
- **关系分类生命周期**：写入时先做候选发现，再用 LLM 判定 `SUPERSEDES / CONTRADICTS / REFINES / DUPLICATES / SUPPORTS / TEMPORAL_VARIANT / EXCEPTION / UNRELATED`；只有高置信 `SUPERSEDES` 自动弃用，`CONTRADICTS` 保留双方，`DUPLICATES` 才合并。
- **双层记忆**：原始记忆作为 episodic evidence 不改写；`memory_relations` 记录关系边；`memory_beliefs` 记录可修正的认知信念，旧证据保留。
- **预测误差**：关系分类同时输出 `prediction_error`，用于信念更新而非直接删除旧记忆。

关系层默认关闭，配置见 `_conf_schema.json` 的 `memory_relations`。


### 认知层页面（WebUI）

插件面板新增「认知层」页：左侧是原始记忆记录，右侧展示一条记忆的双层结构。

- **底层证据**：原文、状态、重要性、类型、作用域、人格、可见性、时间、被谁取代；
- **标签**：topics、participants、key_facts、记忆原子（factual / episodic / relational / planned）；
- **关系边**：这条记忆指向哪些旧记忆、又有哪些新记忆指向它，含关系类型、置信度、预测误差、模型给出的原因，可直接跳到对端记忆；
- **信念**：由这条记忆作为证据形成的信念，以及同作用域的高置信信念与置信度进度。

对应的 Page API 为 `page/cognition/memory` 与 `page/cognition/relations`。

## 让对话留下有用的记忆

Azure Memory 为 AstrBot 保存长期偏好、人物关系、项目进展和历史约定。它从对话中整理记忆，在需要时结合关键词、语义和图谱召回，并通过归档、衰减和访问强化管理记忆生命周期。

> **最新稳定版：2.10.0**<br>
> 修正召回噪声与保留策略，降低总结与注入成本，并新增数据体检与质量回归门禁。<br>
> [下载 2.10.0](https://github.com/lxfight-s-Astrbot-Plugins/astrbot_plugin_azurememory/releases/tag/2.10.0) · [版本与升级](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/releases) · [历史版本](https://github.com/lxfight-s-Astrbot-Plugins/astrbot_plugin_azurememory/releases)

## 从记住，到想起来

- **自动整理** — 达到配置的对话轮次后生成长期记忆；重要记录可保留原文，方便核验和重新总结。
- **按上下文召回** — 文档与图谱都支持关键词和向量检索，融合排序后结合会话、人格和生命周期筛选。
- **主动回忆与写入** — Agent 可调用 `recall_long_term_memory` 和 `memorize_long_term_memory`，按需读写长期记忆。
- **看得见、可维护** — 在官方插件视图中浏览 2D/3D 图谱、点击节点变焦并查看关联记忆，以及编辑记忆、测试召回、管理提示词和查看系统状态。

## 一个工作区，四种风格

**macOS 26 · 液态玻璃** 的浮动玻璃与壁纸，**Studio · 轻盈** 的柔和卡片，**Paper · 书页** 的暖纸色与衬线标题，或 **Terminal · 终端** 的等宽字体和仪表布局。

每种风格均支持浅色、深色与自动模式。点击管理页面的「外观与主题」即时切换，偏好保存在当前浏览器。放大图谱时标签保持稳定，手机端也能筛选会话、定位记忆和完成管理操作。

3D 图谱使用独立的暖光空间，支持旋转、缩放、节点聚焦和关联记忆查看；大量节点与关系通过 GPU 批量绘制。

[查看主题与操作指南 →](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/webui)

## 开始使用

1. 从 AstrBot 插件市场安装，或将指定版本的插件代码放入 `data/plugins/astrbot_plugin_azurememory`。
2. 先在 AstrBot 后台「模型提供商 → 嵌入」中创建并启用 Embedding Provider（推荐免费的 `BAAI/bge-m3`，见[配置步骤](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/guide/embedding-model)），再重载 AstrBot 并在 Azure Memory 配置中填写其 ID 与 LLM Provider；Embedding 留空只会回退到第一个可用 Provider，容易选错或导致向量/图索引初始化失败。
3. 打开 `插件 → Azure Memory → 视图 → dashboard`（旧版 AstrBot 显示为 `Pages`）。插件视图需要 **AstrBot 4.24.2 或更高版本**。

测试版请从上方指定标签下载，具体安装及回退步骤见[版本与升级](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/releases)。已有数据时，升级前保留插件数据与配置备份。

发送几轮对话后，用 `/lmem status` 查看状态、`/lmem summarize` 手动总结、`/lmem search 关键词` 检查召回。

## 免费的嵌入模型

Azure Memory 的语义召回依赖 Embedding Provider，推荐硅基流动当前免费的 `BAAI/bge-m3`（1024 维）。在 AstrBot「模型提供商 → 嵌入 → 新增模型提供商 → OpenAI Embedding」中填写：

- Provider ID：保留 AstrBot 生成的值，如 `openai_embedding`
- API Base URL：`https://api.siliconflow.cn/v1`
- API Key：硅基流动控制台创建的密钥
- 嵌入模型：`BAAI/bge-m3`
- 嵌入维度：`1024`

保存并点击测试后，把该 Provider ID 填入 Azure Memory 的 `provider_settings.embedding_provider_id`。模型 ID 与 Provider ID 不同，完整说明见[嵌入模型与 BGE-M3](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/guide/embedding-model)。

## 继续了解

[快速开始](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/guide/getting-started) · [配置参考](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/configuration) · [命令速查](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/commands) · [技术架构](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/architecture) · [更新记录](CHANGELOG.md)

从 v1.4.0–v1.4.2 升级时，请先查看[备份与迁移说明](https://lxfight-s-astrbot-plugins.github.io/astrbot_plugin_azurememory/configuration#备份迁移与清理)。

---

社区支持：QQ 二群 `1129994749`（新群） · [QQ 一群 953245617](https://qm.qq.com/cgi-bin/qm/qr?k=WdyqoP-AOEXqGAN08lOFfVSguF2EmBeO&jump_from=webapi&authKey=tPyfv90TVYSGVhbAhsAZCcSBotJuTTLf03wnn7/lQZPUkWfoQ/J8e9nkAipkOzwh)（已满） · 口令：`lxfight`<br>
开源许可证：[AGPL-3.0](LICENSE)
