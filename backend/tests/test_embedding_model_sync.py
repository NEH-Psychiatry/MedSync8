"""The embedding model id must match everywhere it is configured.

The Docker build bakes the model named by the Dockerfile into the image, and
the runtime loads the one named by fly.toml or the code default. If they drift,
the container has to download a model at startup instead of using the baked-in
weights.
"""

import re
from pathlib import Path

from backend.embedders import DEFAULT_LOCAL_MODEL

ROOT = Path(__file__).resolve().parents[2]


def _configured(filename: str, pattern: str) -> str:
    match = re.search(pattern, (ROOT / filename).read_text(), re.MULTILINE)
    assert match, f"LOCAL_EMBED_MODEL not found in {filename}"
    return match.group(1)


def test_dockerfile_prefetches_the_default_model():
    assert _configured(
        "Dockerfile", r"^ARG LOCAL_EMBED_MODEL=(\S+)$"
    ) == DEFAULT_LOCAL_MODEL


def test_fly_config_uses_the_default_model():
    assert _configured(
        "fly.toml", r'^\s*LOCAL_EMBED_MODEL\s*=\s*"([^"]+)"'
    ) == DEFAULT_LOCAL_MODEL
