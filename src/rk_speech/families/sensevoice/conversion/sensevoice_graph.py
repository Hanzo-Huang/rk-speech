"""Fingerprints for the SenseVoice encoder and its fixed shape rewrite."""
import hashlib
from pathlib import Path

GRAPH_SHA256 = "8a6e03b5e065d15e6a6da761931622d7cfb45bbd9c3786430132265f63fecab1"
# ONNX 1.18.0 shape inference annotations for the prepared graph.
PREPARED_SHAPES_SHA256 = "810d26698890d613cc1e0139dd633bedb8a9e61bd6e21fc1c9ebfadae836d6fc"

SOURCE_SHA256 = "b1145eb7e9d2dbb9005fc99ed0313efebfadffea4aee1f4fa68b69a359126227"
TESTED_SHA256 = "ebfdbe962ce2fc5707821792cce39251e210bbf45c7482f3151765ae2da33df9"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def graph_sha256(model) -> str:
    """Hash the whole model except inferred intermediate shape annotations."""
    value_info = list(model.graph.value_info)
    model.graph.ClearField("value_info")
    try:
        return hashlib.sha256(model.SerializeToString(deterministic=True)).hexdigest()
    finally:
        model.graph.value_info.extend(value_info)


def shape_sha256(model) -> str:
    """Hash the ordered intermediate shape annotations separately."""
    digest = hashlib.sha256()
    for value in model.graph.value_info:
        data = value.SerializeToString(deterministic=True)
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def is_reviewed_encoder(path: Path) -> bool:
    if sha256_file(path) == TESTED_SHA256:
        return True
    import onnx

    model = onnx.load(path, load_external_data=False)
    return (graph_sha256(model) == GRAPH_SHA256
            and shape_sha256(model) == PREPARED_SHAPES_SHA256)
