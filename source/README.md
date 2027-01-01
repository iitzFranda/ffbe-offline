# Source code

This folder contains the offline adaptation, local game logic and Android integration.

| Folder | Purpose |
| --- | --- |
| `server/` | Local game logic, campaign persistence and request handlers. |
| `exvius/` | Original-client integration, content preparation and release tools. |
| `memorial/android/` | Android download/bootstrap integration and embedded local runtime. |
| `harness/` | Protocol and content inspection utilities. |
| `docs/` | Supporting format and implementation documentation. |

## Building

The current release script runs on Windows.

The build uses Java 11, Python 3.10, Node.js, Android SDK platform 33 with build-tools 36.0.0, Gradle 7.6.4, Chaquopy 16.1.0, apktool 3.0.3 and Frida Gadget 17.24.3 for arm64.

Set `JAVA_HOME` and `ANDROID_HOME` for your machine. The integration expects the verified original Global v9.0.0 APK at `repository snapshots/FFBE-Global-v9.0.0-original.apk` and the external tools under `tools/vendor/`. Original client binaries and signing keys are not part of the source repository.

The original APK SHA-256 is `955deacfbe4b3d0cd04e2947eb005e310915ba98132d71216626bfb3554ad246`.

The Android runtime is built from `memorial/android/`. Then `exvius/android_build.py --local-engine --speed 1 --release-version 9.0.0-offline.2 --release-code 9002` prepares the integrated client. Package it with apktool, align it with zipalign, and sign it with your own private signing key. Keep the same key for future updates to your installation.

`exvius/build_distribution.ps1` runs these steps with `JAVA_HOME`, `ANDROID_HOME` and `EXVIUS_KEYSTORE_PASSWORD` set. Its `KeyStore` and `KeyAlias` parameters select your private signing key. Distribution builds disable Android debugging.

`exvius/build_release_data.py` packages the complete accepted game data from the established `data/` trees. It uses the same original/recovered/overlay precedence as `exvius/push_client_cache.py`, excludes campaign saves, and generates the release data manifest.

Original APK artwork, fonts and startup resources are in the downloaded `game-assets.apk` archive. `GameAssets` makes it available to Android's asset reader, and the original Cocos asset-path getter points to the same archive. The first-download screen does not need these files. Keep the data download complete before starting the original game activity.

For an existing data release, `exvius/build_release_data.py --add-client-assets --tag v0.1.1 --revision 2` adds this resource pack while reusing the unchanged large data parts.

For a new release, upload the new data parts and APK as release assets, then update `data/latest.json` with their exact URLs, sizes, checksums and increasing version numbers. Keep the APK in `release/` as well for a direct repository download. The app only checks this static manifest; gameplay does not require a hosted game server.

## Simplified Chinese UI preview

### Syncing upstream and releasing the Chinese preview

Merge upstream into an integration branch and review the release manifests, Android launcher, and overlap with fork changes before updating the fork main branch. A source merge does not migrate the Chinese APK. Match the preview base APK, native library and story data revision, then verify fresh startup, same-key upgrades, and both language options before changing the download link. The Chinese preview must only offer APK updates signed with its own release key.

For v0.2.11 (r54), put the upstream APK outside the repository and pass it as the first build argument. The builder checks the APK and library hashes, includes the fork’s pinned data manifest, removes ranked raid networking and rebuilds the save bridge with local-only methods. Supply the reviewed story archive with `--story-column 8` and the matching bilingual battle DAT with `--battle-patch`. The r51–r54 packs leave the r50 battle table and previously translated story paths unchanged. Sign with the same preview key to support updates over existing preview installs. Historical builds v0.2.7 and v0.1.93 use r50 and r39 manifests from Git history.

### Unit and inventory localization on r54

The expanded Simplified Chinese build uses three local outputs from the sibling
`FFBE_localization` repository. Follow its `docs/zh-cn-options.md` instructions
for r54. From the fork root in PowerShell, point `$unitOut` to the output
directory and pass these arguments alongside the existing r54 options,
navigation, story, speaker, battle and quest inputs.

```powershell
--unit-ui "$unitOut/unit-ui.json" `
--mst-text "$unitOut/mst-text.json" `
--ui-sprites "$unitOut/unit-captions.zip"
```

The master index includes localized names, descriptions and parameterized
skill effects. The renderer preserves the game's numerical values and control
tags. The sprite archive includes both languages, the button states used by
unit details and the original tutorial diagrams with translated labels.
Unknown keys and frames use the stock resources. The language picker remains
available. No new game data download is required on an existing r54 install.

Run `python -m unittest discover -s source/exvius -p test_zh_cn_preview.py`
to check the builder. On a test device, open a unit from the party, inspect
equipment, hold a skill for details, open the maximum stats preview and return.
Repeat after switching to English. Keep both the APK and its local inputs
outside Git. The published r54 APK remains a separate release until rebuilt
and published with a higher version code.

### Offline resource bundles

Use Python 3.10+ from the repository root. Original ZIPs and output bundles stay outside Git. The following PowerShell commands use the filenames in the release URLs. Omit `--download` when all originals are already present. Only missing packs are fetched with curl. A failed download can resume from its `.zip.part` file.

```powershell
$local = 'D:/ffbe-local/r54'
python source/exvius/build_offline_bundle.py "$local/Exvius-r54-full.zip" --packs "$local/packs" --download
python source/exvius/build_offline_bundle.py "$local/Exvius-r54-full.zip" --verify
git show 09a7342:data/latest.json | Set-Content -Encoding utf8 "$local/r50.json"
python source/exvius/build_offline_bundle.py "$local/Exvius-r50-to-r54.zip" --packs "$local/packs" --base-manifest "$local/r50.json"
python source/exvius/build_offline_bundle.py "$local/Exvius-r50-to-r54.zip" --verify --base-manifest "$local/r50.json"
```

For r39, use `34d9971:data/latest.json` as the base and change the output name accordingly. On macOS, run the same Python commands with `python3`, set `local="$HOME/ffbe-local/r54"` and use `git show 09a7342:data/latest.json > "$local/r50.json"`. A base must match an exact prefix of the current pack list. If older entries change, use a full bundle.

You can keep the verified full ZIP as your local pack cache. The following PowerShell example builds the r50 upgrade from the full ZIP without extracting it or accessing the network. When building a later revision, combine `--reuse-bundle` with `--download` to fetch missing packs. Files in `--packs` take priority. All reused packs must match the new manifest's size and SHA-256. If a same-size pack changed, put its replacement in `--packs` before retrying. Keep the output path separate from the input ZIP.

```powershell
python source/exvius/build_offline_bundle.py "$local/Exvius-r50-to-r54.zip" --packs "$local/packs" --reuse-bundle "$local/Exvius-r54-full.zip" --base-manifest "$local/r50.json"
```

The outer ZIP64 archive stores the original ZIPs in manifest order as `r54/<pack-id>.zip`. Transfer just one bundle to Downloads over a connection and filesystem supporting large files. Leave it zipped and keep space for the installed data and one temporary pack. The app uses Android’s document picker and the manifest inside the signed APK. It checks each required pack’s size and SHA-256 before extraction, tracks completed packs across restarts, and applies the bundled language patch after installation. It never imports a save or preferences from the source device. After the game starts successfully, the transfer ZIP can be removed from Downloads.

### Chinese release signing

For public builds use `--zh-cn-release` with the reviewed r54 inputs above, `--keystore`, `--key-alias` and the local signing password supplied via `FFBE_PREVIEW_SIGNING_PASSWORD`. Keep credentials and the encrypted key outside Git. Never generate a replacement on missing configuration. Verify the final APK with `apksigner verify --print-certs` before publishing.

- Package: `com.exvius.offline.zhcn`. The build disables Android debugging and verifies the release certificate before writing the output.
- Certificate SHA-256: `8af46eaba7d7bb695b8c7cd2e173e010e13a612575cc3cef17d97a10825982ed`. Keep this identity and increase versionCode on future releases. Review binary manifest attributes and base hashes when updating upstream.
- The current Chinese r54 development build uses Android versionCode `9151` and versionName `0.2.11-zhCN7`. For each new release, update `ZH_CN_VERSION_CODE` and `ZH_CN_VERSION_NAME` in `source/exvius/build_zh_cn_preview.py`. The version code must exceed every previously published Chinese build. For the pinned v0.2.11 manifest, the replacement name must occupy the same 12 UTF-16 code units as `offline.2.11`. Verify both fields in the signed APK with `aapt2 dump badging`.
- Keep the reviewed upstream base at build 9145 for r54 data compatibility checks. A Chinese-only APK update does not change the data revision or require a new ZIP. Compare the embedded `assets/preview-data-manifest.json` with the previous r54 release before publishing.
- The original r54 standalone test used this identity. The legacy v0.2.7 preview uses a separate sandbox. Keep that installation for its saves. A new sandbox needs the full resource bundle or network download.
- Reserve `--standalone-test` for development on isolated devices with a separate development key. It has the same package ID as the release. Do not distribute debug builds or sign them with the release key.

### Simplified Chinese development build 9151

Use the same r54 inputs as 9150 with the changes documented in `FFBE_localization/docs/zh-cn-9151.md`. Keep the previously released APK for comparison. The additional shared speaker table has a fixed path, size and digest. Verify Rain and Lasswell in the scene outside the Earth Shrine and check that the existing 940 scene packs and the battle table are intact.

The title draws its report and save controls independently of the game text tables. `offline_captions.py` checks the r54 draw sites and scopes Android dialog labels to their owning methods. Switch languages through Options and restart. In both languages check the save selector, management choices and report dialog. Cancel the dialog without sending or saving a report. Preserve user-entered names, paths, actions, report contents and the explanation of data included in a report.

Provide `--scene-rows "$out/scene-rows.json"` alongside `--story-column 8`, the 9151 story TAR, the battle data and the usual UI inputs. The extra rows use the full unmodified UTF-8 script line as the lookup key. This includes the ID, English text and other language columns. The resolver checks the language and input bytes before assigning the display string. A miss leaves the existing selection and fallback available. The Global Chinese source can carry language-specific line breaks and pauses. Speaker, page and input controls stay aligned to the r54 script. Keep the local row dictionary out of Git.

Build `navigation.json` using the sibling repository's `build_r54_routes.py` and pass it as `--navigation-text`. The updated sprite atlas contains all twelve footer frames, including the normal and glowing versions of the summon button. Only a complete and recognized set replaces the older child captions. On a new profile, capture several frames during the home summon hint. The caption should appear once throughout the pulse. Check the first and last rows in the Vortex list as well as the English fallback.

The supplemental Dollhouse map packs contain a tenth display column, including puzzles where all the original SG columns were blank. Re-run `verify_zh_cn_resources.py` using 9150 as the previous APK. It verifies the embedded bilingual frame buffers, the complete lookup directory and values, the unchanged prior scenes, the new maps, the battle table and the r54 manifest. Read the separate row and scene counts as overlapping coverage.

### Expanded Simplified Chinese resources in 9150

Follow `FFBE_localization/docs/zh-cn-official.md` in the sibling repository after preparing the 9149 inputs. Use the 9149 shop file for `--unit-ui`. From the new output directory pass `official-ui.json` to `--official-ui`, `mst-text.json` to `--mst-text`, `official-captions.zip` to `--ui-sprites`, `official-story.tar` to `--story-patch` and `quest-details.json` to `--quest-details`. Keep `--story-column 8` and the original battle, NPC, navigation, settings, resource bundle and editor options.

The shared text resolver is restricted to the verified r54 native library and an explicit set of UI keys. The builder checks the frame layout signature. Chinese and English pixels are compressed separately. The native loader checks the geometry, inflates a single matching tile, uploads it and frees the buffer. Non-premultiplied textures accept only opaque pixels. The English resolver and resource fallback remain available.

For acceptance, update an isolated device that already has r54 installed. Check the language setting after relaunch, open a special quest detail page, inspect challenge counts, visit the Mog Minister and compare the same exchange menu in English. Verify the original r54 pack manifest and the release certificate before distribution.

### Simplified Chinese shop and summon screens in 9149

Build the unit catalogue first, then follow `FFBE_localization/docs/zh-cn-shop.md` in the sibling localization checkout. Use the merged `unit-ui.json`, `mst-text.json` and `shop-captions.zip` for `--unit-ui`, `--mst-text` and `--ui-sprites`. The shop catalogue also reads the r54 ordering in `source/server/content/permanent_shops.json`. Keep the current language, navigation, quest, story, battle and editor inputs.

The v0.2.11 ARM64 changes select translated display strings and approved pixel rectangles. They retain native prices, exchange limits, reward data, season IDs and button targets. The dropdown keeps the live counts. Translated step labels use the panel's system font fallback for Chinese glyphs. English mode keeps the stock font and artwork. Recheck the native call sites and the frame layout digest before adapting a different upstream release.

For a local check, run `python -m unittest test_zh_cn_preview test_editor_link test_offline_bundle` with `source/exvius` on `PYTHONPATH`. In the emulator check a bundle list and details, material categories, a shop filter with a nonzero count, step rewards and the English round trip.

### Direct save editing in Chinese builds 9147 and later

Build 9148 adds the optional `common_points` object to the existing protocol. Its presence tells editor 0.4.0 that the game supports common enhancement materials. The game accepts only `points/<token>` entries from the 14-token allowlist, as nonnegative signed 32-bit integer targets. They update only `exvius_unit_points.banks["0"]`. Preserve per-series banks, inventory, existing material units and the roster. Test the 37 denominations against the r54 master by setting `FFBE_R54_UNITS` to the decoded `F_UNIT_MST.ndjson` if the standard local r54 inputs are elsewhere.

Android 11 and later can use the signed companion editor 0.3.0. Only the Chinese release build exposes the separate `com.exvius.offline.zhcn.editor` provider. It uses the existing save handoff process and does not export the game's original providers. The editor checks the game package and certificate. Every provider call checks the caller's package, unique UID ownership and current signing certificate. Debug keys are intentionally rejected.

The release builder reads `../ffbe-save-editor/build/r54-catalog.zip` by default. Pass `--editor-catalog <path>` if needed. It verifies and embeds only numeric item limits, unit level caps and XP tables. Regenerate the catalogue with the editor repo's `prepare_catalog.py`. Review both table hashes and the binary manifest layout when changing the base APK or data revision.

The editor reads a projection of the active slot over a local pipe. Only a slot-bound revision token and a batch of numeric changes go back. The authoritative game process checks the limits, loadouts and unit IDs. The main process holds a file lock until it has stopped its activities. To prevent cached writes, the save handoff process retires the stopped game process on a confirmed change, rechecks the campaign digest and atomically replaces only that slot's campaign. It never accepts paths, slot choices or process IDs from the editor. Open the game again to load the result. Finish battles and save first. Each slot's last edit can be undone in the editor while the saved bytes are unchanged.

Run the editor repo's `python tests/roundtrip.py` first. Then from this repository run `python -m unittest discover -s source/exvius -p test_editor_link.py -v` in PowerShell, or substitute `python3` in a macOS shell. Use a JDK on PATH and the same `ANDROID_JSON_JAR` as the editor. The cross-repo test requires the generated r54 catalogue and synthetic fixtures. It compares ZIP mode and direct editing and tests stale revisions, wrong slots, failed handoff and undo. On an isolated device verify the old-to-new upgrade, foreground exclusion, conflicting updates and in-game reload.

### Building a preview APK (legacy r39 example)

The preview builder takes the published `release/exvius-offline-v0.1.93.apk` and adds a Simplified Chinese choice to the game's language picker. `--options-text` supplies the Options and language dialog translations. `--navigation-text` supplies the shared navigation, main menu, and first-level screen translations. English and any keys without a translation use the original resources. This preview uses the same game data as the published build.

From the repository root in PowerShell, install the assembler with `python -m pip install keystone-engine==0.9.2`. Set `FFBE_PREVIEW_SIGNING_PASSWORD` to the password for a local test key. The example uses Android SDK Build-Tools 36.0.0 and Java on `PATH`.

```powershell
python source/exvius/build_zh_cn_preview.py release/exvius-offline-v0.1.93.apk `
  --options-text ../FFBE_localization/locales/zh-CN/options.json `
  --navigation-text ../FFBE_localization/locales/zh-CN/navigation.json `
  --output D:/ffbe-local/exvius-zh-cn-navigation.apk `
  --build-tools "$env:ANDROID_HOME/build-tools/36.0.0" `
  --keystore D:/ffbe-local/test.jks --key-alias ffbe-test
```

Omit both catalog flags to build the picker-only preview. Install the locally signed APK on a test emulator. Updates signed with the same local key can reuse the existing preview's downloaded data and language preference. Use **Options → Language Settings** to verify both choices. Open each footer destination to check its navigation and first-level labels.

Add `--story-column 8` to make Simplified Chinese map/event scripts read the tenth `^` field for story text and speaker labels, with English fallback when the field is absent. Story CPKs are prepared by `FFBE_localization/scripts/patch_story_zh_cn.py` and copied into the test install with `source/exvius/deploy_zh_cn_story.py`; both scripts leave the original CN APK, patched CPKs and saves outside Git.

To bundle the story data, add the following arguments to that PowerShell command.

```powershell
--story-column 8 --story-patch D:/ffbe-local/common-lang-patched.tar `
--android-jar "$env:ANDROID_HOME/platforms/android-33/android.jar" `
--apktool D:/ffbe-local/apktool.jar
```

Use apktool 3.0.3 and keep `java` and `javac` on `PATH`, or pass their paths with `--java` and `--javac`. The APK applies the bundled CPKs before opening the game with data revision r39. Android root access is unnecessary. An existing r39 installation can reuse its downloaded base data. For a fresh install, use matching r39 resources or build the current r54 preview for the bundles above.

Activity scene CPKs produced with `patch_story_zh_cn.py --story-events` can go in the same TAR. Pass `--battle-patch D:/ffbe-local/Ver127_dhR7sSxt.dat` to bundle the bilingual battle table generated by `FFBE_localization/scripts/patch_battle_zh_cn.py`. The preview selects the Chinese variant only for Simplified Chinese and keeps the original battle commands for the other languages.

To include speaker labels, build the story TAR with `patch_teller_zh_cn.py` and give the battle table builder `--speakers locales/zh-CN/speaker-names.json`. Pass the generated dialogue NPC catalogue to this APK builder with `--npc-names`.

Use `--unit-ui locales/zh-CN/unit-ui.json` with the catalogue from `FFBE_localization` to localize unit detail and equipment captions. For unit, item, equipment and ability names and descriptions, pass the local JSON from `FFBE_localization/scripts/build_unit_item_zh_cn.py` via `--mst-text`. The client looks up these entries only in Simplified Chinese and uses its original text for unmatched keys.

Use `--ui-sprites` with the local ZIP from `FFBE_localization/scripts/extract_sort_ui_zh_cn.py` to display matching official Simplified Chinese artwork for sorting, equipment slots, battle controls and story playback. The preview keeps the native button geometry and uses the stock art for unmatched frames. Existing build commands can also use `--sort-sprites`.
