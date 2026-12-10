import file_handeling.read_n_write as rw
import store_songs.store_music as sm
from pathlib import Path

import json
from datetime import datetime

# getting the file path without issues.
BASE_DIR = Path(__file__).resolve().parent.parent
credit_csv_path = BASE_DIR / "data" /  "song_credits.csv"
full_data_path = BASE_DIR / "data" / "full_data" / "full_data.csv"
full_db_path = BASE_DIR / "data" / "full_data" / "full_db.db"
songs_csv_path = BASE_DIR / "data"  / "songs.csv"
artists_csv_path = BASE_DIR / "data" / "artists.csv"
MARKER = BASE_DIR / "data" / ".initialized.json"

old_dict = {}
new_dict_credits = {}
new_dict_artists = {}
new_dict_songs = {}
new_dict_full = {}

def initialize():
    # checking the existence of the time stamp before running the programme
    # if it exists this code won't run
    if MARKER.exists():
        info = json.loads(MARKER.read_text(encoding="utf-8"))
        print(f"Already initialized at {info['when']}")
        return

    import file_handeling.db as db

    old_dict.clear()
    new_dict_full.clear()

    sm.check_songs(old_dict)
    for i, (_key, data) in enumerate(old_dict.items(), start=1):
        song_id = f"song_{i:04d}"

        if len(data) == 6:
            song, length, artist, file_type, file_path, date_added = data
        else:
            song = _key
            length, artist, file_type, file_path, date_added = data

        times_played = 0
        song_credits = 10

        new_dict_full[song_id] = [song, artist, length, song_credits, file_type, file_path, times_played, date_added]

    # this is where we add all the data of each song to a csv.
    # this will only be updated when the system stops running.
    header = ["Id", "Song", "Artist", "Length", "song_credits", "Audio_type", "File_path", "Times_played", "Date_added"]
    full_data_path.parent.mkdir(parents=True, exist_ok=True)
    rw.write_songs(header, full_data_path, new_dict_full)

    db.initialize_db()
    db.store_data_in_db()

    MARKER.parent.mkdir(parents=True, exist_ok=True)
    MARKER.write_text(
        json.dumps({"when": datetime.now().isoformat()}),
        encoding="utf-8"
    )


def update_csvs():
    local_old = {}
    local_credits = {}
    local_songs = {}
    rw.read_songs(full_data_path, local_old)
    for song_id, data in local_old.items():
        length = data[2]
        song_credits = data[3]
        times_played = data[6]

        local_credits[song_id] = [length, song_credits]
        local_songs[song_id] = [times_played]

    rw.write_songs(["Id", "length", "song_credits"], credit_csv_path, local_credits)
    rw.write_songs(["Id", "Times_played"], songs_csv_path, local_songs)
