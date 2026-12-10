import file_handeling.handle_data as hd
import functions.search as sh
import functions.shuffle as sf
import ui_features.ui as ui
import file_handeling.read_n_write as rw
import file_handeling.db as db

full_data_csv = hd.full_data_path

song_list = []
songs = {}
song_credits = {}

def search(song_ids):
    song_ids.clear()
    while True:
        print("Search for songs ....")
        ui.lines(34)
        print("01. By Song\n02. By Artist \n03. Exit search")
        ui.lines(34)
        user_choice = input("Enter your choice: ").strip()
        ui.clear_screen()
        if user_choice.lower() in ["1", "01", "song", "by song"]:
            print("Search for songs by Title ....")
            ui.lines(45)
            song_search = input("Enter Title of the song : ").strip()
            ui.clear_screen()
            if len(song_search) == 1:
                if song_search.isalpha():
                    print(f"You only entered one letter.\nWe're gonna search for songs starting with {song_search.capitalize()}\n")
                    ui.lines(45)
                    sh.search_by_first_letter(song_search.capitalize(), song_ids)
                    return True
                else:
                    print("Please enter a valid English letter.")
            elif song_search:
                print(f"We're gonna search for {song_search.capitalize()}\n")
                ui.lines(45)
                sh.search_by_title(song_search, song_ids)
                return True
            else:
                print("Please enter a song title.")

        elif user_choice.lower() in ["2", "02", "artist", "by artist"]:
            artist_search = input("Enter the name of the artist : ").strip()
            ui.clear_screen()
            if len(artist_search) == 1:
                if artist_search.isalpha():
                    print(f"You only entered one letter.\nSo We're gonna search for artists starting with {artist_search.capitalize()}\n")
                    ui.lines(45)
                    sh.search_by_artist(artist_search.capitalize(), 1, song_ids)
                    return True
                else:
                    print("Please enter a valid English letter.")
            elif artist_search:
                print(f"We're gonna search for {artist_search.capitalize()}\n")
                ui.lines(45)
                sh.search_by_artist(artist_search, 0, song_ids)
                return True
            else:
                print("Please enter an artist name.")

        elif user_choice.lower() in ["3", "03", "exit", "exit search"]:
            print("You're now exiting the search.")
            return False

        else:
            print("Please enter a valid Input.")
            ui.lines(45)


def use(what_for):
    songs.clear()
    song_list.clear()
    db.read_data_from_db(songs)

    if what_for.lower() == "search":
        proceed = search(song_list)
    elif what_for.lower() == "sort":
        proceed = sort(song_list)
    else:
        return []

    if not proceed:
        return []

    song_ids = song_list
    if not song_ids:
        print("Sorry!\nYour selection has 0 results.")
        print("Please try again.")
        return []

    selected = []

    if what_for.lower() == "search":
        for i, song_id in enumerate(song_ids, start=1):
            data = songs.get(song_id)
            if data is None:
                continue
            print(f"{i:02d}. {data[1]} - {data[0]}")  # artist - title

        while True:
            choice = input("Enter your choice (0 = all, q = quit): ").strip().lower()

            if choice in ("q", "quit"):
                return []

            try:
                num = int(choice)
            except ValueError:
                print("Please enter a number or q.")
                continue

            if num == 0:
                selected = list(song_ids)
                sf.add_credits(selected)
                return selected
            if 1 <= num <= len(song_ids):
                selected = [song_ids[num - 1]]
                sf.add_credits(selected)
                return selected
            print(f"Please enter a number between 0 and {len(song_ids)}")

    # Sort pagination view
    page_size = 20
    current_page = 1
    total_songs = len(song_ids)
    total_pages = max(1, (total_songs + page_size - 1) // page_size)

    while True:
        start_index = (current_page - 1) * page_size
        end_index = start_index + page_size
        page_song_ids = song_ids[start_index:end_index]

        print(f"\n--- Page {current_page} of {total_pages} ---")
        for i, song_id in enumerate(page_song_ids, start=start_index + 1):
            data = songs.get(song_id)
            if data is None:
                continue
            print(f"{i:02d}. {data[1]} - {data[0]}")

        print(" 00. Select all")
        print("\n[N] Next 20 | [P] Previous 20 | [Q] Quit / Type a number to select")
        choice = input("Choose an option: ").strip().lower()

        if choice == "n":
            if current_page < total_pages:
                current_page += 1
            else:
                print(">> You are on the last page.")
        elif choice == "p":
            if current_page > 1:
                current_page -= 1
            else:
                print(">> You are on the first page.")
        elif choice in ("q", "quit"):
            return []
        elif choice in ("0", "00"):
            selected = list(song_ids)
            sf.add_credits(selected)
            return selected
        elif choice.isdigit():
            num = int(choice)
            if 1 <= num <= total_songs:
                selected = [song_ids[num - 1]]
                sf.add_credits(selected)
                return selected
            print(f"Invalid number. Please choose between 1 and {total_songs}.")
        else:
            print("Invalid input. Please try again.")


def sort(Song_ids):
    Song_ids.clear()
    title_opts = {"1", "01", "song", "by song", "title", "by song title"}
    plays_opts = {"2", "02", "times played", "by times played"}
    date_opts = {"3", "03", "added date", "by added date"}
    exit_opts = {"4", "04", "exit", "exit sort"}
    valid_opts = title_opts | plays_opts | date_opts | exit_opts

    while True:
        print("Sort Songs ....")
        print("01. By Song Title \n02. By times played \n03. By Added Date \n04. Exit Sort")
        user_choice = input("Enter your choice: ").strip().lower()
        if user_choice in valid_opts:
            break
        print("Invalid input. Please try again.")

    if user_choice in title_opts:
        while True:
            print("\nSort Songs by song Title ....")
            print("01. Sort ASC \n02. Sort DESC \n03. Exit Sort")
            choice = input("Enter your choice: ").strip().lower()
            if choice in ["1", "01", "asc", "by asc"]:
                db.sort_by_song_title("ASC", Song_ids)
                return True
            elif choice in ["2", "02", "desc", "by desc"]:
                db.sort_by_song_title("DESC", Song_ids)
                return True
            elif choice in ["3", "03", "exit", "exit sort"]:
                return False
            else:
                print("Please enter a valid number.")

    elif user_choice in plays_opts:
        while True:
            print("\nSort Songs by times played ....\n( This will be same as sorted by song if you have not used this music_player before.\nSo we recommend playing a few songs before using this sorting method )")
            print("\n01. Most played \n02. Least played \n03. Exit Sorting by times played")
            choice = input("Enter your choice: ").strip().lower()
            if choice in ["1", "01", "most", "most played"]:
                db.sort_by_times_played("MOST", Song_ids)
                return True
            elif choice in ["2", "02", "least", "least played"]:
                db.sort_by_times_played("LEAST", Song_ids)
                return True
            elif choice in ["3", "03", "exit", "exit sort"]:
                return False
            else:
                print("Please enter a valid number.")

    elif user_choice in date_opts:
        while True:
            print("\nSort Songs by Added Date ....")
            print("01. Sort ASC \n02. Sort DESC \n03. Exit Sort by added date")
            choice = input("Enter your choice: ").strip().lower()
            if choice in ["1", "01", "asc", "by asc"]:
                db.sort_by_added_time("ASC", Song_ids)
                return True
            elif choice in ["2", "02", "desc", "by desc"]:
                db.sort_by_added_time("DESC", Song_ids)
                return True
            elif choice in ["3", "03", "exit", "exit sort"]:
                return False
            else:
                print("Please enter a valid number.")

    elif user_choice in exit_opts:
        print("You're exiting the sorting page.")
        return False
