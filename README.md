# Exvius Offline



**Play Final Fantasy Brave Exvius offline on Android.**

**[下载简体中文真机测试 APK（v0.2.7）](https://github.com/iitzFranda/ffbe-offline/releases/download/v0.2.7-zh-cn-preview/exvius-offline-v0.2.7-zh-cn-release.apk)**

首次安装默认简体中文，设置中可切回 English。APK 内置剧情和战斗对白补丁。首次启动需联网下载约 24.3 GB 游戏资源。已安装旧简中测试版的玩家可以直接覆盖安装，保留存档并复用已有资源。Raid 联网排行榜已停用。

**本地导入功能已加入 v0.2.11 / r54 源码。** 上面的 v0.2.7 下载版仍使用 r50，没有本地导入按钮。请勿卸载已有游戏来解决签名冲突，卸载可能清除存档。

使用支持导入的简中 APK 时，把匹配的 ZIP 传到手机的“下载”目录。全新安装建议在传输前留出 50 GB 可用空间，使用支持超过 4 GB 单个文件的存储介质。

打开游戏，点“从本地导入资源”，直接选择 ZIP，无需解压。全新安装选完整包，升级时可选对应增量包。导入中断后重新选同一文件即可继续。也可以点“联网下载”补齐缺少的分包。确认能正常进游戏后，手机上的 ZIP 就可以删除了。

| 当前资源 | 传到手机的文件 | 大小 |
| --- | --- | --- |
| 首次安装 | `Exvius-r54-full.zip` | 约 24.92 GB |
| r39 | `Exvius-r39-to-r54.zip` | 约 3.35 GB |
| r50 | `Exvius-r50-to-r54.zip` | 约 633 MB |

升级需使用同包名、同签名的 APK。使用 `--standalone-test` 构建的独立测试版可与原版并存，存档和资源各自独立，首次使用请选择完整包。资源包编制步骤见[构建说明](source/README.md#offline-resource-bundles)。



This is a fan project built from the original Global game. Download the game data once, then play it offline.



Replay stages to farm Lapis, pick the summon banner you want, and revisit events you want



This project is still being worked on. It is unofficial and is not affiliated with Square Enix or gumi.



[Upstream changes in v0.2.11](release/notes-v0.2.11.md)



The source tracks **v0.2.11, Android build 9145** with data revision r54. The published Chinese preview above still targets r50.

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

[Download the Simplified Chinese preview APK](https://github.com/iitzFranda/ffbe-offline/releases/download/v0.2.7-zh-cn-preview/exvius-offline-v0.2.7-zh-cn-release.apk). Keep your existing installation to retain your save and reuse downloaded resources.

## Updates and offline play



The Chinese preview uses a bundled game data manifest and does not offer the upstream APK as an update. Install later Chinese preview APKs from this fork over your existing installation.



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
