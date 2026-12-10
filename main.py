import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import file_handeling.handle_data as hd
import functions.use_functions as uf
import functions.shuffle as sf
import file_handeling.read_n_write as rw
import file_handeling.db as db
import music_player.player as p

full_data_csv = hd.full_data_path

song_list = []
songs = {}


def main():
    print("Welcome to Lucivyre")

    # initialization is done only once as it is responsible to make
    # credits 10 for each song, and they will be changed according to user preferences.
    hd.initialize()

    while True:
        while True:
            user_in = input(
                "How would you like to play? \n"
                "01. Play songs \n"
                "02. Play songs at random \n"
                "03. Search for songs \n"
                "04. Sort songs \n"
                "05. Exit\n"
            ).strip()
            if user_in in ["01", "02", "03", "04", "05", "1", "2", "3", "4", "5"]:
                break
            print("Please enter a valid input.")

        songs.clear()
        song_list.clear()
        db.read_data_from_db(songs)
        song_list.extend(songs.keys())

        match user_in:
            case "1" | "01":
                p.run("play", song_list)
            case "2" | "02":
                sf.shuffle(song_list)
                p.run("play at random", song_list)
            case "3" | "03":
                selected = uf.use("search")
                if selected:
                    p.run("search", selected)
            case "4" | "04":
                selected = uf.use("sort")
                if selected:
                    p.run("sort", selected)
            case "5" | "05":
                print("Goodbye !\nThank you for playing.")
                break

    finale()


def finale():
    """We write the csv when the user exits the music_player to store the data in csv."""
    db.read_data_from_db(songs)
    header = ["Id", "Song", "Artist", "Length", "song_credits", "Audio_type", "File_path", "Times_played", "Date_added"]
    rw.write_songs(header, full_data_csv, {sid: list(data) for sid, data in songs.items()})


if __name__ == "__main__":
    main()

