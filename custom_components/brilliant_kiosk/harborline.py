"""Opt-in Harborline bundles, independently pinned in the fork integration.

The catalog is deliberately local and reviewed. A release page, API response or a mutable
checksum served beside a bundle never expands this trust root. No per-panel URL is accepted.
The initial pin records the deterministic artifact built twice from the merged native-theme
source; publish those exact bytes before offering the trial to an opted-in panel.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from pybrilliantkiosk import Release, parse_version

from .pinned import PinnedRelease

FORK_RELEASES_URL = "https://github.com/brentpabst/brilliant-ha-kiosk/releases"
_VERSION = re.compile(r"^v(\d+)\.(\d+)\.(\d+)-harborline\.([1-9]\d*)$")

# Exact merged native theme source: f1d561f62bd13bcffb22255a479f108f7ed654b3.
# Do not generate pins from a mutable remote checksum. Review and publish the exact archive
# independently; the integration verifies its byte count and digest before SSH upload.
HARBORLINE_RELEASES: Mapping[str, PinnedRelease] = {
    "v1.7.7-harborline.1": PinnedRelease(
        sha256="cf9bf3bec5faf92483307f8bf4989d270c5271ddd3166b07834b1269b6336cdc",
        size=1880113,
    ),
    # Exact merged v1.7.8 sync, timer/camera and native clock/screensaver source.
    # 15c920e0341718f6f68618064393ab33b35621f8.
    "v1.7.8-harborline.1": PinnedRelease(
        sha256="b3f74cfdf485f83b6ad8865be8234887eeacf992e3e0338b0bdcabd58238bc6c",
        size=1894211,
    ),
    # Exact merged screensaver, ambient weather and alerts source.
    # 34b7349d6d29740798c34710007ee2ef539c1ffd.
    "v1.7.8-harborline.2": PinnedRelease(
        sha256="afde2ef58fadf19552b01273ca9c1a659d32a5229e79cbf0449a4cd0d2eb6c07",
        size=1899519,
    ),
    # Exact merged shared room-first native layout and preflight fixes.
    # 2e33731ae15337bafbc930b4462e53e3ed24ae15.
    "v1.7.8-harborline.3": PinnedRelease(
        sha256="1a6cae85bc4cdd26105fd33786745de2e73de04a4d424583750628e32dd09e15",
        size=1938279,
    ),
    # Exact merged room refresh, layout, intercom and relay fixes.
    # f29706c28cdda5dd43c7a01cd1ba2ddda4cfeb06.
    "v1.7.8-harborline.4": PinnedRelease(
        sha256="42aca506a22affb333d331738071d1a6937c92bfd177f716990c37ac4f9ee893",
        size=1953731,
    ),
    # Exact merged panel exclusions, Assist feedback and LCD palettes.
    # 0ff218ff0b347da56239833f8e3fc32611a9e565.
    "v1.7.8-harborline.5": PinnedRelease(
        sha256="824b3b8578808ac2fa24f84f75d6d23cf90293d61bd515a14509887ad8a50ef0",
        size=1956768,
    ),
}


def harborline_version(version: str | None) -> tuple[int, int, int, int] | None:
    """Parse only the fork's distinct version namespace; no arbitrary tag strings."""
    match = _VERSION.fullmatch(version or "")
    if match is None:
        return None
    major, minor, patch, revision = map(int, match.groups())
    return major, minor, patch, revision


def harborline_is_newer(candidate: str | None, installed: str | None) -> bool:
    """Offer known fork revisions without automatically downgrading newer official builds."""
    new = harborline_version(candidate)
    if new is None:
        return False
    old = harborline_version(installed)
    if old is not None:
        return new > old
    upstream = parse_version(installed)
    return (
        upstream is not None
        and not upstream.nightly
        and new[:3] >= (upstream.major, upstream.minor, upstream.patch)
    )


def catalog() -> tuple[Release, ...]:
    """Canonical release objects constructed from fixed pins and the fork URL, never fetched."""
    return tuple(
        Release(
            tag=tag,
            version=tag,
            prerelease=False,
            published_at=None,
            body="Reviewed Harborline native kiosk bundle. Opt-in to this panel only.",
            bundle_url=f"{FORK_RELEASES_URL}/download/{tag}/brilliant-ha-kiosk-{tag}.tar.gz",
            sha256_url=None,
        )
        for tag in HARBORLINE_RELEASES
    )


def pinned_harborline(release: Release) -> PinnedRelease | None:
    """Refuse noncanonical release metadata, including an alternate download URL."""
    return HARBORLINE_RELEASES[release.tag] if release in catalog() else None
