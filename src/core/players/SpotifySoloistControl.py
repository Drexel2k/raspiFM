from __future__ import annotations

import json
from pathlib import Path
from queue import Queue
from threading import Thread
import traceback
from websockets import ClientConnection, State
from websockets.sync import client

from common import socketstrings
from core.RaspiFMMessage import RaspiFMMessage
from core.players import spotifysoloiststrings
from common import json

class SpotifySoloistControl:
    __slots__ = ["__message_queue", "__web_client_connection"]
    __instance:SpotifySoloistControl = None
    __message_queue:Queue
    __web_client_connection:ClientConnection

    def __new__(cls, message_queue:Queue = None):
        if cls.__instance is None:
            if message_queue is None:
                raise ValueError("Missing argument on first call (initialization): message_queue")
            
            cls.__instance = super(SpotifySoloistControl, cls).__new__(cls)
            cls.__instance.__init(message_queue)
        return cls.__instance
    
    def __init(self, message_queue:Queue):
        self.__message_queue = message_queue
        self.__web_client_connection = None

    def start_monitoring(self):
        ws_thread = Thread(target=self.__monitor_internal)
        ws_thread.start()                         


    def __listen_playback_state(self):
        try:
            spotify_soloist_port_file = Path.home() / ".local" / "share" / "soloist" / "ws.port"

            if not spotify_soloist_port_file.exists():
                raise FileNotFoundError(f"ws.port not found in {spotify_soloist_port_file} .")

            port = spotify_soloist_port_file.read_text(encoding="utf-8").strip()

            last_active = False
            last_playing = False
            last_title = ""
            last_album = ""
            last_artists = ""
            last_art_url = ""

            self.__web_client_connection = client.connect(f"ws://127.0.0.1:{port}", max_size=None)
            with self.__web_client_connection:
                for raw_message in self.__web_client_connection:
                    data = json.deserialize_from_string_or_bytes(raw_message)
                    event_type = data[spotifysoloiststrings.soloist_type]

                    if event_type == spotifysoloiststrings.soloist_auth_state:
                        active = data[spotifysoloiststrings.soloist_is_active]
                        if active != last_active:
                            self.__active_changed(active, last_playing, last_title, last_album, last_artists, last_art_url)

                        last_active = active

                    if event_type == spotifysoloiststrings.soloist_device_changed:
                        active = data[spotifysoloiststrings.soloist_is_active]
                        if active != last_active:
                            self.__active_changed(active, last_playing, last_title, last_album, last_artists, last_art_url)

                        last_active = active

                    if event_type == spotifysoloiststrings.soloist_playback_state:
                        active = data[spotifysoloiststrings.soloist_is_active]
                        # ignore buffering unless the active state changes with it
                        if active == last_active:
                            if data[spotifysoloiststrings.soloist_status] == spotifysoloiststrings.soloist_buffering:
                                continue

                        playing = data[spotifysoloiststrings.soloist_status] == spotifysoloiststrings.soloist_playing

                        #status idle prevents execution of the next block, so we have to handle playing stopped here.
                        if active != last_active:
                            if not active:
                                self.__notify_not_playing()
                        else:
                            if active:
                                if playing != last_playing:
                                    if not playing:
                                        self.__notify_not_playing()

                        if len(data[spotifysoloiststrings.soloist_item][spotifysoloiststrings.soloist_decorations]) > 0: #idle has no decorations content
                            decorations = data[spotifysoloiststrings.soloist_item][spotifysoloiststrings.soloist_decorations]

                            title = decorations[spotifysoloiststrings.soloist_identity][spotifysoloiststrings.soloist_name]
                            album = decorations[spotifysoloiststrings.soloist_parent][spotifysoloiststrings.soloist_entity][spotifysoloiststrings.soloist_decorations][spotifysoloiststrings.soloist_identity][spotifysoloiststrings.soloist_name]

                            artists = [
                                creator[spotifysoloiststrings.soloist_entity][spotifysoloiststrings.soloist_decorations][spotifysoloiststrings.soloist_identity][spotifysoloiststrings.soloist_name]
                                for creator in decorations[spotifysoloiststrings.soloist_creators]
                            ]

                            covers = decorations[spotifysoloiststrings.soloist_visual_identity][spotifysoloiststrings.soloist_cover]
                            art_url = "" if len(covers) <= 0 else SpotifySoloistControl.__get_cover_url(covers)

                            if active != last_active:
                                if active and playing:
                                    #change to not active was handle before...
                                    self.__active_changed(active, playing, title, album, artists, art_url)
                            else:
                                if active:
                                    if playing != last_playing:
                                        if playing:
                                            self.__notify_playing_changed(title, album, artists, art_url)
                                        #change to not playing was handle before...
                                    else:
                                        if playing:
                                            if title != last_title or album != last_album or sorted(artists) != sorted(last_artists) or art_url != last_art_url:
                                                self.__notify_playing_changed(title, album, artists, art_url)

                            last_title = title
                            last_album = album
                            last_artists = artists
                            last_art_url = art_url

                        last_playing = playing
                        last_active = active
        except:
            self.__message_queue.put(RaspiFMMessage({
                                                        "message":socketstrings.shutdown_string,
                                                        "args":{
                                                                "reason":traceback.format_exc()
                                                                }
                                                    }))
            if self.__web_client_connection is not None:
                if self.__web_client_connection.state != State.CLOSED and self.__web_client_connection.state != State.CLOSING:
                    self.__web_client_connection.close()

    def __active_changed(self, active:bool, playing:bool, title:str, album:str, artists:str, art_url:str) -> None:
        if active:
            if playing:
                self.__notify_playing_changed(title, album, artists, art_url)
        else:
            self.__notify_not_playing()

    def __notify_not_playing(self) -> None:
        self.__message_queue.put(RaspiFMMessage({
                                                                        "message":"spotify_change",
                                                                        "args":{
                                                                                    "spotify_currently_playing":None
                                                                                }
                                                                    }))

    def __notify_playing_changed(self, title, album, artists, art_url) -> None:
        self.__message_queue.put(RaspiFMMessage({
                                            "message":"spotify_change",
                                            "args":{
                                                        "spotify_currently_playing":{
                                                            "title":title,
                                                            "album":album,
                                                            "artists":artists,
                                                            "arturl":art_url}
                                                    }
                                        }))

    def __monitor_internal(self) -> None:
        try:
            self.__listen_playback_state()
        except Exception:
            self.__message_queue.put(RaspiFMMessage({
                "message": socketstrings.shutdown_string,
                "args": {
                    "reason": traceback.format_exc()
                }
            }))

    def __get_cover_url(covers:list) -> str:
        if covers is None or len(covers) <= 0:
            raise ValueError("covers must have entries.")

        by_size = {c[spotifysoloiststrings.soloist_size]: c[spotifysoloiststrings.soloist_url] for c in covers}

        for size in (spotifysoloiststrings.soloist_default,
                     spotifysoloiststrings.soloist_large,
                     spotifysoloiststrings.soloist_small,
                     spotifysoloiststrings.soloist_xlarge):
            if size in by_size:
                return by_size[size]

        return covers[0][spotifysoloiststrings.soloist_url]

    def stop(self) -> None:
        self.__web_client_connection.send(json.serialize_to_string_or_bytes({"type": "command", "command": "pause"}))

    def shutdown(self) -> None:
        #__web_client_connection is also shut down when Spotify Soloist process is killed by touchUI
        if self.__web_client_connection is not None:
            if self.__web_client_connection.state != State.CLOSED and self.__web_client_connection.state != State.CLOSING:
                self.__web_client_connection.close()