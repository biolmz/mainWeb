# -*- coding: utf-8 -*-
"""
optimize_pages.py — 全站页面加载优化批处理脚本（幂等，可重复运行）

做三件事：
  1. Google Fonts 样式表改为非阻塞异步加载（media="print" + onload 切换），
     并补 preconnect / dns-prefetch 提示与 noscript 回退。
  2. 把 <img src="data:image/png;base64,..."> 这类内联图片提取到所在目录的
     assets/ 下（按内容哈希命名、自动去重），替换为外链。
  3. 给缺少 loading 属性的 <img> 补 loading="lazy" decoding="async"。

用法：python scripts/optimize_pages.py [--dry-run]
"""
import base64
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {'.git', '.workbuddy', '.claude', 'node_modules', 'vendor'}
FONT_RE = re.compile(
    r'<link\b[^>]*href="(https://fonts\.googleapis\.com[^"]*)"[^>]*rel="stylesheet"[^>]*>'
)
FONT_HREF_RE = re.compile(r'href="(https://fonts\.googleapis\.com[^"]*)"')
B64_IMG_RE = re.compile(
    r'<img\b[^>]*\bsrc=(["\'])data:image/(png|jpeg|jpg|gif|webp);base64,([A-Za-z0-9+/=\s]+?)\1[^>]*>'
)
IMG_TAG_RE = re.compile(r'<img\b[^>]*>', re.I)


def has_media_attr(tag: str) -> bool:
    return re.search(r'\bmedia\s*=', tag) is not None


def fix_fonts(html: str) -> tuple[str, int]:
    """字体样式表异步化 + 提示链接 + noscript 回退。返回 (新html, 改动数)。"""
    changed = 0
    converted_hrefs = []

    def repl(m):
        nonlocal changed
        tag = m.group(0)
        href = FONT_HREF_RE.search(tag).group(1)
        if has_media_attr(tag):
            return tag
        changed += 1
        converted_hrefs.append(href)
        # 原有属性顺序不定，把 async 属性插到标签收尾前
        return tag[:-1] + ' media="print" onload="this.media=\'all\'">'

    html = FONT_RE.sub(repl, html)

    if converted_hrefs:
        # preconnect / dns-prefetch（页面还没有时才补）
        if 'rel="preconnect" href="https://fonts.googleapis.com"' not in html:
            first_href = converted_hrefs[0]
            idx = html.find(first_href)
            tag_start = html.rfind('<', 0, idx)
            hints = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
                     '    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n    ')
            html = html[:tag_start] + hints + html[tag_start:]
        # noscript 回退（页面完全没有 noscript 时才补）
        if '<noscript>' not in html:
            links = ' '.join(
                f'<noscript><link href="{h}" rel="stylesheet"></noscript>'
                for h in converted_hrefs
            )
            first_tag = FONT_RE.search(html)
            if first_tag:
                html = html.replace(first_tag.group(0),
                                    first_tag.group(0) + '\n    ' + links, 1)
    return html, changed


def extract_base64_images(html: str, page_path: str) -> tuple[str, int]:
    """内联 base64 图片 → assets/ 外链文件。返回 (新html, 提取数)。"""
    page_dir = os.path.dirname(page_path)
    assets_dir = os.path.join(page_dir, 'assets')
    count = 0
    cache = {}

    def repl(m):
        nonlocal count
        quote, ext, data = m.group(1), m.group(2).lower(), m.group(3)
        if ext == 'jpg':
            ext = 'jpeg'
        try:
            raw = base64.b64decode(data, validate=False)
        except Exception:
            return m.group(0)
        digest = hashlib.md5(raw).hexdigest()[:10]
        fname = f'img-{digest}.{ext if ext != "jpeg" else "jpg"}'
        rel = f'assets/{fname}'
        if digest not in cache:
            os.makedirs(assets_dir, exist_ok=True)
            with open(os.path.join(assets_dir, fname), 'wb') as f:
                f.write(raw)
            cache[digest] = True
        count += 1
        tag = m.group(0)
        # 替换 src
        tag = re.sub(
            r'src=(["\'])data:image/[^"\']*\1',
            f'src="{rel}"', tag, count=1)
        # 补懒加载属性
        if 'loading=' not in tag:
            tag = tag[:-1] + ' loading="lazy" decoding="async">'
        else:
            tag = tag.replace('src=', 'decoding="async" src=', 1) if 'decoding=' not in tag else tag
        return tag

    html = B64_IMG_RE.sub(repl, html)
    return html, count


def add_lazy_to_external_imgs(html: str) -> tuple[str, int]:
    """给没有 loading 属性的普通 <img> 补懒加载。跳过 data: 内联图。"""
    count = 0

    def repl(m):
        nonlocal count
        tag = m.group(0)
        if 'loading=' in tag or 'src="data:' in tag or "src='data:" in tag:
            return tag
        if not re.search(r'\bsrc\s*=', tag):
            return tag
        count += 1
        return tag[:-1] + ' loading="lazy" decoding="async">'

    html = IMG_TAG_RE.sub(repl, html)
    return html, count


def main():
    dry = '--dry-run' in sys.argv
    total = {'fonts': 0, 'imgs_extracted': 0, 'imgs_lazy': 0, 'files': 0}
    report_lines = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if not fn.endswith('.html'):
                continue
            path = os.path.join(root, fn)
            with open(path, encoding='utf-8', errors='ignore') as f:
                html = f.read()
            orig_len = len(html)

            html, n_fonts = fix_fonts(html)
            html, n_b64 = extract_base64_images(html, path)
            html, n_lazy = add_lazy_to_external_imgs(html)

            if not dry and (n_fonts or n_b64 or n_lazy):
                with open(path, 'w', encoding='utf-8', newline='') as f:
                    f.write(html)
            if n_fonts or n_b64 or n_lazy:
                total['files'] += 1
                total['fonts'] += n_fonts
                total['imgs_extracted'] += n_b64
                total['imgs_lazy'] += n_lazy
                report_lines.append(
                    f'{os.path.relpath(path, ROOT)}  字体:{n_fonts}  base64提取:{n_b64}  '
                    f'lazy补加:{n_lazy}  {orig_len // 1024}K→{len(html) // 1024}K')
    print('\n'.join(report_lines))
    print(f"\n共优化 {total['files']} 个文件 | 字体异步化 {total['fonts']} 处 | "
          f"提取图片 {total['imgs_extracted']} 张 | 补 lazy {total['imgs_lazy']} 处")


if __name__ == '__main__':
    main()
