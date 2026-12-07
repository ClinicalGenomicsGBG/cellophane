from __future__ import annotations

import multiprocessing as mp

MP_START_METHOD = "fork"
MP_CONTEXT = mp.get_context(MP_START_METHOD)
