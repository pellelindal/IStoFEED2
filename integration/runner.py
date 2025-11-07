from __future__ import annotations

import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import IntegrationConfig
from .feed_client import FeedClient
from .imageshop_client import ImageFetchResult, ImageShopClient
from .state_store import StateStore


@dataclass
class RunCounters:
    total_products: int = 0
    image_candidates: int = 0
    uploads_succeeded: int = 0
    uploads_failed: int = 0
    images_missing: int = 0
    images_not_valid: int = 0


class IntegrationRunner:
    def __init__(
        self,
        config: IntegrationConfig,
        logger: logging.Logger,
    ) -> None:
        self._config = config
        self._logger = logger
        self._state_store = StateStore(config.export_from_file)
        self._feed_client = FeedClient(config, logger)
        self._image_client = ImageShopClient(config.company_slug, logger)

    def run(self) -> None:
        state = self._state_store.load()
        export_from = state.last_run or self._config.default_export_from

        if export_from:
            self._logger.info("Using exportFrom timestamp: %s", export_from.isoformat())
        else:
            self._logger.info("No exportFrom timestamp found; pulling first page without filter.")

        run_started_at = datetime.now(timezone.utc)
        counters = RunCounters()

        for product in self._feed_client.iter_products_missing_main_image(export_from):
            counters.total_products += 1
            item_code = self._extract_item_code(product)
            if not item_code:
                self._logger.warning("Skipping product without item code: %s", product)
                continue

            image_result = self._image_client.fetch_listing_image(item_code)
            if image_result.status_code == 404:
                counters.images_missing += 1
                continue
            if not image_result.is_successful:
                counters.images_not_valid += 1
                continue

            counters.image_candidates += 1

            try:
                response = self._feed_client.upload_image_from_url(
                    item_code=item_code,
                    image_url=image_result.url,
                    file_name=self._build_file_name(item_code, image_result),
                )
            except Exception as exc:
                counters.uploads_failed += 1
                self._logger.exception("Upload failed for %s: %s", item_code, exc)
                continue

            counters.uploads_succeeded += 1
            guid = self._extract_guid(response)
            self._logger.info("Uploaded main image for %s (guid=%s)", item_code, guid)
            self._write_guid_log(item_code, guid, response, image_result)

        self._logger.info(
            "Run complete: %s total | %s candidates | %s uploaded | %s failed | %s missing | %s invalid",
            counters.total_products,
            counters.image_candidates,
            counters.uploads_succeeded,
            counters.uploads_failed,
            counters.images_missing,
            counters.images_not_valid,
        )

        self._write_summary(run_started_at, counters)
        self._state_store.save(run_started_at)

    @staticmethod
    def _extract_item_code(product: Dict) -> Optional[str]:
        identifier = product.get("identifier") if isinstance(product, dict) else None
        if not isinstance(identifier, dict):
            return None
        product_no = identifier.get("productNo")
        if product_no:
            return str(product_no)
        import_code = identifier.get("importCode")
        return str(import_code) if import_code else None

    @staticmethod
    def _build_file_name(item_code: str, image_result: ImageFetchResult) -> str:
        if image_result.mime_type:
            extension = image_result.mime_type.split("/")[-1]
            return f"{item_code}.{extension}"
        return f"{item_code}.jpg"

    @staticmethod
    def _extract_guid(response: Any) -> Optional[str]:
        if isinstance(response, str):
            return response
        if isinstance(response, dict):
            for key in ("guid", "importId", "id", "mediaId"):
                value = response.get(key)
                if isinstance(value, str):
                    return value
            raw = response.get("rawResponse")
            if isinstance(raw, str) and raw:
                return raw
        return None

    def _write_guid_log(
        self,
        item_code: str,
        guid: Optional[str],
        response: Dict,
        image_result: ImageFetchResult,
    ) -> None:
        self._config.guid_log_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "itemCode": item_code,
            "guid": guid,
            "imageUrl": image_result.url,
            "response": response,
        }
        with self._config.guid_log_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload))
            handle.write("\n")

    def _write_summary(self, run_started_at: datetime, counters: RunCounters) -> None:
        self._config.uploads_summary_file.parent.mkdir(parents=True, exist_ok=True)
        summary = {
            "timestamp": run_started_at.isoformat(),
            **asdict(counters),
        }
        with self._config.uploads_summary_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(summary))
            handle.write("\n")
