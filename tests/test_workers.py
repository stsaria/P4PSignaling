import logging

import pytest

from P4PSignaling import P4PSignaling as signalingModule
from P4PSignaling.Config import Config
from P4PSignaling.__main__ import _resolveWorkerCount


def testResolveExplicitWorkerCount():
    assert _resolveWorkerCount(3) == 3


def testResolveAutomaticWorkerCountUsesCpuAffinity(monkeypatch):
    monkeypatch.setattr("P4PSignaling.__main__.os.sched_getaffinity", lambda _: {0, 1, 2})

    assert _resolveWorkerCount(0) == 3


def testResolveWorkerCountRejectsNegativeValues():
    with pytest.raises(ValueError, match="WORKERS >= 0"):
        _resolveWorkerCount(-1)


@pytest.mark.parametrize(("workerCount", "expectedReusePort"), ((1, False), (2, True)))
def testNetReusePortDependsOnWorkerCount(monkeypatch, workerCount, expectedReusePort):
    class Runner:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def getLogger(self, name):
            return logging.getLogger(name)

    class NodeDHT:
        def __init__(self, runner, **kwargs):
            pass

    monkeypatch.setattr(signalingModule, "P4PRunner", Runner)
    monkeypatch.setattr(signalingModule, "NodeDHT", NodeDHT)
    monkeypatch.setattr(Config, "DISABLE_SECURE_TRANSPORT", False)

    signaling = signalingModule.P4PSignaling(workerCount=workerCount)

    assert signaling._runner.kwargs["netReusePort"] is expectedReusePort


@pytest.mark.asyncio
async def testBeginLogsOnlyCompactWorkerStartedMessage(monkeypatch, caplog):
    class Runner:
        def __init__(self, **kwargs):
            pass

        def getLogger(self, name):
            return logging.getLogger(name)

        async def begin(self):
            pass

    class NodeDHT:
        def __init__(self, runner, **kwargs):
            pass

        async def begin(self):
            pass

        async def end(self):
            pass

    monkeypatch.setattr(signalingModule, "P4PRunner", Runner)
    monkeypatch.setattr(signalingModule, "NodeDHT", NodeDHT)
    monkeypatch.setattr(Config, "DISABLE_SECURE_TRANSPORT", False)
    caplog.set_level(logging.INFO, logger="P4PSignaling.P4PSignaling")
    signaling = signalingModule.P4PSignaling()

    await signaling.begin()

    startupMessages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "P4PSignaling.P4PSignaling"
    ]
    assert startupMessages == ["P4PSignaling worker1 started."]
