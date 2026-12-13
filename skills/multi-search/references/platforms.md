# 平台接入、引用与反馈复核

以下命令从用户的 `~/.agents/skills/multi-search` 执行，使用 Python 3.10+ 标准库。脚本不读取浏览器凭据、不自动登录、不保存原始内容。仅在用户选择 `--opencli` 或 `--open` 时调用外部工具打开网页。

## 登录入口

| 用户意图 | 操作 |
|---|---|
| “小红书、抖音怎么登录” | `python scripts/evidence.py login 小红书 抖音 --status`，先说检索浏览器名称，再给代开选项和备用链接 |
| “查看所有登录入口” | `python scripts/evidence.py login`，按需分组展示。需要独立入口页时用 `login --html` 输出 UTF-8 HTML，在检索浏览器中打开 |
| “帮我打开 X 和知乎登录页” | 若本次检索用 OpenCLI，执行 `python scripts/evidence.py login X 知乎 --opencli`，已知原配置时追加 `--profile 原配置ID`，每站单独开新标签 |
| “小红书已登录” | 若有待恢复任务，只重试小红书上次受阻的操作一次。没有待恢复操作时不试搜、不宣称已验证 |

平台名按独立参数传入，支持中文名或站点标识。只展示目录时不要要求全部登录。打开失败时保留可点击入口，说明应在哪个窗口操作，不自动换浏览器。打开成功只代表发出了打开请求。用户只需在官网扫码或完成验证，不索取密码、验证码、Cookie 或登录截图。

## 一次汇总，同一窗口恢复

用第一次需要的查询判断访问情况。正常时不要调用浏览器检测，不消耗额外检索额度。同一任务内由 Agent 记住原只读操作、配置、已提醒和跳过的平台，不落盘、不在聊天展示内部配置 ID 或敏感链接。不同工具或浏览器配置分别处理。浏览器名称不确定时说“请在我打开的新窗口登录”，不能猜是 Chrome。

1. 用 `screen` 返回的 `check` 或上游明确错误码组装 `平台:操作:状态`。仅传本轮任务各目标的最新状态。以下为示例，实际操作只用真实记录。已指定 OpenCLI 配置时从首次提示开始传 `--profile`。脚本只读本机 OpenCLI 连接和配置，在 Windows 同时识别 HTTPS 默认浏览器。若配置不明或断开，不转到默认浏览器。用 `opencli profile list` 确认原配置，仍无法定位时提示用户恢复原连接。

```sh
python scripts/evidence.py report 小红书:search:OK 小红书:comments:AUTH_REQUIRED 抖音:search:AUTH_REQUIRED 微博:search:NOT_FOUND
```

2. 先说浏览器名称和使用新窗口的提示，再展示表格、缺口的影响及回复选项。用户选“全部打开”时用同一批记录追加 `--opencli --profile 原配置ID`。只开明确要求登录且未跳过的站点，验证码在原页面完成。只选部分平台时筛掉其他记录。仅给官网备用链接时提醒不要使用另一个浏览器。
3. 用户回复“已登录”后，运行 `python scripts/evidence.py login --status --profile 原配置ID`。退出码为零才用 `opencli --profile 原配置ID` 加原参数重读该平台受阻内容一次，复用返回结果，不额外试搜。若本人完成验证码，同样只复查原操作。没有原操作时不声称已恢复。不要自动重复提交 AI 问题。
4. 原结果通过下文的 `screen` 路径验证。只有 `check=OK` 且内容确属目标时才说该操作已恢复。搜索检查标题或摘要和链接，详情与评论检查正文，AI 引用检查链接。只有评论数、空数组、页面外壳、广告或登录页均不能算真实反馈。仍失败时说明缺口，不循环提示。最终报告区分已恢复、仍受限、已跳过的操作。

AI Search Hub 在它已有的独立窗口中按提示登录。Last30Days 依来源及授权方式处理，Agent Reach 仅显式调用时使用自己的会话。不得把这些工具的错误交给 OpenCLI 批量打开。

## 先看目标操作是否成功

将第一次需要的查询作为访问检查。未探测不代表没登录。用 `opencli <站点> <命令> --help` 查本机参数。正文、评论和 AI 提问分开判断。出现失败不要重复搜，依据错误码处理。

```sh
python scripts/evidence.py screen xiaohongshu comments --error AUTH_REQUIRED
python scripts/evidence.py login xiaohongshu weibo
```

受限提示中直接给出受影响平台的官网链接、缺失的操作和对结论的影响。未收录站点先核对其官方入口。仅当用户要求打开且默认浏览器就是检索会话时使用 `--open`。AI Search Hub 使用独立配置时在它的窗口登录。网页登录不证明 GitHub CLI、Discord Bot 或 Last30Days 的独立授权可用。

> 本次使用 Google Chrome 检索，直接点链接可能进入默认的 Edge。小红书笔记可读，评论需登录，暂时无法核对跟帖中的使用体验。回复「打开小红书」后，请在我打开的新标签页用小红书 App 扫码，再回复「已登录」。也可以回复「跳过小红书」或「仅公开资料」。我会继续核对其他已授权来源。

- 仅当用户指定的必需资料被卡住时等待选择，其他缺口合并提醒一次。用户跳过的渠道本次不再催促。恢复时只重读失败的操作一次，仍失败则报告现状。登录过期重新提示。
- `AUTH_REQUIRED` 通常需要登录。抖音适配器可能将验证码也归到此类。验证由本人完成。权限不足、浏览器未连接、接口额度耗尽分别解释，不要求反复登录。Discord Bot 需要独立的频道授权。
- 微博 `NOT_FOUND`、`EMPTY_RESULT`、空数组均保留为原因未确认。仅当平台明确显示无匹配时使用 `NO_MATCH`。提示词、帖子正文含“请登录”不算访问错误。
- 确认同一操作能读取目标字段后，才能称已覆盖。不声称搜遍全站。补查后仅更新受影响结论。

## 原生 AI 只用于发现缺口

同一问题选一个入口。免费资格、模型和额度以当前账号页面为准，未核实不承诺免费。用户要求免费时遇到付费提示停止该渠道，不开通订阅、云计费或尝试消费接口额度。送出问题前确认已获授权，仅用可公开的关键词。

| 渠道 | 入口及限制 | 可追溯信息 |
|---|---|---|
| 小红书点点 | [小红书](https://www.xiaohongshu.com/explore)登录后可使用本机支持的 `opencli xiaohongshu ask`。这是对外提交问题的写操作 | [适配器说明](https://github.com/jackwener/OpenCLI/blob/main/docs/adapters/browser/xiaohongshu.md)中的 `sources[]`。即使有答案也可能没有引用 |
| 百度 | [百度首页](https://www.baidu.com/)搜索框中查看 AI 入口，以页面实际显示为准。网页与云接口分开 | 已有授权的[智能搜索生成](https://ai.baidu.com/ai-doc/AppBuilder/amaxd2det)非流式结果取 `references[]`。仅有片段时回到站点。另见[云服务计费入口](https://cloud.baidu.com/product/ai-search.html) |
| 微博智搜 | [微博](https://weibo.com/)登录后，在搜索框查看智搜或搜索结果的智搜标签，参见[官方说明](https://www.weibo.com/wbsearch)。界面无入口就记录未覆盖 | 逐条定位智搜引用的微博。普通 `weibo search` 和 `weibo post` 可回查，不能声称调用了智搜 |
| 其他 | Gemini、Grok、豆包、元宝等按具体问题选一个。OpenCLI 和 AI Search Hub 不重复问同一产品 | 仅有回答而找不到原始资料时，保留为待查线索 |

## 本地筛选

每次只传一个平台、同类的一批 JSON。示例适用于 PowerShell 7 UTF-8 会话，先检查上游退出码。错误用上面的错误码命令处理，勿把 stderr 混入 JSON。保留已有结果，避免为了筛选重新请求。

```powershell
$rows = opencli xiaohongshu search "扫地机 卡毛" --limit 5 -f json
if ($LASTEXITCODE -eq 0) { $rows | python scripts/evidence.py screen xiaohongshu search }
```

从原始数组按输出的 `row`（从 1 开始）选取需要深读的项。将完整链接仅用于本机原工具，不把带令牌链接写入报告。下例的 `$full` 来自已选条目的原始 URL，`$public` 是该条去除令牌的公开 URL。不要从摘要拼造链接。

```powershell
$note = opencli xiaohongshu note $full -f json
if ($LASTEXITCODE -eq 0) { $note | python scripts/evidence.py screen xiaohongshu detail --parent $public }
$comments = opencli xiaohongshu comments $full --limit 10 -f json
if ($LASTEXITCODE -eq 0) { $comments | python scripts/evidence.py screen xiaohongshu comments --parent $public }
```

已获准使用点点时，普通搜索和 AI 发现按需选一。AI 入口不接受内部文档、账号信息或原始带令牌链接。

```powershell
$answer = opencli xiaohongshu ask "扫地机卡毛有哪些实测笔记" --source-limit 5 -f json
if ($LASTEXITCODE -eq 0) { $answer | python scripts/evidence.py screen xiaohongshu ai }
```

- `screen baidu ai` 同样可读既有百度非流式 JSON。其他 AI 若只有可见链接，按实际引用整理为 `[{"title":"原文标题","url":"原文地址"}]` 用 `search` 筛选，写明发现途径。不要将回答正文当原文。
- `detail` 支持 OpenCLI 小红书笔记、微博原帖的 field/value 数组。`comments` 支持包含 author/user、text/content、time/date 的数组。其他来源转为相同字段再传入，保留实际的商业标记、转发信息和原始 URL。一个批次的 `--parent` 只用于同一原帖。清理后链接如丢失必要定位参数，回查并补上安全公开的定位信息，否则不采用。
- `processed_at` 是处理时间。检索时另记查阅日期，时间值保留原始精度。小红书搜索日期可能由笔记 ID 推算，不能冒充原文发布日期。相对时间保留原词并注明查阅日期。

## 广告与来源复核

只把独立消费者自己使用、购买或退换的具体体验纳入真实反馈。市场调研仍可单列品牌宣传用于分析卖点，不得与用户样本混算。

| 脚本状态 | 如何处理 |
|---|---|
| excluded | 明确商业标志、广告、赞助、赠品或其他披露，排除。只保留原批次序号和原因 |
| hold | 疑似带货、返现、引流，缺作者或原文，或同批不同作者复制长文案。默认不纳入。对“商家诱导好评返现，我拒绝了”等反例回看上下文，确认非推广再说明改判依据。脚本以去标点后至少 24 个字母、数字或汉字的相同正文作为复核提示，阈值未经真实样本校准 |
| lead | 搜索结果和 AI 引用只供定位。必须另读正文 |
| duplicate | 同批相同记录跳过。另查跨平台同源、同作者复发和批量模板，不当作多个独立案例 |
| candidate | **仍需逐条复核**。确认原帖、商家身份、合作标签、商品卡、图片字幕、置顶评论、返利链接和上下文。账号或文本疑似批量铺稿、只复述广告、证据不足时隔离 |

没有商业标签、自称“自购无广”、高赞或负面态度都不足以证明独立。广告帖下的评论要另核实，不能直接算独立样本。无法查看关键上下文时明示“独立性未核实”，不计入。取样依据可参考[市场监管总局《互联网广告管理办法》第九条](https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/fgs/art/2023/art_d93a579afd45413e8576e4623fab348f.html)及[FTC 对赠品和关联关系的说明](https://www.ftc.gov/business-guidance/resources/disclosures-101-social-media-influencers)。筛选服务于研究取样，不作法律定性。

交付时分别列出候选笔记数、已读笔记数和已读评论数。按同一统计单位给出明确排除、疑似或无法核实、重复、最终纳入数与理由，未读不进分母。每个结论关联编号。来源明细用「编号｜平台与原文链接｜作者或公开标题｜发布/查阅日期｜定位与支持内容」。无评论直链时以原帖、公开昵称或匿名标识、时间和短摘共同定位，注明无直链，切勿把批次行号当作评论 ID。无合格样本时明确报告，不能用广告或 AI 总结填充。
