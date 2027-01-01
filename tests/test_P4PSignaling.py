import os
import asyncio
import pytest

from P4PCore.common.model.Signer import Signer
from P4PCore.common.model.NodeIdentify import NodeIdentify
from P4PCore.common.model.HashableMLDSA65PublicKey import HashableMLDSA65PublicKey

from P4PSignaling.Config import Config
from P4PSignaling.P4PSignaling import P4PSignaling


def _makeNode(port: int, ip: str = "127.0.0.1") -> NodeIdentify:
    return NodeIdentify(
        ip=ip,
        port=port,
        publicKey=HashableMLDSA65PublicKey(Signer().publicKey.publicKeyBytes),
    )


async def _createSignaling(monkeypatch: pytest.MonkeyPatch, port: int) -> P4PSignaling:
    monkeypatch.setattr(Config, "BIND_IPV4", "127.0.0.1")
    monkeypatch.setattr(Config, "BIND_PORT", port)
    return P4PSignaling()


class TestP4PSignaling:
    @pytest.mark.asyncio
    async def testCreateUsesConfiguredMLDSA65Key(self, monkeypatch):
        signaling = await _createSignaling(monkeypatch, port=18801)

        expectedPublicKeyBytes = Signer(
            bytes.fromhex(Config.MLDSA65_PRIVATE_KEY_SEED_HEX)
        ).publicKey.publicKeyBytes
        assert signaling._runner.signer.publicKey.publicKeyBytes == expectedPublicKeyBytes

        await signaling.end()

    @pytest.mark.asyncio
    async def testBeginEndLifecycleDoesNotRaise(self, monkeypatch):
        signaling = await _createSignaling(monkeypatch, port=18803)

        await signaling.begin()
        await asyncio.sleep(0)
        await signaling.end()

    @pytest.mark.asyncio
    async def testTwoSignalingServersCanShareNodesThroughDHT(self, monkeypatch):
        signalingA = await _createSignaling(monkeypatch, port=18804)
        await signalingA.begin()

        signalingB = await _createSignaling(monkeypatch, port=18805)
        await signalingB.begin()

        await asyncio.sleep(0)

        node = _makeNode(port=18805)
        assert signalingB._nodeDHT.addNode(node)
        assert node in signalingB._nodeDHT.routingTable[
            next(iter(signalingB._nodeDHT.routingTable))
        ]

        await signalingA.end()
        await signalingB.end()
