# Exvius Offline



**Play Final Fantasy Brave Exvius offline on Android.**

**[下载简体中文独立版 APK（v0.2.11 第 3 版 · 9147 · 约 156 MiB）](https://github.com/iitzFranda/ffbe-offline/releases/download/v0.2.11-zh-cn.3/exvius-offline-v0.2.11-zh-cn.3.apk)** · [版本说明及 SHA-256 校验值](https://github.com/iitzFranda/ffbe-offline/releases/tag/v0.2.11-zh-cn.3)

**[下载配套存档编辑器 v0.3.0（可选，约 19.6 MiB）](https://github.com/iitzFranda/ffbe-save-editor/releases/download/v0.3.0/lapis-editor-v0.3.0.apk)** · [编辑器版本说明](https://github.com/iitzFranda/ffbe-save-editor/releases/tag/v0.3.0)

**已装 r54 简中独立版，且能进入游戏的玩家，直接覆盖安装即可。** 无需卸载、清除数据、重新导入 ZIP 或下载游戏资源。新版沿用原有包名 `com.exvius.offline.zhcn` 和签名。

本次更新支持修改器直接读取和写入当前存档。保留兵员、道具、装备、技能汉化，以及剧情和战斗对白补丁。首次安装默认简体中文，设置中可切换到 English。部分图标、教学插图和界面仍为英文。Raid 联网排行榜已停用。

**还在使用 v0.2.7 等早期预览版的玩家，请保留旧应用和存档。** 旧预览版与本版可并存，存档和资源各自独立。首次使用独立版需要完整资源，无法直接复用旧预览版的增量包。

**开发进度**　9150 延续 9149 的商店和召唤汉化，补充好友、任务详情、战斗攻略、次元夹缝、活动图和异界对白，并按国服资料统一部分兵员及技能名称。设置里仍可切回 English。部分宣传图和教学插图还含外文。上方下载链接仍为已发布的 9147。

### 修改器直连（Android 11 及以上）

开发版游戏 **9148 及以上** 搭配修改器 **0.4.0** 可在「物品修改 → 强化材料」里按罐子、强化门和金属仙人掌的规格增加通用强化点数。写入后在游戏内自行分配。只修改这些材料不会增加兵员、改变兵员属性或动用专属点数。上方 9147 下载版仍支持原有直连功能。

将游戏 **9147** 和存档编辑器 **0.3.0** 装在同一台手机的同一 Android 用户下。两个应用可分别覆盖升级。普通游玩无需安装修改器。

回到游戏主页并等保存完成，切到修改器点「连接游戏」。改好后点右上角「写入」，核对角色和存档槽，再点「写入游戏」。游戏会结束后台的旧会话，点「返回游戏」重新载入即可。无需手动导出、导入，也无需 Root 或联网。未结算的战斗和未保存操作不会保留。游戏再次保存前可在修改器「账户信息」撤回上次写入。

### 游戏资源

本次发布只提供 APK。资源版本仍为 r54，已有的 `Exvius-r54-full.zip` 可直接复用。首次安装可在游戏中联网下载，或把匹配的 ZIP 传到手机的“下载”目录。全新安装建议在传输前留出 50 GB 可用空间，使用支持超过 4 GB 单个文件的存储介质。

打开游戏，点“从本地导入资源”，直接选择 ZIP，无需解压。全新安装选完整包，升级时可选对应增量包。导入中断后重新选同一文件即可继续。也可以点“联网下载”补齐缺少的分包。确认能正常进游戏后，手机上的 ZIP 就可以删除了。

| 当前资源 | 传到手机的文件 | 大小 |
| --- | --- | --- |
| 首次安装 | `Exvius-r54-full.zip` | 约 24.92 GB |
| r39 | `Exvius-r39-to-r54.zip` | 约 3.35 GB |
| r50 | `Exvius-r50-to-r54.zip` | 约 633 MB |

增量包仅适用于本应用内已有对应版本资源的情况。资源包编制步骤见[构建说明](source/README.md#offline-resource-bundles)。



This is a fan project built from the original Global game. Download the game data once, then play it offline.



Replay stages to farm Lapis, pick the summon banner you want, and revisit events you want



This project is still being worked on. It is unofficial and is not affiliated with Square Enix or gumi.



[Upstream changes in v0.2.11](release/notes-v0.2.11.md)



The source tracks upstream **v0.2.11, Android build 9145** with data revision r54. The third Chinese release uses Android build **9147** and the same r54 resources.

Only install updates signed with the same key as the installed app to retain your save.



## Screenshots



| Home | Choose a summon season | Choose an event season |

| :---: | :---: | :---: |

| ![Home screen](release/screenshots/home.png) | ![Summon dropdown showing Standard, Seasons 1 to 4 and Collab](release/screenshots/summon-seasons.png) | ![Vortex dropdown showing All Events, Permanent, Seasons 1 to 4, Collab and Other Events](release/screenshots/vortex-seasons.png) |



## What changed from the online game?



### You can farm Lapis by replaying stages.



Quest objectives that award Lapis can pay out again when you replay the stage and meet those objectives again. For example, if a quest gives Lapis for clearing it without using an item, you can earn that Lapis again on another successful run.



Other first-clear rewards, such as equipment, units and tickets, stay one-time. Normal battle drops still work as usual. This gives you a way to keep earning Lapis for summons without a cash shop.



### You choose which summon banners you want.



The dropdown at the top of **Summon** lets you pick **Standard, Season 1, Season 2, Season 3, Season 4 or Collab**. Choose a group, then use the Rare Summon, Standard Summon and Limited Time tabs to find its banners.



Seasons group banners by when they came out. Collab groups crossover banners by series.



Banner prices, featured units, tickets, step-ups and guarantees are kept where their original details are known. Some missing campaign details use replacements. You can check the current pool and rates through the banner's **Drop Rates** button.



### Events are always available



Open **Vortex** and use **Filter** to choose **All Events, Permanent, Season 1, Season 2, Season 3, Season 4, Collab or Other Events**.

The summon dropdown and Vortex filter are separate. You can browse one season's summons and another season's events on the same save.



### Raids are adjusted for solo play



The shared raid progress is adjusted for one player. The original bosses, battle stats and personal point reward targets are kept; this change is to the shared progress, rather than a blanket reduction in enemy difficulty.



### Former cash bundles cost Lapis



Bundles that used to cost real money are bought with Lapis. There is also a **2,000 Friend Points** bundle for **100 Lapis**.



Daily login rewards use your local save and date.





## Install

[Download the Simplified Chinese APK, build 9147](https://github.com/iitzFranda/ffbe-offline/releases/download/v0.2.11-zh-cn.3/exvius-offline-v0.2.11-zh-cn.3.apk). Install over the previous standalone r54 Chinese build to keep your save and installed data. No new resource download or import is needed if the game already runs. Keep the legacy v0.2.7 preview installed to retain its separate saves. A fresh standalone installation needs the full r54 ZIP or a network download.

The optional [save editor v0.3.0](https://github.com/iitzFranda/ffbe-save-editor/releases/download/v0.3.0/lapis-editor-v0.3.0.apk) supports direct editing on Android 11 and later. Finish battles and wait for the game to save on the home screen before switching to the editor. Writing changes ends the background game session. Return to the game and enter from the title screen to load the updated save.

## Updates and offline play



The standalone Chinese app uses a bundled game data manifest and does not offer the upstream APK as an update. Future releases from this fork will use the same Chinese package ID and signing certificate.



When the bundled revision changes, choose a local ZIP or download missing packs. The installer reuses verified packs recorded on the device.



## Still being worked on



Some advanced upgrades and event interactions still need fixes. Loading can also be slow on some devices.

Restored text, artwork and events may have mistakes, so please report anything you find.

To report a problem, [open an issue](https://github.com/Elvlin/exvius-offline/issues). Tell me which screen or quest you were on, what you tried and what happened. A screenshot helps.



## Support or get in touch



If you would like to support the project, you can find me on [Ko-fi](https://ko-fi.com/elvlin) or [Patreon](https://www.patreon.com/c/ElvlinGame).



You can also contact me there if you have a project request or an idea you want to discuss.



Join the community on [Discord](https://discord.gg/ffszTTDTf3).



## Files in this repository



- [source/](source/): the code and build instructions.

- [release/](release/): historical builds, screenshots and release notes.

- [data/](data/): information about the downloadable game data.



The large game data packs are in GitHub Releases.



## Credits



Final Fantasy Brave Exvius and its original characters, artwork, music and other game content belong to their respective owners, including Square Enix and gumi. This is an unofficial fan project.
