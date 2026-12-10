import os
import sys
import time
import shutil
import sqlite3

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from music_player import shared
from file_handeling import handle_data as hd
from file_handeling import db

# ---- point at your mpv.exe ----
MPV_EXE = r"C:\Users\USER\Downloads\Compressed\mpv-x86_64-20260923-git-f9850ee727\mpv.exe"

import yt_dlp


def search_youtube(query, max_results=5):
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,   # don't resolve each video fully — fast
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{max_results}:{query}", download=False)

    results = []
    for entry in (info or {}).get("entries") or []:
        if not entry or not entry.get("id"):
            continue
        results.append({
            "title":    entry.get("title"),
            "url":      f"https://youtube.com/watch?v={entry['id']}",
            "duration": entry.get("duration"),
            "uploader": entry.get("uploader"),
        })
    return results


player = None


def get_player():
    global player
    if player is None:
        from python_mpv_jsonipc import MPV
        mpv_loc = MPV_EXE if os.path.exists(MPV_EXE) else shutil.which("mpv")
        if not mpv_loc:
            raise FileNotFoundError(
                f"mpv executable not found at {MPV_EXE!r} or on PATH."
            )
        player = MPV(mpv_location=mpv_loc, start_mpv=True)
        player.vo = "null"
    return player


DB_PATH        = hd.full_db_path
DEFAULT_VOLUME = 0.5
TICK_MS        = 50

songs = {}

# ----------------------------------------------------------------------
#  STATE — much smaller now, mpv owns the playback info
# ----------------------------------------------------------------------
state = {
    "playlist":             [],
    "index":                0,
    "current_song_id":      None,
    "running":              True,
    "queued_next":          [],
    "volume":               DEFAULT_VOLUME,
    "muted":                False,
    "saved_volume":         DEFAULT_VOLUME,
    "session_started_at":   0.0,
    "session_paused_total": 0.0,
    "session_paused_at":    0.0,
    "paused":               False,
    "track_started_at":     0.0,
    "track_became_active":  False,
}


# ----------------------------------------------------------------------
#  DATABASE
# ----------------------------------------------------------------------
def get_credits(sid):
    with sqlite3.connect(DB_PATH) as conn:
        r = conn.execute("SELECT song_credits FROM songs WHERE id = ?", (sid,)).fetchone()
    return float(r[0]) if r else None


def set_credits(sid, v):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE songs SET song_credits = ? WHERE id = ?",
            (round(float(v), 3), sid)
        )


def _resume_session_timer():
    if state["paused"] and state["session_paused_at"] > 0.0:
        state["session_paused_total"] += time.time() - state["session_paused_at"]
    state["session_paused_at"] = 0.0
    state["paused"] = False


# ----------------------------------------------------------------------
#  STATUS PUBLISH — read mpv's own properties
# ----------------------------------------------------------------------
def publish_status():
    mpv = get_player()
    now = time.time()

    # mpv tells us everything about the current song
    song_elapsed  = mpv.time_pos or 0.0
    song_duration = mpv.duration or 0.0

    # session timer is ours — mpv doesn't know about "sessions"
    if state["paused"]:
        session_elapsed = state["session_paused_at"] - state["session_started_at"] - state["session_paused_total"]
    else:
        session_elapsed = now - state["session_started_at"] - state["session_paused_total"]

    meta = mpv.metadata or {}
    shared.write_status({
        "title":           meta.get("title", ""),
        "artist":          meta.get("artist", ""),
        "index":           state["index"] + 1,
        "total":           len(state["playlist"]),
        "song_elapsed":    song_elapsed,
        "song_duration":   song_duration,
        "session_elapsed": max(0.0, session_elapsed),
        "paused":          bool(mpv.pause),
        "volume":          (mpv.volume or 0) / 100.0,
        "muted":           state["muted"],
    })


# ----------------------------------------------------------------------
#  PLAYBACK
# ----------------------------------------------------------------------
def play_song(index):
    if index < 0 or index >= len(state["playlist"]):
        return False

    mpv = get_player()
    db.read_data_from_db(songs)
    song_id = state["playlist"][index]
    data = songs.get(song_id)
    if not data:
        print(f"missing {song_id}")
        return False

    _resume_session_timer()
    state["index"] = index
    state["current_song_id"] = song_id
    state["track_started_at"] = time.time()
    state["track_became_active"] = False

    try:
        mpv.play(data[5])          # data[5] = file path
        mpv.pause = False
        mpv.volume = state["volume"] * 100
    except Exception as e:
        print(f"can't play {data[0]}: {e}")
        return False

    db.increment_times_played(song_id)
    print(f"[{index+1}/{len(state['playlist'])}] {data[1]} - {data[0]}")
    return True


def play_next_valid(start_index):
    total = len(state["playlist"])
    if total == 0:
        return False
    for offset in range(total):
        idx = (start_index + offset) % total
        if play_song(idx):
            return True
    return False


def choose_next(action):
    if action == "next" and state["queued_next"]:
        nxt = state["queued_next"].pop(0)
        if nxt in state["playlist"]:
            return state["playlist"].index(nxt)
        state["playlist"].insert(state["index"] + 1, nxt)
        return state["index"] + 1

    if action == "next":
        nxt = state["index"] + 1
        return 0 if nxt >= len(state["playlist"]) else nxt

    if action == "back":
        pos = get_player().time_pos or 0.0
        if pos > 3.0:
            return state["index"]
        return max(0, state["index"] - 1)

    return state["index"]


def deduct(sid, played):
    if not sid:
        return
    dur = get_player().duration or 0.0
    if dur <= 0 or played >= dur:
        return
    frac = max(0.0, min(1.0, played / dur))
    c = get_credits(sid)
    if c is not None:
        set_credits(sid, c * frac)


# ----------------------------------------------------------------------
#  VOLUME
# ----------------------------------------------------------------------
def vol_up():
    if state["muted"]:
        state["saved_volume"] = min(1.0, round(state["saved_volume"] + 0.05, 2))
    else:
        state["volume"] = min(1.0, round(state["volume"] + 0.05, 2))
        get_player().volume = state["volume"] * 100


def vol_down():
    if state["muted"]:
        state["saved_volume"] = max(0.0, round(state["saved_volume"] - 0.05, 2))
    else:
        state["volume"] = max(0.0, round(state["volume"] - 0.05, 2))
        get_player().volume = state["volume"] * 100


def mute_toggle():
    if state["muted"]:
        state["volume"] = state["saved_volume"]
        state["muted"] = False
    else:
        state["saved_volume"] = state["volume"]
        state["volume"] = 0.0
        state["muted"] = True
    get_player().volume = state["volume"] * 100


def pause_toggle():
    mpv = get_player()
    if mpv.pause:
        mpv.pause = False
        _resume_session_timer()
    else:
        mpv.pause = True
        state["session_paused_at"] = time.time()
        state["paused"] = True


# ----------------------------------------------------------------------
#  COMMAND HANDLER
# ----------------------------------------------------------------------
def handle_command(cmd):
    mpv = get_player()
    if cmd in ("p", "r"):
        pause_toggle()

    elif cmd == "n":
        played = mpv.time_pos or 0.0
        deduct(state["current_song_id"], played)
        if not play_next_valid(choose_next("next")):
            state["running"] = False

    elif cmd == "b":
        played = mpv.time_pos or 0.0
        target = choose_next("back")
        if target != state["index"]:
            deduct(state["current_song_id"], played)
        if not play_song(target):
            state["running"] = False

    elif cmd == "+":  vol_up()
    elif cmd == "-":  vol_down()
    elif cmd == "m":  mute_toggle()
    elif cmd == "q":  state["running"] = False


# ----------------------------------------------------------------------
#  MAIN
# ----------------------------------------------------------------------
def run(what_for, playlist):
    if not playlist:
        print("Playlist is empty.")
        return

    shared.ensure_runtime()
    mpv = get_player()

    state["playlist"] = list(playlist)
    state["index"] = 0
    state["current_song_id"] = None
    state["queued_next"] = []
    state["running"] = True
    state["paused"] = False
    state["session_started_at"] = time.time()
    state["session_paused_total"] = 0.0
    state["session_paused_at"] = 0.0

    mpv.volume = state["volume"] * 100

    print("Player running. Keep this window open.")
    print("Open a second terminal and run: python controller.py")
    print()

    if not play_next_valid(0):
        print("Can't start playlist.")
        return

    while state["running"]:
        for cmd in shared.take_commands():
            handle_command(cmd)
            if not state["running"]:
                break

        if not state["running"]:
            break

        idle = bool(mpv.idle_active)
        if not idle:
            state["track_became_active"] = True

        # natural end — mpv sets idle_active True after track finishes
        if (not state["paused"]
                and state["current_song_id"]
                and idle
                and (state["track_became_active"] or (time.time() - state["track_started_at"]) > 1.5)):
            if not play_next_valid(choose_next("next")):
                state["running"] = False
                break

        publish_status()
        time.sleep(TICK_MS / 1000)

    mpv.stop()
    try:
        os.remove(shared.STATUS_FILE)
    except FileNotFoundError:
        pass
    print("Player stopped.")


if __name__ == "__main__":
    songs_dict = {}
    listing = []
    db.read_data_from_db(songs_dict)
    for song_id in songs_dict:
        listing.append(song_id)
    run("bye", listing)