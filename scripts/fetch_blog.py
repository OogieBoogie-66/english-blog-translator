#!/usr/bin/env python3
"""
fetch_blog.py — 抓取英文博客并保存为 Markdown

用法：
    python fetch_blog.py <URL> [--out-dir <项目根目录>]

行为：
    1. 用 trafilatura 抓正文，输出 Markdown
    2. 提取站点域名 → 作为子目录
    3. 提取页面标题（首选）/ URL 末段（降级） → kebab-case 2-6 词 → 文件名
    4. 落盘到 <out-dir>/<domain>/<slug>.md
    5. stdout 打印最终文件路径，stderr 打印诊断信息

依赖：
    pip install trafilatura

退出码：
    0  成功
    1  抓取失败（网络 / 解析 / 内容为空）
    2  参数错误
"""

import argparse
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

try:
    import trafilatura
    from trafilatura.settings import use_config
except ImportError:
    print("ERROR: 缺少依赖 trafilatura。请运行：pip install trafilatura", file=sys.stderr)
    sys.exit(2)

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


# ---------- 工具函数 ----------

STOPWORDS = {
    "the", "a", "an", "of", "and", "to", "in", "on", "for", "with",
    "is", "are", "was", "were", "be", "by", "at", "as", "or", "from",
    "this", "that", "it", "its", "i", "you", "we", "they",
}


def extract_domain(url: str) -> str:
    """github.com / blog.langchain.dev / mp.weixin.qq.com"""
    netloc = urlparse(url).netloc.lower()
    # 去 www. 前缀，其它子域名保留（blog.x.com 算独立站点）
    if netloc.startswith("www."):
        netloc = netloc[4:]
    if not netloc:
        raise ValueError(f"无法从 URL 提取域名: {url}")
    return netloc


def slugify(text: str, max_words: int = 6, min_words: int = 2) -> str:
    """
    文本 → kebab-case，2-6 个最具信息量的词。
    - 仅保留 ASCII 字母数字
    - 去停用词
    - 截断到 max_words
    """
    # 全转小写，非字母数字 → 空格
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", text.lower()).strip()
    if not cleaned:
        return ""
    words = cleaned.split()
    # 去停用词，但若全是停用词则保留
    content_words = [w for w in words if w not in STOPWORDS]
    if not content_words:
        content_words = words
    # 截到 max_words
    selected = content_words[:max_words]
    if len(selected) < min_words and len(words) >= min_words:
        # 内容词不够，补回原始词序的前几个
        selected = words[: max(min_words, len(selected))]
    return "-".join(selected)


def derive_slug(title: str | None, url: str) -> str:
    """标题优先；失败/为空/纯非ASCII → 降级 URL 末段路径"""
    # 尝试标题
    if title:
        slug = slugify(title)
        if slug and len(slug) >= 2:
            return slug
    # 降级：URL 路径末段
    path = urlparse(url).path.strip("/")
    if path:
        last_segment = path.split("/")[-1]
        # 去扩展名 .html .htm .md
        last_segment = re.sub(r"\.(html?|md|php|aspx?)$", "", last_segment, flags=re.IGNORECASE)
        slug = slugify(last_segment)
        if slug and len(slug) >= 2:
            return slug
        # 再降级：用整段路径
        slug = slugify(path)
        if slug:
            return slug
    # 终极降级
    return "untitled-blog"


def fetch_and_extract(url: str) -> tuple[str, str | None]:
    """
    返回 (markdown_content, title)。失败抛 RuntimeError。
    优先 trafilatura.fetch_url；失败则 requests 兜底。
    """
    config = use_config()
    config.set("DEFAULT", "DOWNLOAD_TIMEOUT", "30")
    config.set("DEFAULT", "USER_AGENTS", USER_AGENT)

    downloaded = trafilatura.fetch_url(url, config=config)

    # Fallback: 部分站点对 trafilatura 默认 UA 不友好
    if not downloaded and HAS_REQUESTS:
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*"},
                timeout=30,
                allow_redirects=True,
            )
            if resp.status_code == 200 and resp.text:
                downloaded = resp.text
        except Exception as e:
            print(f"WARN: requests fallback 也失败: {e}", file=sys.stderr)

    if not downloaded:
        raise RuntimeError(f"无法下载页面: {url}")

    # 提取正文为 markdown
    md = trafilatura.extract(
        downloaded,
        output_format="markdown",
        include_links=True,
        include_images=True,
        include_tables=True,
        include_formatting=True,
        with_metadata=False,
        config=config,
    )
    if not md or not md.strip():
        raise RuntimeError("提取的正文为空，可能是 JS 渲染页面或无主体内容。")

    # 单独取元数据拿标题
    title = None
    try:
        metadata = trafilatura.extract_metadata(downloaded)
        if metadata is not None:
            title = getattr(metadata, "title", None)
    except Exception:
        pass

    return md, title


# ---------- 主流程 ----------

def main():
    parser = argparse.ArgumentParser(description="抓取英文博客 → Markdown")
    parser.add_argument("url", help="博客 URL")
    parser.add_argument(
        "--out-dir", default=".",
        help="项目根目录（默认当前目录）"
    )
    args = parser.parse_args()

    url = args.url.strip()
    if not url.startswith(("http://", "https://")):
        print(f"ERROR: URL 必须以 http:// 或 https:// 开头", file=sys.stderr)
        sys.exit(2)

    # 1. 抓取
    try:
        markdown_body, title = fetch_and_extract(url)
    except Exception as e:
        print(f"ERROR: 抓取失败 — {e}", file=sys.stderr)
        sys.exit(1)

    # 2. 域名 + slug
    try:
        domain = extract_domain(url)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    slug = derive_slug(title, url)

    # 3. 组装 markdown（顶部加元信息）
    header_lines = []
    if title:
        header_lines.append(f"# {title}")
    header_lines.append(f"> Source: {url}")
    header_lines.append("")
    full_md = "\n".join(header_lines) + "\n" + markdown_body

    # 4. 落盘
    out_dir = Path(args.out_dir).resolve() / domain
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{slug}.md"
    out_path.write_text(full_md, encoding="utf-8")

    # 5. 输出
    print(f"INFO: domain={domain}", file=sys.stderr)
    print(f"INFO: title={title or '(无)'}", file=sys.stderr)
    print(f"INFO: slug={slug}", file=sys.stderr)
    print(f"INFO: words={len(markdown_body.split())}", file=sys.stderr)
    # stdout 只输出最终路径，方便管道
    print(str(out_path))


if __name__ == "__main__":
    main()
