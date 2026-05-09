# English Blog Translator

一个 Claude Skill：把任意英文博客 URL 抓取为本地 Markdown，并翻译为高质量中文。

## 功能

三步固定流程，每步产物明确：

| 步骤 | 执行方式 | 输入 | 产出 |
|---|---|---|---|
| 1. 抓取 | Python 脚本（trafilatura） | URL | `<domain>/<slug>.md`（英文） |
| 2. 翻译 | Claude 直接执行（固定 prompt） | 英文 MD | `<domain>/中译-<slug>.md`（初译） |
| 3. 润色 | Claude 直接执行（固定 prompt + 术语表） | 英文 MD + 初译 | 同上文件覆盖（最终稿） |

## 输出结构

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

## 命名规则

- **域名**：`https://www.anthropic.com/x` → `anthropic.com`（去 `www.`，保留独立子域名如 `blog.langchain.dev`）
- **Slug**：标题优先 → 去停用词（the/a/of/and/to/in/on/...）→ 取 2-6 个最具信息量的词 → kebab-case
- **降级**：标题为空 / 全中文 / 全停用词时 → URL 末段路径 → 同样规则做 slug
- **兜底**：`untitled-blog`

## 安装

把目录放到 Claude Code 的 skills 路径下：

```bash
# 用户级
cp -r english-blog-translator ~/.claude/skills/

# 或项目级
cp -r english-blog-translator <your-project>/.claude/skills/
```

首次使用前装依赖：

```bash
pip install trafilatura requests
```

## 使用

任意一句触发：

- 「把 https://example.com/blog/post 翻译成中文」
- 「下载这篇英文文章并翻译，保存到 ./blogs/」
- 「英译中：https://...」

Claude 会自动调用脚本抓取，再按内置 prompt 翻译并润色。

## 目录结构

```
english-blog-translator/
├── SKILL.md                          # 主入口：触发器 + 三步流程 SOP
├── scripts/
│   └── fetch_blog.py                 # 步骤一：URL → 英文 Markdown
└── references/
    ├── translate-prompt.md           # 步骤二：翻译 prompt
    ├── polish-prompt.md              # 步骤三：润色 prompt
    └── glossary.md                   # 术语表
```

## 自定义

- **修改翻译风格**：编辑 `references/translate-prompt.md`
- **修改润色规则**：编辑 `references/polish-prompt.md`
- **维护术语表**：编辑 `references/glossary.md`，增删行即可

## 已知限制

- **JS 渲染 SPA**：trafilatura 抓不到正文 → 脚本会报错并提示
- **付费墙 / 登录墙**：抓出的 MD 通常很短，会触发提醒
- **微信公众号防盗链**：部分文章取不到正文，按异常处理

## License

MIT
