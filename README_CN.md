> **仅供研究与工程演示，不构成投资建议或证券推荐。**

[English](README.md)

# Investment Ledger

**确定性 AI 股票投研引擎。** Python 负责财务算术、反向 DCF 和经营情景赔率。大模型分析业务、解释假设并提出最强反方论证。

[下载 Lite v0.1.0 源码 ZIP](https://github.com/investment-ledger/investment-ledger/archive/refs/tags/v0.1.0.zip) · [离线快速开始](#60-秒快速开始)

## 在线作品展厅

[打开 GitHub Pages 展厅][showcase] · [贵州茅台](docs/showcase/moutai.html) · [Meta Platforms（英文）](docs/showcase/meta.html) · [能力白皮书](docs/whitepaper.html) · [PDF](docs/Investment_Ledger_Whitepaper.pdf)

[![贵州茅台和 Meta 公开样例，包含现价隐含增速与经营情景赔率图](assets/showcase-charts.png)][showcase]

两份作品是历史研究的脱敏公开版，展示经营分析、时点输入与估值敏感性如何衔接。

![贵州茅台 r72 与 Meta r68 公开样例首屏](assets/showcase-first-screens.png)

![四层系统架构：证据、确定性计算、研究判断与呈现](assets/architecture.png)

## 通用大模型直出 vs Investment Ledger

| 维度 | 通用大模型直出 | Investment Ledger |
| --- | --- | --- |
| 财务算术 | 算式和结果随回答生成 | Python 按冻结输入和显式公式复算 |
| 原始证据 | 引用和数字来源取决于提示词与复核 | Lite 显式列出输入与假设。Pro 提供原件回对和分层溯源 |
| 时间口径 | 依赖提示词和人工检查日期 | Lite 锁定价格日。Pro 增加来源截止日校验 |
| 估值 | 常用单点目标或文字区间 | 多折现率反算增长，并列经营情景收益和赔率临界价 |
| 研究判断 | 同一段生成文本可混合推理和计算 | 大模型基于计算输出解释商业驱动和反证 |
| 交付 | 对话文本 | 计算结果渲染为离线 HTML。Pro 支持有审核记录的发布流程 |

## 60 秒快速开始

在仓库根目录使用 Python 3.11 或更高版本。仅需标准库，无需 `pip install`、联网或 API Key。

```sh
python3 nl.py snapshot --input examples/quickstart/case.json
python3 nl.py expectations --input examples/quickstart/case.json --output out/expectations.json
python3 tools/render_research.py --input out/expectations.json --output out/research.html
```

合成样例价格为 **70.00 美元**，总市值 **7,000.00 百万美元**。在 8%、10%、12% 折现率下，隐含年化税后经营利润增长率分别为 **5.97%、13.88%、20.64%**。条件盈亏比为 **0.61∶1**，两端情景打平所需的乐观端权重为 **62.10%**。**1.5∶1** 和 **2.0∶1** 临界价分别为每股 **59.97** 和 **56.95 美元**。用浏览器直接打开 `out/research.html`。

```sh
python3 nl.py earnings --input examples/quickstart/earnings.json
python3 nl.py sources discover --mcp-config config/free-mcp.example.json
```

[基础架构](references/architecture.md) · [DCF 与赔率公式](references/valuation.md) · [通用免费 MCP 配置](references/free-mcp.md) · [Lite Skill](SKILL.md)

## Open-Core Lite 与 Pro

| 能力 | Lite · Apache-2.0 开源 | Pro · 商业能力 |
| --- | --- | --- |
| 投研方法 | 四步基础研报流和三份导论 | 40 份买方方法手册 |
| 证据 | 公开 MCP 盘点和显式样例输入 | 原件 PDF 逐行回对与分层溯源 |
| 校验 | 基础财报勾稽与估值回算 | 30+ 投研与交付门禁 |
| 专题 | 反向 DCF、经营情景赔率与临界价 | 行业、宏观、冲击和生物医药专题引擎 |
| 打包 | 标准库 CLI 与 Lite Skill | 适配支持的 MCP 宿主的自包含部署包 |
| 团队接入 | 免费公开 MCP 配置样例 | 团队私有数据源定制与集成 |

## 商业授权、Pro 与联系

版本与商业合作动态以 [Investment Ledger 项目主页](https://github.com/investment-ledger) 为准。

<!-- Project contact settings: <YOUR_EMAIL>, <YOUR_SUBSTACK_OR_SITE>, <PRO_WAITLIST_URL> -->

[Apache-2.0 协议](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)

[showcase]: https://investment-ledger.github.io/investment-ledger/
