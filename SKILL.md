---
name: english-blog-translator
description: 将任意英文博客 URL 转换为本地 Markdown 文件，并翻译为高质量中文。用户提供 URL 即触发此技能。任何时候用户说「翻译这篇英文博客」「把这个 URL 翻成中文」「下载这篇英文文章」「转换成中文 Markdown」「保存博客」「英译中」，或贴出英文博客链接并表达想要中文版的意图，都使用此技能，即使没有显式说「翻译」二字。涵盖 GitHub、Medium、Substack、个人博客、技术媒体等绝大多数英文博客站点。
---

# English Blog Translator（英文博客翻译）

## 技能概述

将英文博客抓取为 Markdown 并翻译为中文。**三步固定流程**，每步产物明确：

| 步骤 | 执行方式 | 输入 | 产出 |
|---|---|---|---|
| 1. 抓取 | Python 脚本 | URL | `<domain>/<slug>.md`（英文） |
| 2. 翻译 | Claude 直接执行 | 英文 MD | `<domain>/中译-<slug>.md`（初译） |
| 3. 润色 | Claude 直接执行 | 英文 MD + 初译 | 同上文件覆盖（最终稿） |

## 触发条件

用户提供任意一个英文博客 URL 并表达「想要中文版 / 翻译 / 保存为本地 Markdown」时使用本技能。

## 执行步骤

### 第 0 步：明确项目根目录

询问用户保存位置（如未指定）。默认 `./blogs/`。后续所有路径相对此根目录。

### 第 1 步：抓取英文博客

调用本技能附带的脚本：

```bash
python <skill-path>/scripts/fetch_blog.py <URL> --out-dir <项目根目录>
```

**脚本行为**（已内置，无需关心实现）：
- 用 trafilatura 抓正文 → Markdown，含 requests UA 兜底
- 自动从 URL 提取 `<domain>`（去 `www.` 前缀）
- 标题优先做 slug；标题不可用降级 URL 末段
- slug 规则：去停用词 → 取 2-6 个最具信息量的词 → kebab-case
- 输出：`<项目根目录>/<domain>/<slug>.md`
- stdout 输出最终路径，stderr 输出诊断信息

**依赖**：首次使用需安装 `pip install trafilatura requests`

**异常处理**：
- 退出码 1：抓取失败（网络问题或 JS 渲染页面）→ 告知用户，建议手动保存 HTML 后用其他方式处理
- 退出码 2：参数或依赖问题

### 第 2 步：翻译

读取第 1 步产出的英文 Markdown 文件，按 `references/translate-prompt.md` 的规则翻译为中文。

**关键规则**（脱开看 prompt 文件细节）：
- 保留全部 Markdown 结构、代码块、链接、图片
- 代码块**内容**不翻译，只翻**注释**
- 专有名词（公司、产品、库、API）保留英文
- 缩写首次出现给「中文（英文）」
- 中英文之间空格
- 这一轮追求准确度，宁直译不过度意译

将翻译结果保存到 `<同目录>/中译-<slug>.md`。

> 详见 `references/translate-prompt.md`

### 第 3 步：润色

读取英文原文 + 第 2 步初译稿，按 `references/polish-prompt.md` 的规则润色，**覆盖**初译稿文件。

**关键规则**：
- 以英文原文为准修正误译
- 去翻译腔（拆长句、改主动、删冗余短语）
- 按 `references/glossary.md` 统一术语
- 不改写原意

> 详见 `references/polish-prompt.md` 和 `references/glossary.md`

## 输出文件结构

```
<项目根目录>/
└── <domain>/
    ├── <slug>.md          # 英文版
    └── 中译-<slug>.md     # 中文最终版
```

例：
```
blogs/
└── github.com/
    ├── how-to-debug-with-copilot.md
    └── 中译-how-to-debug-with-copilot.md
```

## 命名规则细节

**域名提取**：
- `https://github.blog/foo` → `github.blog`
- `https://www.anthropic.com/news/x` → `anthropic.com`（去 `www.`）
- `https://blog.langchain.dev/post` → `blog.langchain.dev`（保留独立子域名）

**Slug 提取**（标题优先）：
- 全转小写，非字母数字 → 空格
- 去停用词：the, a, an, of, and, to, in, on, for, with, is, are, ...
- 取前 6 个最具信息量的词
- 内容词不足 2 个时回退到原始词序

**标题不可用时**（标题为空 / 全中文 / 全停用词）：
- 取 URL 末段路径段，去 `.html/.htm/.md/.php` 扩展名
- 同样规则做 slug
- 终极兜底：`untitled-blog`

## 完整调用示例

用户：「把 https://example.com/blog/post 翻译成中文，保存到当前目录」

执行：

```bash
# 第 1 步
python <skill-path>/scripts/fetch_blog.py "https://example.com/blog/post" --out-dir .
# 输出: ./example.com/some-slug.md
```

读 `./example.com/some-slug.md`，按 `references/translate-prompt.md` 翻译，写入 `./example.com/中译-some-slug.md`。

读英文原文 + 中文初译，按 `references/polish-prompt.md` + `references/glossary.md` 润色，覆盖中文文件。

完成后向用户报告：
- 英文版路径
- 中文版路径
- 字数统计

## 边界情况处理

- **付费墙 / 登录墙**：trafilatura 会拿到登录页内容，提取出来可能很短或没价值。检查抓出的 MD 长度，若 < 200 词，提醒用户该页面可能需登录。
- **JS 渲染 SPA**：抓不到正文，脚本会报错。告知用户该站点需要浏览器渲染，建议手动保存 HTML 后改用其他工具。
- **超长博客（>10000 词）**：翻译时分段进行，避免一次性输出过长。每段保持上下文连贯（保留前文最后 2-3 句作为衔接锚点）。
- **微信公众号**（mp.weixin.qq.com）：trafilatura 通常能处理，但部分文章因防盗链取不到正文，遇到时按上述异常处理。
- **同名文件已存在**：直接覆盖（用户重新抓取多半是想更新版本）。如需保留旧版本，由用户在调用前自行备份。
