from dataclasses import dataclass
from typing import Optional

import requests

import paths


@dataclass
class UpdateInfo:
    current_version: str
    latest_version: str
    has_update: bool
    release_url: str
    download_url: Optional[str] = None
    notes: str = ""


def _parse_version(version: str) -> tuple[int, ...]:
    clean = version.strip().lstrip("vV").split("-", 1)[0]
    parts = []
    for part in clean.split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def check_for_update(
    repo: str,
    current_version: str = paths.APP_VERSION,
    asset_suffix: str = "-Setup.exe",
    timeout: int = 10,
) -> UpdateInfo:
    """Query GitHub Releases latest endpoint and compare with current_version."""
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    resp = requests.get(
        url,
        headers={"Accept": "application/vnd.github+json"},
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()

    tag = str(data.get("tag_name", current_version)).strip()
    release_url = str(data.get("html_url", f"https://github.com/{repo}/releases"))
    notes = str(data.get("body", "") or "")

    download_url: Optional[str] = None
    for asset in data.get("assets", []) or []:
        name = str(asset.get("name", ""))
        if name.endswith(asset_suffix):
            download_url = asset.get("browser_download_url")
            break

    has_update = _parse_version(tag) > _parse_version(current_version)
    return UpdateInfo(
        current_version=current_version,
        latest_version=tag.lstrip("vV"),
        has_update=has_update,
        release_url=release_url,
        download_url=download_url,
        notes=notes,
    )
