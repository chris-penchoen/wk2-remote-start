"""Best-effort live school closure/delay detection on the official district homepage."""
import os
import re
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

MAX_BYTES = 3_000_000

# Match an operational announcement, not ordinary Monday late start, early release,
# limited bus routes, or historical closure guidance in linked documents.
DISRUPTION = re.compile(
    r"\b(?:"
    r"no school(?: today| tomorrow)?|"
    r"school(?:s)?\s+(?:(?:will be|are|is|remain)\s+)?(?:closed|cancelled|canceled)|"
    r"(?:all|district)\s+(?:schools?\s+)?(?:closed|closure)|"
    r"school\s+(?:closure|closing|cancellation)|"
    r"classes\s+(?:(?:are|will be)\s+)?(?:cancelled|canceled)|"
    r"(?:two|2|one|1|three|3)[ -]+hours?[ -]+(?:late|delay(?:ed)?)|"
    r"(?:delayed|emergency late)\s+(?:start|opening)|"
    r"school(?:s)?\s+(?:(?:will|are)\s+)?(?:start|open)(?:ing)?\s+(?:late|on a delay)|"
    r"emergency\s+(?:closure|closing)|"
    r"(?:remote|virtual|asynchronous)\s+learning\s+day|"
    r"snow day"
    r")\b", re.IGNORECASE
)

class PageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.ignored = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.ignored.append(tag)

    def handle_endtag(self, tag):
        if self.ignored and tag == self.ignored[-1]:
            self.ignored.pop()

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)

    def text(self):
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def parse_homepage(html: str) -> bool:
    """True if a possible disruption is visible; raise if format is unfamiliar.

    A false result means only that this homepage has no recognized notice.
    It does not prove that every school is open.
    """
    parser = PageText()
    parser.feed(html)
    parser.close()
    text = parser.text().casefold().translate(str.maketrans({"–": "-", "—": "-", "‑": "-"}))
    identity = os.environ["JEEP_CLOSURE_PAGE_IDENTITY"].strip().casefold()
    if not identity or identity not in text:
        raise ValueError("School status page identity missing")
    # Optional markers bracket the current notice section, excluding calendars.
    start = os.getenv("JEEP_CLOSURE_START_MARKER", "").strip().casefold()
    end = os.getenv("JEEP_CLOSURE_END_MARKER", "").strip().casefold()
    if bool(start) != bool(end):
        raise ValueError("Configure both notice markers or neither")
    if start:
        left = text.find(start)
        right = text.find(end, left + len(start))
        if left < 0 or right < 0:
            raise ValueError("School status page layout not recognized")
        text = text[left + len(start):right]
    return bool(DISRUPTION.search(text))


def live_disruption() -> bool:
    url = os.environ["JEEP_CLOSURE_URL"].strip()
    origin = urlsplit(url)
    if origin.scheme != "https" or not origin.hostname or origin.username or origin.password:
        raise ValueError("Use an official public HTTPS school status page")
    request = Request(url, headers={
        "User-Agent": "JeepSchoolDayCheck/1.0",
        "Accept": "text/html",
        "Cache-Control": "no-cache",
    })
    with urlopen(request, timeout=12) as response:
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.hostname != origin.hostname:
            raise ValueError("Unexpected district redirect")
        if response.headers.get_content_type() != "text/html":
            raise ValueError("Unexpected district response type")
        age = response.headers.get("Age")
        if age is not None and int(age) > 300:
            raise ValueError("District response is too old")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("District page exceeds size limit")
        return parse_homepage(raw.decode(response.headers.get_content_charset() or "utf-8"))
