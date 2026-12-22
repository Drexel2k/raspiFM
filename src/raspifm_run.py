
from datetime import date, timedelta, datetime
import os
from pathlib import Path
import platform
import shutil
import subprocess
from subprocess import Popen
import tarfile
import tempfile
from urllib import request

#Spotify Soloist binary expires every 90 days, so we need to update it regularly
def update_spotify_soloist_if_required():
    architecture = get_cpu_architecture()
    spotify_solist_target_path = Path.home() / ".local/bin/spotify_soloist"
    spotify_soloist_archive_file = f"soloist_release_{architecture}.tar.gz"
    spotify_soloist_source_url = f"https://soloist-builds.spotifycdn.com/{spotify_soloist_archive_file}"
    spotify_soloist_archive_binary_name = "soloist"

    version_info = subprocess.run([spotify_solist_target_path, "--version"], capture_output=True, text=True).stdout.strip()
    build_date = datetime.strptime(version_info.split()[4], '(%Y%m%d)').date()
    if date.today() - build_date > timedelta(days=80):
        with tempfile.TemporaryDirectory() as tmp_dir:
                archive_path = Path(tmp_dir) / spotify_soloist_archive_file
                binary_path = Path(tmp_dir) / spotify_soloist_archive_binary_name

                request.urlretrieve(spotify_soloist_source_url, archive_path)

                with tarfile.open(archive_path, "r:gz") as archive:
                    # raises KeyError if the file is not in the archive
                    with archive.extractfile(spotify_soloist_archive_binary_name) as source:
                        with open(binary_path, "wb") as destination:
                            shutil.copyfileobj(source, destination)

                    shutil.copy(binary_path, spotify_solist_target_path)
                    #open(binary_path, "wb") doesnt' create with executable permissions and permissions are copied, so we need to correct the permissions
                    spotify_solist_target_path.chmod(0o755)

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

update_spotify_soloist_if_required()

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
    #spotifyd, more logs in syslog/journal
    spotifyd_log = open("/var/log/raspifm/spotifyd.log", "a")
    spotifyd_log.write(started_string)
    spotifyd_process = Popen(["/usr/bin/spotifyd"], cwd="/usr/bin/local/raspifm", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=log_env)
    ts_spotifyd_process = Popen(["ts", "[%Y-%m-%d %H:%M:%.S]"], stdin=spotifyd_process.stdout, stdout=spotifyd_log, stderr=subprocess.STDOUT, text=True, env=log_env)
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
    #spotifyd
    Popen(["/usr/bin/spotifyd"], cwd="/usr/bin/local/raspifm")
    #uwsgi socket
    Popen(["/usr/bin/local/raspifm/.venv/bin/uwsgi", "--ini", "webui/uwsgi.ini"], cwd="/usr/bin/local/raspifm", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    #touchui
    Popen(["/usr/bin/local/raspifm/.venv/bin/python3", "-m", "touchui_run"], cwd="/usr/bin/local/raspifm", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)