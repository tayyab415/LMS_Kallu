"""Verify cached Hindi cues or fetch a pinned public playlist subset. No account or media."""
import argparse
from hashlib import sha256
from pathlib import Path

from evals.moments.gp.fetch import (embedded, encode, require, values, captions, WATCH, CHANNEL, CAPTIONS)
from evals.pause.data import CACHE, digest, read

PLAYLIST = "https://www.youtube.com/playlist?list=PLU6SqdYcYsfIdsgzEZPlEz2PIn3gWgBtq"
VIDEOS = {6:"yh8ZLXQJA6o",7:"sl5kFhpSGvY",8:"5nalI6_fw3M",9:"elQvtmS0-90",11:"PFU5PvQFxg0",15:"i3_zoP6BPLM"}
SOURCES = Path(__file__).with_name("sources.json")
LOCAL = CACHE / "gp"


def listing():
    page = embedded(PLAYLIST, "ytInitialData")
    require(any(CHANNEL in values(owner,"browseId") for owner in values(page["sidebar"],"videoOwnerRenderer")),
            "Playlist changed owner")
    ids = [r["videoId"] for r in values(page["contents"],"playlistVideoRenderer")]
    if not ids:
        ids = [r["contentId"] for r in values(page["contents"],"lockupViewModel")
               if r.get("contentType")=="LOCKUP_CONTENT_TYPE_VIDEO"]
    require(all(ids[n-1:n]==[vid] for n,vid in VIDEOS.items()), "Playlist changed")


def collect():
    listing()
    files, sources, manifest = {}, [], []
    for j,(position,vid) in enumerate(VIDEOS.items(),1):
        lid = f"gp-b{j}"
        player = embedded(WATCH+vid,"ytInitialPlayerResponse")
        details = player["videoDetails"]
        require(player["playabilityStatus"]["status"]=="OK" and details["videoId"]==vid and
                details["channelId"]==CHANNEL and not details.get("isPrivate"), "Public recording mismatch")
        tracks = player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]
        require(any(t.get("languageCode")=="hi" and t.get("kind")=="asr" for t in tracks),"Missing Hindi subtitles")
        duration = int(details["lengthSeconds"])
        cues, clipped = captions(vid,details["title"],duration)
        require(cues[0]["start"] < 90 and duration-max(r["end"] for r in cues) < 120,"Check timing")
        files[lid+".json"] = encode(cues)
        sources.append(dict(id=lid,position=position,watch=WATCH+vid,captions_url=CAPTIONS.format(vid),
                            duration=duration,cues=len(cues),clipped=clipped,
                            sha256=sha256(files[lid+".json"]).hexdigest()))
        manifest.append(dict(id=lid,video_id=vid,duration=duration,captions=lid+".json"))
        print(lid,position,len(cues),flush=True)
    public = dict(channel="https://www.youtube.com/channel/"+CHANNEL,playlist=PLAYLIST,
                  language="hi",lectures=sources)
    files["manifest.json"] = encode(manifest)
    require(sum(map(len,files.values()))<6_000_000,"Check sizes")
    if SOURCES.exists():
        require(read(SOURCES)==public,"A public input changed, cache untouched")
    LOCAL.mkdir(parents=True,exist_ok=True)
    for name,content in files.items():
        (LOCAL/name).write_bytes(content)
    if not SOURCES.exists():
        SOURCES.write_bytes(encode(public))


def check():
    origin = read(SOURCES)
    require(origin["playlist"]==PLAYLIST and origin["channel"].endswith(CHANNEL),"Source mismatch")
    manifest = read(LOCAL/"manifest.json")
    for j,(record,ref,(pos,vid)) in enumerate(zip(manifest,origin["lectures"],VIDEOS.items(),strict=True),1):
        lid = f"gp-b{j}"
        require(record==dict(id=lid,video_id=vid,duration=ref["duration"],captions=lid+".json")
                and ref["position"]==pos and ref["id"]==lid and ref["watch"]==WATCH+vid
                and ref["captions_url"]==CAPTIONS.format(vid),"Manifest changed")
        file = LOCAL/record["captions"]
        cues = read(file)
        require(digest(file)==ref["sha256"] and len(cues)==ref["cues"],"Changed captions")
        require(any(any("\u0900"<=c<="\u097f" for c in r["text"]) for r in cues),"No Hindi cues")
        require(all(0<=r["start"]<r["end"]<=ref["duration"] for r in cues),"Cue outside recording")
    print(len(manifest),"verified recordings,",sum(r["cues"] for r in origin["lectures"]),
          "caption cues,",sum(r["clipped"] for r in origin["lectures"]),"clipped")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch",action="store_true")
    if p.parse_args().fetch:
        collect()
    check()
