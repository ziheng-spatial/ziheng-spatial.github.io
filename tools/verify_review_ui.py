#!/usr/bin/env python3
"""校验 static/review 下的复习页面改造：脚本引入完整、md-raw 与渲染管线未被破坏。

检查项（每个页面）：
 1. 恰好 1 处 review-ui.css 链接 + 1 处 review-ui.js（defer），且都位于 </head> 之前；
 2. review-ui.js 位于 KaTeX / auto-render 脚本之后（defer 顺序）；
 3. <script type="text/plain" id="md-raw"> 恰好 1 个（可选 --base 指定 git 基线比对字节一致性）；
 4. 正文 HTML 及 md-raw 扫描：不得出现未渲染的 <rect、<path、<svg 或裸露 <!-- 注释（且 <svg> 内无空行、无 >2 空格缩进、无弯引号属性），且 <code> 标签/反引号行内代码内不得包含成对 $ 公式定界符；
 5. 渲染管线顺序：占位符保护 $$ → $ → marked.parse → 还原 → renderMathInElement；
 6. 相对路径指向的 assets 文件存在。
另检查：全部页面覆盖、总目录页链接均有效、review-ui.js 不含对渲染函数的改写；若存在 public/review 构建产物，一并扫描其正文文本。
用法：py -3 tools/verify_review_ui.py [--base HEAD]
"""
import argparse
from html.parser import HTMLParser
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = REPO / "static" / "review"
DIRS = ["photogrammetry", "gnss", "remote_sensing", "gis"]
RAW_RE = re.compile(rb'<script type="text/plain" id="md-raw">(.*?)</script>', re.S)
CSS_TAG = b'<link rel="stylesheet" href="../assets/review-ui.css">'
JS_TAG = b'<script defer src="../assets/review-ui.js"></script>'
LEAK_TAG_RE = re.compile(r"<(?:rect|path|svg)(?=[\s/>]|$)|<!--", re.I)
HTML_BLOCK_START_RE = re.compile(
    r"^ {0,3}</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|"
    r"col|colgroup|dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|"
    r"form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|"
    r"menuitem|nav|noframes|ol|optgroup|option|p|param|pre|search|section|summary|"
    r"table|tbody|td|tfoot|th|thead|title|tr|track|ul|svg)(?:[\s/>]|$)",
    re.I,
)
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CURLY_QUOTE_RE = re.compile(r"[\u201c\u201d\u2018\u2019]")
SVG_TAG_RE = re.compile(r"<(?:svg|defs|marker|rect|path|line|text|g|circle|ellipse|polygon|polyline)\b[^>]*>", re.I)
SCRIPT_STYLE_RE = re.compile(r"<(?:script|style)\b[^>]*>.*?</(?:script|style)>", re.I | re.S)
CODE_TAG_MATH_RE = re.compile(r"<code\b[^>]*>[^<]*\$[^<\n]+\$[^<]*</code>", re.I)
INLINE_CODE_SPAN_RE = re.compile(r"`[^`\n]+`")
PAIR_DOLLAR_RE = re.compile(r"\$[^$\n]+\$")

# 动态校验：每个课程目录均至少包含 1 个复习页面，且与 index.html 条目数完全一致（可用 --expected 指定固定页数）
errors = []


def err(msg):
    errors.append(msg)
    print("  FAIL:", msg)


def git_show(base, rel):
    r = subprocess.run(["git", "show", f"{base}:{rel}"], cwd=REPO, capture_output=True)
    return r.stdout if r.returncode == 0 else None


class _BodyTextExtractor(HTMLParser):
    """提取 HTML 可见文本节点（跳过 script/style），用于检测转义泄漏的标签文本。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.leaks = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in ("script", "style"):
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag.lower() in ("script", "style") and self.skip_depth > 0:
            self.skip_depth -= 1

    def handle_data(self, data):
        if self.skip_depth == 0:
            m = LEAK_TAG_RE.search(data)
            if m:
                self.leaks.append(m.group(0))


def check_html_body_text(rel, html_text):
    parser = _BodyTextExtractor()
    parser.feed(html_text)
    parser.close()
    if parser.leaks:
        err(f"{rel}: HTML 正文文本中出现未渲染标签 {parser.leaks[0]!r}")


def check_html_code_math(rel, html_text):
    body_only = SCRIPT_STYLE_RE.sub("", html_text)
    for m in CODE_TAG_MATH_RE.finditer(body_only):
        err(f"{rel}: <code> 标签内包含未渲染公式定界符 {m.group(0)!r}")


def check_md_raw_svg_html(rel, md_raw):
    in_fence = False
    fence_char = ""
    fence_len = 0
    in_html_block = False
    in_svg = False

    for lineno, line in enumerate(md_raw.splitlines(), 1):
        fm = FENCE_RE.match(line)
        if fm:
            marker = fm.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and line[fm.end():].strip() == "":
                in_fence = False
            continue
        if in_fence:
            continue

        for sp in INLINE_CODE_SPAN_RE.finditer(line):
            if PAIR_DOLLAR_RE.search(sp.group(0)):
                err(f"{rel}: md-raw 第 {lineno} 行：反引号行内代码内包含成对 $ 公式定界符 {sp.group(0)!r}")
        cm = CODE_TAG_MATH_RE.search(line)
        if cm:
            err(f"{rel}: md-raw 第 {lineno} 行：<code> 标签内包含成对 $ 公式定界符 {cm.group(0)!r}")

        if line.strip() == "":
            if in_svg:
                err(f"{rel}: md-raw 第 {lineno} 行：<svg> 内部存在空行，会中断 HTML 块解析")
            in_html_block = False
            continue

        if not in_html_block and HTML_BLOCK_START_RE.match(line):
            in_html_block = True

        if re.search(r"<svg(?:\s|>|$)", line, re.I):
            in_svg = True

        if not in_html_block:
            m = LEAK_TAG_RE.search(line)
            if m:
                err(f"{rel}: md-raw 第 {lineno} 行：HTML 块外出现未渲染风险标签 {m.group(0)!r}")

        if in_svg:
            if "<!--" in line:
                err(f"{rel}: md-raw 第 {lineno} 行：<svg> 内部不允许出现裸露注释 <!--")
            leading_spaces = len(line) - len(line.lstrip(" "))
            if line.startswith("\t") or leading_spaces > 2:
                err(f"{rel}: md-raw 第 {lineno} 行：<svg> 内部行首缩进超过 2 空格")
            for tag_m in SVG_TAG_RE.finditer(line):
                if CURLY_QUOTE_RE.search(tag_m.group(0)):
                    err(f"{rel}: md-raw 第 {lineno} 行：SVG 标签属性包含弯引号")

        if in_svg and re.search(r"</svg>", line, re.I):
            in_svg = False

    if in_svg:
        err(f"{rel}: md-raw 中存在未闭合的 <svg> 标签")


def check_page(p, base):
    rel = p.relative_to(REPO).as_posix()
    data = p.read_bytes()
    head_end = data.find(b"</head>")

    for tag, name in ((CSS_TAG, "review-ui.css"), (JS_TAG, "review-ui.js")):
        n = data.count(tag)
        if n != 1:
            err(f"{rel}: {name} 引入次数为 {n}（应为 1）")
        elif data.find(tag) > head_end:
            err(f"{rel}: {name} 不在 <head> 内")

    j = data.find(JS_TAG)
    for lib in (b"katex.min.js", b"auto-render.min.js", b"marked.min.js"):
        k = data.find(lib)
        if k < 0:
            err(f"{rel}: 缺少 {lib.decode()}")
        elif 0 <= j < k:
            err(f"{rel}: review-ui.js 出现在 {lib.decode()} 之前")

    raws = RAW_RE.findall(data)
    if len(raws) != 1:
        err(f"{rel}: md-raw 数量为 {len(raws)}（应为 1）")
    elif not raws[0].strip():
        err(f"{rel}: md-raw 为空")

    if base:
        baseline = git_show(base, rel)
        if baseline is not None:
            # core.autocrlf=true 时 git 对象为 LF，工作区为 CRLF：统一换行后再逐字节比对
            baseline = baseline.replace(b"\r\n", b"\n")
            data_n = data.replace(b"\r\n", b"\n")
        if baseline is None:
            print(f"  warn: {rel} 在 {base} 中不存在，跳过基线比对")
        else:
            braws = RAW_RE.findall(baseline)
            if len(braws) != 1 or (raws and braws[0] != raws[0].replace(b"\r\n", b"\n")):
                err(f"{rel}: md-raw 内容与基线不一致")
            stripped = data_n.replace(CSS_TAG + b"\n", b"", 1).replace(JS_TAG + b"\n", b"", 1)
            baseline_stripped = baseline.replace(CSS_TAG + b"\n", b"", 1).replace(JS_TAG + b"\n", b"", 1)
            if stripped != baseline_stripped:
                err(f"{rel}: 去除新增引入后与基线不一致（原有内容被改动）")

    text = data.decode("utf-8")
    check_html_body_text(rel, text)
    check_html_code_math(rel, text)
    if raws:
        check_md_raw_svg_html(rel, raws[0].decode("utf-8"))
    inline = text[text.find("</script>", text.find('id="md-raw"')):]
    order = [
        'replace(/\\$\\$([\\s\\S]*?)\\$\\$/g',
        'replace(/\\$([^\\$\\n]+?)\\$/g',
        "marked.parse(",
        "KATEXMATHBLOCK(\\d+)END",
        "KATEXMATHINLINE(\\d+)END",
        "renderMathInElement(",
    ]
    pos = -1
    for s in order:
        q = inline.find(s, pos + 1)
        if q < 0:
            err(f"{rel}: 渲染管线缺少/乱序: {s}")
            break
        pos = q

    for asset in ("review-ui.css", "review-ui.js"):
        if not (p.parent.parent / "assets" / asset).is_file():
            err(f"{rel}: assets/{asset} 不存在")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="", help="可选：与指定 git 基线逐字节比对（如 HEAD），默认跳过")
    ap.add_argument("--expected", type=int, default=0, help="可选：显式指定预期总页数，0 表示按各课程目录动态检测")
    args = ap.parse_args()
    base = args.base

    pages = []
    for d in DIRS:
        d_pages = sorted((ROOT / d).glob("*.html"))
        if not d_pages:
            err(f"课程目录 {d} 下未发现任何复习页面")
        pages.extend(d_pages)
    print(f"发现复习页面 {len(pages)} 个（按 {len(DIRS)} 个课程目录动态统计）")
    if args.expected > 0 and len(pages) != args.expected:
        err(f"页面总数为 {len(pages)}（应为 {args.expected}）")
    for p in pages:
        print("check", p.relative_to(ROOT).as_posix())
        check_page(p, base)

    js = (ROOT / "assets" / "review-ui.js")
    css = (ROOT / "assets" / "review-ui.css")
    if not js.is_file() or not css.is_file():
        err("assets 公共文件缺失")
    else:
        jt = js.read_text(encoding="utf-8")
        if re.search(r"renderMathInElement\s*=|window\.marked\s*=|marked\.parse\s*=", jt):
            err("review-ui.js 不应改写 renderMathInElement / marked")
        if "MutationObserver" not in jt:
            err("review-ui.js 缺少渲染完成后挂载逻辑")

    idx = ROOT / "index.html"
    it = idx.read_text(encoding="utf-8")
    hrefs = re.findall(r'class="item" href="([^"]+)"', it)
    if len(hrefs) != len(pages):
        err(f"index.html 条目数 {len(hrefs)} != 页面数 {len(pages)}")
    for h in hrefs:
        if not (ROOT / h).is_file():
            err(f"index.html 链接失效: {h}")

    public_review = REPO / "public" / "review"
    if public_review.is_dir():
        built_pages = sorted(public_review.rglob("*.html"))
        for bp in built_pages:
            brel = bp.relative_to(REPO).as_posix()
            btext = bp.read_text(encoding="utf-8")
            check_html_body_text(brel, btext)
            check_html_code_math(brel, btext)
            bm = RAW_RE.search(bp.read_bytes())
            if bm:
                check_md_raw_svg_html(brel, bm.group(1).decode("utf-8"))

    print()
    if errors:
        print(f"校验失败：{len(errors)} 个问题")
        return 1
    print("校验通过：全部 %d 个页面均已引入公共资源，渲染管线与内嵌 SVG/HTML 块均完整合规。" % len(pages))
    return 0


if __name__ == "__main__":
    sys.exit(main())
