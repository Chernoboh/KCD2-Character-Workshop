"""Install only the SHA-256-pinned official portable converter, on demand."""
import hashlib
import os
from pathlib import Path
import tempfile
from time import monotonic
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

URL = "https://github.com/Markemp/Cryengine-Converter/releases/download/v2.0.2/cgf-converter.exe"
HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
SIZE = 89738648
RELATIVE = Path("tools/CryengineConverter_2.0.2/cgf-converter.exe")


def trusted(url):
    p = urlsplit(url)
    return p.scheme == "https" and p.hostname in HOSTS and p.port in (None, 443) and not p.username and not p.password


class ReleaseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not trusted(newurl):
            raise ValueError("Unexpected converter download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def matches(path, pin):
    try:
        if path.stat().st_size != SIZE or not path.is_file():
            return False
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == pin
    except OSError:
        return False


def install_converter(root, configured=None, *, status=lambda _: None, opener=None):
    """Return (valid path, just downloaded); no config writes or executable launch."""
    from workshop import PIN
    root = Path(root).resolve()
    if configured:
        path = Path(configured).expanduser()
        path = (root / path).resolve()
        if matches(path, PIN):
            return path, False
    target = root / RELATIVE
    if not target.resolve().is_relative_to(root):
        raise ValueError("Converter installation path leaves Workshop")
    if matches(target, PIN):
        return target, False
    status("Downloading the official converter…")
    target.parent.mkdir(parents=True, exist_ok=True)
    opener = opener or build_opener(ReleaseRedirect())
    req = Request(URL, headers={"User-Agent": "KCD2-Character-Workshop/0.4.3", "Accept-Encoding": "identity"})
    tmp = None
    deadline = monotonic() + 180
    try:
        with opener.open(req, timeout=15) as response:
            if not trusted(response.geturl()):
                raise ValueError("Unexpected converter download source")
            length = response.headers.get("Content-Length")
            if length and int(length) != SIZE:
                raise ValueError("Unexpected converter download size")
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".converter-", suffix=".tmp", delete=False) as f:
                tmp = Path(f.name)
                got = 0
                digest = hashlib.sha256()
                while got <= SIZE:
                    if monotonic() > deadline:
                        raise TimeoutError("Converter download timed out")
                    chunk = response.read(min(1024 * 1024, SIZE + 1 - got))
                    if not chunk:
                        break
                    got += len(chunk)
                    if got > SIZE:
                        raise ValueError("Unexpected converter download size")
                    f.write(chunk)
                    digest.update(chunk)
                if got != SIZE or digest.hexdigest() != PIN:
                    raise ValueError("Converter download did not match the official SHA-256")
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp, target)
        return target, True
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
