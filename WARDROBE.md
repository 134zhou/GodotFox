# 年糕狐衣物包

桃花茶会的款式 ID 为 `peach_tea`。在 `headwear`、`top`、`bottom`、`sock_left`、`sock_right`、`shoes` 六个位置分别调用 `p.set_item(slot, "peach_tea")` 即可穿上整套。默认六槽均穿戴 `jiuhu`。头饰可选 `jiuhu` 狐面、`jiuhu_straw_hat` 草帽与狐面、`niangaohu` 和 `peach_tea`。头饰使用 Head 骨骼与人物共用的转头视差，每顶点的 headwear 影响值为视差深度。运行时侧发饰片和耳根饰边与头皮共用 1.25 的深度。桃花上衣的袖口滑程是 16 个画布像素。

运行 demo.py 会打开本地人物窗口。在工程目录运行下面的命令试穿独立示例。

```powershell
& 'python' demo.py 'examples/plum-ribbon'
```

连接窗口后，用同一个 Player 实例发指令。load_item 会读取整个文件夹并立即穿上，返回值的 outfit 给出当前六个位置。成功后可在本次窗口中按款式 ID 再次切回。文件错误通过 Python 异常返回。

```python
p.play_action("wave_right")
p.load_item(r"examples/plum-ribbon")
p.set_item("top", "niangaohu")
p.set_item("top", "plum_ribbon")
p.set_item("sock_left", "cocoa_long")
p.set_item("shoes", "cocoa")
```

## 制作另一款

`examples/plum-ribbon` 包含独立的梅子领结上衣及全部画片。运行 `python tools/example_item.py` 可从可可上衣重建示例。用 `python tools/example_item.py --standalone ../exports/plum-ribbon` 导出到其他目录。调试面板与 MCP 依次扫描 `items/`、`examples/` 及可选的 `../clothes/`，同槽位相同 ID 以后者优先。

复制 items 中同位置、轮廓最接近的文件夹，修改 item.json 的 style，填写一个稳定的款式 ID。slot 可取 headwear、top、bottom、sock_left、sock_right、shoes。按参考 PNG 的尺寸、透明边界和位置绘制自己的配色，然后用 load_item 加载文件夹。tools/example_item.py 展示了复制可可上衣并为领结单独换色的全过程。

改变长度或轮廓时，在 Krita 打开 source/NianGaoHu.ora，按照人物站姿画新图层。画布 1024 × 1536，原点在左上，x 向右、y 向下。以现有图层命名为样例，使用新的款式名并保留各片的功能后缀，例如 bottom.plum 与 bottom.plum.back。保存分层稿后运行 tools/rebuild.py。生成的 items/bottom/plum 可整体复制到工程外。只编辑现有衣服文件夹时可直接重新加载；重新执行重建会从 ORA 生成内置包。

## 网格、骨骼与物理约定

桃花款的验收并入 `python tools/verify_wardrobe.py`，输出包括原速度、慢放、头饰与衣物混搭、绿袖边界和鞋口纹样对照，图片仍在 `checks/peach_tea/`。

新旧衣包共用 `niangao-v1`。年糕狐、可可和桃花的平面上衣、袜与鞋采用绑定点。以下为年糕狐右袖。

```json
{"id":"sleeve-r","image":"sleeve-r.png","size":[221,324],"kind":"sleeve","z":61,
 "binding":{"part":"arm-r","bone":"Wrist","point":[44.5,301.5]}}
```

`point` 是相对 PNG 左上角的像素坐标，可落在画片外。原画位置由骨骼中立坐标减去这个点得到。袖子和内衬用 arm-r / arm-l 与 Wrist，鞋袜用 leg-r / leg-l 与 Ankle，上衣主片与领结用 torso 与 Chest。左侧骨骼由程序自动追加 L。保留现有 id 命名，sleeve- 表示外袖，lining- 表示内衬，sock_ 表示袜，l 和 r 表示鞋面。画片尺寸和描点按 1024 × 1536 的中立姿势登记。换纹样后重新计算贴合。

旧版显式网格包的 pieces 按画片记录 id、image、z、origin、size、vertices、uv、triangles、weights、kind、side 和 influence。origin 是原画裁片左上角。vertices 已包含该偏移，直接使用画布坐标。uv 使用本片 PNG 的像素坐标。每个三角形引用三个顶点索引，每条骨骼的 weights 与顶点一一对应，同一顶点的骨骼权重总和为 1。size 顺序为宽、高。可参考 tools/item_mesh.py 中的 panel 函数生成规则网格，另行制作的非规则网格也使用相同格式。

| 骨链 | 中立位置，从根向末端列出 |
|---|---|
| Root → Pelvis → Spine → Chest → Neck → Head | (0,0)、(503,848)、(503,670)、(503,532)、(503,465)、(503,448) |
| Chest → Shoulder → Elbow → Wrist，角色右 | (396,503)、(310,667)、(236.5,806.5) |
| Chest → ShoulderL → ElbowL → WristL，角色左 | (610,503)、(696,667)、(782,809) |
| Pelvis → Hip → Knee → Ankle → Ball，角色右 | (465,852)、(445,1128)、(444,1406)、(448,1465) |
| Pelvis → HipL → KneeL → AnkleL → BallL，角色左 | (541,852)、(561,1128)、(562,1406)、(558,1465) |
| Pelvis → Tail0 → Tail1 → Tail2 → Tail3 | (523,949)、(566,1092)、(690,1206)、(819,1142) |

表内是 `rig.gd` 中 `bone()` 的实际中立位置，也是 weights 绑定到的骨骼。年糕狐白模、肤色和绑定点衣片共享 `rig.gd` 的权重，肘部过渡为 633–698，膝部 1068–1188，踝部 1382–1430，前脚掌 1420–1490。酒狐外观的尾巴改用另一组 Tail 坐标，衣物作者的画片按上面的年糕狐数值绘制即可。

z 从小到大绘制。尾巴 0，后发 2，后裙 4，腿 10，袜 20，鞋底 26，鞋面 30，躯干 40，袖内壁 44，前臂 48，手 52，年糕狐原装外袖 61，衣身 62，领结 64，前裙 68，其他外袖 76，头部从 80 开始。酒狐还用到后肩花边 43、前肩花边 77、冠发 79、草帽后片 78、草帽前片 104、铃铛 103、遮罩 105。双鞋属于一个款式，可包含四片。层名到绘制层级的唯一来源是 `tools/draw_order.py`。

酒狐上衣的 `physics.sleeve_tube` 保存左右裁边、裸臂与肩顶截面、躯干轮廓、掌指轮廓与布面贴图。双袖在 120 Hz 的 Jolt 软体空间里分别求解，肩口一圈固定，袖口自由。肩、肘、腕在角色坐标下驱动连续碰撞体。大幅姿势变化沿关节弧线细分，子步总时长为 1/120 秒。前后布面参照碰撞外壳的深度投影到原有绘制层。三角面接触模块的构建与复测见[袖侧接触说明](native/sleeve_contact/README.md)。单袖质量、刚性与阻尼在 `jolt_sleeve.gd` 中设置。

二维衣包的 physics.rate 控制回稳速度，内置值为 8 或 12。physics.slide 是抬臂时沿小臂最多滑动的原画像素，原装 25，可可 19。每片 influence 是与顶点等长的数组，各项均为 0 至 1：

| kind | 每顶点影响量，按顺序 |
|---|---|
| fixed | 空数组，使用骨骼蒙皮 |
| bow | 自由度。结心设为 0，翼端与垂片逐渐增加 |
| sleeve | 下缘垂落与袖筒轴向滑动。标记 side 为 R 或 L。内外袖口使用相同轴向权重 |
| skirt、skirt_back | 右至中插值、中至左插值、下摆自由度、抬膝托举量、后片内部独立自由度。侧缝最后一项为 0，腰口的摆动与托举量为 0 |

左右方向均按人物自身。sock_left 和 sock_right 支持按该版型 PNG 尺寸调用 load_item_png。替换图像在本次窗口内切走再切回仍会保留。

## 衣片由白模撑开

`rig.gd` 读取白模四肢轮廓。`binding.gd` 将画片的实际不透明区与白模截面对齐，生成网格、UV 和关节权重。袖山与衣身在胸部坐标系共享肩缝位置。袖摆和滑动计算之后，逐行约束袖宽，保留宽松部分。肘部沿同一蒙皮截面变形，避免切向滑动造成穿透。袜子沿腿部截面收放，延伸至足尖。原装上衣两侧绿色弧片属于衣身，袖子沿用原来的肘部收褶和袖带。袖山的安装高度取自白模肩部。

三款鞋在 `binding` 内用 `instep` 和 `ball` 标出画片内脚背和前掌的左右横坐标，鞋面与鞋底共用足部截面。`rim` 为浅口鞋口在原画画布上的高度，后壁使用鞋面材质。可可鞋为封闭鞋帮。描点由 `tools/item_mesh.py` 导出。

旧网格的二维衣片仍走 `expand_over_limb()`，酒狐袖筒沿用 Jolt。验证窗口用 `inspect_fit` 临时染色，关闭后原始图片和导入缓存保持不变。
