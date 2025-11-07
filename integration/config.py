from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class OAuthConfig:
    token_url: str
    client_id: str
    client_secret: str
    scope: Optional[str] = None


@dataclass(frozen=True)
class FeedEndpoints:
    export_url: str
    media_upload_url: str


@dataclass(frozen=True)
class IntegrationConfig:
    company_slug: str
    page_size: int
    export_from_file: Path
    guid_log_file: Path
    uploads_summary_file: Path
    default_export_from: Optional[datetime]
    oauth: OAuthConfig
    feed: FeedEndpoints
    request_timeout: int = 30

    @staticmethod
    def load(path: Path) -> "IntegrationConfig":
        with path.open("r", encoding="utf-8") as handle:
            raw_config: Dict[str, Any] = json.load(handle)

        base_dir = path.parent
        oauth_block = raw_config.get("oauth", {})
        feed_block = raw_config.get("feed", {})
        files_block = raw_config.get("files", {})

        client_id = os.getenv("FEED_CLIENT_ID", oauth_block.get("clientId"))
        client_secret = os.getenv("FEED_CLIENT_SECRET", oauth_block.get("clientSecret"))
        if not client_id or not client_secret:
            raise ValueError(
                "Client credentials must be provided either in config file or via "
                "FEED_CLIENT_ID / FEED_CLIENT_SECRET environment variables."
            )

        token_url = oauth_block.get("tokenUrl")
        if not token_url:
            raise ValueError("Missing OAuth token URL in configuration.")

        export_url = feed_block.get("exportUrl")
        media_upload_url = feed_block.get("mediaUploadUrl")
        if not export_url or not media_upload_url:
            raise ValueError("Feed export and media upload URLs must be configured.")

        export_from_path = files_block.get("exportFromPath", "state/last_run.json")
        guid_log_path = files_block.get("guidLogPath", "state/upload_guids.jsonl")
        summary_log_path = files_block.get("summaryLogPath", "state/run_summary.jsonl")

        default_export_from = raw_config.get("defaultExportFrom")
        parsed_default: Optional[datetime] = None
        if default_export_from:
            parsed_default = datetime.fromisoformat(default_export_from.replace("Z", "+00:00")).astimezone(
                timezone.utc
            )

        config = IntegrationConfig(
            company_slug=raw_config.get("companySlug", "consilimo"),
            page_size=int(raw_config.get("pageSize", 100)),
            export_from_file=(base_dir / export_from_path).resolve(),
            guid_log_file=(base_dir / guid_log_path).resolve(),
            uploads_summary_file=(base_dir / summary_log_path).resolve(),
            default_export_from=parsed_default,
            oauth=OAuthConfig(
                token_url=token_url,
                client_id=client_id,
                client_secret=client_secret,
                scope=oauth_block.get("scope"),
            ),
            feed=FeedEndpoints(
                export_url=export_url,
                media_upload_url=media_upload_url,
            ),
            request_timeout=int(raw_config.get("requestTimeoutSeconds", 30)),
        )
        return config
