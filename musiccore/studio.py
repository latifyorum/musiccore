"""Assets shared by the workspace and the three local web servers."""
from base64 import b64decode
from importlib.resources import files
from io import BytesIO
import json
import os
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile


def serve_midi_archive(handler):
    if handler.path != "/api/starred-midi":
        return False
    try:
        size = int(handler.headers.get("Content-Length", 0))
        if not 0 < size <= 16 * 1024 * 1024:
            raise ValueError
        entries = json.loads(handler.rfile.read(size))
        if not isinstance(entries, list) or not 1 <= len(entries) <= 320:
            raise ValueError
        archive = BytesIO()
        names = set()
        with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
            for name, encoded in entries:
                if not re.fullmatch(r"[\w#-]+\.mid", name) or name in names:
                    raise ValueError
                midi = b64decode(encoded, validate=True)
                if not midi.startswith(b"MThd"):
                    raise ValueError
                names.add(name)
                bundle.writestr(name, midi)
    except (TypeError, ValueError):
        handler._send(400, b"Invalid MIDI archive request", "text/plain")
    else:
        handler._send(200, archive.getvalue(), "application/zip")
    return True


def _piano_samples():
    directory = os.environ.get("MUSICCORE_PIANO_DIR")
    if not directory:
        return {}
    try:
        root = Path(directory).expanduser().resolve(strict=True)
        return {
            int(path.stem): path
            for path in root.iterdir()
            if re.fullmatch(r"(?:0|[1-9][0-9]{0,2})", path.stem)
            and int(path.stem) <= 127
            and path.suffix == ".wav"
            and not path.is_symlink()
            and path.is_file()
        }
    except (OSError, RuntimeError):
        return {}


def serve_asset(handler):
    instrument = re.fullmatch(r"/samples/(piano|guitar|electric-bass|upright-bass)/"
                              r"(samples\.json|[0-9]{1,3}-[0-9]-[0-9]\.flac)", handler.path)
    if instrument:
        name, filename = instrument.groups()
        root = files("musiccore").joinpath("samples").joinpath(name)
        custom = _piano_samples() if name == "piano" and filename == "samples.json" else {}
        if filename == "samples.json":
            if custom:
                rows = [[pitch, 0, f"/piano/{pitch}.wav"] for pitch in sorted(custom)]
            else:
                rows = []
                entries = sorted(root.iterdir(), key=lambda item: item.name) if root.is_dir() else ()
                for entry in entries:
                    match = re.fullmatch(r"([0-9]{1,3})-([0-9])-[0-9]\.flac", entry.name)
                    if match and entry.is_file():
                        pitch, layer = map(int, match.groups())
                        rows.append([pitch, layer, f"/samples/{name}/{entry.name}"])
            handler._send(200, json.dumps(rows).encode(), "application/json")
        else:
            try:
                data = root.joinpath(filename).read_bytes()
            except OSError:
                handler._send(404, b"", "text/plain")
            else:
                handler._send(200, data, "audio/flac")
        return True
    if handler.path == "/piano/samples.json":
        handler._send(200, json.dumps(sorted(_piano_samples())).encode(), "application/json")
        return True
    sample = re.fullmatch(r"/piano/([0-9]{1,3})\.wav", handler.path)
    if sample:
        path = _piano_samples().get(int(sample[1]))
        try:
            data = path.read_bytes() if path else None
        except OSError:
            data = None
        if data is None:
            handler._send(404, b"", "text/plain")
        else:
            handler._send(200, data, "audio/wav")
        return True
    content_types = {"/studio.css": "text/css", "/studio.js": "text/javascript",
                     "/piano.js": "text/javascript", "/roll.js": "text/javascript"}
    if handler.path not in content_types:
        return False
    data = files("musiccore").joinpath(handler.path[1:]).read_bytes()
    handler._send(200, data, content_types[handler.path])
    return True
