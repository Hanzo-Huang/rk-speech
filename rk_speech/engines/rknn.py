"""Load an RKNN graph and release its resources if initialization fails."""
from pathlib import Path

from rknnlite.api import RKNNLite


def open_graph(path: Path) -> RKNNLite:
    model = RKNNLite()
    try:
        if (code := model.load_rknn(str(path))) != 0:
            raise RuntimeError(f"Cannot load RKNN graph {path.name} (error {code})")
        if (code := model.init_runtime(core_mask=RKNNLite.NPU_CORE_AUTO)) != 0:
            raise RuntimeError(f"Cannot initialize RKNN graph {path.name} (error {code})")
        return model
    except Exception:
        model.release()
        raise
