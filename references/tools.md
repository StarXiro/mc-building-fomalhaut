# 离线工具手册

从技能根目录执行 `python scripts/mcbuild.py --help`。在别处工作时把脚本和样例改成完整路径，输出放进自己的工程。命令的标准输出是 UTF-8 JSON，输入允许 UTF-8 BOM。输出目录和报告文件必须是新路径。工具不会连接游戏、修改存档或运行生成的命令。

## 生成和交换

```sh
python scripts/mcbuild.py demo out/bridge
python scripts/mcbuild.py build examples/scene.json out/gate
python scripts/mcbuild.py build out/bridge/scene.json out/replay
```

[门框输入](../examples/scene.json) 中 `blocks` 每行是整数 X、Y、Z 和方块状态，+X 向东，+Y 向上，+Z 向南。使用原版 ID。属性写在方括号中。一个位置只能定义一次。

- `edits` 每行依次是 X、Y、Z、旧状态、新状态。用 null 表示场景中空缺。旧值需要吻合，属性顺序自动归一。省略的默认属性不会自动展开。对同一坐标的多次修改分成多个版本。
- `protected` 指定输入里要锁定的坐标。`openings` 指定最终必须为空的坐标。两者都只作用于本次内存中的场景。清空一格意味着省略该位置，导出不会清理目标世界的旧方块。
- `colors` 按状态或无属性方块名提供 #RRGGBB 预览色，缺省为灰色。SVG 按完整立方体画占位，隐藏面剔除。薄件、透明度、原版纹理和光照需要游戏检查。
- `scene.json` 保留输入和修改记录。`build.mcfunction` 是相对执行原点的 setblock 指令，按高度从低到高写出，使用 keep。仅有函数正文，未附数据包外壳。先在空白副本检验，附近方块可能引起更新。
- 需要 Java 结构文件时加 `--data-version N`，将 N 换成目标版本实际的正整数 DataVersion。可从该版本导出的结构文件读取。该参数写入版本号，不转换方块。加 `--registry /path/to/blocks.json` 可用本地 Java 数据报告检查方块名和显式属性组合。注册表需由调用者匹配目标版本，键为命名空间 ID，值含 states 数组。未提供时只做语法检查。
- `build.nbt` 每轴最多 48 格，使用最小占用角作局部零点。在目标场景摆放时，将输出的 origin 加到设计原点得到粘贴角。保留非空气方块状态，不写普通实体、方块实体数据、容器物品、群系、流体模拟或世界设置。超过限制请按接缝分片。带数据的原件另用能保留数据的编辑器。

## 分析几何与颜色

```sh
python scripts/mcbuild.py select examples/select.json
python scripts/mcbuild.py terrain examples/terrain.json
python scripts/mcbuild.py view examples/view.json
python scripts/mcbuild.py route examples/route.json
python scripts/mcbuild.py find 屋檐
```

| 命令 | 输入和约定 | 结果怎样读 |
|---|---|---|
| [select](../examples/select.json) | parts 提供状态、基础色 color 和分面色 faces。target 为各面的期望色，coverage 小于 1 时传入该面背衬 back。max_size 限制外包尺寸，touch 指定要触及的格边 | 按各面 OKLab 距离均值的 60% 与最差面距离的 40% 排序。pixels 是按正对相机估算的三个轴长度。格边触及不保证与邻件接点重合 |
| [terrain](../examples/terrain.json) | heights 按 Z 行、X 列排列。preserve 为局部 [x,z]。water 为水面高度，footprint 为宽深，max_cut 为允许的单列挖填上限 | 返回平滑后高度、向下最大坡降、八邻汇流量和最多三个不重叠干地候选。corner 为最小角，earth 为总挖填量。直接扫描每个候选，适合小样地 |
| [view](../examples/view.json) | 眼位 eye、角度 yaw/pitch、垂直 fov 和图像宽高 size。正南 yaw=0，向下 pitch 为正。points 放在目标格内部，pick 取左上为原点的像素与已知平面的交点 | pixel、是否在画框内、射线上最早的阻挡或未知格。忽略目标所在格本身。平行和背向射线没有向前交点 |
| [route](../examples/route.json) | 脚底中心点序列 route。默认身宽 0.6、高 1.8、步距 0.2 格。盒子按单位格换算 | flagged 统计碰撞、无支撑或未知模型的采样点。最多列十个例子。默认示例故意放了一块卡头的上半砖 |
| [find](../examples/lessons.json) | 搜索问题、检查方法和反例。用 --book 指向同格式的个人案例 | 返回若干词面相关的条目。应根据题材、比例和距离重新判断 |

模型按完整状态名匹配。一个盒子用局部最小角和最大角表示，顺序为 [x0,y0,z0,x1,y1,z1]，16 表示一格。boxes 是视觉近似，collision 是碰撞形状。solid 为 true 表示两者均按整块处理。空数组表示该类形状为空，未提供的已占用格标为 unknown。选材表省略 boxes 时用整块。没有列入 blocks 的位置按空气处理，因此导入局部片段前须确认包含整条视线和活动范围。

## 试改前后对照

`compare`、`catalog` 和 `review` 需要 Pillow。可在独立环境中运行 `python -m pip install -r requirements-images.txt`。

先运行上面的 demo。用已有场景和一份独立的[试改清单](../examples/bridge-study.json)生成可离线查看的 HTML。

```sh
python scripts/mcbuild.py compare out/bridge/scene.json examples/bridge-study.json out/pair.html
```

- 基准是当前场景应用已有 edits 后的实际状态。试改清单的 edits 在此基础上生效，仍检查旧值、protected 和 openings。输出只含报告，不会改写场景。试两种方案时用同一个基准和相同机位，各写一份新报告。
- views 填 1 至 12 个具名机位，eye 为眼位，yaw、pitch 和垂直 fov 均用度，size 默认 [320,180]，最大 [640,480]。可选 note 写下这个位置想看清什么。试改清单内可补充 colors，两个版本使用同一套色卡。
- 从每个像素中心发出一条射线，沿该方向最多检查 64 格。changed_pixels 表示第一处命中的坐标或方块状态发生变化的像素数，包括原来只看见天空的位置。即便预览颜色相同也可能有变化。细小的指路标记只占几像素，挡住它仍然可能影响使用。
- 这是整格占位预览，所有方块都按不透明立方体计算。缺少配色的方块显示灰色。检查薄件与玻璃时改用 view 的显式模型和游戏实拍。试改效果已确定时，再将改动写回可重放的工程。

## 可选的本地材质取样与实拍比较

```sh
python scripts/mcbuild.py catalog my-project/faces.json my-project/samples.json
python scripts/mcbuild.py select my-project/samples.json
python scripts/mcbuild.py review my-project/review.json my-project/comparison.html
```

在自己的工程中，按下面的结构给出已选好的**单面** PNG 小样。每个候选可有多个面。文件路径相对于清单，不能越出清单目录。透明度用作像素权重。工具只记录颜色和平均覆盖率，无需分享素材。动画、旋转、群系染色和资源包需先体现在取样中。将已有模型的 boxes 一同填入，即可按截面筛选。

```json
{"target":{"south":"#866148"},"back":{"south":"#665445"},
 "parts":[{"state":"spruce_planks","textures":{"south":"wall.png"}}]}
```

复制 [复查清单](../examples/review.json)，填写实拍文件、机位、环境和观察框。区域为 [左,上,右,下]，右下边界不含。两图尺寸一致且 previous 和 camera 完全相同，包含非空 conditions，才计算差值。conditions 建议写入时间、天气、亮度、资源包、裁切和视距。只传 after 也能单独观察。文件必须在清单目录内。

区域缩至最大 256 × 256 后取样。L、C 为 OKLab 明度和彩度均值乘 100，span 为明度第 90 与第 10 百分位之差。程序按填写的信息核对机位，无法从像素确认它。HTML 内嵌截图，分享前先检查画面隐私。原始图仍留在本地。

## 续作与返修

将 [工程清单](../examples/project.json) 和所引用的样例文件复制到同一新目录，例如 my-project。按实际工序修改 steps，files 写相对路径，needs 写上游步骤。不要把登录信息或整个游戏目录加入清单。

```sh
python scripts/mcbuild.py record my-project/project.json my-project/checkpoint.json
python scripts/mcbuild.py status my-project/checkpoint.json
```

改变一份输入后再次运行 status。stale 列出文件变动、丢失和依赖这些文件的步骤。把截图和实际导出物也列入 files，逐项复查受影响部分，再生成新的记录。清单依赖关系改变时需重新登记。记录没有待复查项仅说明跟踪的文件保持一致。
