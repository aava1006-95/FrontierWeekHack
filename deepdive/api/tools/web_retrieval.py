
from datetime import datetime, timezone
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from api.tools.approved_sources import (
    get_approved_source,
)


ALLOWED_HOSTS = {
    "www.epa.gov",
    "marinedebris.noaa.gov",
    "www.unep.org",
}

MAX_CONTENT_LENGTH = 18000
MAX_DOWNLOAD_BYTES = 2_000_000
TIMEOUT = 15
USER_AGENT = "DeepDiveResearch/0.1"


def validate_url(url: str) -> None:
    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.hostname not in ALLOWED_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
    ):
        raise ValueError("URL is not permitted")


def fetch_html(url: str) -> str:
    validate_url(url)

    with requests.get(
        url,
        timeout=TIMEOUT,
        allow_redirects=False,
        stream=True,
        headers={"User-Agent": USER_AGENT},
    ) as response:

        if response.status_code != 200:
            raise ValueError(
                f"HTTP status {response.status_code}"
            )

        content = bytearray()

        for chunk in response.iter_content(8192):
            content.extend(chunk)

            if len(content) > MAX_DOWNLOAD_BYTES:
                raise ValueError("Download too large")

        return content.decode(
            response.encoding or "utf-8",
            errors="replace",
        )


def retrieve_approved_source(
    source_id: str,
) -> dict:

    try:
        source = get_approved_source(source_id)
        validate_url(source.url)

        parsed = urlparse(source.url)

        robots_url = (
            f"https://{parsed.hostname}/robots.txt"
        )

        robots = RobotFileParser()

        robots.parse(
            fetch_html(robots_url).splitlines()
        )

        if not robots.can_fetch(
            USER_AGENT, source.url
        ):
            raise ValueError(
                "Automated retrieval not permitted"
            )

        html = fetch_html(source.url)

        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        for element in soup(
            [
                "script",
                "style",
                "nav",
                "footer",
                "header",
                "aside",
                "iframe",
                "noscript",
            ]
        ):
            element.decompose()

        main = (
            soup.find("main")
            or soup.find("article")
            or soup.body
        )

        if main is None:
            raise ValueError("No readable content")

        paragraphs = []

        for paragraph in main.find_all("p"):
            text = paragraph.get_text(
                separator=" ",
                strip=True,
            )

            if len(text) >= 50:
                paragraphs.append(text)

        passages = []
        total_length = 0

        for index, text in enumerate(
            paragraphs, start=1
        ):
            if (
                total_length + len(text)
                > MAX_CONTENT_LENGTH
            ):
                break

            passages.append({
                "passage_id": (
                    f"{source_id}_p{index}"
                ),
                "text": text,
            })

            total_length += len(text)

        if not passages:
            raise ValueError(
                "Insufficient readable content"
            )

        return {
            "status": "success",
            "source_id": source.source_id,
            "title": source.title,
            "publisher": source.publisher,
            "url": source.url,
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "passages": passages,
        }

    except (requests.RequestException, ValueError) as error:
        return {
            "status": "unavailable",
            "source_id": source_id,
            "error": str(error),
            "passages": [],
        }
