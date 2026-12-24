
from datetime import date, timedelta, datetime
from io import TextIOWrapper
import os
from pathlib import Path
import platform
import shutil
import subprocess
from subprocess import Popen
import tarfile
import tempfile
from urllib import request

spotify_solist_dir = Path.home() / ".local" / "bin"
spotify_solist_file = spotify_solist_dir / "spotify_soloist"

#Spotify Soloist binary expires every 90 days, so we need to update it regularly
def update_spotify_soloist_if_required(log: TextIOWrapper):
    log.write("Soloist update: Checking architecture.\n")
    architecture = get_cpu_architecture()
    log.write(f"Soloist update: Architecture is {architecture}.\n")

    spotify_soloist_archive_file = f"soloist_release_{architecture}.tar.gz"
    spotify_soloist_source_url = f"https://soloist-builds.spotifycdn.com/{spotify_soloist_archive_file}"
    spotify_soloist_archive_binary_name = "soloist"

    log.write("Soloist update: Checking build date.\n")
    version_info = subprocess.run([spotify_solist_file, "--version"], capture_output=True, text=True).stdout.strip()
    build_date = datetime.strptime(version_info.split()[4], '(%Y%m%d)').date()
    log.write(f"Build date is {build_date}.\n")

    delta = date.today() - build_date

    log.write(f"Soloist update: Build age: {delta}.\n")
    if delta > timedelta(days=80):
        log.write("Soloist update: Update required.\n")
        with tempfile.TemporaryDirectory() as tmp_dir:
                archive_path = Path(tmp_dir) / spotify_soloist_archive_file
                binary_path = Path(tmp_dir) / spotify_soloist_archive_binary_name

                request.urlretrieve(spotify_soloist_source_url, archive_path)

                with tarfile.open(archive_path, "r:gz") as archive:
                    # raises KeyError if the file is not in the archive
                    with archive.extractfile(spotify_soloist_archive_binary_name) as source:
                        with open(binary_path, "wb") as destination:
                            shutil.copyfileobj(source, destination)

                    shutil.copy(binary_path, spotify_solist_file)
                    #open(binary_path, "wb") doesnt' create with executable permissions and permissions are copied, so we need to correct the permissions
                    spotify_solist_file.chmod(0o755)
    else:
        log.write("Soloist update: No update required.\n")

def get_cpu_architecture():
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        return "x86_64"
    elif machine in ("i386", "i686", "x86"):
        return "x86"
    elif machine in ("arm64", "aarch64", "armv8b", "armv8l"):
        return "arm64"
    elif machine.startswith("armv") or machine == "arm":
        return "arm32"
    return machine

log = True
if log:
    #sudo mkdir /var/log/raspifm
    #sudo chown raspifm:raspifm /var/log/raspifm
    now = datetime.now()
    started_string = f"[{now.strftime('%Y-%m-%d %H:%M:%S.%f')}] RaspiFM started.\n"
    #core
    log_env = os.environ.copy()
    log_env["PYTHONUNBUFFERED"] = "1"
    core_log = open("/var/log/raspifm/core.log", "a")
    core_log.write(started_string)
    core_process = Popen(["/usr/bin/local/raspifm/.venv/bin/python3", "-m", "core_run"], cwd="/usr/bin/local/raspifm", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=log_env)
    ts_core_process = Popen(["ts", "[%Y-%m-%d %H:%M:%.S]"], stdin=core_process.stdout, stdout=core_log, stderr=subprocess.STDOUT, text=True, env=log_env)
    #spotify soloist
    spotify_soloist_log = open("/var/log/raspifm/spotify_soloist.log", "a")
    spotify_soloist_log.write(started_string)
    spotify_soloist_log.write("Check if Spotify Soloist update is required.\n")
    update_spotify_soloist_if_required(spotify_soloist_log)
    spotify_soloist_process = Popen([spotify_solist_file, "--device-name", "raspiFM", "--ws", "127.0.0.1:0"], cwd=spotify_solist_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=log_env)
    ts_spotify_soloist_process = Popen(["ts", "[%Y-%m-%d %H:%M:%.S]"], stdin=spotify_soloist_process.stdout, stdout=spotify_soloist_log, stderr=subprocess.STDOUT, text=True, env=log_env)
    #uwsgi socket
    uwsgi_log = open("/var/log/raspifm/uwsgi.log", "a")
    uwsgi_log.write(started_string)
    uwsgi_process = Popen(["/usr/bin/local/raspifm/.venv/bin/uwsgi", "--ini", "webui/uwsgi.ini"], cwd="/usr/bin/local/raspifm", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=log_env)
    ts_uwsgi_process = Popen(["ts", "[%Y-%m-%d %H:%M:%.S]"], stdin=uwsgi_process.stdout, stdout=uwsgi_log, stderr=subprocess.STDOUT, text=True, env=log_env)
    #touchui
    touchui_log = open("/var/log/raspifm/touchui.log", "a")
    touchui_log.write(started_string)
    touchui_process = Popen(["/usr/bin/local/raspifm/.venv/bin/python3", "-m", "touchui_run"], cwd="/usr/bin/local/raspifm", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=log_env)
    ts_touchui_process = Popen(["ts", "[%Y-%m-%d %H:%M:%.S]"], stdin=touchui_process.stdout, stdout=touchui_log, stderr=subprocess.STDOUT, text=True, env=log_env)
else:
    #core
    Popen(["/usr/bin/local/raspifm/.venv/bin/python3", "-m", "core_run"], cwd="/usr/bin/local/raspifm", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    #spotify soloist
    Popen([spotify_solist_file, "--device-name", "raspiFM", "--ws", "127.0.0.1:0"], cwd=spotify_solist_dir)
    #uwsgi socket
    Popen(["/usr/bin/local/raspifm/.venv/bin/uwsgi", "--ini", "webui/uwsgi.ini"], cwd="/usr/bin/local/raspifm", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    #touchui
    Popen(["/usr/bin/local/raspifm/.venv/bin/python3", "-m", "touchui_run"], cwd="/usr/bin/local/raspifm", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)