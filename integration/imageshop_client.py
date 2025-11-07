from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import requests


@dataclass
class ImageFetchResult:
    status_code: int
    url: str
    content: Optional[bytes]
    mime_type: Optional[str]

    @property
    def is_successful(self) -> bool:
        return (
            self.status_code == 200
            and self.content is not None
            and self.mime_type is not None
            and self.mime_type.startswith("image/")
        )


class ImageShopClient:
    def __init__(self, company_slug: str, logger: logging.Logger) -> None:
        self._company_slug = company_slug
        self._logger = logger
        self._session = requests.Session()

    def fetch_listing_image(self, item_code: str) -> ImageFetchResult:
        url = f"https://v.imgi.no/{self._company_slug}-{item_code}/listing"
        self._logger.debug("Checking ImageShop listing %s", url)

        response = self._session.get(url, timeout=30)

        mime_type = response.headers.get("Content-Type")
        content = response.content if response.status_code == 200 else None

        if response.status_code == 404:
            self._logger.debug("Listing not found for %s", item_code)
        elif response.status_code != 200:
            self._logger.warning(
                "Unexpected status %s from ImageShop for %s", response.status_code, item_code
            )

        return ImageFetchResult(
            status_code=response.status_code,
            url=url,
            content=content,
            mime_type=mime_type,
        )
