"""Discover public YouTube videos and read only captions made accessible by YouTube."""
from urllib.parse import urlparse
from researcher import discover
def search_youtube(query,limit=8):
 results=discover(query+" site:youtube.com/watch",limit)
 return [dict(x,source_type="video") for x in results if "youtube.com/watch" in x.get("url","") or "youtu.be/" in x.get("url","")]
def get_transcript(video_url,languages=("en",)):
 try: from youtube_transcript_api import YouTubeTranscriptApi
 except ImportError as e: raise RuntimeError("Install youtube-transcript-api first") from e
 parsed=urlparse(video_url); video_id=""
 if parsed.hostname in {"youtu.be","www.youtu.be"}:video_id=parsed.path.strip("/")
 elif parsed.hostname and "youtube.com" in parsed.hostname:
  from urllib.parse import parse_qs
  video_id=parse_qs(parsed.query).get("v",[""])[0]
 if not video_id:raise ValueError("Could not identify a YouTube video ID")
 api=YouTubeTranscriptApi()
 transcript=api.fetch(video_id,languages=list(languages))
 return " ".join(x.text for x in transcript)
