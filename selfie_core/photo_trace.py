"""Ephemeral, owner-scoped snapshots of workspace test inputs only."""
import base64
from contextvars import ContextVar

current_test = ContextVar("selfie_workspace_test", default=None)


class PhotoTrace:
    MAX_BYTES = 64 * 1024 * 1024

    def __init__(self, site, model):
        self.site, self.model = site, model
        self.preparation = []
        self.attempts = []
        self._images = []
        self._bytes = 0

    def _snapshot(self, content):
        try:
            return self._images.index(content)
        except ValueError:
            if self._bytes + len(content) > self.MAX_BYTES:
                return None
            self._bytes += len(content)
            self._images.append(content)
            return len(self._images) - 1

    def record(self, *, site, model, prompt, size, endpoint, uploads, style, negative):
        row = {"site": site, "model": model, "size": size, "n": 1, "endpoint": endpoint,
               "style": style, "prompt": prompt, "negative": list(negative or ()),
               "refs": [{"name": name, "index": self._snapshot(content)}
                        for name, content in uploads]}
        self.attempts.append(row)
        return row

    def image(self, index):
        if type(index) is not int or not 0 <= index < len(self._images):
            return None
        raw = self._images[index]
        mime = ("jpeg" if raw.startswith(b"\xff\xd8") else
                "webp" if raw.startswith(b"RIFF") else "png")
        return {"image": f"data:image/{mime};base64," + base64.b64encode(raw).decode("ascii")}

    def details(self, state, error):
        return {"site": self.site, "model": self.model, "state": state, "error": error,
                "preparation": self.preparation, "attempts": self.attempts}
