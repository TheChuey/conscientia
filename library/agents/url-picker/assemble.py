"""URL Picker assemble: the chosen pages as a list of title, address and description, all from code."""

from __future__ import annotations

from parts import assemble_from_picks


def assemble(options, accepted, context):
    pages = []
    for record in assemble_from_picks(options, accepted):
        about = context.extras["about"][record["url"]]
        quote = ". ".join(filter(None, (record["title"].rstrip("."), about["description"])))
        pages.append({"title": record["title"], "url": record["url"], **about, "quote": quote})
    return pages
