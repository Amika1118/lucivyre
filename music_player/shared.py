import os
import json
import time
import shutil

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNTIME     = os.path.join(BASE_DIR, "runtime")
CMD_FILE    = os.path.join(RUNTIME, "cmd.txt")
STATUS_FILE = os.path.join(RUNTIME, "status.json")

_cmd_buffer = []


def ensure_runtime():
    os.makedirs(RUNTIME, exist_ok=True)


# ----------------------------------------------------------------------
#  STATUS (music_player writes, controller reads)
# ----------------------------------------------------------------------
def write_status(data):
    tmp = STATUS_FILE + ".tmp"
    try:
        with open(tmp, "w") as f:
            json.dump(data, f)
    except OSError:
        return

    for _ in range(5):
        try:
            os.replace(tmp, STATUS_FILE)
            return
        except PermissionError:
            time.sleep(0.01)

    # still locked — clean up and skip this round
    try:
        os.remove(tmp)
    except OSError:
        pass


def read_status():
    for _ in range(3):
        try:
            with open(STATUS_FILE) as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, PermissionError):
            time.sleep(0.005)
    return None


# ----------------------------------------------------------------------
#  COMMANDS (controller writes, music_player reads)
# ----------------------------------------------------------------------
def write_command(cmd):
    ensure_runtime()
    for _ in range(5):
        try:
            with open(CMD_FILE, "a", encoding="utf-8") as f:
                f.write(cmd + "\n")
            return
        except PermissionError:
            time.sleep(0.01)
        except OSError:
            return


def take_commands():
    """Atomically drain queued commands from the command file."""
    tmp = CMD_FILE + ".read"
    for _ in range(3):
        try:
            os.replace(CMD_FILE, tmp)
        except FileNotFoundError:
            return []
        except PermissionError:
            time.sleep(0.005)
            continue
        except OSError:
            return []

        try:
            with open(tmp, encoding="utf-8") as f:
                cmds = [line.strip() for line in f if line.strip()]
        except OSError:
            cmds = []
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        return cmds
    return []


def take_command():
    """Read and return the next queued command, or None."""
    if not _cmd_buffer:
        _cmd_buffer.extend(take_commands())
    if _cmd_buffer:
        return _cmd_buffer.pop(0)
    return None


# ----------------------------------------------------------------------
#  FORMATTING
# ----------------------------------------------------------------------
def fmt(seconds):
    s = int(seconds or 0)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def status_bar(left, right):
    width = shutil.get_terminal_size(fallback=(80, 24)).columns
    gap = max(1, width - len(left) - len(right) - 1)
    line = left + " " * gap + right
    return line[: max(1, width - 1)].ljust(max(1, width - 1))