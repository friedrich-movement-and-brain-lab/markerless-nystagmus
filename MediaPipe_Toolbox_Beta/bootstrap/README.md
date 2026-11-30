# The files that are not in the repository

These two assets are fetched on first run, if not please install manually:

| | size | why it is not committed |
|---|---:|---|
| `face_landmarker.task` | 3.8 MB | the binary model for the face landmark by Google |
| `uv` for four platforms | 70 MB | installer for handling binaries|

## How it works

`assets.json` pins a version, an address and a sha256 for each file. Nothing is
kept unless its digest matches: a file that does not match is deleted and the
install stops with an explanation. A wrong model is worse than a missing one,
because the tool would go on measuring with it and say nothing.

The launchers do this by themselves, with `curl` and `shasum` on macOS and
`curl.exe` and `certutil` on Windows — both ship with the system, so no Python
is needed before Python exists. They read the digests from `assets.sh` and
`assets.bat`, which are generated from `assets.json`.

```
assets.json          the pins: version, URL, sha256            <- edit this
  |
  +-- sync_assets.py --> assets.sh    read by start-nystagmus.sh
  |                  --> assets.bat   read by start-nystagmus.bat
  |
  +-- check_assets.py    fails if the two are out of step
  +-- fetch_assets.py    does the same download from Python
```

## Changing a pinned version

1. edit `assets.json`;
2. run `python bootstrap/sync_assets.py`;
3. run `python bootstrap/check_assets.py`;
4. commit all three files together.

Step 3 is what stops a half-finished edit from shipping: the launchers would
otherwise download a new version and check it against the old digest, and the
install would fail on every machine with a message about a corrupted download.

Where the digests come from:

- **uv** publishes a `.sha256` beside each asset. The values in `assets.json`
  were taken from those sidecars for version 0.13.10. To move to a new
  version, read the sidecars of that release.
- **the model** is pinned to the digest of the copy this tool was developed
  and validated with. That is deliberate: if Google ever replaces the file at
  that address, the install stops rather than silently measuring with a
  different model. Updating it is then a decision to take, after looking at
  what changed, not something that happens by itself.

## Running without a launcher

```bash
python bootstrap/fetch_assets.py          # the model, into the tool's folder
python bootstrap/fetch_assets.py --uv     # and every uv build, for an offline bundle
python bootstrap/fetch_assets.py --into /somewhere/else
```

The program also looks for the model in the per-user support folder the
launchers download into, and honours `NYSTAGMUS_MODEL` if it is set, so a copy
kept outside the checkout works too.

## Offline and air-gapped installs

`package_release.sh` fetches both and puts them inside the release archives, so
what a recipient downloads from the Releases page is exactly as self-contained
as before. A machine with no internet at all still needs Python and the
analysis libraries, which the first run downloads; that has always been true
and is not changed here.
