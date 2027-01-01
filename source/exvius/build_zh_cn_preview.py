"""Build a locally signed Exvius Offline Simplified Chinese preview APK."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tarfile
import tempfile
import zipfile
import zlib

from keystone import KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN, Ks
from editor_link import editor_manifest, editor_tables
from offline_captions import DRAW_LABELS, bind_labels, localize_offline_dialogs, render_label_code


APK_HASH_V0211 = '86d540d1f4030e6321683a73f15a938acdc9f642559de9fa05cd36d866f1c1b3'
LIB_HASH_V0211 = '8ed3cadda2185d2967e090c85774aceb59fc22d86726571ac00062e7f10217de'
APK_HASH_V027 = '52f0946ea19c0b43bda45e6f3d727a26dae67529e75f943ec9b7d72883a8e342'
LIB_HASH_V027 = '73549692b13081ffbd630f48155c03a96dd86cb35cff6e639a78ed793a1c4b39'
APK_HASH = 'e839a805b8736d8a529ac3d0c3d7ddf535b23aa2ead5a9639d1461b30862602e'
BOOTSTRAP_DEX = 'classes8.dex'
WEBVIEW_DEX = 'classes.dex'
BATTLE_TABLE = 'native/localized_texts/en/Ver127_dhR7sSxt.dat'
REPO_ROOT = Path(__file__).resolve().parents[2]
ANDROID_SOURCE = REPO_ROOT / 'source/memorial/android/src/main/java'
STORY_PACK_PATH = re.compile(r'common_lang/sd/(?:event|map)/(?:[A-Za-z0-9_-]+/)+[A-Za-z0-9_]+\.cpk')
SHARED_TELLERS = 'common_lang/sd/common/Ver94_map_common_tutorial.cpk'
SHARED_TELLERS_SHA256 = 'a419228c90683cc1df02ac999476eaaa1448973fd86edcf9b29e62c484393066'
LIB_HASH = 'dc5ca54ba0fce486b52a2367aaf73a7d04ef6c69e269dcbc3b9baabc20f8d2aa'
LIB_ENTRY = 'lib/arm64-v8a/libgame.so'
ASSEMBLY = Path(__file__).with_name('zh_cn_preview_arm64.s')
OPTIONS_ASSEMBLY = Path(__file__).with_name('zh_cn_options_arm64.s')
NAVIGATION_ASSEMBLY = Path(__file__).with_name('zh_cn_navigation_arm64.s')
PREVIEW_LABEL = '简体中文'.encode('utf-8') + b'\0'
LANGUAGE_KEY_OFFSET = 0x03dbf7a9
LANGUAGE_KEY_OFFSET_V027 = 0x03e561d1
LANGUAGE_KEY_OFFSET_V0211 = 0x03e7ef89
PROGRAM_HEADER = struct.Struct('<IIQQQQQQ')
GAME_SCENE_GET_TEXT = 0x0132ec50
TEXT_MANAGER_GET_TEXT = 0x0137ca80
GAME_SPRITE_FROM_FRAME = 0x0130c340
LAYOUT_SPRITE_FROM_FRAME = 0x0130c080
LAYOUT_SPRITE_FROM_NAME = 0x01344130
OPTIONS_CODE_RANGES = (
    (0x02321784, 0x023222d8),  # Download notification settings popup.
    (0x0232269c, 0x0233f934),  # Language dialogs and Options scene.
)
OPTIONS_ENTRY_LABELS = (
    'options_get_text', 'options_language_notice', 'options_sprite',
    'options_batch_frame', 'options_batch_named', 'options_back_sprite', 'options_account_label',
    'options_text_manager',
)
NAVIGATION_ENTRY_LABELS = (
    'navigation_footer_sprite', 'navigation_home_carousel_frame',
    'navigation_summon_tab_frame', 'navigation_archive_selected', 'navigation_archive_row', 'navigation_archive_filter',
    'navigation_town_confirm', 'navigation_recipe_scene', 'navigation_recipe_text',
    'navigation_rank_bonus_number',
)
NAVIGATION_CODE_RANGES = (
    (0x019f0edc, 0x019f1368),  # Shared Quest Report button and progress count.
    (0x01a56800, 0x01a56c00),  # Esper board attribute and resistance labels.
    (0x01f7e04c, 0x01f7e050),  # Tutorial heading.
    (0x01e60244, 0x01e60338),  # Craft menu heading.
    (0x01e63c48, 0x01e65694),  # Global shop layout.
    (0x01e65694, 0x01e65794),  # Shop heading.
    (0x01e66d48, 0x01e66d4c),  # Shop Lapis Held heading.
    (0x01e6745c, 0x01e68a24),  # Alternate shop layout.
    (0x020315ac, 0x020315b0),  # Tutorial heading.
    (0x02058534, 0x02058538),  # Esper list title.
    (0x0205c444, 0x0205c448),  # Insufficient esper skill points.
    (0x02064964, 0x02064968),  # Esper selection title.
    (0x02067ce0, 0x02067ce4),  # Paid esper board reset confirmation.
    (0x02067e3c, 0x02067e40),  # Esper board reset result.
    (0x02068098, 0x0206809c),  # Paid esper board reset title.
    (0x02068204, 0x02068208),  # Free esper board reset confirmation.
    (0x02068290, 0x02068294),  # Free esper board reset title.
    (0x0206a210, 0x0206a214),  # Empty esper magic list.
    (0x0206a7b0, 0x0206a7b4),  # Esper magic list title.
    (0x0206bff8, 0x0206bffc),  # Empty esper special list.
    (0x0206c598, 0x0206c59c),  # Esper special list title.
    (0x0206fd00, 0x0206fd04),  # Esper enhancement title.
    (0x020988b8, 0x0209a284),  # Shared upper status bar.
    (0x020ed48c, 0x020eda48),  # Friends menu layout used by the offline wrapper.
    (0x020edfc4, 0x020ee0c4),  # Friends heading.
    (0x02198ca0, 0x02198cbc),  # Empty Vortex category message.
    (0x0219954c, 0x02199588),  # Vortex heading.
    (0x0219ed98, 0x0219edb4),  # Empty Vortex dungeon list.
    (0x021a7db4, 0x021a7ddc),  # Empty Vortex mission list.
    (0x021a23f4, 0x021a23f8),  # How to Play heading.
    (0x021b5ae4, 0x021b5ae8),  # How to Play heading.
    (0x021be080, 0x021be084),  # How to Play heading.
    (0x021cbdac, 0x021cbdb0),  # How to Play heading.
    (0x021ad218, 0x021ad21c),  # Raid level countdown heading.
    (0x021ad328, 0x021ad32c),  # Raid time remaining label.
    (0x021af574, 0x021af578),  # Wave battle time remaining label.
    (0x021b0490, 0x021b0494),  # Challenge event time remaining label.
    (0x021b2338, 0x021b233c),  # Community event time remaining label.
    (0x0211fa0c, 0x0211fb0c),  # Summon heading.
    (0x02122ac0, 0x02122adc),  # Empty summons list message.
    (0x021335b4, 0x021335b8),  # Offline total Lapis in the original paid-Lapis slot.
    (0x02133608, 0x0213360c),  # Friend points owned in summon confirmation.
    (0x021336b0, 0x021336b4),  # Lapis owned in summon confirmation.
    (0x02133718, 0x0213371c),  # Currency name in summon confirmation.
    (0x02133770, 0x02133774),  # Owned currency count in summon confirmation.
    (0x02133b64, 0x02133c0c),  # Remaining uses and laps in summon confirmation.
    (0x0213506c, 0x02135070),  # Tickets owned in summon confirmation.
    (0x02136118, 0x0213611c),  # Owned count in multi-summon confirmation.
    (0x02136888, 0x0213688c),  # Owned count for alternate multi-summon layout.
    (0x02137090, 0x0213712c),  # Remaining uses and laps in multi-summon confirmation.
    (0x0213a978, 0x0213a97c),  # Step-up summon currency label.
    (0x0213aeb4, 0x0213aeb8),  # Step-up summon owned count.
    (0x02140e78, 0x02140e7c),  # Summon detail ticket possession.
    (0x0214284c, 0x02142850),  # Summon detail item possession.
    (0x021685ac, 0x021685b0),  # Ticket summon confirmation count.
    (0x0216bc0c, 0x0216bc10),  # Ticket inventory row label.
    (0x0216c0dc, 0x0216c0e0),  # Empty ticket inventory.
    (0x0216c370, 0x0216c374),  # Ticket inventory heading.
    (0x0219197c, 0x02191980),  # Drop rates WebView heading.
    (0x021fa6e4, 0x021fb280),  # Items page and heading.
    (0x021fc074, 0x021fc078),  # Item loadout quantity heading.
    (0x021fe524, 0x021fe528),  # Item loadout selection heading.
    (0x02242454, 0x02242458),  # Mail detail received date.
    (0x02249e34, 0x02249e38),  # Mail list heading.
    (0x0224a9cc, 0x0224a9d0),  # Empty mailbox message.
    (0x0224bc20, 0x0224bc24),  # Mail row received date.
    (0x0228e424, 0x0228e964),  # Town menu confirmation dialogs.
    (0x022bdac8, 0x022bf74c),  # Main menu and heading.
    (0x022c0620, 0x022c077c),  # Main menu button captions.
    (0x022ca2e0, 0x022ca2e4),  # Help button.
    (0x022ca4f8, 0x022ca4fc),  # Tutorial button.
    (0x022ca80c, 0x022ca810),  # How to Play menu heading.
    (0x022cb3d4, 0x022cb3d8),  # Tutorial menu heading.
    (0x022ccde8, 0x022cd190),  # Shared library list title and sort heading.
    (0x022d10a8, 0x022d11a8),  # Library title.
    (0x022d34f0, 0x022d35f0),  # Recipe library title.
    (0x022d9ddc, 0x022d9edc),  # Esper library title.
    (0x022dd7ac, 0x022dd8ac),  # Item library title.
    (0x022e170c, 0x022e180c),  # Material library title.
    (0x022e4d50, 0x022e4e50),  # Monster library title.
    (0x023b4678, 0x023b467c),  # How to Play heading.
    (0x023e9790, 0x023e9794),  # Cannot load any units from the preset.
    (0x023ea724, 0x023ea728),  # Confirm loading a preset.
    (0x023eb6fc, 0x023eb700),  # Confirm saving a preset.
    (0x023ed618, 0x023ed61c),  # Loaded preset differs from saved units or equipment.
    (0x023f0c74, 0x023f0c78),  # Preset load subheading.
    (0x023f0d70, 0x023f0d74),  # Preset load title.
    (0x023f0e14, 0x023f0e18),  # Preset load instructions.
    (0x023f0eb8, 0x023f0ebc),  # Preset load footer notice.
    (0x023f118c, 0x023f1190),  # Cannot save an empty party.
    (0x023f1304, 0x023f1308),  # Preset save subheading.
    (0x023f1400, 0x023f1404),  # Preset save title.
    (0x023f14a4, 0x023f14a8),  # Preset save instructions.
    (0x023f1548, 0x023f154c),  # Preset save footer notice.
    (0x02401a6c, 0x02401fc8),  # Quest Report empty and filtered states.
    (0x02403634, 0x02404564),  # Quest Report window.
    (0x0243e9a8, 0x0243e9ac),  # Shared result title on subsequent pages.
    (0x02445be4, 0x02445be8),  # Challenge reward delivery note.
    (0x0244bc98, 0x0244bc9c),  # Result summary title.
    (0x0244d388, 0x0244d38c),  # Result summary gil label.
    (0x0244d864, 0x0244d868),  # Result summary rank EXP label.
    (0x0244ddb4, 0x0244ddb8),  # Result summary unit EXP label.
    (0x0245166c, 0x02451670),  # Result summary rank-up announcement.
    (0x024517e0, 0x024517e4),  # Result summary rank-up energy gain.
    (0x0246b718, 0x0246b71c),  # How to Play heading.
    (0x024fbd18, 0x024fbd1c),  # Shop slot expansion confirmation heading.
    (0x024fe278, 0x024fe27c),  # Shop slot expansion category heading.
    (0x024ff89c, 0x024ff8a0),  # Shop slot expansion performance note.
    (0x024ff990, 0x024ff994),  # Shop slot expansion minimum.
    (0x024ffa6c, 0x024ffa70),  # Shop slot expansion maximum.
    (0x02500830, 0x02500834),  # Shop slot expansion selection heading.
    (0x02514a70, 0x02514a74),  # Shop recovery item detail heading.
    (0x02516044, 0x02516048),  # Shop recovery item detail quantity held.
    (0x025183b4, 0x025183b8),  # Shop recovery item list quantity held.
    (0x02518c00, 0x02518c04),  # Shop recovery empty list.
    (0x025195f8, 0x025195fc),  # Shop recovery full energy notice.
    (0x0251a804, 0x0251a808),  # Shop recovery Lapis held.
    (0x0251af7c, 0x0251af80),  # Shop recovery Lapis price.
    (0x0251b0b0, 0x0251b0b4),  # Shop recovery energy description.
    (0x0251c110, 0x0251c114),  # Shop recovery list heading.
    (0x0251c1c4, 0x0251c1c8),  # Shop recovery alternate full energy notice.
    (0x0253ceac, 0x0253e54c),  # Quest progress and reward labels.
    (0x0253e54c, 0x0253fa90),  # Daily quest progress and reward labels.
    (0x02542a94, 0x02542b94),  # Quest list heading.
    (0x02543c7c, 0x02543c80),  # Daily quest claim-all confirmation.
    (0x02543cc4, 0x02543cc8),  # Alternate daily quest claim-all confirmation.
    (0x02544628, 0x02544ec0),  # Quest reward delivery note.
    (0x025460c4, 0x025460c8),  # Daily quest tab title.
    (0x0254687c, 0x02546880),  # Daily quest refresh label.
    (0x02546ed8, 0x02546edc),  # Daily quest claim-all button.
    (0x02549624, 0x02549628),  # Alternate daily quest claim-all button.
    (0x0254dbac, 0x0254dcac),  # Quest menu heading.
    (0x02553514, 0x02553518),  # Special quest detail heading.
    (0x02553d4c, 0x02553d50),  # Special quest detail Go button.
    (0x0256386c, 0x02563870),  # How to Play heading.
    (0x025a3a2c, 0x025a3a30),  # How to Play heading.
    (0x025ecd84, 0x025ecd88),  # Tutorial heading.
    (0x026e7630, 0x026e77dc),  # Party heading.
    (0x026e7ec0, 0x026e8844),  # Units menu layout.
)
FOOTER_SPRITE_SITES = (
    0x020947f4, 0x02094820,  # Home, idle and pressed.
    0x020948f0, 0x0209491c,  # Units.
    0x020949ec, 0x02094a18,  # Items.
    0x02094ae8, 0x02094b14,  # Shop.
    0x02094be4, 0x02094c10,  # Summon.
    0x02094ce0, 0x02094d10,  # Friends.
)
SUMMON_TAB_FRAME_SITES = (0x02123d20, 0x02123d58, 0x02123d78, 0x02123da8, 0x02123de4, 0x02123e04)
# These scenes share the unit catalogue but also render dynamic artwork.
# Only redirect the two text getters here, leaving frames and layouts alone.
UNIT_TEXT_RANGES = (
    (0x01a8c840, 0x01a9a5fc),  # Ability targets, effects and vocabulary.
    (0x01aac030, 0x01ab03a0),  # Equipment properties and restrictions.
    (0x01abf4fc, 0x01ac02c8),  # Exclusive ability owners.
    (0x020a1d14, 0x020bd8bc),  # Crafting ingredients and equipment recipes.
    (0x021fabbc, 0x0222e620),  # Inventory, item use, equipment and filters.
    (0x022d2e68, 0x022dd7e8),  # Recipe, ability and item guides.
    (0x022ea8e0, 0x022ec470),  # Unit guide detail.
    (0x02529cac, 0x0253807c),  # Skill details and related ability list.
    (0x025574a0, 0x02558980),  # Enhanced and latent skill descriptions.
    (0x025c0174, 0x02612e70),  # Unit details, copy, compare and unequip dialogs.
    (0x02618044, 0x02687fd0),  # Awakening, EX bonuses, trust rewards and fusion.
    (0x0268dd20, 0x026ece0c),  # Unit lists, skills, bulk fusion and reserves.
    (0x026f5cb8, 0x0271ae74),  # Vision card details, equipment and enhancement.
)
UNIT_TEXT_TARGETS = {GAME_SCENE_GET_TEXT: 'options_get_text', TEXT_MANAGER_GET_TEXT: 'options_text_manager'}
# The r54 shop and summon screens use the same two getters. Other calls in
# these ranges load art, compute prices or handle transactions; leave them alone.
SHOP_TEXT_RANGES = (
    (0x01e63b38, 0x01e76094),  # Shop home, list, category and balance labels.
    (0x0211d168, 0x021954a0),  # Summon list, ticket/step previews, confirmations and results.
    (0x0229a0f8, 0x022b3dec),  # Town stores, vault and exchange.
    (0x024c9664, 0x0251c2a0),  # Bundle details, exchange shops, slots and recovery.
)
SHOP_LITERAL = re.compile(r'(?:STEP [0-9]{1,2} ?/ ?[0-9]{1,2}|[0-9]{1,3}(?:\+[0-9]{1,2})? summons?)')
SHOP_PROMPTS = frozenset((
    "Rewards: ", "Season: ",
    "This shop's limited stock is already full.",
    "You need 10,000,000 Gil to refresh stock.",
    "Spend 10,000,000 Gil to restore this shop's limited stock?",
))
UNIT_UI_CODE_RANGES = (
    (0x019cdbfc, 0x019ce4f8),  # Active unit sort criterion.
    (0x019d5218, 0x019d5558),  # Friend activity time display.
    (0x019edeac, 0x019eeb78),  # Common reward text formatter.
    (0x019f5fdc, 0x019f658c),  # Reward item and currency names.
    (0x01aa02fc, 0x01aa05dc),  # Party preset default name.
    (0x01ff7c0c, 0x01ff9744),  # Record section headings.
    (0x01ff9800, 0x01ff9900),  # Records title.
    (0x01ffdd84, 0x01ffde84),  # Medal details title.
    (0x01ffebe0, 0x01ffece0),  # Medal rewards title.
    (0x01fff288, 0x02000228),  # Medal reward rows and empty state.
    (0x02000290, 0x02000294),  # Bronze medal reward.
    (0x020002ec, 0x020002f0),  # Silver medal reward.
    (0x02000348, 0x0200034c),  # Gold medal reward.
    (0x02002970, 0x02002a70),  # Medal page heading.
    (0x020098dc, 0x0200a368),  # Next trophy reward heading.
    (0x0202ddbc, 0x0202fae0),  # Battle menu headings and controls.
    (0x0209d634, 0x0209d898),  # Craft recipe category headings.
    (0x020a93a8, 0x020aa17c),  # Recipe quantity and source hints.
    (0x020ab46c, 0x020ab658),  # Forge list sort heading.
    (0x020b1860, 0x020b1904),  # Empty recipe list.
    (0x020b44c8, 0x020b5808),  # Crafting confirmation.
    (0x020b81b4, 0x020b8be0),  # Common recipe detail.
    (0x020b9584, 0x020ba7b4),  # Recipe material list and currency.
    (0x020bbab0, 0x020bd40c),  # Recipe list counts and availability.
    (0x020bd5d4, 0x020bdb4c),  # Refreshed recipe availability.
    (0x020bf3e0, 0x020bff84),  # Equipment recipe filters.
    (0x020c0548, 0x020c0980),  # Item recipe filters.
    (0x020c12e0, 0x020c1718),  # Ability recipe filters.
    (0x01a596ec, 0x01a59a2c),  # Equipment enhancement return confirmation.
    (0x0203a9ec, 0x0203ab1c),  # Equipment enhancement battle loss.
    (0x020ceee0, 0x020cef84),  # Equipment enhancement ability confirmation.
    (0x020cf73c, 0x020cfa50),  # Equipment enhancement ability selection prompt.
    (0x020d165c, 0x020d22f8),  # Equipment enhancement full ability slots and replacement prompts.
    (0x020d3a2c, 0x020d3ad0),  # Equipment enhancement removal confirmation.
    (0x020d438c, 0x020d4580),  # Equipment enhancement final floor confirmation.
    (0x020d49a0, 0x020d4a7c),  # Equipment enhancement previous abilities heading.
    (0x020d8aa0, 0x020d8be8),  # Equipment enhancement selection confirmation.
    (0x020d8ee0, 0x020d8f84),  # Equipment enhancement detail confirmation heading.
    (0x020d9278, 0x020d96c8),  # Equipment enhancement equipment list heading and sort.
    (0x020da070, 0x020da228),  # Equipment enhancement unequip confirmation.
    (0x020dafe0, 0x020db084),  # Equipment enhancement game-over confirmation.
    (0x020db890, 0x020db9d8),  # Equipment enhancement give-up confirmation.
    (0x020e21c0, 0x020e23b4),  # Equipment enhancement return prompt.
    (0x020e77c4, 0x020e88e4),  # Equipment enhancement landing page prompts.
    (0x01a57fd8, 0x01a58ad4),  # Equipment enhancement empty ability label.
    (0x01a67f10, 0x01a68db8),  # Active equipment and ability sort criteria.
    (0x01a8c794, 0x01a8d48c),  # Ability detail target captions.
    (0x01a8d690, 0x01a8d694),  # Shared ability detail vocabulary lookup.
    (0x02103520, 0x021046b4),  # Friend gift row labels.
    (0x0210c72c, 0x0210cdb4),  # Friend list empty state.
    (0x0210d268, 0x0210d8a8),  # Friend list heading and active sort criterion.
    (0x0210f398, 0x021108b0),  # Friend row rank and activity labels.
    (0x02111e4c, 0x02113bd0),  # Friend requests.
    (0x021163ec, 0x021172a4),  # Friend search.
    (0x021196dc, 0x021198a8),  # Suggested friend list heading.
    (0x0211a6f0, 0x0211ab98),  # Suggested friend list messages.
    (0x0211b478, 0x0211b7a0),  # Active suggested friend sort criterion.
    (0x021fd0b0, 0x021fd0b4),  # Item loadout quantity held.
    (0x021ffd5c, 0x02202000),  # Equipment item details.
    (0x0220ba68, 0x0220bdac),  # Empty inventory messages.
    (0x0220e0f8, 0x0220e564),  # Inventory list titles and sort heading.
    (0x0220eadc, 0x0220efb8),  # Inventory sell and sort/filter buttons.
    (0x02210ba0, 0x02211830),  # Item slot frame and caption.
    (0x0221a6b8, 0x0221ab20),  # Sell list header.
    (0x0221affc, 0x0221c9f4),  # Town shop sell quantity.
    (0x0221d118, 0x0221d440),  # Inventory sale confirmation.
    (0x0221e0b8, 0x0221e990),  # Inventory multi-sale totals.
    (0x02221ec8, 0x02222410),  # Equipment filter bottom buttons.
    (0x02222b40, 0x02224c8c),  # Equipment rarity, type, element and ailment headings.
    (0x02228078, 0x02228c58),  # Optimize equipment element headings.
    (0x0222a630, 0x0222a8d4),  # Item filter bottom buttons.
    (0x0222b52c, 0x0222ba74),  # Ability filter bottom buttons.
    (0x0222c2a4, 0x0222dc80),  # Ability rarity, kind, type and element headings.
    (0x0222f3d0, 0x0222f674),  # Material filter bottom buttons.
    (0x0226ce58, 0x0226d6a4),  # Challenge panel navigation.
    (0x0229b2a8, 0x0229cc54),  # Town shop stock and held counts.
    (0x022a02b8, 0x022a0520),  # Town shop quantity and total.
    (0x022a2698, 0x022a45f0),  # Town shop equipment details.
    (0x022a5ac8, 0x022a5f50),  # Town shop recipe types.
    (0x022a7dc4, 0x022a947c),  # Town shop item details.
    (0x022acc98, 0x022ade20),  # Town shop recipe details.
    (0x022b0248, 0x022b0348),  # Town shop sell category header.
    (0x022f0f40, 0x022f0f44),  # Empty unit library.
    (0x022f0f6c, 0x022f0f70),  # No matching units in the library filter.
    (0x023e93d8, 0x023e9fb4),  # Party preset availability.
    (0x023ea6e4, 0x023ea8f0),  # Load preset confirmation.
    (0x023eb6bc, 0x023eb81c),  # Save preset confirmation.
    (0x023ed440, 0x023ed768),  # Party preset load result.
    (0x023f0bd4, 0x023f0e78),  # Load party preset headings.
    (0x023f0fec, 0x023f1508),  # Save party preset headings and empty notice.
    (0x023f1bbc, 0x023f2d74),  # Party preset list.
    (0x0226df20, 0x0226e3e0),  # Challenge panel reward headings.
    (0x02276890, 0x02277690),  # Companion list title and active sort criterion.
    (0x02277f4c, 0x02278e20),  # Companion selection alternatives.
    (0x0231accc, 0x0231b528),  # Unacquired emblem caption.
    (0x0231bd78, 0x0231c868),  # Player emblem selection title and instructions.
    (0x0231d3c0, 0x0231f79c),  # Player information title and rank.
    (0x0236912c, 0x0236948c),  # Mission departure carried items heading.
    (0x023694e4, 0x0236a554),  # Mission departure companion.
    (0x0236c980, 0x0236d478),  # Mission departure item list.
    (0x023d1a00, 0x023d1a04),  # Esper selection from the party screen.
    (0x024412dc, 0x024412e0),  # Shared result Next button.
    (0x02445648, 0x0244564c),  # Result challenge heading.
    (0x02445948, 0x0244594c),  # Result first-clear reward heading.
    (0x02445a38, 0x02445a3c),  # Result achievement reward heading.
    (0x02449f2c, 0x02449f30),  # Result item page Next button.
    (0x024e574c, 0x024e5750),  # Exchange shop list quantity held.
    (0x024eac28, 0x024eac2c),  # Global exchange shop list quantity held.
    (0x02529cac, 0x0252a710),  # Ability detail skill category and type.
    (0x0253a1a0, 0x0253a3c0),  # Shared filter confirmation.
    (0x025c2e54, 0x025c4e5c),  # Shared unit header.
    (0x025d5c08, 0x025eb960),  # Unit details, tabs and equipment.
    (0x025ee94c, 0x025eed60),  # Unit details Limit Burst heading.
    (0x025f323c, 0x025fa9c0),  # Detailed unit statistics.
    (0x025fc7b4, 0x025fcbb0),  # Equipment selection slot headings and sort.
    (0x025fda30, 0x025fdb3c),  # Equipment selection empty states.
    (0x02602a88, 0x02602ca8),  # Ability selection heading.
    (0x02603be0, 0x02603cec),  # Ability selection empty states.
    (0x0260c764, 0x0260ca38),  # Unit equipment slot content.
    (0x02611fdc, 0x026122f8),  # Change equipment availability heading.
    (0x02612de8, 0x02613104),  # Change ability availability heading.
    (0x0261b098, 0x0261b6fc),  # Unit enhancement tabs.
    (0x0261c6e8, 0x0261ca8c),  # Unit enhancement and awakening headings.
    (0x026330b8, 0x02633328),  # Standard awakening menu action.
    (0x0263517c, 0x026354f8),  # Awakening materials heading.
    (0x02636dd8, 0x02637050),  # Awakening action button.
    (0x0263748c, 0x026387b0),  # Awakening fee and item selling caption.
    (0x02653488, 0x02653588),  # Unit enhancement list heading.
    (0x0266b794, 0x0266dbe4),  # Enhancement experience and material captions.
    (0x0266e1c0, 0x0266e520),  # Level up action caption.
    (0x02670b10, 0x02670fd8),  # Enhancement confirmation button.
    (0x0268068c, 0x026813f4),  # Unit enhancement status labels.
    (0x0269424c, 0x026944fc),  # Unit list sort caption.
    (0x02697a88, 0x02697a8c),  # Empty unit list.
    (0x02697d3c, 0x02697de0),  # Owned unit list heading.
    (0x0269b0fc, 0x0269c218),  # Unit filter bottom controls.
    (0x0269de28, 0x026a60a4),  # Unit filter section headings.
    (0x026a83d0, 0x026a83d4),  # Skill unlock level caption.
    (0x026a8e90, 0x026ad330),  # Unit menu and selection popup.
    (0x026b4058, 0x026b405c),  # Bulk fusion base rarity heading.
    (0x026dac9c, 0x026daca0),  # Empty unit sale or conversion list.
    (0x02719800, 0x02719e30),  # Vision card element resistance heading.
)


def assemble(assembler, source, address):
    code, _ = assembler.asm(source, address)
    return bytes(code)


def assemble_block(assembler, source, address):
    # Keystone resolves numerical PC-relative operands before laying out inline
    # data. Put a fixed-width marker at each such instruction and encode the
    # instruction separately once its actual address is known.
    instructions = []

    def mark(match):
        instructions.append(match[0].strip())
        return f'brk #{0x4000 + len(instructions) - 1:#x}'

    source = re.sub(
        r'^[ \t]*(?:b(?:l|\.[a-z]+)?|cbn?z|tbn?z|adrp?)[ \t]+[^\r\n]*#0x[0-9a-fA-F]+[ \t]*$',
        mark, source, flags=re.MULTILINE)
    code = bytearray(assemble(assembler, source, address))
    for index, instruction in enumerate(instructions):
        marker = assemble(assembler, f'brk #{0x4000 + index:#x}', address)
        offset = code.find(marker)
        if offset < 0 or offset % 4 or code.find(marker, offset + 1) != -1:
            raise ValueError(f'Unresolved assembly marker for {instruction}')
        code[offset:offset + 4] = assemble(assembler, instruction, address + offset)
    return bytes(code)


def read_assembly(path):
    return '\n'.join(line.split('//', 1)[0] for line in path.read_text(encoding='utf-8').splitlines())


def byte_directive(data):
    return '\n'.join('.byte ' + ', '.join(str(byte) for byte in data[start:start + 24])
                     for start in range(0, len(data), 24))


EFFECT_TEMPLATE = re.compile(
    r'MST_(?:(?:AREA_)?PROCESS_(?:PASSIVE_)?TYPE_EXPLAIN_LONG_\d+|DESCRIPTION_FORMAT_[12](?:,\d+)+)')
FIELD_EFFECT = re.compile(r'FIELD_EFFECT_EXPLAIN_(?:LONG|SHORT)_\d+')


def read_catalog(path, max_bytes=1024, *, master=False):
    if path is None:
        return {}
    text = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(text, dict) or not text:
        raise ValueError(f'The UI catalog must be a nonempty JSON object: {path}')
    for key, value in text.items():
        # Commas in the engine's composite effect keys separate numeric operation IDs.
        template = master and EFFECT_TEMPLATE.fullmatch(key)
        literal = not master and (SHOP_LITERAL.fullmatch(key) or key in SHOP_PROMPTS)
        if len(key) > 96 or (not template and not literal and not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_. -]{0,95}', key)):
            raise ValueError(f'Invalid UI text key: {key}')
        if master and not (key.startswith('MST_') or FIELD_EFFECT.fullmatch(key)):
            raise ValueError(f'Invalid master text key: {key}')
        # Templates can include thousands of conditional tags. The catalog stores
        # lengths in unsigned halfwords; ordinary labels keep their tighter limit.
        limit = 0xffff if template else max_bytes
        if not isinstance(value, str) or not value or '\0' in value or len(value.encode('utf-8')) > limit:
            raise ValueError(f'Invalid UI text value for {key}')
    notice = text.get('LANGUAGE_NOTICE')
    if notice is not None and (notice.count('%s') != 1 or '%' in notice.replace('%s', '')
                               or len(notice.encode('utf-8')) > 256):
        raise ValueError('LANGUAGE_NOTICE must contain exactly one %s language placeholder')
    return text


# An r54 wait command lacking its equals sign is a non-layout marker. Accept
# the corrected command only on its exact, previously reviewed source row.
# The source key, all language columns and the order of commands stay intact.
SCENE_PAUSE_TYPOS = {
    'd62e6ceab0252259': ('<wait-20>', '<wait=20>'),
    'efdee8ad4cc0d461': ('<wait-30>', '<wait=30>'),
    '7d91ed83f0c42847': ('<wait110>', '<wait=110>'),
    'a7aa32e8f7e5ca13': ('<wait120>', '<wait=120>'),
    'e4b851b74646f82d': ('<wait40>', '<wait=40>'),
    '58eb7b4d72ef31e6': ('<wait40>', '<wait=40>'),
    '18a966d9b6e7d8d2': ('<wait100>', '<wait=100>'),
    'b1c1083726e8b9a9': ('<wait0=110>', '<wait=110>'),
}


# Only these six r54 SPR35 lines share a soldier's teller reference with
# SPR34 while the local script names Elle. Retain the actual soldier's name.
ELLE_REPLIES = {
    '05fd4c5a25302513', 'f41a1e592d51f489', 'c7b069f6a6c55394',
    '0f820b2f7a85bedc', 'c84e769e237b9bec', '6230bebef65e9ca7',
}


def reviewed_scene_marker(row, original, translated, markers):
    key = hashlib.sha256(row.encode('utf8')).hexdigest()[:16]
    correction = SCENE_PAUSE_TYPOS.get(key)
    if key in ELLE_REPLIES:
        correction = ('<name=300001>', '<name_npc=100002600>')
    if not correction or original.count(correction[0]) != 1:
        return False
    expected = original.replace(*correction)
    return markers.findall(expected.replace('<br>', '')) == markers.findall(translated.replace('<br>', ''))


def read_scene_rows(path):
    """Match the full r54 row, including its ID, original text and language columns."""
    if path is None:
        return {}
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('Duplicate scene row')
        return result

    data = json.loads(path.read_text(encoding='utf8'), object_pairs_hook=unique)
    if not isinstance(data, dict) or not data:
        raise ValueError('Expected a nonempty scene dictionary')
    markers = re.compile(r'<[^<>]*>|%(?:\d+\$)?[dsuf]|{\d+}')
    # The matching Global Chinese column has its own line breaks and short
    # pauses. Speaker, variable, speed, interaction and page controls must
    # always follow the current English script, in order, including repeats.
    layout = re.compile(r'<(?:br|wait=[0-9]{1,3})>')
    for row, text in data.items():
        parts = row.split('^')
        if (not re.fullmatch('[0-9]+', parts[0]) or len(parts) not in (7, 8, 9, 10) or not parts[1]
                or '\0' in row or len(row.encode('utf8')) > 65535 or not isinstance(text, str)
                or not text.strip() or '\0' in text or '^' in text or len(text.encode('utf8')) > 8192):
            raise ValueError('Invalid scene row or display text for ' + parts[0][:16])
        changed = markers.findall(layout.sub('', parts[1])) != markers.findall(layout.sub('', text))
        if (re.search(r'[<>]', markers.sub('', text))
                or (changed and not reviewed_scene_marker(row, parts[1], text, markers))):
            raise ValueError('Unexpected scene markers for ' + parts[0])
    return data


def encode_catalog(text, shared=()):
    # Each row stores two lengths followed by the key and its NUL-terminated value.
    # The shared UI resolver only returns strings in the first len(shared)
    # slots. The hash directory still covers all keys and is sorted separately.
    if shared and not set(shared) <= text.keys():
        raise ValueError("Missing shared UI labels")
    rows = bytearray()
    index = []
    ordered = sorted(text, key=lambda key: (key not in shared, key)) if shared else sorted(text)
    for ordinal, key in enumerate(ordered):
        value = text[key]
        key_bytes = key.encode('utf8')
        value_bytes = value.encode('utf-8')
        if not 0 < len(key_bytes) <= 0xffff or not 0 < len(value_bytes) <= 0xffff:
            raise ValueError('Invalid text catalogue length')
        hashed = 0xcbf29ce484222325
        for byte in key_bytes:
            hashed = ((hashed ^ byte) * 0x100000001b3) & 0xffffffffffffffff
        index.append((hashed, len(rows), ordinal))
        rows.extend(struct.pack('<HH', len(key_bytes), len(value_bytes)))
        rows.extend(key_bytes + value_bytes + b'\0')
    rows.extend(b'\0\0')
    if len({entry[0] for entry in index}) != len(index):
        raise ValueError('Two text catalog keys have the same hash')
    directory = struct.pack('<II', len(index), 0)
    return directory + b''.join(struct.pack('<QII', *entry) for entry in sorted(index)), rows


def code_offset(segments, address, size):
    for offset, base, length in segments:
        if base <= address and address + size <= base + length:
            return offset + address - base
    raise ValueError(f'UI instruction range lies outside an executable segment: {address:#x}')


def ui_call_sites(library, segments, ranges, targets):
    # Patch call sites within the settings screens because other screens use
    # many of the same text keys and sprite names.
    for start, end in ranges:
        file_start = code_offset(segments, start, end - start)
        region = library[file_start:file_start + end - start]
        for offset, (word,) in enumerate(struct.iter_unpack('<I', region)):
            if word >> 26 != 0b100101:
                continue
            address = start + offset * 4
            displacement = ((word & 0x03ffffff) ^ 0x02000000) - 0x02000000
            target = address + displacement * 4
            if target in targets:
                yield address, file_start + offset * 4, targets[target]


# Additional English-frame labels rendered by build_unit_captions.py.
# Keep this separate from the older CN-atlas pairs and accept only reviewed controls.
UNIT_CAPTION_FRAME = re.compile(
    r'(?:search_bar|remove_(?:long|mini)2?|unit_leaderskillbg'
    r'|commonR_btnDiamondM_(?:maxStatus|braveShift)-off'
    r'|gacha_btn_(?:bs|raritymax_info)_(?:normal|on)|unit_bs_button[12]'
    r'|unit_magic_lv|unit_raritystar_nv(?:plus)?2?'
    r'|sort_label_(?:JumpDamageUp|MythicalBeastDamageUp)_l[12]'
    r'|miniButton_(?:label_release|long_label_SLBbuff)'
    r'|minibutton_label_(?:list|otherparts|warehouse)'
    r'|middlebutton_label_(?:buy|check|exchange|increase|latent|purchase|recovery|reset|unit)'
    r'|minibutton_label_(?:basechange|batchselection|bulkselection|cancellation|deckriset|evo_ex_reward'
    r'|evodetail|itemfull|latentdetail|lvmax|materialclear|party_batchselection|powerupdetail|preemption'
    r'|rating_(?:attack|endurance|normal|summon)|recommend|samename|(?:send|takeout)_warehouse'
    r'|toevo(?:_ex|_nv)?|toggleview|topowerup|unittransform)'
    r'|middlebutton_label_(?:acquisition|alluniteqp_remove|classup|conversion|exevo|fragmentconvert'
    r'|gimmicklist|item|nvmenu|owneqp_remove|partyuniteqp_(?:except_)?remove|powerup_awake'
    r'|powerup_braveability|rating_(?:attack|endurance|normal|summon)|skill_details|transform|union'
    r'|unlock|upgrade|useitem|uselapis)'
    r'|middlebutton_s_label_(?:display_switch|equipcopy|equipfav|remove_all|strongest)'
    r'|largebutton_label_(?:equip|strengthen|vcstrengthen|visioncardlist|visioncardpowerup)'
    r'|largebutton_slim_label_(?:abilitycrystallist|craft|equiplist|itemlist|materiallist|visioncardlist)'
    r'|unit_chara_label_(?:activeskill2?|leaderskill2?|lv2|lv_red|nolatent|unitfix|used)'
    r'|unit_item(?:-noUnit)?_label_have|unit_latentdetail_label_[1-4]'
    r'|unit_label_(?:activeskill|drop_bonus|ep_bonus|exlv_reset|leaderskill2?|ls|status_bonus|unique)'
    r'|unit_rating_label_(?:beaststup|lbpower)|unit_wave_button_label_[123]editing'
    r'|unit_status_button_label_(?:chara|magic|special)'
    r'|unit_status_label_(?:base(?:-exlv)?|damage_correction|dh|dhtdh|eqstats|esper|exlv|hit_correction'
    r'|lv_red|magic_avoid|physics_avoid|stats|tdh|tdw|visions)'
    r'|unit_tab_(?:awakenableabilities|awakening|gilchange|latentabilities'
    r'|(?:classupprism|fragment|nvcoin|trustcoin)_transform)_[12])\.png'
)


# The reader uses a 32-bit count and relative offsets. Bound both record count
# and uncompressed size, since a tutorial page alone costs nearly 4 MiB for
# the pair of languages.
MAX_UI_FRAMES = 3072
MAX_UI_SPRITE_BYTES = 512 * 1024 * 1024
# The r54 Vortex layout totals 1,536,497,256 bytes across both languages.
# The runtime still inflates only one tile at a time, at most 16 MiB.
MAX_INFLATED_UI_BYTES = 1472 * 1024 * 1024
MAX_UI_TILE_BYTES = 16 * 1024 * 1024
LEGACY_OFFICIAL_LAYOUT = 'cfb2b91417036c06c5b315383ad7f6e49db0fc08d93f8526499c89097cf17071'
FOOTER_LAYOUT_SHA256 = '1a71f205163a78dcff4e892cb6db5a1879c1c53fbaa1d87ae19855f3864ba723'
OFFICIAL_LAYOUT_SHA256 = 'c05d8f63b7972c6f88c654147dc722634617c9ff9b3df3c02f1cf214810175f8'
FOOTER_FRAMES = frozenset(f'footer_btn_{button}_{state}.png'
                          for button in ('home', 'unit', 'item', 'shop', 'gacha', 'friend')
                          for state in ('off', 'on'))
SHOP_LAYOUT_SHA256 = 'fde600bea88a38973f058be3dd1fc53d0159db36a280ed11c32e1c8d4350cf82'


def shop_layout(frames):
    """Only accept the reviewed set of shop labels, including native atlas rectangles and dimensions."""
    selected = {k: row for k, row in frames.items() if isinstance(row, dict) and row.get('scope') == 'shop'}
    if selected:
        encoded = json.dumps(selected, sort_keys=True, separators=(',', ':')).encode('ascii')
        if hashlib.sha256(encoded).hexdigest() != SHOP_LAYOUT_SHA256:
            raise ValueError('Unexpected shop UI layout')
    return selected


def official_layout(frames):
    selected = {k: row for k, row in frames.items() if isinstance(row, dict) and row.get('scope') == 'official'}
    if selected:
        encoded = json.dumps(selected, sort_keys=True, separators=(',', ':')).encode('ascii')
        if hashlib.sha256(encoded).hexdigest() not in (OFFICIAL_LAYOUT_SHA256, FOOTER_LAYOUT_SHA256, LEGACY_OFFICIAL_LAYOUT):
            raise ValueError('Unexpected official UI layout')
    return selected


def complete_footer(path):
    # The legacy pack includes only the two shop frames. Keep its native
    # caption path unless the reviewed atlas covers every normal/glow state.
    if not path:
        return False
    with zipfile.ZipFile(path) as source:
        frames = official_layout(json.loads(source.read("frames.json")))
    return FOOTER_FRAMES <= frames.keys()


def pack_sort_sprites(path, *, compressed=False):
    if path is None:
        return b''
    # Pixel rectangle, atlas size, payload offsets, then last uploaded GPU texture and locale.
    record = struct.Struct('<4f2H5IQ')
    fixed_frame_sizes = {'unit_resistbg.png': (640, 232), 'unit_resistbg_s.png': (640, 156),
                         'commonR_btnDiamondM_maxStatus-off.png': (112, 112),
                         'commonR_btnDiamondM_braveShift-off.png': (112, 112),
                         'unit_magic_lv.png': (28, 20),
                         **{f'gacha_btn_bs_{state}.png': (84, 78) for state in ('normal', 'on')},
                         **{f'gacha_btn_raritymax_info_{state}.png': (72, 78) for state in ('normal', 'on')},
                         'unit_bs_button1.png': (112, 88), 'unit_bs_button2.png': (112, 88),
                         'unit_raritystar_nv.png': (114, 32), 'unit_raritystar_nv2.png': (114, 48),
                         'unit_raritystar_nvplus.png': (128, 32), 'unit_raritystar_nvplus2.png': (128, 48),
                         'search_bar.png': (640, 28), 'unit_leaderskillbg.png': (640, 92),
                         'quest_result_animation.png': (943, 510), 'battle_animation.png': (880, 496),
                         'battle_chain_animation.png': (466, 736), 'title_animation.png': (523, 87),
                         'mission_clear_telop.png': (639, 96), 'mission_clearwindow_top.png': (569, 96),
                         'mission_plate_list_clear.png': (624, 168),
                         'rb_rewards.png': (640, 48),
                         'eg_chooseability_bg_top.png': (640, 184),
                         'eg_abilitybg.png': (640, 339),
                         'eg_nextfloor_frame.png': (620, 232), 'equipgrow_animation.png': (640, 486),
                         'eg_frame_big.png': (640, 288), 'eg_frame_small.png': (629, 179),
                         'eg_growable_frame.png': (610, 184), 'eg_rareability_line.png': (534, 44),
                         **{f'rb_{label}_frame_top.png': (640, 64)
                            for label in ('attendancerule', 'reward', 'specialrule', 'unitbonusrule')}}
    tutorial_page = re.compile(
        r'(?:tuto(?:(?:9000|28000)_[1-3]|(?:6000|8000|12000|19000)_1|(?:18000|20000)_[12])'
        r'|global_unittypes_tuto1000_1|tuto(?:4000_[1-7]|5000_[1-3]|6600_[1-4]'
        r'|7000_[1-6]|(?:32000|36000|37400)_[1-3]|34000_[12]|35000_(?:[1-9]|1[01])|37200_1|37300_[1-4])'
        r'|global_expd_tuto(?:2000_[1-3]|[345]000_[12]))\.png'
    )
    with zipfile.ZipFile(path) as bundle:
        frames = json.loads(bundle.read('frames.json'))
        if not isinstance(frames, dict) or not 1 <= len(frames) <= MAX_UI_FRAMES:
            raise ValueError(f'Expected between 1 and {MAX_UI_FRAMES} UI frames')
        shop_frames = shop_layout(frames)
        official_frames = official_layout(frames)
        approved = shop_frames | official_frames
        table = bytearray(struct.pack('<II', len(frames), int(compressed)))
        payload_base = len(table) + len(frames) * record.size
        pixels = bytearray()
        total = 0
        for name, frame in sorted(frames.items()):
            is_tutorial_page = tutorial_page.fullmatch(name) is not None
            if not re.fullmatch(r'(?:sort_[a-z0-9_]+|unit_equip_category_[a-z0-9_]+'
                                r'|unit_tab_(?:normal|other|all)_[12]'
                                r'|unit_btn9_text_(?:all|buttlesupport|statussupport|special|magic)_[12]'
                                r'|unit_resistbg(?:_s)?'
                                r'|unit_lvup_info'
                                r'|unit_chara_label_(?:friend|guest|leader|party(?:sub)?|lv(?:max)?|type|have)|unit_notequipped|rank'
                                r'|unit_multipleparty_infobutton_help[12]'
                                r'|unit_skill_info|unit_magic_category_(?:chara|materia|potential|summons|trust|weapon)'
                                r'|unit_special_category_(?:auto|command)'
                                r'|fellow_status_label_(?:hp|mp|attack|defense|magic|mind)'
                                r'|result_(?:txt_(?:exp|gil|unitexp)|rankup_info)'
                                r'|unit_status_label_(?:lv|pot|flvbonus|(?:hp|mp|attack|defense|magic|mind)(?:_off)?)'
                                r'|unit_resist_label_(?:invalid|resist|weak)'
                                r'|battle_com_[a-z]+_btn[12]|battle_list_return_btn[12]'
                                r'|battle_unit_(?:limit_gauge(?:_full)?|hp_gauge|mp_(?:long_)?gauge)'
                                r'|battlenum_(?:battle|turn)|battle_txt_turn|escape_icon[12]'
                                r'|battle_prog_(?:start|boss)'
                                r'|battle_anitxt_(?:damage|chain)|battle_txt_1turndamage'
                                r'|middlebutton_label_(?:option|yes|no|return|next|change|powerup|evo|getreward|itemedit)'
                                r'|middlebutton_label_(?:ok|close|home|sell|cancellation|decide|receive)'
                                r'|middlebutton_label_sizereset|dic_(?:no_(?:big|mini)|totalkillnum)'
                                r'|middlebutton_label_(?:giveup|goback|growth|growthequipmen|remove)'
                                r'|largebutton_label_challenge'
                                r'|largebutton_label_getreward'
                                r'|largebutton_label_rb_(?:battlestart|ok|start)'
                                r'|rb_(?:colosseum_icon[12]|button_(?:ranker|detail|friend|oneself)[12]'
                                r'|button_label_(?:partyedit|selectopponent)'
                                r'|minibutton_label_(?:currentranking|lastranking)|arenapt_total|rankingpt(?:_total)?'
                                r'|result(?:_(?:arenapt|rankingpt|bonus|unitbonus))?'
                                r'|tabbutton_(?:rule|(?:weekly_|monthly_)?reward)[12]'
                                r'|period|rate|bonus|unitbonus|winningstreak|rewards'
                                r'|(?:attendancerule|reward|specialrule|unitbonusrule)_frame_top)'
                                r'|eg_(?:button_(?:select_eg|depart|to_battle)[12]|ability_new|abilitybg|acquire|chooseability_bg_top'
                                r'|difficulty(?:_large)?|floor|frame_(?:big|small)|growable_frame'
                                r'|next_arrow|nextfloor_frame|orbcost(?:_large)?|rareability_line)'
                                r'|(?:rareability|settingequipment)_icon[12]'
                                r'|mission_(?:animation|clear_telop|clearwindow_top|plate_list_clear'
                                r'|plate_challenge_(?:perioddisplay|upper_limit))'
                                r'|middlebutton_label_(?:buy|detail|trade)_town'
                                r'|largebutton_label_(?:sumboard|sumpowerup)|middlebutton_label_(?:magic|resist|special)'
                                r'|minibutton_long_label_boardreset|summon_label_lv_big'
                                r'|middlebutton_red_label_(?:details|receivingreward)'
                                r'|quest_tab_mission_[12]|quest_mission_(?:cleared|achieving)'
                                r'|quest_tab_(?:favorite|(?:event|enemy)(?:1st|2nd))_[12]'
                                r'|(?:home|sp_dungeon)_icon[12]|largebutton_label_departure'
                                r'|(?:townmenu|minimap|menu|worldmap|hint)_icon[12]'
                                r'|party_(?:load|save)_icon[12]'
                                r'|unit_party(?:load|save)|(?:normal|arena)_party_icon[12]'
                                r'|spd_tab_(?:event|training|special|enemy)[12]|spd_new'
                                r'|sq_label_(?:quest|episode)[12]|sq_new|help_new'
                                r'|largebutton_label_create(?:equip|item|ability)'
                                r'|middlebutton_label_create'
                                r'|largebutton_label_(?:buy|sell)_item'
                                r'|largebutton_label_sell_category_(?:item|material|equip|ability)'
                                r'|cre_label_(?:weapon|armor|accessory|recovery|strecovery|support|attack|other'
                                r'|magic_(?:white|black|green|blue)|special)_[12]'
                                r'|achieve_tab_(?:achieve|quest|colosseum|arena|enemy|total)_[12]'
                                r'|mogmeter_(?:info|num|tap)'
                                r'|largebutton_label_(?:commentedit|changename|setemblem)'
                                r'|largebutton_label_inc_(?:unit|friend|item|material|equip|ability)capa'
                                r'|largebutton_label_dic_(?:item|material|equip|ability|recipe|unit|monster|summon|gallery|visioncard)'
                                r'|minibutton_label_(?:sortfilter|filtering|selectall|selectclear|leaderchange|close'
                                r'|cancel|load|save|mail_getall'
                                r'|select(?:multi|single)(?:_s)?'
                                r'|ability_(?:giveup|replace)|choose|confirm'
                                r'|achievedetail|rewards|set|medals|complete|current|percentage|campaign|unitlist)'
                                r'|quest_(?:level|wave|stamina(?:_large)?|clear(?:_big)?|new|rankbonus|nocontinue)'
                                r'|quest_raid_(?:full|hp|info|levelbonus|lv|orbcost(?:_large)?|stamina_large)'
                                r'|mail_(?:receipt|noreceipt|read|unread)'
                                r'|raid_gacha_icon[12]'
                                r'|gacha_(?:bondsinfo|arenaticketinfo|(?:lapis)?ticketinfo_[12])'
                                r'|gacha_boxtab_(?:green|red)_[1-5]_[12]'
                                r'|gacha_btn_(?:a_(?:default|multi)|c_(?:default|multi)'
                                r'|n2?|n_default_[lr]|r|r_(?:default_[lr]|ticket|free|multi|[2-7]times))_[12]'
                                r'|thenumberof_(?:area|stage)|campaign_(?:rank|stamina)'
                                r'|mypage_icon_(?:dailyreward|eg)[12]|rule_icon[12]'
                                r'|mypage_(?:craft|expedition|summon)[123]'
                                r'|mypage_colosseum[123]'
                                r'|res_spd_title|quest(?:_result)?_animation|battle_animation(?:_ext2)?|battle_chain_animation'
                                r'|title_animation|common_animation|rankingbattle_animation|equipgrow_animation|loading_txt'
                                r'|quest_unavailable_(?:ability|attack|item|limit|magic|special|summon)'
                                r'|event_skip(?:button[12])?|event_pause-08)\.png', name) \
                    and not is_tutorial_page and name not in approved and not UNIT_CAPTION_FRAME.fullmatch(name):
                raise ValueError(f'Unsupported UI frame: {name}')
            left, top, width, height = frame['rect']
            atlas_width, atlas_height = frame['atlas']
            expected_size = (640, 755) if is_tutorial_page else fixed_frame_sizes.get(name)
            if name in approved:
                expected_size = tuple(approved[name]['rect'][2:])
            valid_size = (width, height) == expected_size if expected_size else 0 < width <= 512 and 0 < height <= 512
            if not (valid_size and 0 <= left and 0 <= top
                    and left + width <= atlas_width <= 4096 and top + height <= atlas_height <= 4096
                    and (not is_tutorial_page or (left, top, atlas_width, atlas_height) == (0, 0, width, height))):
                raise ValueError(f'Invalid pixel rectangle for {name}')
            name_offset = payload_base + len(pixels)
            pixels.extend(name.encode('ascii') + b'\0')
            size = width * height * 4
            total += size * 2
            if size > MAX_UI_TILE_BYTES or total > MAX_INFLATED_UI_BYTES:
                raise ValueError('UI frame catalog exceeds uncompressed size limit')
            offsets = []
            for locale in ('en', 'cn'):
                member = f'{locale}/{name}.rgba'
                if bundle.getinfo(member).file_size != size:
                    raise ValueError(f'Invalid RGBA tile size: {member}')
                raw = bundle.read(member)
                offsets.append(payload_base + len(pixels))
                if compressed:
                    stream = zlib.compress(raw, 3)
                    pixels.extend(struct.pack('<II', len(stream), size))
                    pixels.extend(stream)
                else:
                    pixels.extend(raw)
                if payload_base + len(pixels) > MAX_UI_SPRITE_BYTES:
                    raise ValueError('UI frame catalog exceeds payload size limit')
            table.extend(record.pack(left, top, width, height, atlas_width, atlas_height,
                                     name_offset, *offsets, 0, 0, 0))
    return table + pixels


def patch_library(original, options_text=None, navigation_text=None, story_column=None, battle_dialogue=False,
                  npc_names=None, mst_text=None, unit_ui=None, sort_sprites=b'', quest_details=False, official_ui=None,
                  scene_rows=None, atlas_footer=False):
    digest = hashlib.sha256(original).hexdigest()
    if digest not in (LIB_HASH, LIB_HASH_V027, LIB_HASH_V0211):
        raise ValueError('The native library differs from the supported v0.1.93, v0.2.7 and v0.2.11 builds')
    modern = digest != LIB_HASH
    # The original game addresses remain stable. Appended offline functions move per build.
    moved = {
        0x041b957c: 0x0420f158,
        0x040142cc: 0x0402a124,
        0x04012e0c: 0x040289b0,
        0x04190ae4: 0x041d8ed8,
        0x041afd08: 0x041ff6a0,
        0x041b008c: 0x041ff8f0,
        0x041b02c0: 0x041ffa9c,
        0x041af820: 0x0420064c,
        0x041b0228: 0x041ffac8,
    } if modern else {}
    if digest == LIB_HASH_V0211:
        moved = {
            0x041b957c: 0x0422888c,
            0x040142cc: 0x0402ea2c,
            0x04012e0c: 0x0402d2b8,
            0x04190ae4: 0x041eb0d0,
            0x041afd08: 0x04217fa4,
            0x041b008c: 0x042181f4,
            0x041b02c0: 0x042183a0,
            0x041af820: 0x04218f50,
            0x041b0228: 0x042183cc,
        }

    def address_in_build(address):
        return moved.get(address, address)

    assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    phoff = struct.unpack_from('<Q', original, 0x20)[0]
    entsize, count = struct.unpack_from('<HH', original, 0x36)
    load_headers = [phoff + i * entsize for i in range(count)]
    text_segments = [(file, virtual, size) for kind, flags, file, virtual, _, size, _, _ in
                     (PROGRAM_HEADER.unpack_from(original, offset) for offset in load_headers)
                     if kind == 1 and flags & 1]
    code_header = next(offset for offset in load_headers if PROGRAM_HEADER.unpack_from(original, offset)[:4] ==
                       (1, 5, 0x0399c000, 0x03f10000))
    _, _, file_start, virtual_start, _, file_size, mem_size, _ = PROGRAM_HEADER.unpack_from(original, code_header)
    if mem_size != file_size:
        raise ValueError('Unexpected memory-only area in the executable segment')
    patch_file = file_start + file_size
    patch_virtual = virtual_start + file_size
    patched = bytearray(original)
    source = read_assembly(ASSEMBLY).replace('@SIMPLIFIED_LABEL@', byte_directive(PREVIEW_LABEL))
    story_code = ''
    if story_column is not None:
        if not 0 <= story_column < 16:
            raise ValueError('The story text column must be between 0 and 15')
        story_code = (f'ldr x9, [sp]\n'
                      f'mov w10, #{story_column}\n'
                      f'str w10, [x9, #0xe8]')
    source = source.replace('@STORY_COLUMN@', story_code)
    if scene_rows and (digest != LIB_HASH_V0211 or story_column != 8 or not options_text):
        raise ValueError('Scene rows require the r54 Chinese build and its existing story column')
    # These are the unmodified input strings retained by the two r54 parsers.
    # Restore length registers after lookup before checking the fallback path.
    source = source.replace('@SCENE_TEXT@', '''
add x0, sp, #0x20
add x1, sp, #0x68
bl localized_scene_row
ldrb w8, [sp, #0x20]
ldr x9, [sp, #0x28]
lsr x10, x8, #1
tst w8, #1
csel x9, x10, x9, eq
''' if scene_rows else '')
    source = source.replace('@SCENE_TELLER@', '''
ldr x0, [sp, #0x10]
ldr x1, [sp]
bl localized_scene_row
''' if scene_rows else '')
    source = source.replace('@BATTLE_ENTRY@', 'b select_battle_dialogue' if battle_dialogue else '')
    battle_code = read_assembly(ASSEMBLY.with_name('zh_cn_battle_arm64.s')) if battle_dialogue else ''
    source = source.replace('@BATTLE_CODE@', battle_code)
    source = source.replace('@NPC_NAME_ENTRY@', 'b npc_name_lookup' if npc_names else '')
    source = source.replace('@MST_TEXT_ENTRY@', 'b mst_text_lookup' if mst_text else '')
    source = source.replace('@UNIT_UI_ENTRY@', 'b options_batch_named' if unit_ui else '')
    source = source.replace('@SORT_SPRITE_ENTRY@', 'b localize_sort_frame' if sort_sprites else '')
    source = source.replace('@ANIMATION_TEXTURE_ENTRY@', 'b localize_animation_texture' if sort_sprites else '')
    source = source.replace('@NAMED_TEXTURE_ENTRY@', 'b localize_catalog_texture' if sort_sprites else '')
    source = source.replace('@SUMMON_FREE_PRICE_ENTRY@', 'b skip_free_summon_price' if sort_sprites else '')
    source = source.replace('@SUMMON_FREE_POSSESSION_ENTRY@', 'b skip_free_summon_possession' if sort_sprites else '')
    text = dict(options_text or {})
    for key, value in [*(navigation_text or {}).items(), *(npc_names or {}).items(), *(mst_text or {}).items(),
                       *(unit_ui or {}).items(), *(official_ui or {}).items()]:
        if key in text and text[key] != value:
            raise ValueError(f'Conflicting UI translations for {key}')
        text[key] = value
    if scene_rows:
        if text.keys() & scene_rows.keys():
            raise ValueError('Scene key collides with the UI catalogue')
        text.update(scene_rows)
    for key in ('TOWN_CONFIRM_JOIN', 'TAIL_OF_RECIPE_ITEM_NAME'):
        template = (navigation_text or {}).get(key)
        if template is not None and (template.count('%s') != 1 or template.count('%') != 1):
            raise ValueError(f'{key} must contain exactly one %s placeholder')

    entry_labels = OPTIONS_ENTRY_LABELS + (NAVIGATION_ENTRY_LABELS if navigation_text else ())
    shop = bool(digest == LIB_HASH_V0211 and unit_ui and 'SG_BUNDLE_LIMIT' in unit_ui)
    if official_ui:
        if digest != LIB_HASH_V0211:
            raise ValueError('The shared Chinese UI catalogue is pinned to r54')
        entry_labels += ('official_main_text', 'official_formatted_text')
    if digest == LIB_HASH_V0211 and text:
        entry_labels += ('title_localize_label',)
        entry_labels += tuple(f'draw_label_{address:x}' for address, *_ in DRAW_LABELS)
    if unit_ui:
        entry_labels += ('unit_layout_caption', 'inventory_refresh_caption')
    if shop:
        entry_labels += ('shop_archive_caption', 'shop_step_caption', 'shop_link_caption', 'shop_filter_title',
                         'shop_product_name', 'shop_product_description', 'shop_header', 'shop_stock_prompt')
        if sort_sprites:
            entry_labels += ('shop_disk_texture', 'shop_cached_texture', 'shop_banner_sprite', 'vortex_cpk_texture')
    if text or sort_sprites:
        state_position = {LIB_HASH: 0x03de4000, LIB_HASH_V027: 0x03e80000, LIB_HASH_V0211: 0x03ea8000}[digest]
        state_header = next(offset for offset in load_headers if PROGRAM_HEADER.unpack_from(original, offset)[:4] ==
                            (1, 6, state_position, 0x04710000))
        _, _, state_file, state_start, _, state_filesize, state_memsize, _ = PROGRAM_HEADER.unpack_from(original, state_header)
        if state_file + state_filesize != len(original) or state_filesize > state_memsize:
            raise ValueError('The UI catalog requires the verified final writable segment')
        state_offset = (state_memsize + 7) & ~7
        # An initialization guard followed by one 24-byte libc++ string per key.
        index_offset = state_offset + 8 + 24 * len(text)
        index, catalog = encode_catalog(text, official_ui or ())
        catalog_offset = index_offset + len(index)
        sort_offset = catalog_offset + len(catalog)
        if sort_sprites:
            sort_offset = (sort_offset + 7) & ~7
        size = sort_offset + len(sort_sprites)
        # Preserve the existing zero-filled memory and store the catalog outside the code padding.
        patched.extend(bytes(index_offset - state_filesize))
        patched.extend(index)
        patched.extend(catalog)
        patched.extend(bytes(sort_offset - catalog_offset - len(catalog)))
        patched.extend(sort_sprites)
        struct.pack_into('<QQ', patched, state_header + 32, size, size)
        state_address = state_start + state_offset
        catalog_address = state_start + catalog_offset
        index_address = state_start + index_offset
        sort_code = ''
        if sort_sprites:
            sort_address = state_start + sort_offset
            sort_code = (read_assembly(ASSEMBLY.with_name('zh_cn_sort_sprites_arm64.s'))
                         .replace('@SORT_SPRITE_PAGE@', hex(sort_address & ~0xfff))
                         .replace('@SORT_SPRITE_OFFSET@', hex(sort_address & 0xfff)))
        source = source.replace('@SORT_SPRITE_CODE@', sort_code)
        source = source.replace('@OPTIONS_ENTRIES@', '\n'.join(f'b {name}' for name in entry_labels))
        source = source.replace('@OPTIONS_INITIALIZE@', 'bl initialize_options_text')
        options_source = (read_assembly(OPTIONS_ASSEMBLY)
                          .replace('@OPTIONS_STATE_PAGE@', hex(state_address & ~0xfff))
                          .replace('@OPTIONS_STATE_OFFSET@', hex(state_address & 0xfff))
                          .replace('@UI_INDEX_PAGE@', hex(index_address & ~0xfff))
                          .replace('@UI_INDEX_OFFSET@', hex(index_address & 0xfff))
                          .replace('@UI_CATALOG_PAGE@', hex(catalog_address & ~0xfff))
                          .replace('@UI_CATALOG_OFFSET@', hex(catalog_address & 0xfff)))
        options_code, data_label, options_data = options_source.partition('\noptions_caption_font:')
        if digest == LIB_HASH_V0211:
            options_code += render_label_code(byte_directive)
        if scene_rows:
            options_code += '\n' + read_assembly(ASSEMBLY.with_name('zh_cn_scene_rows_arm64.s'))
        if navigation_text:
            options_code += '\n' + read_assembly(NAVIGATION_ASSEMBLY)
        if shop:
            options_code += '\n' + read_assembly(ASSEMBLY.with_name('zh_cn_shop_arm64.s'))
        if official_ui:
            limit = state_address + 8 + 24 * len(official_ui)
            options_code += '\n' + (read_assembly(ASSEMBLY.with_name('zh_cn_official_arm64.s'))
                                    .replace('@MAIN_UI_PAGE@', hex(limit & ~0xfff))
                                    .replace('@MAIN_UI_OFFSET@', hex(limit & 0xfff)))
        source = source.replace('@OPTIONS_CODE@', options_code)
        source = source.replace('@OPTIONS_DATA@', data_label + options_data)
    else:
        for placeholder in ('@OPTIONS_ENTRIES@', '@OPTIONS_INITIALIZE@', '@OPTIONS_CODE@', '@OPTIONS_DATA@',
                            '@SORT_SPRITE_CODE@'):
            source = source.replace(placeholder, '')
    if modern:
        for old, new in ((0x041b9580, moved[0x041b957c] + 4),
                         (0x04190ae4, moved[0x04190ae4]), (0x041af820, moved[0x041af820])):
            source = source.replace(f'#0x{old:08x}', f'#0x{new:08x}')
    blob = assemble_block(assembler, source, patch_virtual)
    quest_entry = None
    if quest_details:
        blob += bytes(-len(blob) % 4)
        quest_entry = patch_virtual + len(blob)
        quest_source = read_assembly(ASSEMBLY.with_name('zh_cn_quest_detail_arm64.s'))
        blob += assemble_block(assembler, quest_source, quest_entry)
    blob += bytes(-len(blob) % 8)
    carousel_entry = patch_virtual + len(blob)
    carousel_source = read_assembly(ASSEMBLY.with_name('home_carousel_projection_arm64.s'))
    blob += assemble_block(assembler, carousel_source, carousel_entry)
    end = patch_file + len(blob)
    following_segment = min(PROGRAM_HEADER.unpack_from(original, offset)[2] for offset in load_headers
                            if PROGRAM_HEADER.unpack_from(original, offset)[2] > file_start)
    if end > following_segment or any(original[patch_file:end]):
        raise ValueError('The native preview does not fit in the executable segment padding')

    patched[patch_file:end] = blob
    struct.pack_into('<QQ', patched, code_header + 32, file_size + len(blob), mem_size + len(blob))

    entries = [
        (0x01a6138c, 'bl #0x01344ae0', 'bl', 'register Simplified Chinese'),
        (0x01a3e204, 'bl #0x013235a0', 'bl', 'use English preview resources'),
        (0x02323eec, 'bl #0x0130af10', 'bl', 'draw the preview button'),
        (0x0232269c, 'sub sp, sp, #0x1b0', 'b', 'label the confirmation dialog'),
        (0x023260f0, 'blr x8', 'bl', 'label the current language in Options'),
        (0x01a34f9c, 'cbz x9, #0x1a34e94', 'bl', 'fall back to English for untranslated story text'),
        ((0x01a35364, 'bl #0x01a36cd0', 'bl', 'select localized teller names with English fallback')
         if story_column is not None else
         (0x01a35298, 'and w1, w22, #1', 'mov w1, #0', 'use the English teller-name column')),
    ]
    if battle_dialogue:
        entries.append((0x01cde784, 'mov x0, x20', 'b', 'select the battle dialogue language'))
    if npc_names:
        entries.append((0x01d02d60, 'bl #0x01326670', 'bl', 'select localized dialogue NPC names'))
    if mst_text:
        entries.append((0x041b957c, 'stp x29, x30, [sp, #-0x20]!', 'b', 'select localized item and unit data'))
    if unit_ui:
        entries.append((0x01a453b8, 'b #0x01344130', 'b', 'localize named layout captions'))
    if sort_sprites:
        entries.append((0x02a8f070, 'sub sp, sp, #0x70', 'b', 'localize approved UI sprite frames'))
        entries.append((0x01ee51d4, 'bl #0x01f39248', 'bl', 'localize supported SpriteStudio textures'))
        named_texture_entry = patch_virtual + len(entries) * 4
        entries.append((0x02144718, 'bl #0x01f39248', 'bl', 'localize the summon button'))
        entries.append((0x02144294, 'cmp w23, #1', 'b', 'skip duplicate price on the free summon button'))
        entries.append((0x021350bc, 'cbz x0, #0x021337f4', 'b', 'skip the empty free summon possession row'))
    for index, (address, instruction, branch, purpose) in enumerate(entries):
        address = address_in_build(address)
        offset = code_offset(text_segments, address, 4)
        old = assemble(assembler, instruction, address)
        if original[offset:offset + 4] != old:
            raise ValueError(f'Unexpected instruction for {purpose} at {address:#x}')
        destination = patch_virtual + index * 4
        code = f'{branch} #{destination:#x}' if branch in ('bl', 'b') else branch
        patched[offset:offset + 4] = assemble(assembler, code, address)

    if sort_sprites:
        texture_sites = (0x02144758, 0x02134798, 0x021347d8, 0x02589210)
        if shop:
            # Normal, step-up, ticket-only, anniversary, ad and confirmation layouts.
            texture_sites += (
                0x0212c9a8, 0x0212c9e8, 0x021372f0, 0x02137330, 0x0213a3f0, 0x0213a430,
                0x02141518, 0x02141558, 0x021565a8, 0x021565e8, 0x02158840, 0x02158880,
                0x0216ae74, 0x0216aeb4, 0x0218aa44, 0x0218aa84, 0x02187e20, 0x02187e64,
                0x024f8bf8,  # Exchange listing. Leave its pressed-state highlight alone.
            )
        if official_ui:
            texture_sites += (
                0x01a46354, 0x01a464a8,  # Standalone UI files loaded by LayoutUtils.
                0x01aa1710, 0x01fd6dec,  # Playback chapters and town entry titles.
                0x02031494, 0x020314d0,  # Battle tutorial.
                0x02168728, 0x02168794, 0x02168ae4, 0x02168b50,  # Ticket backgrounds.
                0x021ac82c, 0x021af1d0, 0x021b0104, 0x021b0d38, 0x021b14ac, 0x021b1f9c, 0x021b2a48,
                0x0225afd0, 0x0225d620, 0x02263110,  # Area map, towns and dungeons.
                0x022b6404, 0x022b6470, 0x022b83e4, 0x022b8424, 0x022b8584, 0x022b85c4,
                0x022b8890, 0x022bbab4, 0x022bce80,  # World selector.
                0x022c4664, 0x022c4a5c,  # Daily login.
                0x022dbb28, 0x022df72c, 0x022df74c, 0x022e86c0, 0x022e8d38, 0x022e8fc8,
                0x022e925c, 0x022e9340,  # Library.
                0x024c4cac, 0x025466a8, 0x025466d0, 0x0254af4c,  # Panel and daily quest rewards.
            )
        for address in texture_sites:
            offset = code_offset(text_segments, address, 4)
            if original[offset:offset + 4] != assemble(assembler, 'bl #0x01f39248', address):
                raise ValueError(f'Unexpected catalogue texture call at {address:#x}')
            patched[offset:offset + 4] = assemble(assembler, f'bl #{named_texture_entry:#x}', address)

    if quest_entry is not None:
        for index, address in enumerate((0x0255402c, 0x025540cc)):
            offset = code_offset(text_segments, address, 4)
            if original[offset:offset + 4] != assemble(assembler, 'sub sp, sp, #0x50', address):
                raise ValueError('Unexpected special quest URL code')
            patched[offset:offset + 4] = assemble(assembler, f'b #{quest_entry + index * 4:#x}', address)

    carousel_site = address_in_build(0x040142cc)
    offset = code_offset(text_segments, carousel_site, 4)
    if original[offset:offset + 4] != assemble(assembler, 'fabs d1, d8', carousel_site):
        raise ValueError('Unexpected home carousel projection code')
    patched[offset:offset + 4] = assemble(assembler, f'bl #{carousel_entry:#x}', carousel_site)

    if text:
        ui_entries = {name: patch_virtual + index * 4 for index, name in enumerate(entry_labels, start=len(entries))}
        if digest == LIB_HASH_V0211:
            bind_labels(original, patched, ui_entries,
                        lambda address, length: code_offset(text_segments, address, length),
                        lambda op, address: assemble(assembler, op, address))
        targets = {**UNIT_TEXT_TARGETS,
                   GAME_SPRITE_FROM_FRAME: 'options_sprite',
                   LAYOUT_SPRITE_FROM_FRAME: 'options_batch_frame', LAYOUT_SPRITE_FROM_NAME: 'options_batch_named'}
        ranges = OPTIONS_CODE_RANGES if options_text else ()
        if unit_ui:
            ranges += UNIT_UI_CODE_RANGES
        if navigation_text:
            ranges += NAVIGATION_CODE_RANGES
        for address, offset, name in ui_call_sites(original, text_segments, ranges, targets):
            patched[offset:offset + 4] = assemble(assembler, f'bl #{ui_entries[name]:#x}', address)
        if unit_ui:
            text_ranges = UNIT_TEXT_RANGES + (SHOP_TEXT_RANGES if shop else ())
            for address, offset, name in ui_call_sites(patched, text_segments, text_ranges, UNIT_TEXT_TARGETS):
                patched[offset:offset + 4] = assemble(assembler, f'bl #{ui_entries[name]:#x}', address)
            layout_target = {0x013621c0: 'unit_layout_caption'}
            for address, offset, name in ui_call_sites(original, text_segments, UNIT_UI_CODE_RANGES, layout_target):
                patched[offset:offset + 4] = assemble(assembler, f'bl #{ui_entries[name]:#x}', address)
        back_hook = 'options_batch_named' if navigation_text else 'options_back_sprite'
        specific_sites = [
            (0x01e8064c, 'bl', LAYOUT_SPRITE_FROM_NAME, back_hook),
            (0x01e80698, 'bl', LAYOUT_SPRITE_FROM_NAME, back_hook),
        ]
        if official_ui:
            specific_sites.extend((
                (0x04228768, 'bl', 0x01a34728, 'official_main_text'),
                (0x01a34a0c, 'bl', 0x0134ce60, 'official_formatted_text'),
            ))
        if unit_ui:
            specific_sites.append((0x0220ed50, 'bl', 0x0137bc70, 'inventory_refresh_caption'))
            specific_sites.extend((address, 'bl', GAME_SCENE_GET_TEXT, 'options_get_text')
                                  for address in (0x020302ec, 0x02030758))
        if shop:
            specific_sites.extend((
                (0x01e4d13c, 'bl', GAME_SCENE_GET_TEXT, 'options_get_text'),  # Home summon hint.
                (0x0228ee3c, 'bl', GAME_SCENE_GET_TEXT, 'options_get_text'),  # Town summon hint.
                (0x04222068, 'bl', 0x04218f50, 'shop_archive_caption'),
                (0x04218028, 'bl', 0x01380970, 'shop_filter_title'),
                (0x0421b298, 'bl', 0x03f1b5dc, 'shop_step_caption'),
                (0x041fd574, 'bl', 0x01e7b8a4, 'shop_link_caption'),
                (0x04211644, 'bl', 0x01e7b8a4, 'shop_link_caption'),
                (0x04211eb8, 'bl', 0x01e7b8a4, 'shop_link_caption'),
                (0x041f06b0, 'bl', 0x01e7b8a4, 'shop_link_caption'),
                (0x041f1160, 'bl', 0x01345ae0, 'shop_stock_prompt'),
                (0x041f1670, 'bl', 0x041ee64c, 'shop_product_name'),
                (0x041f172c, 'bl', 0x041ee64c, 'shop_product_description'),
                (0x041f17e8, 'bl', 0x041ee64c, 'shop_product_name'),
                (0x041f1a30, 'bl', 0x01325f30, 'shop_header'),
            ))
            if navigation_text:
                specific_sites.append((0x0420d4b4, 'bl', 0x04218f50, 'navigation_archive_filter'))
            if sort_sprites:
                specific_sites.extend((
                    (0x04030350, 'bl', 0x0137d200, 'shop_disk_texture'),
                    (0x0403d894, 'bl', 0x0137d200, 'shop_disk_texture'),
                    (0x0403d880, 'bl', 0x0130fd10, 'shop_cached_texture'),
                    (0x0211cc48, 'bl', 0x01384ec0, 'shop_banner_sprite'),
                    # The same list can mix local PNGs and CPK-backed textures.
                    # CPK lookups take a const char* rather than a C++ string.
                    (0x04041460, 'bl', 0x01ef2154, 'vortex_cpk_texture'),
                    (0x04041620, 'bl', 0x01ef2154, 'vortex_cpk_texture'),
                ))
        if options_text:
            specific_sites.extend((
                (0x0233e9c8, 'b', LAYOUT_SPRITE_FROM_NAME, 'options_batch_named'),
                (0x0233e664, 'bl', GAME_SCENE_GET_TEXT, 'options_account_label'),
            ))
            if 'LANGUAGE_NOTICE' in options_text:
                specific_sites.append((0x02322c0c, 'bl', 0x01375d10, 'options_language_notice'))
        if digest == LIB_HASH_V0211 and text:
            specific_sites.extend(
                (address, 'b', 0x04228ec0, 'title_localize_label')
                for address in (0x04229224, 0x04229244, 0x04229284, 0x042292a4)
            )
        if navigation_text:
            if not atlas_footer:
                specific_sites.extend((address, 'bl', LAYOUT_SPRITE_FROM_NAME, 'navigation_footer_sprite')
                                      for address in FOOTER_SPRITE_SITES)
            specific_sites.extend((address, 'bl', 0x0137bc70, 'navigation_summon_tab_frame')
                                  for address in SUMMON_TAB_FRAME_SITES)
            specific_sites.extend((
                (0x04012e0c, 'bl', 0x013768a0, 'navigation_home_carousel_frame'),
                (0x041b008c, 'bl', 0x04190ae4, 'navigation_archive_selected'),
                (0x041afd08, 'bl', 0x04190ae4, 'navigation_archive_selected'),
                (0x041b02c0, 'bl', 0x04190ae4, 'navigation_archive_selected'),
                (0x041b0228, 'bl', 0x041af820, 'navigation_archive_filter'),
            ))
            # The old row builder was replaced in v0.2.7. Keep the new renderer intact.
            if not modern:
                specific_sites.append((0x041b4498, 'bl', 0x03fc35b4, 'navigation_archive_row'))
            if 'TOWN_CONFIRM_JOIN' in navigation_text:
                specific_sites.append((0x022994b8, 'bl', 0x0136aa70, 'navigation_town_confirm'))
            if 'TAIL_OF_RECIPE_ITEM_NAME' in navigation_text:
                specific_sites.extend((
                    (0x019ee474, 'bl', 0x0134b270, 'navigation_recipe_text'),
                    (0x020b90e8, 'bl', 0x0136aa70, 'navigation_recipe_scene'),
                ))
            if b'quest_rankbonus.png\0' in sort_sprites:
                specific_sites.extend(
                    (address, 'bl', 0x01347230, 'navigation_rank_bonus_number')
                    for address in (0x021a5d58, 0x02267690, 0x025a5698)
                )
        for address, branch, target, name in specific_sites:
            address, target = address_in_build(address), address_in_build(target)
            offset = code_offset(text_segments, address, 4)
            old = assemble(assembler, f'{branch} #{target:#x}', address)
            if original[offset:offset + 4] != old:
                raise ValueError(f'Unexpected UI instruction at {address:#x} for {name}')
            patched[offset:offset + 4] = assemble(assembler, f'{branch} #{ui_entries[name]:#x}', address)

    # A recognized saved language already branches to 0x01a3ddec.
    # Only the fallback path should choose the preview's Simplified Chinese enum.
    for address, old, new in (
        (0x01a3ddb4, 'ldr x0, [sp, #0x70]', 'mov w20, #2'),
        (0x01a3ddb8, 'cbz x0, #0x01a3df6c', 'b #0x01a3ddec'),
    ):
        offset = code_offset(text_segments, address, 4)
        if original[offset:offset + 4] != assemble(assembler, old, address):
            raise ValueError(f'Unexpected language fallback instruction at {address:#x}')
        patched[offset:offset + 4] = assemble(assembler, new, address)

    language_key_offset = {LIB_HASH: LANGUAGE_KEY_OFFSET, LIB_HASH_V027: LANGUAGE_KEY_OFFSET_V027,
                           LIB_HASH_V0211: LANGUAGE_KEY_OFFSET_V0211}[digest]
    language_list_offset = language_key_offset + 0x50
    language_key = b'P_GS_ACTIVE_LANGUAGES\0'
    if original[language_key_offset:language_key_offset + len(language_key)] != language_key:
        raise ValueError('The embedded language list key was not found')
    languages = b'en:zh-CN\0'
    prior_value = b'en\0'.ljust(len(languages), b'\0')
    if original[language_list_offset:language_list_offset + len(languages)] != prior_value:
        raise ValueError('Unexpected bytes in the embedded language list')
    patched[language_list_offset:language_list_offset + len(languages)] = languages
    return patched


def apk_signing_entry(name):
    directory, _, filename = name.upper().rpartition('/')
    return directory == 'META-INF' and (filename == 'MANIFEST.MF' or filename.endswith(('.SF', '.RSA', '.DSA', '.EC')))


def pack_story_data(patch_tar, staging, battle_patch=None, revision=39):
    archive = staging / 'story-preview.zip'
    unpacked_size = 0
    names = set()
    with tarfile.open(patch_tar, 'r:*') as source, zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        for member in source:
            if member.isdir() or (member.isfile() and member.name == 'report.json'):
                continue
            shared = revision == 54 and member.name == SHARED_TELLERS
            if not member.isfile() or member.name in names or not (shared or STORY_PACK_PATH.fullmatch(member.name)):
                raise ValueError(f'Unexpected story patch entry: {member.name}')
            if shared:
                with source.extractfile(member) as data:
                    if member.size != 1912004 or hashlib.sha256(data.read()).hexdigest() != SHARED_TELLERS_SHA256:
                        raise ValueError('Unexpected r54 common speaker table')
            names.add(member.name)
            unpacked_size += member.size
            with source.extractfile(member) as contents, output.open(f'native/{member.name}', 'w') as entry:
                shutil.copyfileobj(contents, entry)
        if battle_patch:
            unpacked_size += battle_patch.stat().st_size
            output.write(battle_patch, BATTLE_TABLE)
    if not names:
        raise ValueError('The story patch archive contains no CPK files')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    return archive, f'revision={revision}\nunpackedSize={unpacked_size}\nsha256={digest}\n'


def decode_dex(args, staging, entry):
    staging.mkdir()
    dex_apk = staging / 'bootstrap.apk'
    decoded = staging / 'bootstrap'
    with zipfile.ZipFile(args.apk) as source, zipfile.ZipFile(dex_apk, 'w') as output:
        output.writestr('AndroidManifest.xml', source.read('AndroidManifest.xml'))
        output.writestr('classes.dex', source.read(entry))
    apktool = [args.java, '-jar', args.apktool]
    subprocess.run([*apktool, 'd', '-r', '-o', decoded, dex_apk], check=True)
    return apktool, decoded


def rebuild_bootstrap_dex(args, staging, modern=False):
    # Keep unrelated classes from the matching upstream APK.
    apktool, decoded = decode_dex(args, staging, BOOTSTRAP_DEX)
    rebuilt = staging / 'stripped.apk'
    stripped_dex = staging / 'stripped.dex'
    classes = staging / 'classes'
    dex_output = staging / 'dex'
    dex_output.mkdir()
    launcher = decoded / 'smali/com/exvius/local'
    # Use the fork's complete SaveSlots class so new native raid entry points
    # cannot accidentally call upstream networking or collect device metadata.
    replace = ['DataDownloadActivity', 'DataUpdates']
    if modern:
        replace.append('SaveSlots')
    if args.zh_cn_release:
        replace.append('SaveRestartActivity')
        localize_offline_dialogs(launcher)
    for name in replace + (['RaidRanking'] if modern else []):
        (launcher / f'{name}.smali').unlink()
        for companion in launcher.glob(f'{name}$*.smali'):
            companion.unlink()
    if modern and any('Lcom/exvius/local/RaidRanking;' in path.read_text(encoding='utf-8')
                      for path in decoded.rglob('*.smali')):
        raise ValueError('An upstream ranking reference survived isolation')
    subprocess.run([*apktool, 'b', '-o', rebuilt, decoded], check=True)
    with zipfile.ZipFile(rebuilt) as output:
        stripped_dex.write_bytes(output.read('classes.dex'))

    local = ANDROID_SOURCE / 'com/exvius/local'
    sources = replace + (['EditorProvider'] if args.zh_cn_release else [])
    subprocess.run([args.javac, '--release', '8', '-encoding', 'UTF-8', '-classpath', args.android_jar,
                    '-sourcepath', ANDROID_SOURCE, '-d', classes,
                    *(local / f'{name}.java' for name in sources)], check=True)
    compiled = classes / 'com/exvius/local'
    replacements = sorted(path for name in replace + ['BundledStoryPatch', 'OfflineBundle', 'EditorGate',
                                                        'EditorProvider', 'EditorCampaign', 'EditorStore']
                          for path in compiled.glob(f'{name}*.class'))
    d8 = args.build_tools / 'lib/d8.jar'
    subprocess.run([args.java, '-cp', d8, 'com.android.tools.r8.D8', '--min-api', '24',
                    '--lib', args.android_jar, '--classpath', classes, '--output', dex_output,
                    stripped_dex, *replacements], check=True)
    return (dex_output / 'classes.dex').read_bytes()


def rebuild_webview_dex(args, staging):
    apktool, decoded = decode_dex(args, staging, WEBVIEW_DEX)
    webview = decoded / 'smali/com/square_enix/android_googleplay/FFBEWW/webview'
    post = webview / 'LapisWebView$b.smali'
    body = post.read_text(encoding='utf-8')
    original = ('    invoke-static {v0, v2, v3}, Lcom/exvius/local/DirectWeb;'
                '->postLocalPage(Landroid/webkit/WebView;Ljava/lang/String;[B)V')
    if body.count(original) != 1:
        raise ValueError('Unexpected Android WebView POST code')
    balance = (
        '    invoke-static {v0, v2}, Lcom/exvius/local/LocalLapisBalance;'
        '->show(Landroid/webkit/WebView;Ljava/lang/String;)Z\n'
        '    move-result v1\n'
        '    if-nez v1, :goto_1\n'
    )
    post.write_text(body.replace(original, balance + original), encoding='utf-8')

    source_names = ['LocalLapisBalance']
    if args.quest_details:
        client = webview / 'LapisWebViewClient.smali'
        body = client.read_text(encoding='utf-8')
        for register in ('p2', 'v0'):
            original = (f'    invoke-static {{{register}}}, Lcom/exvius/local/DirectWeb;'
                        '->webResource(Ljava/lang/String;)Landroid/webkit/WebResourceResponse;')
            if body.count(original) != 1:
                raise ValueError('Unexpected Android WebView interception code')
            replacement = (
                f'    invoke-static {{p1, {register}}}, Lcom/exvius/local/BundledQuestDetails;'
                '->intercept(Landroid/webkit/WebView;Ljava/lang/String;)Landroid/webkit/WebResourceResponse;\n'
                '    move-result-object p1\n'
                '    if-eqz p1, :original_web_resource\n'
                '    return-object p1\n'
                '    :original_web_resource\n' + original
            )
            body = body.replace(original, replacement)
        client.write_text(body, encoding='utf-8')
        source_names.append('BundledQuestDetails')

    rebuilt = staging / 'webview.apk'
    subprocess.run([*apktool, 'b', '-o', rebuilt, decoded], check=True)
    webview_dex = staging / 'webview.dex'
    with zipfile.ZipFile(rebuilt) as output:
        webview_dex.write_bytes(output.read('classes.dex'))
    classes = staging / 'classes'
    local_sources = ANDROID_SOURCE / 'com/exvius/local'
    subprocess.run([args.javac, '--release', '8', '-encoding', 'UTF-8', '-classpath', args.android_jar,
                    '-sourcepath', ANDROID_SOURCE, '-d', classes,
                    *(local_sources / f'{name}.java' for name in source_names)], check=True)
    dex_output = staging / 'dex'
    dex_output.mkdir()
    subprocess.run([args.java, '-cp', args.build_tools / 'lib/d8.jar', 'com.android.tools.r8.D8',
                    '--min-api', '24', '--lib', args.android_jar, '--classpath', classes, '--output', dex_output,
                    webview_dex, *(classes / 'com/exvius/local' / f'{name}.class' for name in source_names)], check=True)
    return (dex_output / 'classes.dex').read_bytes()


RELEASE_CERT_SHA256 = '8af46eaba7d7bb695b8c7cd2e173e010e13a612575cc3cef17d97a10825982ed'
ZH_CN_VERSION_CODE = 9151
ZH_CN_VERSION_NAME = '0.2.11-zhCN7'


def check_release_signer(report):
    digests = re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([\da-fA-F]{64})$', report, re.M)
    if [value.lower() for value in digests] != [RELEASE_CERT_SHA256]:
        raise ValueError('Expected exactly the pinned Simplified Chinese release signer')


def standalone_identity(filename, contents, release=False):
    """Use the dedicated Chinese app sandbox and provider authorities."""
    # v0.2.11 uses UTF-16 string pools. Keep all lengths and offsets unchanged.
    original = 'com.exvius.offline.test'
    separate = 'com.exvius.offline.zhcn'
    if filename == 'AndroidManifest.xml':
        replacements = [(original + suffix, separate + suffix)
                        for suffix in ('', '.fileprovider', '.androidx-startup', '.localgame', '.save_restart')]
        if release:
            replacements.extend([('Exvius', 'ＦＦＢＥ简中'), ('Exvius Offline', '简中离线版 · Ｅｘｖｉｕｓ'),
                                 ('offline.2.11', ZH_CN_VERSION_NAME)])
            # Only update the pinned base's typed android:versionCode attribute.
            # Resource compatibility still uses the upstream build number.
            version = bytes.fromhex('80000000 16000000 ffffffff 08000010') + struct.pack('<I', 9145)
            if contents.count(version) != 1:
                raise ValueError('Unexpected versionCode attribute in release manifest')
            contents = contents.replace(version, version[:-4] + struct.pack('<I', ZH_CN_VERSION_CODE))
            # Pinned v0.2.11 binary XML: resource index 5 = android:debuggable.
            flag = bytes.fromhex('05000000 ffffffff 08000012 ffffffff')
            if contents.count(flag) != 1:
                raise ValueError('Unexpected debuggable attribute in release manifest')
            contents = contents.replace(flag, flag[:-4] + bytes(4))
        else:
            replacements.extend([('Exvius', '简中离线测试'), ('Exvius Offline', '简中测试版 · Ｅｘｖｉｕｓ')])
    elif filename == 'resources.arsc':
        replacements = [(original, separate)]
    else:
        return contents
    for before, after in replacements:
        source = (before + '\0').encode('utf-16le')
        target = (after + '\0').encode('utf-16le')
        if len(source) != len(target) or contents.count(source) != 1:
            raise ValueError(f'Unexpected application identity in {filename}: {before}')
        contents = contents.replace(source, target)
    if original.encode('utf-16le') in contents:
        raise ValueError(f'Incomplete test application identity in {filename}')
    return contents


def build_apk(args):
    digest = hashlib.sha256(args.apk.read_bytes()).hexdigest()
    if digest not in (APK_HASH, APK_HASH_V027, APK_HASH_V0211):
        raise ValueError('Supply the published Exvius Offline v0.1.93, v0.2.7 or v0.2.11 APK')
    modern = digest != APK_HASH
    if (args.standalone_test or args.zh_cn_release) and digest != APK_HASH_V0211:
        raise ValueError('The standalone package requires the v0.2.11 base APK')
    editor_assets = editor_tables(args.editor_catalog) if args.zh_cn_release else {}
    if modern and not args.story_patch:
        raise ValueError('This build requires a matching story patch and the isolated Android launcher')
    if args.apk.resolve() == args.output.resolve():
        raise ValueError('Choose a separate output path for the preview APK')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    options_text = read_catalog(args.options_text)
    navigation_text = read_catalog(args.navigation_text)
    npc_names = read_catalog(args.npc_names)
    mst_text = read_catalog(args.mst_text, max_bytes=8192, master=True)
    unit_ui = read_catalog(args.unit_ui)
    official_ui = read_catalog(args.official_ui)
    scene_rows = read_scene_rows(args.scene_rows)
    sort_sprites = pack_sort_sprites(args.sort_sprites, compressed=bool(official_ui))
    atlas_footer = bool(official_ui) and complete_footer(args.sort_sprites)
    if any(not re.fullmatch(r'MST_NPC_NAME_[0-9]+', name) for name in npc_names):
        raise ValueError('The dialogue NPC catalogue can only contain NPC name keys')
    zipalign = args.build_tools / ('zipalign.exe' if os.name == 'nt' else 'zipalign')
    apksigner = args.build_tools / 'lib' / 'apksigner.jar'
    password = 'env:FFBE_PREVIEW_SIGNING_PASSWORD'
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temporary:
        staging = Path(temporary)
        unaligned = staging / 'unaligned.apk'
        aligned = staging / 'aligned.apk'
        signed = staging / 'signed.apk'
        if args.story_patch:
            revision, version_code, snapshot = {
                APK_HASH: (39, 9133, '34d997151f8c5cd7c66c8b66bf9efc045f18ba25'),
                APK_HASH_V027: (50, 9141, '09a73421890381d5b584bb2ea658aa0818557526'),
                APK_HASH_V0211: (54, 9145, None),
            }[digest]
            if snapshot:
                manifest = json.loads(subprocess.check_output(
                    ['git', 'show', f'{snapshot}:data/latest.json'], cwd=REPO_ROOT))
            else:
                manifest = json.loads((REPO_ROOT / 'data/latest.json').read_bytes())
            if manifest['revision'] != revision or manifest['minAppVersionCode'] > version_code:
                raise ValueError('The data manifest does not match the preview APK and story patch')
            manifest.pop('app', None)
            story_archive, story_metadata = pack_story_data(args.story_patch, staging, args.battle_patch, revision)
            bootstrap_dex = rebuild_bootstrap_dex(args, staging / 'launcher', modern)
        if args.story_patch or args.quest_details:
            webview_dex = rebuild_webview_dex(args, staging / 'webview')
        with zipfile.ZipFile(args.apk) as source, zipfile.ZipFile(unaligned, 'w') as output:
            for member in source.infolist():
                if apk_signing_entry(member.filename):
                    continue
                contents = source.read(member)
                if args.standalone_test or args.zh_cn_release:
                    contents = standalone_identity(member.filename, contents, release=args.zh_cn_release)
                    if args.zh_cn_release and member.filename == 'AndroidManifest.xml':
                        contents = editor_manifest(contents)
                if member.filename == LIB_ENTRY:
                    contents = patch_library(contents, options_text, navigation_text, args.story_column,
                                             battle_dialogue=args.battle_patch is not None, npc_names=npc_names,
                                             mst_text=mst_text, unit_ui=unit_ui, sort_sprites=sort_sprites,
                                             quest_details=args.quest_details is not None, official_ui=official_ui,
                                             scene_rows=scene_rows, atlas_footer=atlas_footer)
                elif args.story_patch and member.filename == BOOTSTRAP_DEX:
                    contents = bootstrap_dex
                elif (args.story_patch or args.quest_details) and member.filename == WEBVIEW_DEX:
                    contents = webview_dex
                if modern and member.filename.endswith('.dex') and any(marker in contents for marker in (
                        b'Lcom/exvius/local/RaidRanking', b'ffbeoffline.space/api/raid-ranking',
                        b'last-fused-battle.json.gz')):
                    raise ValueError(f'Unexpected ranked raid code in {member.filename}')
                output.writestr(member, contents)
            for path, data in editor_assets.items():
                output.writestr(path, data, compress_type=zipfile.ZIP_DEFLATED)
            if args.story_patch:
                output.writestr('assets/preview-data-manifest.json', json.dumps(manifest))
                output.write(story_archive, 'assets/story-preview.zip')
                output.writestr('assets/story-preview.properties', story_metadata)
            if args.quest_details:
                output.write(args.quest_details, 'assets/quest-details.json', compress_type=zipfile.ZIP_DEFLATED)
        subprocess.run([zipalign, '-P', '16', '4', unaligned, aligned], check=True)
        sign = [args.java, '-jar', apksigner, 'sign', '--ks', args.keystore, '--ks-key-alias', args.key_alias,
                '--ks-pass', password, '--key-pass', password, '--v4-signing-enabled', 'false',
                '--out', signed, aligned]
        subprocess.run(sign, check=True)
        verify = [args.java, '-jar', apksigner, 'verify']
        if args.zh_cn_release:
            check_release_signer(subprocess.check_output(
                [*verify, '--print-certs', signed], text=True, encoding='utf-8', errors='replace'))
        else:
            subprocess.run([*verify, signed], check=True)
        signed.replace(args.output)
    print(args.output.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--build-tools', type=Path, required=True)
    parser.add_argument('--keystore', type=Path, required=True)
    parser.add_argument('--key-alias', required=True)
    identity = parser.add_mutually_exclusive_group()
    identity.add_argument('--zh-cn-release', action='store_true',
                          help='Build the non-debuggable Chinese app with its pinned release signer')
    parser.add_argument('--editor-catalog', type=Path,
                        default=REPO_ROOT.parent / 'ffbe-save-editor/build/r54-catalog.zip',
                        help='Verified r54 save editor catalog for the signed Chinese build')
    identity.add_argument('--standalone-test', action='store_true',
                        help='Build a separate v0.2.11 test app that leaves existing installations untouched')
    parser.add_argument('--options-text', type=Path, help='Simplified Chinese Options translation catalog')
    parser.add_argument('--navigation-text', type=Path, help='Simplified Chinese navigation translation catalog')
    parser.add_argument('--story-column', type=int,
                        help='Zero-based text column (after the row ID) for map/event story text')
    parser.add_argument('--story-patch', type=Path, help='Local TAR containing patched story CPKs')
    parser.add_argument('--scene-rows', type=Path, help='Local dictionary of exact r54 scene rows and display text')
    parser.add_argument('--battle-patch', type=Path, help='Local bilingual battle dialogue DAT')
    parser.add_argument('--npc-names', type=Path, help='Local Simplified Chinese dialogue NPC catalogue')
    parser.add_argument('--mst-text', type=Path, help='Local Simplified Chinese master text catalogue')
    parser.add_argument('--quest-details', type=Path, help='Local bilingual special quest detail catalogue')
    parser.add_argument('--unit-ui', type=Path, help='Simplified Chinese unit detail and equipment captions')
    parser.add_argument('--official-ui', type=Path, help='Verified r54 main UI strings eligible for shared lookup')
    parser.add_argument('--sort-sprites', '--ui-sprites', type=Path,
                        help='Local bundle of matched English and Chinese UI sprites')
    parser.add_argument('--android-jar', type=Path, help='Android SDK platform android.jar for rebuilding Java code')
    parser.add_argument('--apktool', type=Path, help='apktool 3.0.3 JAR for rebuilding Java code')
    parser.add_argument('--javac', default='javac', help='Path to the Java compiler')
    parser.add_argument('--java', default='java', help='Path to Java used by apksigner')
    args = parser.parse_args()
    if not os.environ.get('FFBE_PREVIEW_SIGNING_PASSWORD'):
        parser.error('Set FFBE_PREVIEW_SIGNING_PASSWORD to the password for the local test key')
    if args.story_patch and (args.story_column != 8 or not args.android_jar or not args.apktool):
        parser.error('--story-patch requires --story-column 8, --android-jar and --apktool')
    if args.battle_patch and not args.story_patch:
        parser.error('--battle-patch requires --story-patch')
    if args.quest_details and not (args.android_jar and args.apktool):
        parser.error('--quest-details requires --android-jar and --apktool')
    build_apk(args)


if __name__ == '__main__':
    main()
