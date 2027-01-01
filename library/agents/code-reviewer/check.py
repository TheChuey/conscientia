"""Code Reviewer extra check: the verdict has to match what code found, so broken code is never called clean."""

from __future__ import annotations


def check(accepted, context, opts):
    issues = context.extras.get("issues", [])
    if any((pick["label"] == "CLEAN") == bool(issues) for pick in accepted):
        return [f"Code found {len(issues)} problems, so the verdict is {'ISSUES' if issues else 'CLEAN'}."]
    return []
