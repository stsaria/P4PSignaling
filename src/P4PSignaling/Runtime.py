import asyncio
import signal
from multiprocessing.synchronize import Event as ProcessEvent

from P4PSignaling.P4PSignaling import P4PSignaling


class Runtime:
    async def run(
        self,
        workerCount:int=1,
        workerIndex:int=0,
        stopEvent:ProcessEvent | None=None
    ) -> None:
        signaling = P4PSignaling(workerCount, workerIndex)
        stopped = asyncio.Event()
        loop = asyncio.get_running_loop()
        for stopSignal in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(stopSignal, stopped.set)
            except NotImplementedError:
                pass

        try:
            await signaling.begin()
            while not stopped.is_set() and not (stopEvent and stopEvent.is_set()):
                await asyncio.sleep(0.1)
        finally:
            await signaling.end()

    def workerMain(self, workerCount:int, workerIndex:int, stopEvent:ProcessEvent) -> None:
        asyncio.run(self.run(workerCount, workerIndex, stopEvent))
