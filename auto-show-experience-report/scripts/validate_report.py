#!/usr/bin/env python3
"""Validate section navigation and basic image accessibility in a report HTML."""

from html.parser import HTMLParser
from pathlib import Path
import re
import sys


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


class ReportParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.in_nav = False
        self.in_dialog = False
        self.link = None
        self.links = []
        self.article = None
        self.articles = []
        self.capture = None
        self.images = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        classes = attrs.get("class", "").split()
        if tag == "dialog":
            self.in_dialog = True
        if tag == "nav" and "nav" in classes:
            self.in_nav = True
        if self.in_nav and tag == "a":
            self.link = {"href": attrs.get("href", ""), "text": ""}
        if tag == "article" and "observation" in classes:
            self.article = {"id": attrs.get("id", ""), "no": "", "title": ""}
        if self.article is not None:
            if tag == "div" and "obs-no" in classes:
                self.capture = "no"
            elif tag == "h3":
                self.capture = "title"
        if tag == "img" and not self.in_dialog:
            self.images.append({"src": attrs.get("src", ""), "alt": attrs.get("alt", "")})

    def handle_data(self, data):
        if self.link is not None:
            self.link["text"] += data
        if self.article is not None and self.capture:
            self.article[self.capture] += data

    def handle_endtag(self, tag):
        if tag == "a" and self.link is not None:
            self.link["text"] = clean(self.link["text"])
            self.links.append(self.link)
            self.link = None
        if tag == "dialog":
            self.in_dialog = False
        if tag == "nav":
            self.in_nav = False
        if self.article is not None and tag in ("div", "h3"):
            self.capture = None
        if tag == "article" and self.article is not None:
            self.article["no"] = clean(self.article["no"])
            self.article["title"] = clean(self.article["title"])
            self.articles.append(self.article)
            self.article = None


def main():
    if len(sys.argv) != 2:
        print("Usage: python validate_report.py <report.html>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    parser = ReportParser()
    parser.feed(path.read_text(encoding="utf-8"))
    errors = []
    nav_by_id = {link["href"][1:]: link["text"] for link in parser.links if link["href"].startswith("#")}

    for link in parser.links:
        href = link["href"]
        if href.startswith("#") and href[1:] not in parser.ids:
            errors.append(f"目录锚点不存在：{href}（{link['text']}）")

    seen_numbers = set()
    for article in parser.articles:
        label = f"{article['no']} {article['title']}"
        if article["id"] not in nav_by_id:
            errors.append(f"正文小节缺少目录项：{label}")
        elif nav_by_id[article["id"]] != label:
            errors.append(f"目录与正文不一致：{nav_by_id[article['id']]} ≠ {label}")
        if not article["no"] or not article["title"]:
            errors.append(f"小节编号或标题为空：article#{article['id']}")
        if article["no"] in seen_numbers:
            errors.append(f"小节编号重复：{article['no']}")
        seen_numbers.add(article["no"])

    for index, image in enumerate(parser.images, 1):
        if not image["src"].strip():
            errors.append(f"第 {index} 张图片缺少 src")
        if not image["alt"].strip():
            errors.append(f"第 {index} 张图片缺少 alt：{image['src']}")

    if errors:
        print(f"FAIL: {len(errors)} 个问题")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"PASS: {len(parser.articles)} 个小节，{len(parser.links)} 个目录链接，{len(parser.images)} 张图片")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
