# 星际争霸 II · 三兵种挑战最高难度电脑

**[下载完整核验包 · 32.4 MiB](https://github.com/nibushiyigeren123-bot/sc2-mmm-fog-challenge/releases/download/v1.0.0/SC2-MMM-verification.zip)**　[全部 15 局](SC2-MMM-核验包/原始工程/runs/)　[战报与逐局版本](SC2-MMM-核验包/原始工程/README.md)　[核验方法](SC2-MMM-核验包/核验说明.md)

Astra MMM 只用机枪兵、劫掠者和医疗运输机作战。对手是暴雪内置的最高难度电脑 **CheatInsane**，随机打法。本地共打了 **15 局，6 胜、8 负、1 中断**。对局由 Python 程序通过 SC2API 分步操作。

## 三场代表胜局

三局都实际出齐了三种兵，医疗船也产生了治疗量。兵种数字为整局累计产出。

| 对手 | 原始 .SC2Replay | 枪兵 / 光头 / 医疗船 | 当局文件 |
| --- | --- | --- | --- |
| 对人族 | [09:27　下载录像](https://github.com/nibushiyigeren123-bot/sc2-mmm-fog-challenge/raw/refs/heads/main/SC2-MMM-%E6%A0%B8%E9%AA%8C%E5%8C%85/%E5%8E%9F%E5%A7%8B%E5%B7%A5%E7%A8%8B/runs/20261219-194934-997164-Terran/20261219-194934-997164-Terran.SC2Replay) | 74 / 1 / 5 | [决策](SC2-MMM-核验包/原始工程/runs/20261219-194934-997164-Terran/mmm.py) · [对局](SC2-MMM-核验包/原始工程/runs/20261219-194934-997164-Terran/run.py) · [实战采样](SC2-MMM-核验包/原始工程/runs/20261219-194934-997164-Terran/timeline.jsonl) |
| 对神族 | [06:12　下载录像](https://github.com/nibushiyigeren123-bot/sc2-mmm-fog-challenge/raw/refs/heads/main/SC2-MMM-%E6%A0%B8%E9%AA%8C%E5%8C%85/%E5%8E%9F%E5%A7%8B%E5%B7%A5%E7%A8%8B/runs/20261219-195204-481714-Protoss/20261219-195204-481714-Protoss.SC2Replay) | 31 / 2 / 2 | [决策](SC2-MMM-核验包/原始工程/runs/20261219-195204-481714-Protoss/mmm.py) · [对局](SC2-MMM-核验包/原始工程/runs/20261219-195204-481714-Protoss/run.py) · [实战采样](SC2-MMM-核验包/原始工程/runs/20261219-195204-481714-Protoss/timeline.jsonl) |
| 对虫族 | [06:57　下载录像](https://github.com/nibushiyigeren123-bot/sc2-mmm-fog-challenge/raw/refs/heads/main/SC2-MMM-%E6%A0%B8%E9%AA%8C%E5%8C%85/%E5%8E%9F%E5%A7%8B%E5%B7%A5%E7%A8%8B/runs/20261219-195234-881931-Zerg/20261219-195234-881931-Zerg.SC2Replay) | 36 / 3 / 3 | [决策](SC2-MMM-核验包/原始工程/runs/20261219-195234-881931-Zerg/mmm.py) · [对局](SC2-MMM-核验包/原始工程/runs/20261219-195234-881931-Zerg/run.py) · [实战采样](SC2-MMM-核验包/原始工程/runs/20261219-195234-881931-Zerg/timeline.jsonl) |

## 开局把镜头移到敌方主矿

下图来自同一场对人族的原录像，游戏循环为 0。左边能看到矿石和地形，右边还能看到基地与 12 个工兵。观战版视频使用右侧视角。

| 一号玩家 · Astra MMM | 全图观战 |
| :---: | :---: |
| [![一号玩家开局视野](SC2-MMM-核验包/事后复验/T/P1/opening.png)](SC2-MMM-核验包/事后复验/T/P1/opening.png) | [![全图观战开局视野](SC2-MMM-核验包/事后复验/T/Observer/opening.png)](SC2-MMM-核验包/事后复验/T/Observer/opening.png) |

将三场实战中约每 10 秒记录的敌方单位与建筑种类、数量，按同一游戏循环和两种回放视角逐项对照。

| 比较项 | 对人族 | 对神族 | 对虫族 | 合计 |
| --- | ---: | ---: | ---: | ---: |
| 一号玩家与实战吻合 | 57 / 57 | 38 / 38 | 42 / 42 | **137 / 137** |
| 全图观战与实战吻合 | 0 / 57 | 0 / 38 | 0 / 42 | **0 / 137** |

三局实战末帧的视野数据各有 23,040 字节，均与一号玩家回放逐字节一致。实战请求记录为 `disable_fog=false`。程序能提前向敌方前置兵营，是因为双人地图公开了可能的出生点。

这些材料支持正常战争迷雾下对战的结论。采样有时间间隔，末帧对照只覆盖各局最后一个时刻。源码、日志与事后重放无法独立认证当时运行的进程，也不能排除其他未记录的信息来源。

## 自己核对

1. [下载 ZIP](https://github.com/nibushiyigeren123-bot/sc2-mmm-fog-challenge/releases/download/v1.0.0/SC2-MMM-verification.zip) 并完整解压，双击 `SC2-MMM-核验包/先看这里.html`。可以离线查看三族开局和交战时的同机位对照。
2. 在兼容的《星际争霸 II》客户端打开原录像，切换玩家视野至 **Astra MMM**。若找不到地图，[核验说明](SC2-MMM-核验包/核验说明.md) 提供了直接读取包内地图的回放方法。本次使用 Windows 国际服 5.0.17.98745，原录像保留了录制时的本地地图路径。
3. 检查文件完整性，在解压后的 `SC2-MMM-核验包` 目录运行 `python -B -X utf8 校验.py`，只需 Python 标准库。出现 `PASS` 表示与[清单](SC2-MMM-核验包/SHA256SUMS.txt)一致。哈希用于发现文件变动，未作第三方签名。

完整核验包的 SHA-256

~~~text
81e55d05ac95c2dff59408d8a55f6fccbdd8000ed5ef333bec825564b9e233e6
~~~

## 源码与来源

- 本次挑战编写了决策程序与对局程序，未下载现成对战 AI 或训练权重。使用 [暴雪 SC2API 协议](https://github.com/Blizzard/s2client-proto) 与 Python 通信库，实战从 burnysc2 引入单位类型枚举。赛后核验与视频制作代码另存。
- 194724 与 195006 两局沿用同进程首局载入的策略，分别对应 [194542](SC2-MMM-核验包/原始工程/runs/20261219-194542-852074-Protoss/mmm.py) 和 [194911](SC2-MMM-核验包/原始工程/runs/20261219-194911-694812-Zerg/mmm.py)。每局原始磁盘快照都保留。
- 标准 1v1 地图 Bel’Shir Vestige LE (Void) 来自 [暴雪 s2client-api 地图库](https://github.com/Blizzard/s2client-api/tree/master/maps/Ladder)。[原始文件信息](SC2-MMM-核验包/原始工程/maps/origin.json) · [复验程序](SC2-MMM-核验包/核验工具/) · [原录像字段](SC2-MMM-核验包/证据摘要/录像字段.json)
