from __future__ import annotations

import logging
from datetime import datetime, timezone
import re
from typing import Dict, Iterator, List, Optional, Tuple

import requests
from requests import Response, Session

from .config import IntegrationConfig


class FeedClient:
    def __init__(self, config: IntegrationConfig, logger: logging.Logger) -> None:
        self._config = config
        self._logger = logger
        self._session = Session()
        self._access_token: Optional[str] = None

    def _ensure_token(self) -> str:
        if self._access_token:
            return self._access_token

        self._logger.debug("Requesting OAuth token from %s", self._config.oauth.token_url)
        response = self._session.post(
            self._config.oauth.token_url,
            data={"grant_type": "client_credentials"},
            auth=(
                self._config.oauth.client_id,
                self._config.oauth.client_secret,
            ),
            timeout=self._config.request_timeout,
        )

        self._raise_for_status(response, "Failed to retrieve OAuth token")
        payload = response.json()
        access_token = payload.get("access_token")
        if not access_token:
            raise RuntimeError("OAuth token response missing access token.")
        self._access_token = access_token
        self._logger.debug("OAuth token acquired.")
        return access_token

    @staticmethod
    def _raise_for_status(response: Response, message: str) -> None:
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            details = ""
            try:
                details = response.json()
            except ValueError:
                details = response.text
            raise RuntimeError(f"{message}: {details}") from exc

    def iter_products_missing_main_image(
        self, export_from: Optional[datetime]
    ) -> Iterator[Dict]:
        page = 0
        while True:
            products, last_page = self._fetch_product_page(page, export_from)
            for product in products:
                yield product
            if last_page:
                break
            page += 1

    def _fetch_product_page(
        self, page: int, export_from: Optional[datetime]
    ) -> Tuple[List[Dict], bool]:
        access_token = self._ensure_token()
        params = {
            "showInactive": "true",
            "types": "PRODUCT",
            "orderByLanguageCode": "nb",
            "dateFormat": "SHORT",
            "page": str(page),
            "size": str(self._config.page_size),
            "excludeData": ",".join(
                [
                    "PRODUCT_HEAD",
                    "ATTRIBUTE",
                    "TEXT",
                    "RELATION",
                    "LINKED_TO",
                    "VARIANT",
                    "STRUCTURE",
                    "PACKAGING",
                    "ETIM",
                    "EPD",
                ]
            ),
            "missingMainImage": "true",
        }

        if export_from:
            export_from_utc = export_from.astimezone(timezone.utc)
            params["exportFrom"] = export_from_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

        self._logger.debug(
            "Requesting product page %s (exportFrom=%s)", page, params.get("exportFrom")
        )

        response = self._session.post(
            self._config.feed.export_url,
            params=params,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            },
            timeout=self._config.request_timeout,
        )
        self._raise_for_status(response, "Failed to fetch product page")
        payload = self._parse_json(response, context="product export")

        content = payload.get("content") or []
        last = payload.get("last", True)
        total = payload.get("totalElements", len(content))

        self._logger.debug(
            "Fetched %s products on page %s (last=%s, totalElements=%s)",
            len(content),
            page,
            last,
            total,
        )

        return content, bool(last)

    def upload_image_from_url(
        self,
        item_code: str,
        image_url: str,
        file_name: Optional[str] = None,
    ) -> Dict:
        access_token = self._ensure_token()
        body: Dict[str, object] = {
            "fileName": f"{item_code}.jpg",
            "url": image_url,
            "products": [
                {
                    "identifier": {
                        "importCode": item_code,
                        "productNo": item_code,
                    },
                    "mediaRoleCodes": [
                        "main_web",
                    ],
                    "sortNo": 0,
                }
            ],
        }
        self._logger.debug("Uploading media for %s via %s", item_code, image_url)
        response = self._session.post(
            self._config.feed.media_upload_url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "*/*",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=self._config.request_timeout,
        )
        self._raise_for_status(response, f"Media upload failed for {item_code}")
        payload = self._parse_json(
            response,
            context=f"media upload for {item_code}",
            allow_plain_text=True,
        )
        self._logger.debug("Media upload response for %s: %s", item_code, payload)
        return payload

    _GUID_PATTERN = re.compile(r"^[0-9a-fA-F-]{32,36}$")

    def _parse_json(
        self,
        response: Response,
        context: str,
        allow_plain_text: bool = False,
    ) -> Dict:
        try:
            return response.json()
        except ValueError as exc:
            if allow_plain_text:
                raw_text = response.text.strip()
                content_type = (response.headers.get("Content-Type") or "").lower()
                if self._looks_like_guid(raw_text):
                    self._logger.debug(
                        "Received GUID-only response during %s: %s", context, raw_text
                    )
                    return {"guid": raw_text}
                if "text/plain" in content_type:
                    self._logger.warning(
                        "Plain text response during %s (status=%s, content=%s)",
                        context,
                        response.status_code,
                        raw_text[:500],
                    )
                    return {"rawResponse": raw_text}

            raw_text = response.text.strip()
            snippet = raw_text[:500] + ("..." if len(raw_text) > 500 else "")
            content_type = response.headers.get("Content-Type")
            self._logger.error(
                "Expected JSON but received %s during %s (status=%s, snippet=%s)",
                content_type,
                context,
                response.status_code,
                snippet,
            )
            raise RuntimeError(f"Non-JSON response encountered during {context}") from exc

    def _looks_like_guid(self, text: str) -> bool:
        if not text:
            return False
        return bool(self._GUID_PATTERN.fullmatch(text))
