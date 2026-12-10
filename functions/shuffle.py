import math, random
import file_handeling.handle_data
import file_handeling.read_n_write as rw
import file_handeling.db as db

credits_file = file_handeling.handle_data.credit_csv_path

# Every song starts life with 10 credits.
INITIAL_CREDITS = 10


def effective_score(credits):
    # Turns raw credits into a "weight" for the shuffle.
    # Bigger weight = plays sooner.

    # Three tiers:
    #   above 15   → favorite, boost it 3x
    #   below 5    → fading out, cut it to a tenth
    #   in between → leave it alone
    if credits > 15.0:
        return credits * 3.0
    if credits < 5.0:
        # Floor at 0.05 so we never divide by zero later
        return max(credits, 0.05) * 0.1
    return credits


def shuffle(shuffled_list):
    # Shuffle the songs, but "cheat" toward higher-credit ones.
    # A low-credit song can still sneak in - it's random, just weighted.

    # Trick: give each song a random key = log(u) / weight.
    # Sort by that key, biggest first. Higher weight → bigger key → plays sooner.
    shuffled_list.clear()
    songs = {}
    db.read_data_from_db(songs)

    # Whatever order comes out, dump the IDs into shuffled_list.
    keys = []
    for song_id, data in songs.items():
        credits = float(data[3])                          # credits are at position 3
        s_prime = effective_score(credits)                # apply the tier boost/cut
        u = random.uniform(0.0001, 0.9999)          # random 0..1, avoid the edges
        k = math.log(u) / s_prime                         # always negative, bigger = better
        keys.append((k, song_id))

    # Highest key first
    keys.sort(key=lambda x: x[0], reverse=True)

    # Copy just the IDs out, in order
    for _, song_id in keys:
        shuffled_list.append(song_id)


def _export_credits_csv(all_songs):
    csv_credits = {
        sid: [float(data[2]), float(data[3])]
        for sid, data in all_songs.items()
    }
    rw.write_songs(["Id", "length", "song_credits"], credits_file, csv_credits)


def deduct_credits(song_id, played_time):
    # Take credits away from a song depending on how much of it you actually heard.

    # Played it all the way → keep all credits.
    # Skipped halfway       → keep half.
    # Skipped instantly     → keep basically nothing.

    # Watch out: played_time and length must be in the SAME unit (both seconds,
    # or both milliseconds). Mixing them up = the fraction gets clamped and
    # nothing gets deducted.

    all_songs = {}
    db.read_data_from_db(all_songs)

    # Song isn't in the table? Nothing to do.
    if song_id not in all_songs:
        print(f"Song {song_id} not found.")
        return

    data = all_songs[song_id]
    length = float(data[2])
    credit = float(data[3])

    # Figure out the new credit value
    if length > 0:
        # Clamp to [0, 1] in case played_time is weird
        fraction = max(0.0, min(1.0, played_time / length))
        new_credit = round(credit * fraction, 3)
    else:
        # Song has no length? Don't touch the credits.
        new_credit = credit

    # Update the database and CSV backup
    db.update_db(song_id, new_credit)
    row_list = list(data)
    row_list[3] = new_credit
    all_songs[song_id] = tuple(row_list)
    _export_credits_csv(all_songs)


def add_credits(song_list):
    # Give a little bonus to songs you searched for.
    # If you picked one specific song → +0.10
    # If you picked a bunch at once    → +0.05 each

    # Idea: searching for a song shows you wanted it, so it deserves a nudge.

    all_songs = {}
    db.read_data_from_db(all_songs)

    # Bigger bonus for a single careful pick than for a batch
    bonus = 0.1 if len(song_list) == 1 else 0.05

    for song_id in song_list:
        if song_id not in all_songs:
            continue

        data = all_songs[song_id]
        credit = float(data[3])
        new_credit = round(credit + bonus, 3)

        db.update_db(song_id, new_credit)
        row_list = list(data)
        row_list[3] = new_credit
        all_songs[song_id] = tuple(row_list)

    _export_credits_csv(all_songs)