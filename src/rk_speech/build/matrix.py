"""Select variants and image tags for GitHub Actions."""
from collections import defaultdict

from .config import variants


def matrix(model: str, include_private: bool, publish: bool, platform: str = "rk3576"):
    groups = defaultdict(list)
    refs = set()
    selected = []
    for entry, voice_tags in variants(platform):
        engine = entry["engine"]
        version = entry["rknn_version"]
        identity = entry["id"]
        private = entry["private"]
        slug = identity.lower().replace("_", "-")
        package, tag, alias = f"{engine}-{slug}", platform, ""
        if voice_tags:
            package, tag = engine, f"{platform}-{slug}"
            if entry.get("default_for_locale"):
                alias = platform + "-" + entry["language"].lower().replace("_", "-")
        for value in filter(None, (tag, alias)):
            ref = f"{package}:{value}"
            if ref in refs:
                raise ValueError(f"Duplicate image reference: {ref}")
            refs.add(ref)

        if model:
            if model not in {identity, f"{engine}/{identity}"}:
                continue
        elif entry.get("manual_only") or (private and not include_private):
            continue

        selected.append(f"{engine}/{identity}")
        publishable = entry.get("publish", True) and (not private or include_private)
        if publish and not publishable:
            continue
        groups[(engine, version, private, publishable)].append({
            "id": identity, "package": package, "tag": tag, "alias": alias,
        })

    if model and len(selected) > 1:
        raise ValueError(f"Ambiguous model ID {model!r}. Select one of: {', '.join(selected)}")
    if not selected:
        raise ValueError(f"Model {model!r} is unavailable for {platform}" if model
                         else f"No eligible models to build for {platform}")
    if not groups:
        raise ValueError("No selected model is eligible for publication")
    return [
        {"soc": platform, "engine": engine, "rknn_version": version, "private": private,
         "publishable": publishable, "voices": voices}
        for (engine, version, private, publishable), voices in sorted(groups.items())
    ]
