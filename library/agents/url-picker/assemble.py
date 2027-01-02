"""URL Picker assemble: only the pages that passed, each as its address, title and description. All of it is from code."""

from __future__ import annotations


def assemble(options, accepted, context):
    about = context.extras["about"]
    return [{"url": page["url"], "title": page["title"], "description": about[page["url"]]} for page in accepted]
