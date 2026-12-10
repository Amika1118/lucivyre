import csv
import json

# the csv writer
def write_songs(header, file, dictionary):
    with open(file, "w", newline="", encoding="utf-8") as csvfile:  # clear file safely
        writer = csv.writer(csvfile)
        if header:
            writer.writerow(header)
        for title, values in dictionary.items():
            writer.writerow([title] + list(values))


# the csv reader
def read_songs(file, dictionary):
    dictionary.clear()
    with open(file, "r", newline="", encoding="utf-8") as csvfile:
        reader = csv.reader(csvfile)
        next(reader, None)  # skip the first row (header)

        for row in reader:
            if not row:
                continue
            if len(row) == 2:
                song_id, times_played = row
                dictionary[song_id] = [times_played]
            elif len(row) == 3:
                title, length, credits = row
                dictionary[title] = [length, credits]
            elif len(row) == 9:
                song_id = row[0]
                title = row[1]
                artist = row[2]
                length = row[3]
                credits = row[4]
                audio_type = row[5]
                file_path = row[6]
                times_played = row[7]
                date_added = row[8]
                dictionary[song_id] = [title, artist, length, credits, audio_type, file_path, times_played, date_added]