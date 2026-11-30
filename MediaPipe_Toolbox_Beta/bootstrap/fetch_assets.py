"""Download the large files this tool needs, and verify them.

The launchers do this by themselves on first run, so probably a user will never need to call
this. It exists for three cases: running the tool from a checkout without a
launcher, preparing an offline bundle, and fixing an install whose model file
went missing.

    python bootstrap/fetch_assets.py                 # the model, into the tool folder
    python bootstrap/fetch_assets.py --uv            # the model and every uv build
    python bootstrap/fetch_assets.py --into DIR      # somewhere else

Every file is checked against the digest in ``assets.json`` before it is kept.
A file that does not match is deleted and the command fails: a wrong model is
worse than a missing one, because the tool would go on measuring with it.
"""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent

#: Read in blocks so a 25 MB download does not sit in memory twice.
BLOCK = 1 << 20


def digest_of(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(BLOCK), b""):
            h.update(block)
    return h.hexdigest()


def download(url, destination, expected, label):
    """Fetch one file and keep it only if its digest matches."""
    if destination.exists() and digest_of(destination) == expected:
        print(f"  already here and verified: {destination.name}")
        return True

    print(f"  downloading {label} ...")
    partial = destination.with_suffix(destination.suffix + ".part")
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as response, \
                partial.open("wb") as handle:
            total = int(response.headers.get("Content-Length") or 0)
            seen = 0
            while True:
                block = response.read(BLOCK)
                if not block:
                    break
                handle.write(block)
                seen += len(block)
                if total:
                    print(f"\r    {100 * seen // total:3d}%  "
                          f"{seen / 1e6:6.1f} / {total / 1e6:.1f} MB",
                          end="", flush=True)
            if total:
                print()
    except Exception as error:                       # noqa: BLE001
        partial.unlink(missing_ok=True)
        print(f"    FAILED: {error}")
        print("    This is almost always a network problem; a hospital "
              "firewall may be blocking it.")
        return False

    actual = digest_of(partial)
    if actual != expected:
        partial.unlink(missing_ok=True)
        print(f"    FAILED: the file does not match its expected digest.")
        print(f"      expected {expected}")
        print(f"      got      {actual}")
        print("    The file was deleted. Either the download was corrupted, "
              "or what is published at that address has changed; in the "
              "second case bootstrap/assets.json has to be updated "
              "deliberately, after checking what changed.")
        return False

    partial.replace(destination)
    print(f"    verified: {destination.name}")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--into", default=None,
                        help="folder to download into (default: the tool's folder)")
    parser.add_argument("--uv", action="store_true",
                        help="also fetch every uv build, for an offline bundle")
    arguments = parser.parse_args()

    assets = json.loads((HERE / "assets.json").read_text(encoding="utf-8"))
    into = Path(arguments.into) if arguments.into else TOOL

    print(f"fetching into {into}")
    model = assets["model"]
    ok = download(model["url"], into / model["name"], model["sha256"],
                  f"{model['name']} ({model['bytes'] / 1e6:.1f} MB)")

    if arguments.uv:
        uv = assets["uv"]
        for asset, expected in sorted(uv["platforms"].items()):
            ok &= download(f"{uv['base_url']}/{asset}",
                           into / "vendor" / "uv" / asset, expected,
                           f"{asset} (uv {uv['version']})")

    print()
    print("done" if ok else "one or more files could not be fetched")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
