import file_handeling.db as db


def sort_by_title():
    """Sort songs by title (A->Z and Z->A)."""
    songs = {}
    db.read_data_from_db(songs)

    asc_items = sorted(songs.items(), key=lambda item: item[1][0].lower())
    desc_items = sorted(songs.items(), key=lambda item: item[1][0].lower(), reverse=True)

    sorted_songs = dict(asc_items)
    reverse_sorted_songs = dict(desc_items)
    return sorted_songs, reverse_sorted_songs


def sort_by_artist():
    """Group song IDs under each artist name (alphabetical by artist)."""
    songs = {}
    db.read_data_from_db(songs)

    sorted_songs = {}
    for song_id, data in sorted(songs.items(), key=lambda item: item[1][1].lower()):
        sorted_songs.setdefault(data[1], []).append(song_id)

    return sorted_songs


def sort_by_date():
    """Group song IDs by date added (ascending and descending)."""
    songs = {}
    db.read_data_from_db(songs)

    sorted_songs = {}
    reverse_sorted_songs = {}

    for song_id, data in sorted(songs.items(), key=lambda item: item[1][-1]):
        sorted_songs.setdefault(data[-1], []).append(song_id)

    for song_id, data in sorted(songs.items(), key=lambda item: item[1][-1], reverse=True):
        reverse_sorted_songs.setdefault(data[-1], []).append(song_id)

    return sorted_songs, reverse_sorted_songs


def sort_by_times_played():
    """Group song IDs by play count (ascending)."""
    songs = {}
    db.read_data_from_db(songs)

    sorted_songs = {}
    for song_id, data in sorted(songs.items(), key=lambda item: int(item[1][6])):
        times_played = int(data[6])
        sorted_songs.setdefault(times_played, []).append(song_id)

    return sorted_songs