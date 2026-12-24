import logging
from queue import Queue

import setproctitle

from common import log
from core.players.VlcRadioMonitor import VlcRadioMonitor
from core.players.SpotifySoloistControl import SpotifySoloistControl
from core.RaspiFM import RaspiFM
from core.RaspiFMMessageManager import RaspiFMMessageManager
from core.players.SpotifyInfo import SpotifyInfo

logger = log.init_logger(log.core_logger_name)

setproctitle.setproctitle("raspiFM core")

raspifm_call_queue = Queue()
VlcRadioMonitor(raspifm_call_queue)
SpotifySoloistControl(raspifm_call_queue)
raspifm = RaspiFM()

SpotifySoloistControl().start_monitoring()
RaspiFMMessageManager()
RaspiFMMessageManager().handle_messages(raspifm, raspifm_call_queue)