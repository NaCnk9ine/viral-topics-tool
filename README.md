# Viral Topics Finder

A Streamlit app that finds **topics going viral in the 3D-animated curiosity Shorts niche**
(Zack D. Films style: "what happens if…", human body, survival, how things work, weird facts).

It searches YouTube for recent short videos, keeps only those from **small channels**, and
ranks them by **views per subscriber**. A small channel with a big view count means the
topic did the work, not the channel's existing audience. Those are the topics worth remaking.

## What it does

- Searches keyword groups you can tick on or off, plus your own extra keywords
- Filters by days back, max channel subscribers, min views, Shorts only, English
- Matches each video to its own channel by ID (the original script paired them by list
  position, which gave wrong subscriber counts)
- Skips channels that hide their subscriber count
- Shows how much of your daily API quota a run will use
- Exports results to CSV

## Deploy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
   This repo is private, so allow Streamlit access to private repositories when asked.
2. **Create app** → pick this repository, branch `main`, main file `app.py`.
3. Open **Advanced settings → Secrets** and paste:
   ```toml
   YOUTUBE_API_KEY = "your-key-here"
   # APP_PASSWORD = "optional-password"
   ```
4. Deploy. Apps from a private repo are private by default; keep it that way or set
   `APP_PASSWORD`, otherwise anyone with the link can spend your quota.

**Never paste the API key into `app.py` or any file in this repo.** It belongs only in
Streamlit's Secrets box (or a local `.streamlit/secrets.toml`, which git ignores).

## Get a YouTube API key

1. [Google Cloud Console](https://console.cloud.google.com/) → create a project.
2. **APIs & Services → Library** → enable **YouTube Data API v3**.
3. **Credentials → Create credentials → API key**.
4. Edit the key → **API restrictions → Restrict key** → tick only YouTube Data API v3.

## Quota

The free quota is 10,000 units a day. Each keyword search costs 100 units, so all 23
default keywords use about 2,300 units, about 4 full runs a day. Untick groups to run more often.

## Run locally

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then add your key
streamlit run app.py
```

## Tune the niche

Edit `KEYWORD_GROUPS` at the top of `app.py`. Each keyword is one search (100 quota units).
