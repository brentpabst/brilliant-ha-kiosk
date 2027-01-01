# Harborline native kiosk trial (fork)

This is an opt-in deployment path for the reviewed Harborline fork of Brilliant Kiosk. The
existing upstream [Brilliant Kiosk integration](https://github.com/MikeI-Code/ha-brilliant-kiosk)
is the original Home Assistant distribution. The panel bundle and the Home Assistant integration
are separate packages. This fork does not publish or replace the upstream PyPI project.

## Before any live installation

* The first catalog entry, `v1.7.7-harborline.1`, is a candidate built twice, byte-identically,
  from merged native theme source `f1d561f62bd13bcffb22255a479f108f7ed654b3`, using
  `scripts/build-bundle.sh v1.7.7-harborline.1`. It contains 140 files listed in its internal
  MANIFEST.sha256, and has size 1,880,113 bytes and SHA-256
  `cf9bf3bec5faf92483307f8bf4989d270c5271ddd3166b07834b1269b6336cdc`.
* The second catalog entry, `v1.7.8-harborline.1`, is built twice, byte-identically, from merged
  source `15c920e0341718f6f68618064393ab33b35621f8`, using the same immutable builder and toolchain. It contains
  145 manifest files and has size 1,894,211 bytes and SHA-256
  `b3f74cfdf485f83b6ad8865be8234887eeacf992e3e0338b0bdcabd58238bc6c`. The earlier trial and official stable pins remain unchanged.
* The third catalog entry, `v1.7.8-harborline.2`, is built twice, byte-identically, from merged
  screensaver source `34b7349d6d29740798c34710007ee2ef539c1ffd`. It contains 147 manifest files,
  size 1,899,519 bytes, and SHA-256
  `afde2ef58fadf19552b01273ca9c1a659d32a5229e79cbf0449a4cd0d2eb6c07`. All earlier pins remain unchanged.
  The matching fork integration version is `0.5.11+harborline.3`.
* The fourth catalog entry, `v1.7.8-harborline.3`, is built twice, byte-identically, from merged
  room-first source `2e33731ae15337bafbc930b4462e53e3ed24ae15`. It contains 165 manifest files,
  size 1,938,279 bytes, and SHA-256
  `1a6cae85bc4cdd26105fd33786745de2e73de04a4d424583750628e32dd09e15`. All earlier reviewed pins remain unchanged.
  The matching fork integration version is `0.5.11+harborline.4`. Room-first is opt-in
  via `ROOM_UI=1`; the existing dashboard and stock appearance remain the default.
* The fifth catalog entry, `v1.7.8-harborline.4`, is built twice, byte-identically, from merged
  source `f29706c28cdda5dd43c7a01cd1ba2ddda4cfeb06`. It contains 166 manifest files,
  size 1,953,731 bytes, and SHA-256
  `42aca506a22affb333d331738071d1a6937c92bfd177f716990c37ac4f9ee893`. Earlier pins remain unchanged.
  The matching fork integration version is `0.5.12+harborline.2`. This includes the room refresh,
  tile sizing, navbar Intercom and relay capability fixes.
* The sixth catalog entry, `v1.7.8-harborline.5`, is built twice, byte-identically, from merged
  source `0ff218ff0b347da56239833f8e3fc32611a9e565`. It contains 167 manifest files,
  size 1,956,768 bytes, and SHA-256
  `824b3b8578808ac2fa24f84f75d6d23cf90293d61bd515a14509887ad8a50ef0`. Earlier pins remain unchanged.
  The matching fork integration version is `0.5.12+harborline.3`. It adds per-panel control exclusions,
  Assist command feedback (wake tone off by default), and native LCD palette tuning.
* Publish the exact reviewed archive as the matching fork release asset, e.g.
  `brilliant-ha-kiosk-v1.7.8-harborline.5.tar.gz` on tag `v1.7.8-harborline.5`.
  The tag must identify its corresponding reviewed native source above. Independently download it and verify size,
  SHA-256 and internal manifest against the integration's pinned catalog before installing.
  No release is claimed to be published merely because a pin exists. A missing or mismatched
  download fails without reaching SSH upload. Never rebuild/replace a published tag's bundle;
  use a distinct version for changed bytes. The normal release workflow deliberately skips
  `-harborline.` tags; use the dedicated manual workflow below.

### Publish through GitHub Actions

In the fork's **Actions → Harborline trial release → Run workflow**, select branch **main**
and the intended reviewed tag (**v1.7.8-harborline.5** is the new default). The default unchecked **Publish** setting only builds and
verifies the pinned archive, and saves the three verified assets for review. No tag or release
is created in this mode. Once the owner approves publication, dispatch again with **Publish**
checked. The workflow repeats all checks before it creates anything.

The repeatable build uses the exact reviewed native commit (not the latest main), the original
builder, an isolated amd64 Debian 13.7 slim image pinned by digest (GNU tar 1.35, gzip 1.13),
a fixed umask, locale and source commit timestamp. A size or checksum mismatch stops the
workflow before any tag/release write. Inspect the runner/tool versions, source checkout,
file modes and internal manifest if it cannot reproduce the pin; never change the integration
pin just to make the job pass.

Only the explicit publish job receives GitHub contents-write permission. It refuses a tag
pointing to another commit, creates a draft prerelease, uploads missing assets without overwrite,
downloads every asset again and checks exact bytes before publishing. A matching previously
published prerelease is a verified no-op; a mismatching one is refused. An interrupted matching
draft can be resumed with a new approved dispatch, but existing wrong bytes/extra assets are
never overwritten or deleted. This workflow never marks the trial as GitHub's latest release.
It is disabled outside the fork's main branch and never publishes on PRs.

The HA management component remains a separately versioned integration package, not part of
this panel release. The workflow does not distribute or install it, publish PyPI packages, access
your Home Assistant instance, or operate any panel.
* The catalog is a reviewed local trust root, not a signature from the release page. If the
  release site is later compromised, changing the archive or its accompanying checksum cannot
  change the accepted bytes. Any later fork pin requires a reviewed integration update.
* Prepare a full Home Assistant backup and preserve the existing `custom_components/brilliant_kiosk`
  directory and integration version. Existing config entries, SSH host-key trust, entity IDs,
  panel settings and credentials remain where HA already stores them. Do not copy them to the
  fork, to a package, or to a separate tool.

## Install the HA management code

The fork's management component has the same HA domain `brilliant_kiosk` and retains
`pybrilliantkiosk==0.1.11` from official PyPI. It cannot coexist with a second component using
that same domain. The official library's installed-panel key discovery reads `ha-kiosk-setup`'s
actual allowlist, so it supports the new theme settings after a successful update without an
unpublished PyPI package or a runtime monkey patch.

For a controlled private trial, build the review-only integration ZIP described below and
replace **only** `/config/custom_components/brilliant_kiosk` with the prepared component, using
your existing Home Assistant configuration-management workflow. Stage and back up the original
directory rather than overlaying old files. Restart Home Assistant once and confirm every
existing panel device is healthy; do not remove/re-add config entries, MQTT devices or credentials.
Do not install the panel tarball into the integration directory.

For longer-term HACS/Marketplace distribution, publish the fork management code in a separate
integration-only distribution repository (for example a future
`brentpabst/ha-brilliant-kiosk-harborline`, not created by this change), preserving the usual
`custom_components/brilliant_kiosk` layout, its own `hacs.json` and its own integration release
versions. Do not register the panel bundle repository as the upstream integration or distribute
the integration under the upstream PyPI identity. Remove or pause the official integration
distribution's automatic updates while managing the local fork; do not uninstall the live HA
integration or delete any existing entries as part of a repository change. An official integration
update offered by Repairs is an upstream update, not a new fork management package.

## Opt in one already managed panel

1. Confirm the device's displayed room and current kiosk version, `Manage installs` is on,
   and the panel is connected. Select **Harborline (reviewed fork)** on that panel's existing
   **Release channel** selector only. Other panels continue using their own Stable or Nightly
   choice. Initial setup continues to install only the upstream stable channel.
2. Its existing Kiosk update entity offers the reviewed fork version if the current stable
   baseline is not newer (a nightly or unrecognized installed version needs an explicit choice).
   Review the update and install it, or use the existing admin-only action with that specific
   panel's config-entry ID:
   ```yaml
   action: brilliant_kiosk.install_version
   data:
     config_entry_id: 01J0EXAMPLE
     tag: v1.7.8-harborline.3
   ```
   This uses the existing host-key-pinned SSH connection, archive verification, detached
   `ha-kiosk-setup` installation and connected-heartbeat/automatic rollback. It does not send
   a replacement kiosk.env, token, layout, voice, slider or intercom setting. It does not issue
   any release download or SSH call to another device. A changed channel during download also
   cancels the custom install before upload.
3. Confirm this device reports the fork VERSION, active and connected. Stock remains the default
   native theme even on the new bundle. Enable Harborline with the existing admin action:
   ```yaml
   action: brilliant_kiosk.set_env
   data:
     config_entry_id: 01J0EXAMPLE
     values:
       KIOSK_THEME: harborline
       KIOSK_THEME_MODE: auto
     restart: true
   ```
   Only the selected panel's theme settings change. The integration validates the effective theme
   settings against that panel's installed setup tool before using its existing locked settings
   write. `auto` uses a valid ambient sensor, sun, or local clock fallback as described in
   [the manual](MANUAL.md). You can set mode to `dark` or `light` explicitly.

## Roll back

For a visual-only issue, set `KIOSK_THEME: stock` with the same action and restart that panel.
For a version issue the installer attempts its existing rollback automatically on activation
failure; if a successful trial needs reversal, clear the five theme settings with the service
(`delete`) or switch to stock before rollback, select **Stable** (or the original Nightly
channel), then enable and press the existing **Rollback** button for the panel. Check the prior
version and active/connected state; use the existing explicit `install_version` action for a
reviewed official version if the prior archive is unavailable. Selecting a channel itself never
installs anything. An explicit older version install or rollback is an intentional downgrade.
The panel may continue to offer the fork after a rollback if you leave Harborline selected.

If reverting the Home Assistant management code as well, restore its backed-up component folder
and restart HA. Keep existing config entries. With official integration code a fork version is
not recognized for automatic version ordering, so return the panel to an official version before
reverting management code. No physical panel behavior or hardware operation should be tested
during a remote software rollback.

## Build/review the HA integration artifact

From a clean reviewed source commit, run
`python scripts/build-harborline-integration.py`. This creates a deterministic ZIP of just the
tracked custom component (including the independently reviewed pin), license notices, its SHA-256 and source
metadata in ignored `dist/`. It is a local management package, not a release or a panel tarball.
A clean commit and fork-marked component version are required; it never publishes anything,
installs anything or reads Home Assistant configuration.
