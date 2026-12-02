from __future__ import annotations

import asyncio
import datetime as dt
import re
from typing import Any
from urllib.parse import urlencode

import httpx
from apify import Actor

try:
    from curl_cffi.requests import AsyncSession as CurlAsyncSession
except ImportError:
    CurlAsyncSession = None  # type: ignore

REDDIT_BASE = "https://www.reddit.com"
ARCTIC_BASE = "https://arctic-shift.photon-reddit.com/api"

TIME_WINDOW_SECONDS = {
    "hour": 3600,
    "day": 86400,
    "week": 7 * 86400,
    "month": 30 * 86400,
    "year": 365 * 86400,
    "all": None,
}

DEFAULT_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}


def clean_subreddit(name: str) -> str:
    return re.sub(r"^/?r/", "", name.strip(), flags=re.IGNORECASE).strip("/")


def to_iso(ts: float | int | None) -> str:
    if not ts:
        return ""
    return dt.datetime.fromtimestamp(float(ts), tz=dt.timezone.utc).isoformat()


def build_markdown(item: dict[str, Any]) -> str:
    lines = [
        f"# {item['title']}",
        f"- **Subreddit:** r/{item['subreddit']} | **Author:** u/{item['author']} | "
        f"**Upvotes:** {item['score']} | **Comments:** {item['numComments']}",
        f"- **Created:** {item['createdIso']} | **URL:** {item['permalink']}",
    ]
    if item.get("selftext"):
        lines.append("")
        lines.append(item["selftext"].strip())
    if item.get("comments"):
        lines.append("")
        lines.append("## Top Comments")
        for c in item["comments"]:
            lines.append(f"- **u/{c['author']}** ({c['score']} pts): {c['body'].strip()}")
    return "\n".join(lines)


def normalize_post(raw: dict[str, Any], matched_query: str, source: str) -> dict[str, Any]:
    post_id = str(raw.get("id") or "")
    subreddit = str(raw.get("subreddit") or "")
    permalink_raw = str(raw.get("permalink") or "")
    if permalink_raw and not permalink_raw.startswith("http"):
        permalink = f"{REDDIT_BASE}{permalink_raw}"
    elif permalink_raw:
        permalink = permalink_raw
    else:
        permalink = f"{REDDIT_BASE}/r/{subreddit}/comments/{post_id}/" if subreddit and post_id else ""

    created_utc = float(raw.get("created_utc") or 0)
    item: dict[str, Any] = {
        "id": post_id,
        "title": str(raw.get("title") or "").strip(),
        "selftext": str(raw.get("selftext") or "").strip(),
        "author": str(raw.get("author") or "[deleted]"),
        "subreddit": subreddit,
        "score": int(raw.get("score") or 0),
        "upvoteRatio": float(raw.get("upvote_ratio") or 0.0),
        "numComments": int(raw.get("num_comments") or 0),
        "createdUtc": created_utc,
        "createdIso": to_iso(created_utc),
        "url": str(raw.get("url") or permalink),
        "permalink": permalink,
        "domain": str(raw.get("domain") or ""),
        "flair": raw.get("link_flair_text") or None,
        "isNsfw": bool(raw.get("over_18")),
        "isVideo": bool(raw.get("is_video")),
        "matchedQuery": matched_query,
        "dataSource": source,
        "comments": [],
    }
    item["markdown"] = build_markdown(item)
    return item


async def fetch_json(
    url: str,
    proxy_url: str | None = None,
    timeout: float = 20.0,
) -> tuple[int, dict[str, Any] | None]:
    if CurlAsyncSession is not None:
        proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
        async with CurlAsyncSession(impersonate="chrome124", timeout=timeout) as session:
            resp = await session.get(url, headers=DEFAULT_HEADERS, proxies=proxies)
            if resp.status_code == 200:
                try:
                    return 200, resp.json()
                except Exception:
                    return resp.status_code, None
            return resp.status_code, None

    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        proxy=proxy_url,
        timeout=timeout,
        follow_redirects=True,
    ) as client:
        resp = await client.get(url)
        if resp.status_code == 200:
            try:
                return 200, resp.json()
            except Exception:
                return resp.status_code, None
        return resp.status_code, None


async def fetch_reddit_listing(
    base_url: str,
    params: dict[str, Any],
    max_items: int,
    proxy_config: Any | None,
) -> tuple[list[dict[str, Any]], bool]:
    """Fetch paginated Reddit JSON listing. Returns (raw_posts, blocked_flag)."""
    collected: list[dict[str, Any]] = []
    after: str | None = None
    blocked = False

    while len(collected) < max_items:
        req_params = dict(params)
        req_params["limit"] = min(100, max_items - len(collected))
        if after:
            req_params["after"] = after
        url = f"{base_url}?{urlencode(req_params)}"

        data = None
        last_status = 0
        for attempt in range(3):
            proxy_url = await proxy_config.new_url() if proxy_config else None
            try:
                status, payload = await fetch_json(url, proxy_url=proxy_url)
                last_status = status
                if status == 200 and isinstance(payload, dict) and "data" in payload:
                    data = payload["data"]
                    break
                if status in (403, 429):
                    blocked = True
                    await asyncio.sleep(1.0 + attempt)
                else:
                    await asyncio.sleep(0.5)
            except Exception as exc:
                Actor.log.warning(f"Reddit request attempt {attempt + 1} failed: {exc}")
                await asyncio.sleep(1.0)

        if not data:
            Actor.log.warning(f"Stopping Reddit direct fetch (status={last_status}) for {base_url}")
            break

        children = data.get("children") or []
        if not children:
            break
        for child in children:
            post = child.get("data")
            if isinstance(post, dict):
                collected.append(post)
        after = data.get("after")
        if not after:
            break
        await asyncio.sleep(0.4)

    return collected[:max_items], blocked


async def fetch_arctic_posts(
    subreddit: str,
    query: str,
    time_filter: str,
    max_items: int,
) -> list[dict[str, Any]]:
    """Resilient zero-proxy fallback via Arctic Shift public archive API."""
    window_sec = TIME_WINDOW_SECONDS.get(time_filter)
    now_ts = dt.datetime.now(tz=dt.timezone.utc).timestamp()
    after_ts = int(now_ts - window_sec) if window_sec else None

    tokens = [t.lower() for t in re.findall(r"\w+", query)] if query else []
    collected: list[dict[str, Any]] = []
    before_ts: int | None = None
    pages = 0
    max_pages = 5 if tokens else 3

    while len(collected) < max_items and pages < max_pages:
        pages += 1
        params: dict[str, Any] = {"subreddit": subreddit, "limit": 100}
        if after_ts:
            params["after"] = after_ts
        if before_ts:
            params["before"] = before_ts
        url = f"{ARCTIC_BASE}/posts/search?{urlencode(params)}"
        try:
            status, payload = await fetch_json(url, proxy_url=None, timeout=20.0)
        except Exception as exc:
            Actor.log.warning(f"Arctic Shift request failed: {exc}")
            break

        if status != 200 or not isinstance(payload, dict):
            break
        rows = payload.get("data") or []
        if not rows:
            break

        for row in rows:
            if tokens:
                haystack = f"{row.get('title', '')} {row.get('selftext', '')}".lower()
                if not all(tok in haystack for tok in tokens):
                    continue
            collected.append(row)
            if len(collected) >= max_items:
                break

        oldest = min(int(r.get("created_utc") or 0) for r in rows)
        if not oldest or (before_ts is not None and oldest >= before_ts):
            break
        before_ts = oldest - 1
        await asyncio.sleep(0.25)

    return collected[:max_items]


async def fetch_comments_for_post(
    post: dict[str, Any],
    max_comments: int,
    proxy_config: Any | None,
) -> list[dict[str, Any]]:
    comments: list[dict[str, Any]] = []
    permalink = post.get("permalink", "")
    post_id = post.get("id", "")

    if permalink:
        url = f"{permalink.rstrip('/')}.json?limit={max_comments}&sort=top"
        proxy_url = await proxy_config.new_url() if proxy_config else None
        try:
            status, payload = await fetch_json(url, proxy_url=proxy_url, timeout=15.0)
            if status == 200 and isinstance(payload, list) and len(payload) > 1:
                children = (payload[1].get("data") or {}).get("children") or []
                for ch in children:
                    if ch.get("kind") != "t1":
                        continue
                    cd = ch.get("data") or {}
                    comments.append(
                        {
                            "id": str(cd.get("id") or ""),
                            "author": str(cd.get("author") or "[deleted]"),
                            "body": str(cd.get("body") or "").strip(),
                            "score": int(cd.get("score") or 0),
                            "createdIso": to_iso(cd.get("created_utc")),
                        }
                    )
                    if len(comments) >= max_comments:
                        return comments
        except Exception:
            pass

    if not comments and post_id:
        url = f"{ARCTIC_BASE}/comments/search?{urlencode({'link_id': f't3_{post_id}', 'limit': max_comments})}"
        try:
            status, payload = await fetch_json(url, proxy_url=None, timeout=15.0)
            if status == 200 and isinstance(payload, dict):
                for cd in payload.get("data") or []:
                    comments.append(
                        {
                            "id": str(cd.get("id") or ""),
                            "author": str(cd.get("author") or "[deleted]"),
                            "body": str(cd.get("body") or "").strip(),
                            "score": int(cd.get("score") or 0),
                            "createdIso": to_iso(cd.get("created_utc")),
                        }
                    )
                    if len(comments) >= max_comments:
                        break
        except Exception:
            pass

    return comments


async def safe_charge(event_name: str, count: int) -> None:
    if count <= 0:
        return
    try:
        if hasattr(Actor, "charge"):
            await Actor.charge(event_name=event_name, count=count)
    except Exception as exc:
        Actor.log.debug(f"PPE charge skipped/local mode ({event_name} x{count}): {exc}")


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}

        queries = [str(q).strip() for q in (actor_input.get("queries") or []) if str(q).strip()]
        subreddits = [
            clean_subreddit(str(s)) for s in (actor_input.get("subreddits") or []) if str(s).strip()
        ]
        sort = str(actor_input.get("sort") or "new")
        time_filter = str(actor_input.get("timeFilter") or "month")
        max_items = max(1, min(5000, int(actor_input.get("maxItems") or 25)))
        include_comments = bool(actor_input.get("includeComments", False))
        max_comments = max(1, min(100, int(actor_input.get("maxCommentsPerPost") or 10)))
        include_nsfw = bool(actor_input.get("includeNsfw", False))

        if not queries and not subreddits:
            queries = ["AI agent"]
            subreddits = ["SaaS"]

        proxy_input = actor_input.get("proxyConfiguration")
        proxy_config = None
        if proxy_input:
            try:
                proxy_config = await Actor.create_proxy_configuration(
                    actor_proxy_input=proxy_input
                )
            except Exception as exc:
                Actor.log.warning(f"Proxy init skipped (local or unavailable): {exc}")

        tasks: list[tuple[str, str]] = []
        if subreddits and queries:
            for sub in subreddits:
                for q in queries:
                    tasks.append((sub, q))
        elif subreddits:
            for sub in subreddits:
                tasks.append((sub, ""))
        else:
            for q in queries:
                tasks.append(("", q))

        seen_ids: set[str] = set()
        total_pushed = 0
        per_task_budget = max(10, (max_items // len(tasks)) + 10)

        for sub, q in tasks:
            if total_pushed >= max_items:
                break
            remaining = max_items - total_pushed
            budget = min(remaining, per_task_budget)
            label = f"r/{sub} | {q}" if sub and q else (f"r/{sub}" if sub else q)
            Actor.log.info(f"Scraping Reddit target: {label} (budget={budget})")

            raw_posts: list[dict[str, Any]] = []
            source = "reddit-json"

            if sub and q:
                url = f"{REDDIT_BASE}/r/{sub}/search.json"
                params = {
                    "q": q,
                    "restrict_sr": "1",
                    "sort": sort,
                    "t": time_filter,
                    "raw_json": "1",
                }
                raw_posts, _ = await fetch_reddit_listing(url, params, budget, proxy_config)
            elif sub:
                feed_sort = sort if sort in ("new", "hot", "top") else "new"
                url = f"{REDDIT_BASE}/r/{sub}/{feed_sort}.json"
                params = {"t": time_filter, "raw_json": "1"}
                raw_posts, _ = await fetch_reddit_listing(url, params, budget, proxy_config)
            else:
                url = f"{REDDIT_BASE}/search.json"
                params = {"q": q, "sort": sort, "t": time_filter, "raw_json": "1"}
                raw_posts, _ = await fetch_reddit_listing(url, params, budget, proxy_config)

            # Resilient fallback when Reddit blocks datacenter IP
            if not raw_posts and sub:
                Actor.log.info(f"Direct Reddit returned 0 for r/{sub}; falling back to Arctic Shift API.")
                raw_posts = await fetch_arctic_posts(sub, q, time_filter, budget)
                source = "arctic-shift-fallback"
                if not raw_posts and q:
                    # Broaden to latest subreddit posts if strict token filter returned 0
                    Actor.log.info(f"No exact keyword match in recent r/{sub} window; fetching latest subreddit posts.")
                    raw_posts = await fetch_arctic_posts(sub, "", time_filter, min(budget, 20))
                    source = "arctic-shift-subreddit"

            batch: list[dict[str, Any]] = []
            for raw in raw_posts:
                pid = str(raw.get("id") or "")
                if not pid or pid in seen_ids:
                    continue
                if not include_nsfw and raw.get("over_18"):
                    continue
                seen_ids.add(pid)
                item = normalize_post(raw, matched_query=label, source=source)
                if include_comments:
                    item["comments"] = await fetch_comments_for_post(
                        item, max_comments=max_comments, proxy_config=proxy_config
                    )
                    item["markdown"] = build_markdown(item)
                batch.append(item)
                total_pushed += 1
                if total_pushed >= max_items:
                    break

            if batch:
                await Actor.push_data(batch)
                await safe_charge("result", len(batch))
                Actor.log.info(f"Pushed {len(batch)} posts (total={total_pushed}/{max_items})")

        Actor.log.info(f"Done! Total unique Reddit posts extracted: {total_pushed}")
