"""Fail if the generated fragments no longer match ``assets.json``.

An edit to ``assets.json`` that is not followed by ``sync_assets.py`` would
leave the launchers downloading the old version against the old digest, and
nothing would say so. This test catches that, and also checks a local copy of
an asset when one is present.

    python bootstrap/check_assets.py
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sync_assets import batch_fragment, load, shell_fragment  # noqa: E402

failures = []


def check(label, condition, detail=""):
    print(f"  {'OK  ' if condition else 'FAIL'} {label}"
          f"{'' if condition else '   ' + detail}")
    if not condition:
        failures.append(label)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    assets = load()

    print("\nthe generated fragments are in step with assets.json")
    for name, expected in (("assets.sh", shell_fragment(assets)),
                           ("assets.bat", batch_fragment(assets))):
        path = HERE / name
        if not path.exists():
            check(name, False, "missing: run bootstrap/sync_assets.py")
            continue
        actual = path.read_text(encoding="utf-8")
        check(name, actual.replace("\r\n", "\n") == expected.replace("\r\n", "\n"),
              "out of date: run bootstrap/sync_assets.py")

    print("\nevery digest is a full-length sha256")
    digests = dict(assets["uv"]["platforms"])
    digests[assets["model"]["name"]] = assets["model"]["sha256"]
    for name, value in digests.items():
        check(name, len(value) == 64 and all(c in "0123456789abcdef" for c in value),
              value)

    print("\nlocal copies, where present, match their digest")
    model = HERE.parent / assets["model"]["name"]
    if model.exists():
        actual = digest(model)
        check(f"{assets['model']['name']} in the tool folder",
              actual == assets["model"]["sha256"], actual)
        check(f"{assets['model']['name']} size",
              model.stat().st_size == assets["model"]["bytes"],
              str(model.stat().st_size))
    else:
        print(f"  --   {assets['model']['name']} is not in the tool folder, "
              "which is normal: it is downloaded on first run")

    print(f"\n{'=' * 60}")
    if failures:
        print(f"{len(failures)} check(s) failed")
        return 1
    print("ALL GREEN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
