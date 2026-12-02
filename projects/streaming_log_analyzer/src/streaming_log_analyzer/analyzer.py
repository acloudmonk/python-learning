"""Parse request records and summarize their statuses and paths."""

from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from heapq import nsmallest
from pathlib import Path


@dataclass
class Summary:
    requests: int = 0
    malformed: int = 0
    client_errors: int = 0
    server_errors: int = 0
    endpoints: Counter[str] = field(default_factory=Counter)
    endpoint_errors: Counter[str] = field(default_factory=Counter)

    @property
    def errors(self) -> int:
        return self.client_errors + self.server_errors

    @property
    def error_rate(self) -> float:
        if not self.requests:
            return 0.0
        return self.errors / self.requests

    def busiest(self, limit: int) -> list[tuple[str, int]]:
        return nsmallest(limit, self.endpoints.items(), key=lambda item: (-item[1], item[0]))


def parse_record(line: bytes) -> tuple[int, str] | None:
    try:
        fields = line.decode("utf-8").removesuffix("\n").removesuffix("\r").split("\t")
    except UnicodeDecodeError:
        return None
    if len(fields) != 2:
        return None

    status_text, endpoint = fields
    if len(status_text) != 3 or not status_text.isascii() or not status_text.isdecimal():
        return None
    status = int(status_text)
    if not 100 <= status <= 599 or not endpoint.startswith("/"):
        return None
    if not endpoint.isprintable() or any(character.isspace() for character in endpoint):
        return None

    return status, endpoint.partition("?")[0]


def iter_records(lines: Iterable[bytes]) -> Iterator[tuple[int, str] | None]:
    for line in lines:
        yield parse_record(line)


def summarize(lines: Iterable[bytes]) -> Summary:
    summary = Summary()
    for record in iter_records(lines):
        if record is None:
            summary.malformed += 1
            continue
        status, endpoint = record
        summary.requests += 1
        summary.endpoints[endpoint] += 1
        if status >= 400:
            summary.endpoint_errors[endpoint] += 1
            if status < 500:
                summary.client_errors += 1
            else:
                summary.server_errors += 1
    return summary


def analyze_file(path: Path) -> Summary:
    with path.open("rb") as log:
        return summarize(log)
