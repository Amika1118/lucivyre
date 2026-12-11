import io
import os
import sys
import time
import shutil
import sqlite3
import subprocess

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from music_player import shared
from file_handeling import handle_data as hd
from file_handeling import db


def search_youtube(query, max_results=5):
    import yt_dlp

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


DB_PATH        = hd.full_db_path
DEFAULT_VOLUME = 0.5
TICK_MS        = 50

songs = {}

# ----------------------------------------------------------------------
#  STATE
# ----------------------------------------------------------------------
state = {
    "playlist":             [],
    "index":                0,
    "current_song_id":      None,
    "current_title":        "",
    "current_artist":       "",
    "current_duration":     0.0,
    "audio_buffer":         None,
    "running":              True,
    "queued_next":          [],
    "volume":               DEFAULT_VOLUME,
    "muted":                False,
    "saved_volume":         DEFAULT_VOLUME,
    "session_started_at":   0.0,
    "session_paused_total": 0.0,
    "session_paused_at":    0.0,
    "paused":               False,
}


def init_mixer():
    if not pygame.mixer.get_init():
        pygame.mixer.init()


def _load_track(file_path):
    """Load audio into pygame.mixer.music, decoding non-native formats like .m4a via ffmpeg if available."""
    state["audio_buffer"] = None
    try:
        pygame.mixer.music.load(file_path)
        return
    except pygame.error:
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise
        kwargs = {"capture_output": True, "check": True, "timeout": 30}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        proc = subprocess.run(
            [ffmpeg_bin, "-v", "error", "-i", file_path, "-vn", "-f", "wav", "pipe:1"],
            **kwargs,
        )
        buf = io.BytesIO(proc.stdout)
        state["audio_buffer"] = buf
        pygame.mixer.music.load(buf, "wav")


def get_song_elapsed():
    if not pygame.mixer.get_init():
        return 0.0
    pos_ms = pygame.mixer.music.get_pos()
    return (pos_ms / 1000.0) if pos_ms >= 0 else 0.0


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
#  STATUS PUBLISH
# ----------------------------------------------------------------------
def publish_status():
    now = time.time()

    song_elapsed  = get_song_elapsed()
    song_duration = state["current_duration"]

    if state["paused"]:
        session_elapsed = state["session_paused_at"] - state["session_started_at"] - state["session_paused_total"]
    else:
        session_elapsed = now - state["session_started_at"] - state["session_paused_total"]

    shared.write_status({
        "title":           state["current_title"],
        "artist":          state["current_artist"],
        "index":           state["index"] + 1,
        "total":           len(state["playlist"]),
        "song_elapsed":    song_elapsed,
        "song_duration":   song_duration,
        "session_elapsed": max(0.0, session_elapsed),
        "paused":          state["paused"],
        "volume":          0.0 if state["muted"] else state["volume"],
        "muted":           state["muted"],
    })


# ----------------------------------------------------------------------
#  PLAYBACK
# ----------------------------------------------------------------------
def play_song(index):
    if index < 0 or index >= len(state["playlist"]):
        return False

    init_mixer()
    db.read_data_from_db(songs)
    song_id = state["playlist"][index]
    data = songs.get(song_id)
    if not data:
        print(f"missing {song_id}")
        return False

    _resume_session_timer()
    state["index"] = index
    state["current_song_id"] = song_id
    state["current_title"] = data[0]
    state["current_artist"] = data[1]
    state["current_duration"] = float(data[2])

    try:
        pygame.mixer.music.stop()
        _load_track(data[5])          # data[5] = file path
        pygame.mixer.music.set_volume(0.0 if state["muted"] else state["volume"])
        pygame.mixer.music.play()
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
        if get_song_elapsed() > 3.0:
            return state["index"]
        return max(0, state["index"] - 1)

    return state["index"]


def deduct(sid, played):
    if not sid:
        return
    dur = state["current_duration"]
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
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(state["volume"])


def vol_down():
    if state["muted"]:
        state["saved_volume"] = max(0.0, round(state["saved_volume"] - 0.05, 2))
    else:
        state["volume"] = max(0.0, round(state["volume"] - 0.05, 2))
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(state["volume"])


def mute_toggle():
    if state["muted"]:
        state["volume"] = state["saved_volume"]
        state["muted"] = False
    else:
        state["saved_volume"] = state["volume"]
        state["volume"] = 0.0
        state["muted"] = True
    if pygame.mixer.get_init():
        pygame.mixer.music.set_volume(0.0 if state["muted"] else state["volume"])


def pause_toggle():
    if not pygame.mixer.get_init():
        return
    if state["paused"]:
        pygame.mixer.music.unpause()
        _resume_session_timer()
    else:
        pygame.mixer.music.pause()
        state["session_paused_at"] = time.time()
        state["paused"] = True


# ----------------------------------------------------------------------
#  COMMAND HANDLER
# ----------------------------------------------------------------------
def handle_command(cmd):
    if cmd in ("p", "r"):
        pause_toggle()

    elif cmd == "n":
        played = get_song_elapsed()
        deduct(state["current_song_id"], played)
        if not play_next_valid(choose_next("next")):
            state["running"] = False

    elif cmd == "b":
        played = get_song_elapsed()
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
    init_mixer()

    state["playlist"] = list(playlist)
    state["index"] = 0
    state["current_song_id"] = None
    state["current_title"] = ""
    state["current_artist"] = ""
    state["current_duration"] = 0.0
    state["audio_buffer"] = None
    state["queued_next"] = []
    state["running"] = True
    state["paused"] = False
    state["session_started_at"] = time.time()
    state["session_paused_total"] = 0.0
    state["session_paused_at"] = 0.0

    pygame.mixer.music.set_volume(0.0 if state["muted"] else state["volume"])

    print("Player running. Keep this window open.")
    print("Open a second terminal and run: python music_player/controller.py")
    print()

    try:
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

            # natural end — get_busy() becomes False when track finishes
            if (not state["paused"]
                    and state["current_song_id"]
                    and not pygame.mixer.music.get_busy()):
                if not play_next_valid(choose_next("next")):
                    state["running"] = False
                    break

            publish_status()
            time.sleep(TICK_MS / 1000)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
                pygame.mixer.quit()
        except Exception:
            pass
        state["audio_buffer"] = None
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