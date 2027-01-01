import json
import logging
import os
import secrets
from dataclasses import asdict, dataclass
from multiprocessing import parent_process

from dotenv import load_dotenv


DOTENV_PATH = ".env"
load_dotenv(DOTENV_PATH)


def _parseBool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in ("true", "1", "t"):
        return True
    if normalized in ("false", "0", "f"):
        return False
    raise ValueError(f"{name} must be a boolean")


def _parsePortPairs(name: str) -> tuple[tuple[str, int], ...]:
    raw = os.getenv(name, "[]")
    try:
        pairs = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{name} must be a JSON array") from exc
    if not isinstance(pairs, list):
        raise ValueError(f"{name} must be a JSON array")
    result: list[tuple[str, int]] = []
    for pair in pairs:
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or not isinstance(pair[0], str)
            or not isinstance(pair[1], int)
        ):
            raise ValueError(f"{name} entries must be [host, port] pairs")
        result.append((pair[0], pair[1]))
    return tuple(result)


def _privateKeySeedHex() -> str:
    value = os.getenv("MLDSA65_PRIVATE_KEY_SEED_HEX")
    legacyValue = os.getenv("ED25519_PRIVATE_KEY_HEX")
    if value is not None:
        if not value:
            raise ValueError("MLDSA65_PRIVATE_KEY_SEED_HEX must not be empty")
        return _validateSeed(value)
    if legacyValue is not None:
        logging.getLogger(__name__).warning(
            "ED25519_PRIVATE_KEY_HEX is deprecated and is being migrated as an "
            "ML-DSA-65 seed. The resulting ML-DSA-65 identity will differ."
        )
        return _validateSeed(legacyValue)
    return secrets.token_bytes(32).hex()


def _validateSeed(value: str) -> str:
    try:
        seed = bytes.fromhex(value)
    except ValueError as exc:
        raise ValueError(
            "MLDSA65_PRIVATE_KEY_SEED_HEX must contain 64 hexadecimal characters"
        ) from exc
    if len(seed) != 32:
        raise ValueError(
            "MLDSA65_PRIVATE_KEY_SEED_HEX must contain exactly 32 bytes"
        )
    return seed.hex()


@dataclass(frozen=True)
class Config:
    BIND_IPV4: str = os.getenv("BIND_IPV4", "0.0.0.0")
    BIND_IPV6: str = os.getenv("BIND_IPV6", "::")
    BIND_PORT: int = int(os.getenv("BIND_PORT", "15987"))
    MLDSA65_PRIVATE_KEY_SEED_HEX: str = _privateKeySeedHex()
    WORKERS: int = int(os.getenv("WORKERS", "0"))
    NET_RCV_BUF_BYTES: int = int(os.getenv("NET_RCV_BUF_BYTES", "4194304"))
    SECURE_NET_HELLOINGS_MAX_SIZE: int = int(
        os.getenv("SECURE_NET_HELLOINGS_MAX_SIZE", "100")
    )
    SECURE_NET_HELLOINGS_TIMEOUT_SECONDS: float = float(
        os.getenv("SECURE_NET_HELLOINGS_TIMEOUT_SECONDS", "4")
    )
    PING_PONG_NET_PING_ALIVE_TIME_SECONDS: float = float(
        os.getenv("PING_PONG_NET_PING_ALIVE_TIME_SECONDS", "5")
    )
    PING_PONG_NET_PING_RESPONSES_STORAGE_MAX_SIZE: int = int(
        os.getenv("PING_PONG_NET_PING_RESPONSES_STORAGE_MAX_SIZE", "1000")
    )
    PING_PONG_NET_REUSE_ALIVE_TIME_SECONDS: float = float(
        os.getenv("PING_PONG_NET_REUSE_ALIVE_TIME_SECONDS", "30")
    )
    PING_PONG_NET_ALIVE_STORAGE_NODES_COUNT: int = int(
        os.getenv("PING_PONG_NET_ALIVE_STORAGE_NODES_COUNT", "1000")
    )
    DISABLE_SECURE_TRANSPORT: bool = _parseBool("DISABLE_SECURE_TRANSPORT", True)
    BOOTSTRAP_NODES: tuple[tuple[str, int], ...] = _parsePortPairs("BOOTSTRAP_NODES")
    DHT_BUCKET_SIZE: int = int(os.getenv("DHT_BUCKET_SIZE", "20"))
    DHT_ALPHA: int = int(os.getenv("DHT_ALPHA", "3"))
    DHT_RPC_TIMEOUT_SECONDS: float = float(
        os.getenv("DHT_RPC_TIMEOUT_SECONDS", "2")
    )
    DHT_VALUE_TTL_SECONDS: float = float(
        os.getenv("DHT_VALUE_TTL_SECONDS", "3600")
    )
    DHT_MAX_VALUE_BYTES: int = int(os.getenv("DHT_MAX_VALUE_BYTES", "4096"))
    MAGIC_STR: str = os.getenv("MAGIC", "P4P6")

    def save(self) -> None:
        data = asdict(self)
        with open(DOTENV_PATH, "w", encoding="utf-8") as envFile:
            for key, value in data.items():
                if key == "BOOTSTRAP_NODES":
                    value = json.dumps(value)
                elif value is None:
                    value = ""
                envFile.write(f"{key.upper()}={value}\n")


if parent_process() is None:
    Config().save()
