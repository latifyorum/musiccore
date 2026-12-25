"""Assets shared by the workspace and the three local web servers."""
from importlib.resources import files


def serve_asset(handler):
    content_types = {"/studio.css": "text/css", "/studio.js": "text/javascript"}
    if handler.path not in content_types:
        return False
    data = files("musiccore").joinpath(handler.path[1:]).read_bytes()
    handler._send(200, data, content_types[handler.path])
    return True
