"""Viral Topics Finder for 3D-animated curiosity Shorts (Zack D. Films style).

Finds recent videos that pulled big views on small channels. A small channel with
a big view count means the topic itself is viral, not the channel's audience.
"""

import hmac
import html
import os
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import streamlit as st

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEO_URL = "https://www.googleapis.com/youtube/v3/videos"
YOUTUBE_CHANNEL_URL = "https://www.googleapis.com/youtube/v3/channels"

DAILY_QUOTA = 10_000  # default free YouTube Data API quota per day
SEARCH_COST = 100     # every search call costs 100 units, whatever maxResults is

# Edit these to tune the niche. Each keyword = one search = 100 quota units.
KEYWORD_GROUPS = {
    "3D animated explainers": [
        "zack d films",
        "3d animation facts",
        "3d animated explainer",
        "3d animation shorts",
    ],
    "What happens if / what if": [
        "what happens if you",
        "what would happen if",
        "what if animation",
    ],
    "Human body & medical": [
        "human body 3d animation",
        "what happens inside your body",
        "medical 3d animation",
        "body facts animation",
    ],
    "Survival": [
        "survival tips animation",
        "how to survive animation",
    ],
    "How things work": [
        "how it works animation",
        "how it's made animation",
        "engineering explained animation",
        "weird inventions animation",
    ],
    "Weird facts & history": [
        "weird facts animation",
        "did you know animation",
        "history facts animation",
        "ancient inventions animation",
    ],
    "Animals & nature": [
        "animal facts animation",
        "nature facts 3d animation",
    ],
}


class QuotaExceeded(Exception):
    pass


def get_secret(name):
    """Read a value from Streamlit secrets, falling back to an environment variable."""
    try:
        return st.secrets[name]
    except Exception:
        return os.environ.get(name)


def api_get(url, params, api_key):
    response = requests.get(url, params={**params, "key": api_key}, timeout=20)
    data = response.json()
    if "error" in data:
        reasons = {e.get("reason") for e in data["error"].get("errors", [])}
        if reasons & {"quotaExceeded", "dailyLimitExceeded"}:
            raise QuotaExceeded(data["error"].get("message", "Quota exceeded"))
        raise RuntimeError(data["error"].get("message", "YouTube API error"))
    return data


def fetch_statistics(url, ids, api_key):
    """Return {id: statistics} for videos or channels, 50 ids per call (1 unit each)."""
    stats = {}
    for i in range(0, len(ids), 50):
        data = api_get(url, {"part": "statistics", "id": ",".join(ids[i:i + 50])}, api_key)
        for item in data.get("items", []):
            stats[item["id"]] = item.get("statistics", {})
    return stats


# ---------------------------------------------------------------- page setup
st.set_page_config(page_title="Viral Topics Finder", page_icon="🎬", layout="wide")
st.title("🎬 Viral Topics Finder")
st.caption("3D-animated curiosity Shorts: find topics blowing up on small channels.")

app_password = get_secret("APP_PASSWORD")
if app_password:
    entered = st.text_input("Password", type="password")
    if not hmac.compare_digest(entered, str(app_password)):
        st.stop()

API_KEY = get_secret("YOUTUBE_API_KEY")
if not API_KEY:
    st.error(
        "No YouTube API key found. In Streamlit Cloud open **App settings → Secrets** "
        "and add `YOUTUBE_API_KEY = \"your-key\"`. Running locally? Copy "
        "`.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in."
    )
    st.stop()

# ---------------------------------------------------------------- filters
with st.sidebar:
    st.header("Filters")
    days = st.number_input("Search the last N days (1-30)", min_value=1, max_value=30, value=7)
    max_subs = st.number_input("Max channel subscribers", min_value=0, value=10_000, step=1_000,
                               help="Only show videos from channels at or below this size.")
    min_views = st.number_input("Min video views", min_value=0, value=10_000, step=5_000)
    per_keyword = st.slider("Videos checked per keyword", 5, 50, 25,
                            help="Costs the same quota whether 5 or 50.")
    shorts_only = st.checkbox("Short videos only (under 4 minutes)", value=True)
    english_only = st.checkbox("Prefer English results", value=True)

groups = st.multiselect("Keyword groups", list(KEYWORD_GROUPS), default=list(KEYWORD_GROUPS))
extra = st.text_area("Extra keywords (one per line)", placeholder="e.g. what happens to your body in space")

keywords = []
for group in groups:
    keywords.extend(KEYWORD_GROUPS[group])
keywords.extend(line.strip() for line in extra.splitlines() if line.strip())
keywords = list(dict.fromkeys(k.lower() for k in keywords))  # de-duplicate, keep order

estimated_cost = len(keywords) * SEARCH_COST + 10
st.caption(
    f"{len(keywords)} keywords → about {estimated_cost:,} of your {DAILY_QUOTA:,} daily quota units "
    f"(roughly {max(DAILY_QUOTA // max(estimated_cost, 1), 0)} runs a day)."
)
if estimated_cost > DAILY_QUOTA:
    st.warning("This run is bigger than the default daily quota. Untick some groups.")

# ---------------------------------------------------------------- fetch
if st.button("Fetch data", type="primary", disabled=not keywords):
    start_date = (datetime.now(timezone.utc) - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = {}  # video_id -> row, so a video found by two keywords appears once
    progress = st.progress(0.0)
    stopped_early = False

    try:
        for i, keyword in enumerate(keywords):
            progress.progress(i / len(keywords), text=f"Searching: {keyword}")
            params = {
                "part": "snippet",
                "q": keyword,
                "type": "video",
                "order": "viewCount",
                "publishedAfter": start_date,
                "maxResults": per_keyword,
            }
            if shorts_only:
                params["videoDuration"] = "short"
            if english_only:
                params["relevanceLanguage"] = "en"

            try:
                items = api_get(YOUTUBE_SEARCH_URL, params, API_KEY).get("items", [])
            except QuotaExceeded:
                st.error("Daily YouTube quota used up. Showing what was found before it ran out.")
                stopped_early = True
                break

            for item in items:
                video_id = item.get("id", {}).get("videoId")
                snippet = item.get("snippet", {})
                if not video_id or not snippet.get("channelId"):
                    continue
                if video_id in found:
                    found[video_id]["keywords"].append(keyword)
                    continue
                found[video_id] = {
                    "video_id": video_id,
                    "channel_id": snippet["channelId"],
                    "title": html.unescape(snippet.get("title", "")),
                    "channel": html.unescape(snippet.get("channelTitle", "")),
                    "published": snippet.get("publishedAt", "")[:10],
                    "keywords": [keyword],
                }
        progress.progress(1.0, text="Fetching view and subscriber counts…")

        # Look up stats by id, not by list position: the channels endpoint
        # de-duplicates and reorders, so zipping lists mismatches channels.
        video_stats = fetch_statistics(YOUTUBE_VIDEO_URL, list(found), API_KEY)
        channel_ids = list({v["channel_id"] for v in found.values()})
        channel_stats = fetch_statistics(YOUTUBE_CHANNEL_URL, channel_ids, API_KEY)
    except QuotaExceeded:
        st.error("Daily YouTube quota used up before the counts could load. Try again tomorrow.")
        st.stop()
    except Exception as e:
        st.error(f"An error occurred: {e}")
        st.stop()
    finally:
        progress.empty()

    rows = []
    for v in found.values():
        vstats = video_stats.get(v["video_id"])
        cstats = channel_stats.get(v["channel_id"])
        if not vstats or not cstats or cstats.get("hiddenSubscriberCount"):
            continue
        views = int(vstats.get("viewCount", 0))
        subs = int(cstats.get("subscriberCount", 0))
        if subs > max_subs or views < min_views:
            continue
        rows.append({
            "Title": v["title"],
            "Channel": v["channel"],
            "Views": views,
            "Subscribers": subs,
            "Views per subscriber": round(views / max(subs, 1), 1),
            "Published": v["published"],
            "Found by": ", ".join(v["keywords"]),
            "URL": f"https://www.youtube.com/watch?v={v['video_id']}",
        })

    st.session_state["results"] = (
        pd.DataFrame(rows).sort_values("Views per subscriber", ascending=False) if rows else pd.DataFrame()
    )
    st.session_state["checked"] = len(found)
    st.session_state["stopped_early"] = stopped_early

# ---------------------------------------------------------------- results
if "results" in st.session_state:
    df = st.session_state["results"]
    if df.empty:
        st.warning(
            f"Checked {st.session_state['checked']} videos; none matched. "
            "Try more days, a higher subscriber cap or a lower view minimum."
        )
    else:
        st.success(
            f"{len(df)} videos from small channels (out of {st.session_state['checked']} checked), "
            "sorted by views per subscriber: the higher, the more the topic did the work."
        )
        st.dataframe(
            df,
            hide_index=True,
            width="stretch",
            column_config={
                "URL": st.column_config.LinkColumn("Link", display_text="Watch"),
                "Views": st.column_config.NumberColumn(format="%d"),
                "Subscribers": st.column_config.NumberColumn(format="%d"),
            },
        )
        st.download_button(
            "Download CSV",
            df.to_csv(index=False).encode("utf-8"),
            file_name=f"viral-topics-{datetime.now():%Y-%m-%d}.csv",
            mime="text/csv",
        )
