import logging
from logging import Logger
import sys

from P4PCore.P4PRunner import P4PRunner
from P4PCore.common.model.Signer import Signer
from P4PCore.common.util.BytesCoverter import itob
from P4PCore.core.protocol.Protocol import PacketFlag, PacketElementSize, STR_ENCODING

from P4PCore.plugin.append.nodeDht.NodeDHT import NodeDHT

from P4PSignaling.Config import Config

class P4PSignaling:
    def __init__(self, workerCount:int=1, workerIndex:int=0):
        if workerCount < 1:
            raise ValueError("workerCount >= 1")
        elif not 0 <= workerIndex < workerCount:
            raise ValueError("0 <= workerIndex < workerCount")

        self._workerCount = workerCount
        handler = logging.StreamHandler(sys.stdout)
        logFormat = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        if workerCount > 1:
            logFormat = f"%(asctime)s [%(levelname)s] %(name)s [worker{workerIndex}]: %(message)s"
        handler.setFormatter(
            logging.Formatter(
                fmt=logFormat,
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )

        self._runner:P4PRunner = P4PRunner(
            signer=Signer(bytes.fromhex(Config.MLDSA65_PRIVATE_KEY_SEED_HEX)),
            magic=Config.MAGIC_STR.encode(encoding=STR_ENCODING),
            loggerHandlers=[handler],
            netV4ListeningAddr=(Config.BIND_IPV4, Config.BIND_PORT) if Config.BIND_IPV4 else None,
            netV6ListeningAddr=(Config.BIND_IPV6, Config.BIND_PORT) if Config.BIND_IPV6 else None,
            netReusePort=workerCount != 1,
            netRcvBufBytes=Config.NET_RCV_BUF_BYTES,
            secureNetHelloingsMaxSize=Config.SECURE_NET_HELLOINGS_MAX_SIZE,
            secureNetHelloingsTimeoutSeconds=Config.SECURE_NET_HELLOINGS_TIMEOUT_SECONDS,
            pingPongNetPingAliveTimeSeconds=Config.PING_PONG_NET_PING_ALIVE_TIME_SECONDS,
            pingPongNetPingResponsesStorageMaxSize=Config.PING_PONG_NET_PING_RESPONSES_STORAGE_MAX_SIZE,
            pingPongNetReuseAliveTimeSeconds=Config.PING_PONG_NET_REUSE_ALIVE_TIME_SECONDS,
            pingPongNetAliveStorageNodesCount=Config.PING_PONG_NET_ALIVE_STORAGE_NODES_COUNT
        )

        if Config.DISABLE_SECURE_TRANSPORT:
            self._runner.baseUserNet.deleteHandler(itob(PacketFlag.SECURE, PacketElementSize.PACKET_FLAG))

        self._nodeDHT:NodeDHT = NodeDHT(
            self._runner,
            bootstrapNodes=set(Config.BOOTSTRAP_NODES),
            bucketSize=Config.DHT_BUCKET_SIZE,
            alpha=Config.DHT_ALPHA,
            rpcTimeoutSeconds=Config.DHT_RPC_TIMEOUT_SECONDS,
            valueTTLSeconds=Config.DHT_VALUE_TTL_SECONDS,
            maxValueBytes=Config.DHT_MAX_VALUE_BYTES,
        )

        self._logger:Logger = self._runner.getLogger(__name__)

    async def begin(self) -> None:
        await self._runner.begin()
        await self._nodeDHT.begin()
        self._logger.info("P4PSignaling worker%d started.", self._workerCount)

    async def end(self) -> None:
        await self._nodeDHT.end()
        await self._runner.end()


