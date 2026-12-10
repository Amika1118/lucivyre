import ui_features.ui as ui
import file_handeling.db as db


def search_by_first_letter(user_input, song_ids):
    """Search for songs by first letter."""
    song_ids.clear()
    songs = {}
    db.read_data_from_db(songs)

    target = user_input.strip().lower()
    if not target:
        return

    for song_id, data in songs.items():
        if data[0] and data[0][0].lower() == target[0]:
            song_ids.append(song_id)


def search_by_title(user_input, song_ids):
    """Search for songs by title."""
    song_ids.clear()
    songs = {}
    db.read_data_from_db(songs)

    target = user_input.strip().lower()
    if not target:
        return

    for song_id, data in songs.items():
        if target in data[0].lower():
            song_ids.append(song_id)


def search_by_artist(user_input, choice, song_ids):
    """Search for songs by artist."""
    song_ids.clear()

    if choice == 1:
        user_in = search_artist(user_input)
        if user_in is None:
            return
    else:
        user_in = user_input.strip()
        if not user_in:
            return

    artist_map = {}
    db.sort_by_artist(artist_map)
    for artist, ids in artist_map.items():
        matched = (artist == user_in) if choice == 1 else (user_in.lower() in artist.lower())
        if matched:
            song_ids.extend(ids)


def search_artist(user_input):
    """Search for artists by the first letter of their name."""
    songs = {}
    db.read_data_from_db(songs)

    target = user_input.strip().lower()
    if not target:
        return None

    artists = []
    seen = set()
    for _song_id, data in songs.items():
        artist_name = data[1]
        if artist_name and artist_name[0].lower() == target[0]:
            if artist_name not in seen:
                seen.add(artist_name)
                artists.append(artist_name)

    artists.sort(key=str.lower)
    if not artists:
        print(f"No artists found starting with '{user_input.strip()}'.")
        return None

    while True:
        print("Search Results for your search ")
        ui.lines(34)
        for i, artist in enumerate(artists, start=1):
            print(f"{i:02d}. {artist}")
        print("00. Cancel")
        print()

        while True:
            try:
                user_choice = int(input("Enter your choice (0 to cancel): "))
                break
            except ValueError:
                print("Please enter a number.")

        if user_choice == 0:
            return None
        if 1 <= user_choice <= len(artists):
            return artists[user_choice - 1]
        print("Please enter a valid number.")