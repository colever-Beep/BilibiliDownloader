"""Shared automatic selection behavior for video-selection views."""

import re


def annotate_auto_select_items(items, source_url):
    url = (source_url or "").lower()
    target_bvid_match = re.search(r"(bv[0-9a-z]+)", url, re.IGNORECASE)
    target_bvid = target_bvid_match.group(1).lower() if target_bvid_match else None
    page_match = re.search(r"[?&]p=(\d+)", url)
    target_page = int(page_match.group(1)) if page_match else None
    episode_match = re.search(r"(?:/ep|cheese/play/(?:ep)?)(\d+)", url)

    if "bangumi/" in url or "cheese/play/" in url:
        group = "bangumi"
    elif target_bvid or "space.bilibili.com/" in url:
        group = "user_uploads"
    else:
        group = "other"

    for index, item in enumerate(items, start=1):
        item["_auto_select_group"] = group
        item["_auto_select_target"] = False
        item.setdefault("index", index)
        item_url = str(item.get("url", "")).lower()
        if group == "bangumi" and episode_match:
            item["_auto_select_target"] = bool(
                re.search(
                    r"(?:/ep|cheese/play/(?:ep)?)"
                    + re.escape(episode_match.group(1))
                    + r"(?:\D|$)",
                    item_url,
                )
            )
        elif group == "user_uploads" and target_bvid:
            item_bvid_match = re.search(r"(bv[0-9a-z]+)", item_url, re.IGNORECASE)
            item_page_match = re.search(r"[?&]p=(\d+)", item_url)
            same_video = bool(
                item_bvid_match and item_bvid_match.group(1).lower() == target_bvid
            )
            same_page = (
                target_page is None
                and (item_page_match is None or item_page_match.group(1) == "1")
            ) or (
                target_page is not None
                and item_page_match is not None
                and int(item_page_match.group(1)) == target_page
            )
            item["_auto_select_target"] = same_video and same_page


def get_auto_selected_items(items, mode, conditions):
    if mode == "all":
        return list(items)
    if mode != "conditional" or not isinstance(conditions, dict):
        return []

    selected = []
    for item in items:
        group = item.get("_auto_select_group", "other")
        choice = conditions.get(group, 0)
        if type(choice) is not int or choice not in (0, 1):
            continue
        if choice == 1 or (
            group in ("user_uploads", "bangumi")
            and item.get("_auto_select_target", False)
        ):
            selected.append(item)
    return selected
