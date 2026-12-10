import hashlib
import re
import time
import urllib.parse
import urllib.robotparser
from pathlib import Path
import requests
import urllib3
from collector.config import DEFAULT_TIMEOUT, MAX_RETRIES, RATE_LIMIT_SECONDS, USER_AGENT

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class PoliteHTTPClient:
    """Rate-limited, retrying HTTP client with robots.txt check and atomic file download."""

    def __init__(self, rate_limit: float = RATE_LIMIT_SECONDS, respect_robots: bool = True):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
        })
        self.rate_limit = rate_limit
        self.respect_robots = respect_robots
        self._last_req_by_host: dict[str, float] = {}
        self._robots_cache: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _throttle(self, url: str):
        host = urllib.parse.urlparse(url).netloc.lower()
        now = time.monotonic()
        last = self._last_req_by_host.get(host, 0.0)
        wait = self.rate_limit - (now - last)
        if wait > 0:
            time.sleep(wait)
        self._last_req_by_host[host] = time.monotonic()

    def is_allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parsed = urllib.parse.urlparse(url)
        host_key = f"{parsed.scheme}://{parsed.netloc}"
        if host_key not in self._robots_cache:
            rp = urllib.robotparser.RobotFileParser()
            robots_url = f"{host_key}/robots.txt"
            try:
                r = self.session.get(robots_url, timeout=10, verify=False)
                if r.status_code == 200 and "<html" not in r.text[:200].lower():
                    rp.parse(r.text.splitlines())
                    self._robots_cache[host_key] = rp
                else:
                    self._robots_cache[host_key] = None
            except Exception:
                self._robots_cache[host_key] = None
        rp = self._robots_cache[host_key]
        if rp is None:
            return True
        return rp.can_fetch("*", url)

    def get(self, url: str, timeout: int = DEFAULT_TIMEOUT, **kwargs) -> requests.Response:
        if not self.is_allowed(url):
            raise PermissionError(f"Blocked by robots.txt: {url}")
        last_err = None
        for attempt in range(1, MAX_RETRIES + 1):
            self._throttle(url)
            try:
                resp = self.session.get(url, timeout=timeout, verify=False, **kwargs)
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)
                    continue
                return resp
            except requests.RequestException as e:
                last_err = e
                if attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)
        raise RuntimeError(f"GET failed after {MAX_RETRIES} retries for {url}: {last_err}")

    def head(self, url: str, timeout: int = 15) -> tuple[int | None, dict]:
        if not self.is_allowed(url):
            return 403, {"error": "robots.txt"}
        self._throttle(url)
        try:
            r = self.session.head(url, timeout=timeout, allow_redirects=True, verify=False)
            return r.status_code, dict(r.headers)
        except Exception as e:
            return None, {"error": str(e)}

    def download_file(self, url: str, dest: Path, timeout: int = 60) -> dict:
        """Download file with resume (.part) support and SHA-256 verification."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.stat().st_size > 0:
            sha = compute_sha256(dest)
            return {
                "status": "SKIPPED_EXISTS",
                "http_status": 200,
                "bytes": dest.stat().st_size,
                "sha256": sha,
            }

        if not self.is_allowed(url):
            return {"status": "BLOCKED_ROBOTS", "http_status": None, "bytes": 0, "sha256": ""}

        part = dest.with_suffix(dest.suffix + ".part")
        last_err = None
        for attempt in range(1, MAX_RETRIES + 1):
            existing_size = part.stat().st_size if part.exists() else 0
            headers = {"Range": f"bytes={existing_size}-"} if existing_size > 0 else {}
            self._throttle(url)
            try:
                with self.session.get(url, headers=headers, stream=True, timeout=timeout, verify=False) as r:
                    if r.status_code == 416 and part.exists():
                        part.replace(dest)
                        return {
                            "status": "DOWNLOADED",
                            "http_status": 200,
                            "bytes": dest.stat().st_size,
                            "sha256": compute_sha256(dest),
                        }
                    if r.status_code in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES:
                        time.sleep(2 ** attempt)
                        continue
                    if r.status_code not in (200, 206):
                        return {"status": "FAILED", "http_status": r.status_code, "bytes": 0, "sha256": "", "error": f"HTTP {r.status_code}"}

                    if r.status_code == 206 and existing_size > 0:
                        content_range = r.headers.get("Content-Range", "")
                        match = re.match(r"bytes\s+(\d+)-", content_range, re.I)
                        if not match or int(match.group(1)) != existing_size:
                            if part.exists():
                                part.unlink()
                            existing_size = 0
                            headers = {}
                            if attempt < MAX_RETRIES:
                                continue
                            return {
                                "status": "FAILED",
                                "http_status": r.status_code,
                                "bytes": 0,
                                "sha256": "",
                                "error": f"Invalid Content-Range while resuming: {content_range!r}",
                            }

                    mode = "ab" if r.status_code == 206 else "wb"
                    with part.open(mode) as f:
                        for chunk in r.iter_content(chunk_size=65536):
                            if chunk:
                                f.write(chunk)

                    part.replace(dest)
                    return {
                        "status": "DOWNLOADED",
                        "http_status": r.status_code,
                        "bytes": dest.stat().st_size,
                        "sha256": compute_sha256(dest),
                    }
            except requests.RequestException as e:
                last_err = e
                if attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)

        return {"status": "FAILED", "http_status": None, "bytes": 0, "sha256": "", "error": str(last_err)}


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()
