from __future__ import annotations

import bleach

ALLOWED_TAGS = [
    "p",
    "br",
    "strong",
    "em",
    "ul",
    "ol",
    "li",
    "code",
    "pre",
    "span",
    "div",
    "blockquote",
    "h1",
    "h2",
    "h3",
    "h4",
    "sup",
    "sub",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "hr",
]

ALLOWED_ATTRIBUTES = {
    "span": ["class"],
    "div": ["class"],
    "code": ["class"],
    "table": ["class"],
    "th": ["class"],
    "td": ["class"],
}


def clean_ai_html(value: str | None) -> str:
    if not value:
        return ""
    return bleach.clean(value, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, strip=True)


def clean_section_payload(sections: list[dict] | None) -> list[dict]:
    sanitized = []
    for section in sections or []:
        sanitized.append(
            {
                "title": bleach.clean(section.get("title", ""), tags=[], strip=True),
                "body": clean_ai_html(section.get("body", "")),
                "collapsed": bool(section.get("collapsed", True)),
                "language": section.get("language"),
            }
        )
    return sanitized

