# 北落师门 · Fomalhaut

> **免责声明：** 本项目99%内容由codex生成，本人未对其生成内容进行监督。

Minecraft building skill for AI agents

让 AI 从玩家的位置看建筑。先想清楚人从哪儿来、在哪里停下、抬头看见什么，再把空间、结构和光色落到方块上。

![三跨廊桥的轴测占位图，青瓦、木柱和三棵树](examples/bridge.svg)

上图由仓库里的 [廊桥生成器](scripts/bridge.py) 绘制。三跨共用四排柱，中央留出三格宽的通道。桥下用蓝色陶瓦拼出水纹。图中使用示意色和完整格子，实际方块在游戏里会有不同的纹理、形状和光照。

## 一分钟试建

需要 Python 3.10 或更高版本。基础工具只用标准库。可以在没有游戏客户端的电脑上运行。

```sh
git clone https://github.com/StarXiro/mc-building-fomalhaut.git minecraft-building
cd minecraft-building
python scripts/mcbuild.py demo out/bridge
```

打开 `out/bridge/preview.svg` 看轴测图。输出目录里还有可编辑的 `scene.json` 和相对坐标的 `build.mcfunction`。想试一个小改动，可以把 [门框样例](examples/scene.json) 的门槛从 `smooth_stone` 改成 `spruce_planks`，再运行下列命令。每次导出使用新目录。

```sh
python scripts/mcbuild.py build examples/scene.json out/gate
```

需要 Java 版压缩结构 `.nbt` 时，给生成命令加上 `--data-version` 和目标环境的数字版本号。支持校验本地 `blocks.json`。导出仅包含非空气方块与状态，先在空白副本检查。详见[坐标、版本与导出约定](references/tools.md)。

## 在 AI 助手中安装

仓库根目录就是一个技能。支持项目级 Agent Skills 的客户端可以从项目根目录执行下面的命令。如果已克隆，也可以直接把完整技能目录放在对应位置。已有同名技能时先保留本地改动。

```sh
git clone https://github.com/StarXiro/mc-building-fomalhaut.git .agents/skills/minecraft-building
```

确认入口在 `.agents/skills/minecraft-building/SKILL.md`。重新加载项目，使用 `$minecraft-building`。也可以直接阅读 [SKILL.md](SKILL.md)，按任务查手册。

> 用 $minecraft-building 在一条河谷上设计一座夜间能走的桥廊。先做一跨，给我桥头眼位和纵剖面。桥下要能看清拱洞，别动两侧原有的树。

> 用 $minecraft-building 分析我这张截图。找出为什么从街口看不清旅店入口。保留整面白墙和窗户间距，只比较改檐深、调整后墙亮度两种做法。

## 从哪里开始

| 想解决的问题 | 参考 | 可选工具 |
|---|---|---|
| 体量笨重、换风格后看起来还一样 | [设计与尺度](references/design.md) · [空间与风格](references/styles.md) | `demo`、`build` |
| 地形满是坑、桥头悬空、玩家被卡住 | [场地与游玩](references/landscape.md) · [施工与表现](references/craft.md) | `terrain`、`route` |
| 薄件太粗、转角跳色、玻璃后面发灰 | [光色与截面](references/surfaces.md) | `catalog`、`select` |
| 雕塑只在正面成立、截图对不齐 | [形体与复刻](references/shape.md) | `view` |
| 多次返修、试加细节、对比截图、换人继续施工 | [审图与交付](references/review.md) · [工具手册](references/tools.md) | `compare`、`review`、`record`、`status`、`find` |

```sh
python scripts/mcbuild.py view examples/view.json
python scripts/mcbuild.py route examples/route.json
python scripts/mcbuild.py select examples/select.json
python scripts/mcbuild.py terrain examples/terrain.json
```

通行样例故意在途中放了一个上半砖。先看报告指出的坐标，再把半砖提高一格复测。工具依据输入的模型和路线计算，不会打开或改写游戏存档。材质取样、视角试改和截图对比需要 Pillow。

## 在桥上看一眼再决定

每跨正中加一根木柱，走在桥上的人会看到什么？运行前面的 demo 后，试试这组[同机位对照](examples/bridge-study.json)。

```sh
python -m pip install -r requirements-images.txt
python scripts/mcbuild.py compare out/bridge/scene.json examples/bridge-study.json out/pair.html
```

打开 `out/pair.html`，依次看桥头、桥中和岸边。桥头几乎看不出差别，桥中看出去却多了一根正对眼睛的柱子。试着只留下两端的柱子，再用另一个输出文件名复查。报告使用整格占位和示意色，保留原场景。

## 一起完善

欢迎带着具体的构造、失败案例和小样来讨论。优先积累可以复现、也能说明适用范围的经验。见[贡献说明与路线图](CONTRIBUTING.md)。

Fomalhaut 从独立的 Minecraft 建筑工作法发展而来。按可见面选材、截面检索与多机位复查等方向受到 `mc-voxel-stage 26.3` 的启发。仓库中的工具和示例独立实现，不包含该包的代码、文档或素材。请在本地提供自己的资源和游戏数据。

[MIT License](LICENSE) · 非官方社区项目，与 Mojang 和 Microsoft 无隶属关系。

### English quick start

Fomalhaut is a Chinese-language Agent Skill for Minecraft architecture, terrain, voxel art and visual review. Clone this repository as `minecraft-building` into a supported skills directory. Start with [SKILL.md](SKILL.md), or run `python scripts/mcbuild.py demo out/bridge` from the repository root. Python 3.10+ is sufficient for the demo. It writes an editable block plan, an axonometric occupancy diagram and relative placement commands. No game connection is required.
