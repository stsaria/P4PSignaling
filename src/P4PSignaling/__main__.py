import asyncio
import importlib.metadata
import logging
import os
import signal
import sys
import time
from multiprocessing import get_context
from multiprocessing.connection import wait as waitForProcesses

from P4PCore.common.model.Signer import Signer

from P4PSignaling.Config import Config
from P4PSignaling.Runtime import Runtime


def _resolveWorkerCount(workers:int) -> int:
    if workers < 0:
        raise ValueError("WORKERS >= 0")
    elif workers > 0:
        return workers
    try:
        affinityWorkerCount = len(os.sched_getaffinity(0))
        if affinityWorkerCount > 0:
            return affinityWorkerCount
    except (AttributeError, NotImplementedError, OSError):
        pass
    return os.cpu_count() or 1


def _stopParent(signum:int, frame) -> None:
    raise KeyboardInterrupt


def _logStartup(workerCount:int) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
    )
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)
    logger.handlers = [handler]
    logger.propagate = False
    publicKeyHex = Signer(
        bytes.fromhex(Config.MLDSA65_PRIVATE_KEY_SEED_HEX)
    ).publicKey.publicKeyBytes.hex()
    logger.info(
        "Begin to a P4PSignaling server\n"
        "Version: %s\n"
        "BindV4: %s\n"
        "BindV6: %s\n"
        "Workers: %d",
        importlib.metadata.version("P4PSignaling"),
        (Config.BIND_IPV4, Config.BIND_PORT),
        (Config.BIND_IPV6, Config.BIND_PORT),
        workerCount,
    )
    logger.debug("ML-DSA-65 Public key hex: %s", publicKeyHex)


def _runWorkers(workerCount:int) -> None:
    context = get_context("spawn")
    stopEvent = context.Event()
    runtime = Runtime()
    processes = [
        context.Process(
            target=runtime.workerMain,
            args=(workerCount, workerIndex, stopEvent),
            name=f"P4PSignaling-worker{workerIndex}",
        )
        for workerIndex in range(workerCount)
    ]
    startedProcesses = []
    previousSigtermHandler = signal.signal(signal.SIGTERM, _stopParent)
    try:
        for process in processes:
            process.start()
            startedProcesses.append(process)

        while startedProcesses:
            readyProcesses = waitForProcesses(
                [process.sentinel for process in startedProcesses]
            )
            for process in startedProcesses[:]:
                if process.sentinel in readyProcesses:
                    process.join()
                    startedProcesses.remove(process)
                    if not stopEvent.is_set():
                        raise RuntimeError(
                            f"{process.name} exited unexpectedly with status {process.exitcode}."
                        )
    except KeyboardInterrupt:
        pass
    finally:
        stopEvent.set()
        shutdownDeadline = time.monotonic() + 10
        while startedProcesses and time.monotonic() < shutdownDeadline:
            waitForProcesses(
                [process.sentinel for process in startedProcesses],
                timeout=max(0.0, min(0.1, shutdownDeadline - time.monotonic())),
            )
            for process in startedProcesses[:]:
                process.join(timeout=0)
                if process.exitcode is not None:
                    startedProcesses.remove(process)
        for process in startedProcesses:
            if process.is_alive():
                process.terminate()
        for process in startedProcesses:
            process.join()
        signal.signal(signal.SIGTERM, previousSigtermHandler)


def main() -> None:
    workerCount = _resolveWorkerCount(Config.WORKERS)
    if workerCount > 1 and Config.BIND_PORT == 0 and (Config.BIND_IPV4 or Config.BIND_IPV6):
        raise ValueError("BIND_PORT must be non-zero when WORKERS > 1.")
    _logStartup(workerCount)
    if workerCount == 1:
        asyncio.run(Runtime().run())
    else:
        _runWorkers(workerCount)


if __name__ == "__main__":
    main()