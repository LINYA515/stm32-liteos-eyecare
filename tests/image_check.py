"""Match test evidence to the exact AXF or its path-redacted public copy."""
from hashlib import sha256
import json
from pathlib import Path


def matches_image(data, recorded, path, manifest=None):
    actual = sha256(data).hexdigest()
    if actual == recorded:
        return True
    if manifest is None:
        manifest = json.loads((Path(__file__).parent / "results/image_provenance.json").read_text())
    row = manifest[path]
    return actual == row["published_sha256"] and recorded == row["tested_sha256"]
