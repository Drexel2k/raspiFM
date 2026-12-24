from __future__ import annotations

from core.players.SpotifyInfo import SpotifyInfo
from core.players.PlayerState import PlayerState
from core.players.SpotifySoloistControl import SpotifySoloistControl

class Spotify:
    __slots__ = ["__state", "__spotifyinfo"]
    __instance:Spotify = None
    __state:PlayerState
    __spotifyinfo:SpotifyInfo

    @property
    def isplaying(self) -> bool:
        return self.__state == PlayerState.Playing
    
    @isplaying.setter
    def isplaying(self, value: bool) -> None:
        if value:
            self.__state = PlayerState.Playing
        else:
            self.__state = PlayerState.Stopped
            self.__spotifyinfo = None
    
    @property
    def currentlyplaying(self) -> SpotifyInfo:
        if self.__state == PlayerState.Playing:
            return self.__spotifyinfo
        else:
            return None
        
    @currentlyplaying.setter
    def currentlyplaying(self, value: SpotifyInfo) -> None:
        self.__spotifyinfo = value

        if self.__spotifyinfo is None:
            self.__state = PlayerState.Stopped
        else:
            self.__state = PlayerState.Playing

    def __new__(cls):
        if cls.__instance is None:
            cls.__instance = super(Spotify, cls).__new__(cls)
            cls.__instance.__init()

        return cls.__instance
    
    def __init(self):
        self.__spotifyinfo = None
        self.__state = PlayerState.Stopped

    def stop(self) -> None:
        SpotifySoloistControl().stop()