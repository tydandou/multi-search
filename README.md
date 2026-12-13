# Multi-Search

让你的 Agent 按问题选择检索工具，核对原文，标明来源，并告诉你哪些平台没查到、哪些结论还缺证据。

[下载 v0.0.1 安装包](https://github.com/tydandou/multi-search/releases/download/v0.0.1/multi-search-v0.0.1.zip) · [发布说明与校验文件](https://github.com/tydandou/multi-search/releases/tag/v0.0.1) · [安装](#install) · [国内 Agent](#cn) · [海外与通用 Agent](#global) · [登录](#login) · [使用示例](#examples)

例如，调研扫地机器人缠头发的问题，Multi-Search 会先找实际使用者的描述，分开记录选购咨询和使用反馈，隔离疑似推广，再回查原帖。只能看到标题时，会明确说明没读到评论。已有证据足够时停止检索，避免向多个工具重复提问。

<a id="install"></a>
## 安装一次，供多个 Agent 使用

安装目标固定为当前用户的 `~/.agents/skills/`。仓库里的 `skills/multi-search/` 是分发源。不要把它复制到各 Agent 的私有目录，也不要建立软链接。不同用户、WSL、SSH 和云端工作区通常有各自的主目录，请在实际运行 Agent 的环境安装。

### 方式一 · 让 Agent 安装

把下面这段话发给能访问网络和本机终端的 Agent。

> 请从 https://github.com/tydandou/multi-search/releases/tag/v0.0.1 下载 multi-search-v0.0.1.zip 和 SHA256SUMS，核对 SHA-256 后解压。阅读 README.md，用 Python 运行解压目录中的 skills/multi-search/scripts/ensure_skills.py。只安装到当前用户的 ~/.agents/skills/。从安装目录再运行 ensure_skills.py --check，告诉我退出码和当前 Agent 的调用方式。不要复制到私有目录，不要创建软链接，不自动安装系统软件或登录平台。

### 方式二 · 手动安装

准备 Python 3.10+。若使用 Last30Days，请选 **Python 3.12+**。首次补齐依赖需要访问 GitHub。已下载 ZIP 的用户解压后进入包含 `README.md` 和 `skills` 的目录，直接运行对应系统的安装命令即可。

也可以用 Git 获取同一版源码，在空闲目录运行以下两行，然后继续安装。

```sh
git clone --depth 1 --branch v0.0.1 https://github.com/tydandou/multi-search.git multi-search-v0.0.1
cd multi-search-v0.0.1
```

**Windows PowerShell**

```powershell
python .\skills\multi-search\scripts\ensure_skills.py
if ($LASTEXITCODE -ne 0) { throw "请检查上方的安装错误" }
python "$HOME/.agents/skills/multi-search/scripts/ensure_skills.py" --check
$LASTEXITCODE
```

**macOS / Linux**

```sh
python3 ./skills/multi-search/scripts/ensure_skills.py &&
python3 "$HOME/.agents/skills/multi-search/scripts/ensure_skills.py" --check &&
echo OK
```

正常时安装器静默运行。最后看到 `0` 或 `OK` 表示关键文件检查通过。Windows 中 `~` 一般对应 `%USERPROFILE%`。如果系统只有 `python3` 或 `py -3`，请让 Agent 使用同一解释器执行下文的 Python 命令。

| 安装内容 | 作用 | 使用前还需要什么 |
| --- | --- | --- |
| [multi-search](skills/multi-search/SKILL.md) | 分配检索任务、核查来源、汇总访问缺口 | 能读取本地文件并运行 Python 的 Agent。公开网页检索使用宿主已有能力 |
| [opencli-usage](https://github.com/jackwener/OpenCLI) | 站内搜索、正文与评论的操作指引 | 单独安装 OpenCLI，浏览器类操作还需连接扩展 |
| [last30days](https://github.com/mvanhorn/last30days-skill) | 近期社区讨论、趋势和反例 | 按所选来源完成首次配置，部分来源需要授权或额度 |
| [ai-search-hub](https://github.com/minsight-ai-info/AI-Search-Hub) | 经允许后向网页 AI 补问、查找引用 | 按上游说明配置 Playwright、浏览器和对应账号 |

[安装脚本](skills/multi-search/scripts/ensure_skills.py)只补齐缺失项，下载时校验固定版本的 SHA-256。已有目录不会自动升级或覆盖。`--check` 只检查安装结构，不检查平台登录、浏览器、API 额度或文件是否为最新版。每个独立任务首次使用时执行一次本地检查。Agent Reach 只用于明确指定的对照测试，不在依赖中。

<a id="cn"></a>
## 国内 Agent 怎么用

先完成上面的统一安装。在本地新会话里先试一个不需要登录的任务，例如“使用 multi-search 列出小红书和微博的登录入口，不打开网页”。下表链接指向各宿主的官方文档。不同版本的技能目录和优先级可能不同，遇到重名请核对实际加载路径。

| Agent | 接入方式 | 调用与检查 |
| --- | --- | --- |
| [通义千问 Qwen Code](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/) | 自动读取用户级 `~/.agents/skills/`。同名的 `~/.qwen/skills/` 条目优先 | 用 `/skills` 打开面板，输入 `/multi-search 对比两个产品的定价口径` |
| [Kimi Code CLI](https://moonshotai.github.io/kimi-cli/en/customization/skills.html) | 支持共享目录。若要指定唯一的外部扫描目录，运行 `kimi --skills-dir "$HOME/.agents/skills"`，这会替代默认发现的用户和项目目录 | 输入 `/skill:multi-search 核实一组市场数据的出处` |
| [TRAE 国内版 IDE](https://docs.trae.cn/ide_skills?lang=zh) | 官方的 `.agents/skills/` 开关面向项目目录。只保留用户级安装时，使用下方的[按路径引用](#manual) | 在 Agent 对话中粘贴引用指令，再要求“整理小红书和 B 站的真实反馈” |
| [腾讯 CodeBuddy Code](https://www.codebuddy.cn/docs/cli/skills) | 用 `/skills` 查看已加载技能。若仅扫描 `.codebuddy/skills/`，用[按路径引用](#manual) | 让 Agent 读取共享文件后执行“核对竞品的功能差异和证据” |
| [Qoder CLI](https://docs.qoder.com/cli/Skills) | 用 `/skills reload` 刷新，再用 `/skills` 查找。未发现共享目录时用[按路径引用](#manual) | 让 Agent 先读共享文件，再查“某个框架版本的兼容性与已知问题” |
| [Qoder CN / 通义灵码](https://help.aliyun.com/zh/lingma/guide-for-using-skills) | 在对话框输入 `/` 检查技能。若只读取 `.lingma/skills/`，用[按路径引用](#manual) | 已识别共享文件时输入 `/multi-search 查询版本变更`，否则粘贴引用指令 |
| [腾讯 WorkBuddy](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market) | 仅在本地文件及命令执行可用时[按路径引用](#manual)。避免会复制文件的导入方式 | 先让它列出平台入口，再发起市场调研 |

<a id="global"></a>
## 海外与通用 Agent 怎么用

| Agent | 接入方式 | 调用与检查 |
| --- | --- | --- |
| [OpenAI Codex CLI / IDE](https://learn.chatgpt.com/docs/build-skills) | 原生扫描 `~/.agents/skills/`。找不到时重启客户端 | 输入 `/skills` 检查，或用 `$multi-search 调研同类产品的用户痛点`。任务符合描述时也可自动选用 |
| [Claude Code](https://code.claude.com/docs/en/plugins-reference) | 在项目工作目录用 `claude --plugin-dir "$HOME/.agents"` 启动，详见下文 | 输入 `/.agents:multi-search 显示平台登录入口` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | 原生读取共享目录 | `/skills reload` 后执行 `/skills list`，再说“使用 multi-search 核实技术方案” |
| [OpenCode](https://opencode.ai/docs/skills/) | 支持共享目录。若有权限限制，检查该技能是否允许使用 | 新会话输入“加载 multi-search，比较两种架构的故障恢复方案” |
| [GitHub Copilot CLI](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | 本机个人技能支持共享目录 | 在终端对话中明确说“使用 multi-search 查找上游 issue 和修复版本” |
| [VS Code](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) | 按聊天窗口实际选用的 Agent 判断。Codex 可直接发现，其他模式先核对技能列表 | 在聊天里输入 `/` 搜索 `multi-search`。没找到时[按路径引用](#manual) |
| [Cursor 系列本地客户端](https://cursor.com/docs/skills) | 支持用户级共享目录的版本可直接发现。远程工作区需单独确认 | 在本地 Agent 里要求“使用 multi-search 对比多个来源”，检查加载路径 |
| [OpenClaw](https://docs.openclaw.ai/tools/skills) | 默认状态目录下可发现个人共享技能。独立配置可把共享目录加入 `skills.load.extraDirs` | 在 Gateway 所在机器执行 [`openclaw skills list`](https://docs.openclaw.ai/cli/skills)，再让目标 Agent 使用 multi-search |
| [Google Antigravity](https://antigravity.google/docs/skills/) | 项目级 `.agents/skills/` 和用户级目录不同。坚持单份安装时使用[按路径引用](#manual) | 在允许读取本地文件的会话中引用，随后描述调研目标 |

### Claude Code 的启动目录

在你要工作的项目目录执行，PowerShell、bash 和 zsh 都可使用同一条命令。

```sh
claude --plugin-dir "$HOME/.agents"
```

这里传入的是包含 `skills/` 的插件根目录 `~/.agents`。该参数只对本次启动有效，会加载其中所有兼容的插件组件，请先确认目录可信。Claude Code 2.1.346 在 Windows 上已验证注册 `/.agents:multi-search`。如果只想引用一个 Skill，可以用下一节的方法。[Claude Code 的普通技能搜索目录](https://code.claude.com/docs/en/skills)与插件加载路径有区别，仅加 `--add-dir` 不会将这个目录注册为插件。

<a id="manual"></a>
### 按路径引用，保持一份安装

将以下内容粘贴到能访问本机文件的 Agent 对话中。也可以把它写入宿主的用户规则，按需读取。无需将 Skill 正文复制到规则里。

```text
遇到市场调研、真实反馈、竞品、技术方案或跨来源事实核实时，
先读取当前用户主目录下的 .agents/skills/multi-search/SKILL.md，
按其中的流程完成任务。配套 Skill 只从同级目录读取。
如无法访问文件或执行脚本，说明限制，不要假设已完成检索。
本次请只列出小红书、微博的登录入口，不打开网页。
```

日常使用时将最后一行换成自己的任务。按路径引用不会注册斜杠命令。若宿主不展开 `~`，在 PowerShell 运行 `Resolve-Path "$HOME/.agents/skills/multi-search/SKILL.md"`，将结果粘贴给 Agent。无法访问本机文件的网页聊天、隔离云端会话不能直接使用这份安装。

<a id="login"></a>
## 登录和浏览器

只查公开资料时无需先登录全部平台。需要站内搜索、正文或评论时，先按 [OpenCLI 安装说明](https://github.com/jackwener/OpenCLI)配置命令行及 Browser Bridge 扩展，再运行 `opencli doctor`。浏览器连接正常只说明桥接可用，具体操作要以实际返回的字段为准。

1. 检索遇到登录限制时，Agent 合并提示检索浏览器、平台、受阻操作和对结果的影响。默认浏览器和检索窗口可能不同。
2. 回复“全部打开”或“仅打开小红书”。在助手打开的窗口自行扫码或验证。不要向 Agent 发送密码、Cookie、验证码或登录截图。
3. 回复“已登录”。Agent 在原会话重试受阻的只读操作一次。也可以回复“跳过登录”或“仅公开资料”。没有查到结果、限流和账号未登录会分别说明。

可直接执行以下命令检查浏览器和查看登录入口。示例使用 PowerShell，macOS / Linux 可把 `python` 换成 `python3`。

```powershell
python "$HOME/.agents/skills/multi-search/scripts/evidence.py" login --status
python "$HOME/.agents/skills/multi-search/scripts/evidence.py" login 小红书 微博 抖音
```

当前目录收录 28 个官网入口，不代表每个平台都能获取全部内容。AI Search Hub 可能使用独立浏览器配置。网页 AI 仅在允许提交问题时使用，回答和引用列表仍需回查原文。详见[登录、筛选及来源说明](skills/multi-search/references/platforms.md)。

<a id="examples"></a>
## 使用示例

直接复制给 Agent，再替换主题、地区、时间范围和目标平台即可。

- **国内用户研究**　用 multi-search 查近 90 天小红书和 B 站扫地机器人缠头发的反馈。区分实测、选购咨询与推广，给出有效样本数、评论定位和未覆盖渠道。
- **海外竞品**　用 multi-search 核实两款 AI 编程工具的美国个人版价格。区分月付与年付，优先查看官网，只在需要用户体验时补查 Reddit。
- **市场与产品方案**　用 multi-search 查中国年度网上零售额，比较首次发布与修订口径，解释对市场规模测算的影响。
- **技术架构**　用 multi-search 核实 SQLite WAL 是否适合多机共享存储。先查官方约束，再查失败案例，列出适用前提和回退方案。

结果应标明原文链接、发布日期或缺失说明、查阅日期和访问缺口。相同首发的转载只计一次。广告脚本只能初筛，候选仍需人工或模型复核。不能用帖子比例估计市场占比。

## 验证与排查

| 现象 | 如何处理 |
| --- | --- |
| 安装失败或 SHA-256 不匹配 | 检查失败项和 GitHub 网络访问，校验异常时停止使用该下载，不跳过校验 |
| 安装检查通过但 Agent 找不到 | 确认 Agent 和安装脚本使用同一用户主目录。刷新技能列表，检查同名项，或按路径引用 |
| 已登录但仍读不到 | 确认登录窗口属于本次检索配置。仅重查失败的操作，区分登录、权限、验证码与限流 |
| 运行旧版本 | 安装器只补缺。先备份并核对现有改动，确认要升级后再替换对应版本目录 |

在源码根目录执行 `python -B -m unittest discover -s tests` 可运行离线测试。v0.0.1 已在 Windows 验证共享安装、Codex 发现、Claude Code 命令注册和 OpenCLI 1.8.7 的浏览器连接。其他宿主按官方文档给出接入方式，尚未逐一实机验收。
