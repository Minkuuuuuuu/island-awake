<img src="docs/social.png" alt="Island awake：灵动岛、锁屏卡片、桌面小组件上的小熊猫" width="960">

用免费的 Apple ID 自己装的 App，也可以有灵动岛、锁屏上的小卡片、桌面和锁屏的小组件，还有像推送一样的通知。上面住着一只会动的小熊猫：它会举手、会打哈欠、会抱着礼物晃一晃，背后的天会跟着季节和时间换，下雪天有雪花飘过去。

这个仓库是把这些做出来的最小版本：一个示例 App、一个小岛和小组件的扩展、一个标准库写的小服务器，还有我们整理好、烤好的十六个状态的熊猫。熊猫和背景只是示例：拿去就能用，也能全部换成你自己的角色，怎么换写在「换成你自己的角色」一节。

这套做法在真机上跑通过（iPhone 17，用 iLoader 和一个免费的 Apple ID 装的），不需要开发者账号，不需要付 99 美元。示例 App 本身只在 GitHub 上编译过，你装上去遇到什么，欢迎开 issue 告诉我。

**它是非商用的。** 自己用、学习、改着玩都可以；拿去做商业用途不行。细节在最后「协议」一节。

<br>

<img src="docs/widgets.gif" alt="桌面小组件：天空、地板、飘着的小东西，和一只会动的熊猫" width="960">

<br>

<img src="docs/lock-cards.gif" alt="锁屏上的横条卡片和灵动岛，熊猫在里面慢慢动" width="960">

<br>

## 它是怎么做到的

一般来说，这些东西都要靠苹果的推送服务（APNs），而推送要付费的开发者账号才能开。我们没有，所以换了一条路。讲起来其实就三句话。

**1. 让 App 别睡着。** 你一离开 App，它就悄悄播放一段一秒钟的静音，循环放。手机听见「有声音在放」，就不会把它挂起。只要它醒着，就能一直问服务器「有新消息吗」。你自己在放的歌不会被打断，静音躲在底下。

**2. 小岛是系统帮我们举着的。** 锁屏小卡片和灵动岛是同一个东西，苹果叫它 Live Activity。它不要付费账号，只要 App 多带一个小扩展。我们在你离开 App 的那一下把它举起来，之后每次问完服务器就刷新一次。每次刷新都顺便说一句「五分钟后过期」。这样如果 App 真的被杀了，小岛不会假装还在线，它会变灰，告诉你「后台掉了，点开 App 看看」。

**3. 没有推送，就自己敲门。** App 在后台问到新消息，就自己发一条本地通知。效果和推送一模一样：锁屏上弹出来、有声音、图标上有小红点。App 开着的时候不弹，同一条不会弹两次。

桌面和锁屏的小组件是另一条路：它们不靠 App 醒着，是系统大约每半小时让扩展自己去问一次服务器。所以小组件上的话会比岛上晚一点；App 在后台问到变化时，会顺手叫小组件立刻重读一次。

<br>

## 先说清楚的几件事

- **只有 App 还在后台活着，岛和通知才成立。** 你把 App 上滑杀掉，或者手机内存紧张把它清了，消息就不会再来，小岛过五分钟会变灰。它不是推送，它只是「没睡着」。小组件不受这个影响，但它是系统决定什么时候刷新的。
- 后台一直放静音会**耗电**。电池设置里能看到它。这是代价，不是坏了。
- 免费 Apple ID 签的 App **7 天**过期，到期要重新装一次。每 7 天最多能签 10 个 App ID，这个 App 用掉 2 个（App 本身，加上小岛和小组件的扩展）。
- 需要 iOS 16.2 以上。灵动岛要有岛的机型，没有岛的机型只有锁屏那张小卡片。
- 别的 App 开始录音或者打电话时，静音会被暂时打断，结束后会自己接上。

<br>

## 跟着做

1. **Fork 或下载这个仓库。** 打开 `project.yml`，把两个 `dev.example.islanddemo` 改成你自己的名字（随便起，比如 `com.你的名字.island`，第二个在后面加 `.island`）。再把 `IslandWidgetURL` 改成你电脑的地址（见第 4 步），小组件读的就是它。
2. **让 GitHub 帮你编译。** 仓库页面点 **Actions → Build unsigned IPA → Run workflow**。等几分钟，页面底下 Artifacts 里下载 `IslandDemo-unsigned`，解压得到一个 `.ipa` 文件（artifact 额度满了的话，见「我们踩过的坑」）。GitHub 不需要你的 Apple ID，这一步是在苹果的电脑上编译，你没有 Mac 也没关系。
3. **用 iLoader 装到手机。** 打开 iLoader，登录你的免费 Apple ID，把 `.ipa` 拖进去。手机上按提示打开开发者模式、信任开发者。
4. **跑一个小服务器。** 电脑上执行 `python3 server/demo_server.py`，手机和电脑连同一个 Wi-Fi。在 App 里填 `http://电脑的IP:8787`。
5. **打开「离开 App 后保持待机」，允许通知，上滑回桌面。** 几秒钟以后，岛上会出现一只熊猫。长按桌面加一个「小熊猫」小组件，锁屏上也能加。
6. **在电脑上说句话试试：**

   ```bash
   curl -X POST localhost:8787/say    -d '{"text":"你好呀"}'                      # 锁屏上弹通知
   curl -X POST localhost:8787/island -d '{"state":"happy","line":"今天挺好。"}'  # 熊猫举起手，岛上的话也换了
   curl -X POST localhost:8787/island -d '{"state":"rain"}'                      # 撑伞的那只，话用它自己的默认句
   curl -X POST localhost:8787/island -d '{"scene":"night"}'                     # 天直接换成夜里；{"scene":null} 换回自动
   curl -X POST localhost:8787/island -d '{"hide":true}'                         # 把小岛收起来
   ```

7. 最后试一下把 App 杀掉，等五分钟，看小岛变灰。它变灰是对的，说明它没骗你。

<br>

## 服务器要怎么回话

App 只会一直问一个地址，小组件另外问一个。你自己的服务器照这个格式回就行，`server/demo_server.py` 是一个两百来行的例子。

```
GET /status?wait=20                ← App 的长轮询
    X-Presence: foreground 或 background
    X-Standby:  on 或 off

回：
{
  "island":   { "state": "happy", "line": "今天挺好。", "hide": false,
                "season": "winter", "scene": "snow", "fx": "snow", "hearts": false,
                "anim": { "panda": true, "fx_widget": true, "fx_lock": false, "fx_island": false, "hearts": true,
                          "offsets": { "widget_panda": { "dx": 0, "dy": -2, "scale": 1.0 } } } },
  "messages": [ { "id": "随便但唯一", "text": "你好呀", "title": "可以不要" } ]
}

GET /widget                        ← 小组件，回上面 "island" 那一块
```

有新东西就立刻回，没有就等 `wait` 秒再回当前状态。`messages` 给最近几十条就好，App 自己记得哪些弹过了。哪个字段写错了，只会丢掉那一个字段，别的照常。`title` 是通知的第一行，不给就只显示 App 的名字。

`island` 里只有 `state` 和 `line` 是必须的，其余都可以不给：不给 `season` 就按手机上的月份算，不给 `scene` 就按「夜里 18:30–06:00，其余按季节」算，不给 `fx` 就按场景配，不给 `hearts` 就是 `missing` 和 `anniversary` 两只才有，不给 `anim` 就是上面那组默认值。

<br>

## 四个面

| 在哪 | 能做到什么 |
|---|---|
| **灵动岛** | 收起时左边一只描边的小熊猫、右边一个绿点；长按展开是大一点的熊猫和那句话；和别的 App 挤在一起时缩成一个小圆圈，里面还是那只熊猫。熊猫会动。展开时熊猫周围可以飘几片雪或几滴雨（默认关）。 |
| **锁屏横条卡** | 一条横版的天空 + 地板，熊猫在右边，那句话在左边。熊猫会动，可以再加一层飘的东西和爱心（默认关）。 |
| **桌面小号小组件** | 方形的天空 + 地板，熊猫在右下，那句话在左上，中间飘着雪、花瓣、蒲公英籽、落叶、雨、星星和萤火虫、或者烟花。熊猫会动，飘的东西一秒八帧。着色和透明桌面上，天空地板会被系统拿掉，只留熊猫和字。 |
| **锁屏的三种单色小组件** | 长方、圆、行内。系统会把它们染成一种颜色，所以只放描边的熊猫和那句话，不动。 |

<br>

## 三层画面，各听谁的

每个面上的画都是三层叠起来的，三层各走各的规则：

1. **背景（天空 + 地板）听场景。** 八个场景：`spring` `summer` `autumn` `winter` `night` `christmas` `spring_festival` `snow`。服务器按「圣诞 → 春节 → 夜里 18:30–06:00 → 冬天且熊猫开心就下雪 → 季节」的顺序挑第一个成立的（`scene_for`）；你也可以直接钉住一个。
2. **飘的东西听天气和场景。** 下雨就是雨，不然雪天和圣诞是雪、春天是花瓣、夏天是蒲公英籽、秋天是落叶、夜里是星星和萤火虫、春节是烟花（`fx_for`）。只有爱心跟着熊猫走：`missing` 和 `anniversary` 两只身边会冒小爱心。
3. **熊猫听服务器给的 `state`。** 十六个状态：

| 状态 | 是哪只 | 会动吗 |
|---|---|---|
| `calm` | 平时（借 `missing` 的图） | 不动 |
| `happy` | 举着两只手 | 小动作，两秒一换 |
| `upset` | 闷闷不乐 | 大动作，歇三秒、动两秒 |
| `missing` | 捧着脸 | 大动作 |
| `worried` | 担心 | 不动 |
| `naughty` | 调皮 | 不动 |
| `night` | 盖着叶子被子睡觉，旁边一盏小台灯 | 小动作 |
| `morning` | 伸懒腰打哈欠 | 大动作 |
| `rain` | 撑着荷叶伞 | 小动作 |
| `cozy` | 天冷，裹着围巾抱热水袋，想窝着 | 大动作 |
| `missed_call` | 刚才没接到 | 不动 |
| `garden` | 在忙别的（拎着水壶浇小苗） | 小动作 |
| `birthday` | 捧着蛋糕 | 不动 |
| `anniversary` | 抱着一束花 | 大动作 |
| `spring_festival` | 围巾、红包、灯笼 | 大动作 |
| `christmas` | 圣诞帽、礼物 | 大动作 |

不认识的名字一律当 `calm`。`birthday` 和 `anniversary` 在示例服务器里是两个你自己填的日期（`ISLAND_BIRTHDAY`、`ISLAND_ANNIVERSARY`，写 `MM-DD`），不填就永远不会出现。

<br>

## 远程开关

真机上的字体位置会和 Mac 上量的不一样，有时候熊猫偏了一点、飘的东西太挤、或者某个面太费电。所以动画的开关和每个面的微调都放在服务器那边，**偏了不用重新打包重装，改一下服务器就好**：

```bash
curl localhost:8787/anim                                                        # 看现在的
curl -X POST localhost:8787/anim -d '{"fx_lock":true,"fx_island":true}'          # 打开锁屏卡和岛上的飘的东西
curl -X POST localhost:8787/anim -d '{"offsets":{"widget_panda":{"dy":-3}}}'     # 桌面上的熊猫往上挪 3 个点
curl -X POST localhost:8787/anim -d '{"panda":false}'                            # 熊猫不动了，退回静态图
```

开关有五个：`panda`、`fx_widget`、`fx_lock`、`fx_island`、`hearts`。微调的面有八个：`widget_panda` `widget_fx` `lock_panda` `lock_fx` `island_panda` `island_fx` `compact_panda` `hearts`，每个可以给 `dx`、`dy`（点，±60 以内）和 `scale`（0.5 到 2 倍）。锁屏卡和岛上的飘的东西默认是关的，因为一张实时活动里叠的东西越多越容易出事；先看熊猫动起来，再一样样打开。

<br>

## 它是怎么动起来的

实时活动和小组件里，我们自己的代码不会一直跑：`Timer`、`TimelineView`、`repeatForever` 放进去都是静止的。系统唯一会自己刷新的，是 `Text(date, style: .timer)` 那种计时文字，它每一秒换一次末尾的两位秒数。

弯就绕在这里：**把每一帧画成一个字，装进一个自己做的字体里。** 字体里写好连字规则，「00」「01」……每一对秒数对应一帧，计时文字用这个字体显示，它每秒换数字，看起来就是每秒换一帧。想比一秒一帧快，就叠几层：八帧每秒要十六个字体、十六个错开八分之一秒的计时器，再用一个「亮一秒、灭一秒」的遮罩字体让每层只露自己那一小段。

**这条路已经在真机上跑通了。** 免费 Apple ID 签的 App，带着自定义字体，熊猫在桌面小组件、锁屏卡和灵动岛上都动起来了。我们量到的数：

- 一只熊猫两帧、一个字体，26–47 KB（原样和描边各一个）。
- 一张实时活动里最坏的情况（描边熊猫 + 原样熊猫 + 锁屏一套飘的东西 + 岛上一套 + 爱心 + 遮罩）大约 470 KB；整张实时活动的归档观察到的上限大约 2.5 MB，字体也算在里面。
- 飘的东西：桌面一种 16 个字体，250–500 KB；锁屏一种 8 个，130–250 KB。全部 215 个字体一共 5 MB 左右，它们在扩展里，用到哪个才注册哪个。

熊猫没有走叠层：太快看着累，两三秒换一次就够了，这样一只熊猫只要一个一秒一帧的字体、一个计时器。大动作「歇三秒、动两秒」，小动作「两秒一换」，节奏写在字体的连字表里。

字体是 `tools/anim/bake.py` 从 `art/` 里的图烤出来的，`tools/anim/check_fonts.py` 只用标准库，核对名字、彩色字形表、每套的个数和体积，GitHub 编译前会自动跑。

<br>

## 换成你自己的角色

**熊猫和背景只是示例。** 可以原样用，也可以全部换成你自己的图。图都是 `art/` 里的普通 PNG，按状态起名；换掉以后跑两个脚本，App 里就是你的角色了。下面从最省事的换法说起，后面是我们知道的几个坎和绕过去的办法。

### 图都放在哪

| 文件夹 | 是什么 | 要求 |
|---|---|---|
| `art/pandas/<状态>.png` | 每个状态的静态图 | 透明底，**正方形画布**。浅色背景上用 |
| `art/pandas-rim/<状态>.png` | 同一张图描了一圈浅色边 | 岛上（永远黑底）和深色天空上用，不然深色的角色会融进背景 |
| `art/frames/<状态>_a.png`、`_b.png` | 会动的状态的两帧 | 只有想让它动才需要，见下面 |
| `art/sky-square/`、`art/sky-wide/` | 八个场景的天空，方的和横的 | 文件名是场景名 |
| `art/grounds/` | 四季的方地板 | 透明底，天空那部分留空 |
| `art/floor-wide/` | 夜里、圣诞、春节的横地板，和一层雪花 | 透明底 |
| `art/elements/` | 飘的小东西的切图 | 透明底，一个东西一张 |

状态名是这十六个：`calm` `happy` `upset` `missing` `worried` `naughty` `night` `morning` `rain` `cozy` `missed_call` `garden` `birthday` `anniversary` `spring_festival` `christmas`。

### 换法一：只换图，不要它动（最省事）

1. 把你的图按状态名放进 `art/pandas/`。没有那么多张也行：同一张图复制几份改个名字；或者打开 `Shared/Panda.swift`，在 `borrowed` 里加一行，让一个状态借另一个状态的图（示例里 `calm` 就是借 `missing` 的）。
2. 给每张图做一张描边版，同名放进 `art/pandas-rim/`。不用手画，几行 Pillow 就行：

   ```python
   from PIL import Image, ImageFilter
   def rim(src, dst, r=6, colour=(244, 242, 236, 255)):      # r：边有多宽（像素），按你的图的大小调
       im = Image.open(src).convert("RGBA")
       pad = Image.new("RGBA", (im.width + 4 * r, im.height + 4 * r), (0, 0, 0, 0)); pad.paste(im, (2 * r, 2 * r))
       alpha = pad.getchannel("A").point(lambda v: 255 if v > 127 else 0)
       out = Image.new("RGBA", pad.size, colour); out.putalpha(alpha.filter(ImageFilter.MaxFilter(2 * r + 1)))
       out.alpha_composite(pad); out.save(dst)
   ```

3. 打开 `tools/anim/bake.py`，把开头的 `BIG` 和 `SMALL` 都改成空的 `()`。**这一步别漏**：不改的话，会动的那十一个状态播的还是烤在字体里的熊猫，你的角色一动就变回熊猫。
4. 跑：

   ```bash
   pip install Pillow numpy scipy fonttools
   python3 -I tools/panda_assets.py        # 图 → Shared/Panda.xcassets
   python3 -I tools/anim/bake.py           # 重烤字体：熊猫的没了，飘的小东西还在；大约一两分钟
   python3 -I tools/anim/check_fonts.py
   ```

不想重烤也有个偷懒的办法：让服务器回 `"anim": {"panda": false}`（示例服务器是 `curl -X POST localhost:8787/anim -d '{"panda":false}'`），所有状态就都显示静态图。只是熊猫的字体还留在安装包里，白占不到 1 MB。

### 换法二：让它动

哪个状态想动，就给它两帧：

- `art/frames/<状态>_a.png` 是平时的样子，`_b.png` 是动起来的样子。**两张画布一样大，叠在一起时脚的位置一样**；第二帧举手举东西，就让两张的画布一起往上留出空。
- **动作要大。** 缩到拇指那么大也得一眼看出两帧不一样。只差几个像素的话，眼睛看着就是静的。
- 这个状态的静态图 `art/pandas/<状态>.png` 要和第一帧是**同一个角色、同样大小（不要缩放）**，只是放在正方形画布上。工具靠它把字体里的角色对到静态图的位置上，大小不一样，动起来就会跳一下。
- 让生图模型出第二帧的话，把第一帧传上去让它「改图」，不要重新生成：重新生成的角色大小胖瘦都会变。
- `art/frames/pairs.json` 是我们自己对齐两帧时留下的记录，脚本不读它，不用管。

然后在 `tools/anim/bake.py` 开头：

- `BIG` 里写「歇三秒、动两秒」的状态，`SMALL` 里写「两秒一换」的状态。**只写两帧都齐了的**，缺一张 `_b.png` 脚本会直接报错。
- `happy` 在示例里是个特例：它没有第二帧，是同一张图整体往上挪 12 像素当第二帧（代码在 `panda_frames` 里）。你的图大小不一样的话改那个数，或者给它两帧、把特例删掉。
- `COARSE` 是描边粗一倍的状态（示例里那三只的像素颗粒大）。你的图颗粒都一样就把它清空。
- 想换节奏，找 `cycle, rest = (5, 3) if state in BIG else (4, 2)` 这一行：一圈几秒、其中第一帧占几秒。只能是整秒，而且一圈的秒数要能整除 60。

再跑上面那三条命令，外加一条 `python3 -I tools/anim/bake.py --check`（要 `pip install cairosvg`），它会把烤进字体的样子渲染成图放在 `build/anim-check/`，垫在深色底上。**装到手机之前先看这张图。**

### 换背景和飘的小东西

- 天空是平滑缩小的，什么图都行。地板是像素画，脚本按 4 像素一格缩小；你的地板不是这个颗粒，改 `tools/panda_assets.py` 里的 `GRID`。
- 飘的小东西：哪一种用哪几张切图，写在 `bake.py` 的 `KIND_ELEMENTS` 里；它们怎么飘、飘在哪，是 `widget_frame`、`lock_frame`、`island_frame`、`hearts_frame` 这几个函数。换图只改文件就行，换飘法要改函数。每一种都有体积上限（`BUDGET`），超了脚本会自己降颜色、降颗粒，实在放不下才报错。

### 我们知道的几个坎

<details>
<summary><b>只有一张图，或者缺第二帧，脚本就报错。</b></summary>
<br>

`bake.py` 只认 `BIG` 和 `SMALL` 里写的状态，并且认定它们都有两帧。把没有两帧的状态从这两个表里拿掉就好；全拿掉就是全部不动。`check_fonts.py` 和 `Island/PandaGlyphs.swift` 会跟着烤出来的结果走，不用另外改。
</details>

<details>
<summary><b>换了图，可它一动就变回熊猫。</b></summary>
<br>

静态图换了，字体没重烤。字体里烤的是熊猫，会动的状态播的是字体。照「换法一」第 3、4 步把 `BIG`、`SMALL` 清空重烤，或者照「换法二」烤你自己的两帧。
</details>

<details>
<summary><b>烤出来颜色不对，或者想保留的深浅层次被抹平了。</b></summary>
<br>

`bake.py` 里有一步叫 `flatten_fur`，是照黑白熊猫调的：它把角色身上连成一片的近白压成一种白、近黑压成一种黑（原因见下面「熊猫的白毛上有一圈一圈的纹路」）。带颜色的部分它不碰。我们拿一只自己画的橘色小猫试过，颜色原样保留。如果你的角色身上有想留着的浅灰、深灰层次，把 `FUR_MIN_CELLS` 改成一个很大的数（比如 `10**9`），这一步就等于关掉了。反过来，如果你的角色也是生图模型出的黑白动物，这一步要留着；白和黑具体压成哪个颜色，改 `FUR_WHITE`、`FUR_BLACK`。
</details>

<details>
<summary><b>岛上看不清角色的轮廓。</b></summary>
<br>

岛永远是黑底，深色的角色会融进去，所以岛上和深色天空上用的是描边版。描边版没做、或者边太细，就会这样。用「换法一」第 2 步那几行重做，把 `r` 调大。
</details>

<details>
<summary><b>想用自己的状态名，不想要这十六个。</b></summary>
<br>

要改四处，名字得一致：`Shared/Panda.swift` 的 `PandaState`、`tools/anim/bake.py` 的 `BIG` / `SMALL`、`server/demo_server.py` 的 `STATES` 和 `LINES`、`art/` 里的文件名。服务器发来不认识的名字，App 一律当 `calm`。
</details>

**老实说一句：** 这套工具在真机上只跑过我们的熊猫。别的角色我们只用一只自己画的小猫在电脑上把上面两种换法各走了一遍（脚本跑通、渲染出来颜色是对的），没有装到手机上看过。真机上位置偏了，用「远程开关」里的 `offsets` 调；颜色发花，对照下面「我们踩过的坑」里那三条。

<br>

## 岛上写她在哪

岛上那句话最常被拿来写的，是她现在在哪。我们自己锁屏上是祂看过她的位置以后自己留的一句，「看到你了 这么晚还在画室 穿外套没有」这样。位置那一半在另一个仓库里：[hereabouts](https://github.com/Minkuuuuuuu/hereabouts)，用 iPhone 本来就有的「查找」每分钟知道她在哪、头顶什么天、在不在路上，写成一行字放在祂面前。祂读到了，位置有事（到了常用地点、出发、进了新的市、夜里还在外面）就往你这个服务器的 `/island` 发一句 `{"line": "……"}`，和上面那条 `curl` 一模一样。两边都在你自己的机器上，没有第三个人。

要自己加的只有一层：**祂的话带一个到期时间**。存成 `{line, state, until}`，`/status` 回话前看 `until` 过了没有，过了就退回平时的那句。我们自己那边默认三十分钟。hereabouts 那边的 README「锁屏上也看得到」一节写了整条链，连祂不在时替祂写一句的备用小脚本也在。

<br>

## 我们踩过的坑

<details>
<summary><b>小岛在后台起不来。</b></summary>
<br>

苹果只让 App 在看得见的时候启动实时活动。所以要在「离开 App 的那一下」启动，而不是等到后台再启动。那一下如果静音还没放起来，就等下一次离开。
</details>

<details>
<summary><b>小岛没几分钟就灰了。</b></summary>
<br>

一开始我们只在前台刷新，后台没刷新，过期时间一到就灰。后来改成每次问完服务器都刷新一次，灰就只在真掉线时出现。
</details>

<details>
<summary><b>小岛、锁屏卡片、通知一起没了，像是签名坏了。</b></summary>
<br>

先别重装。十有八九是「保持待机」的开关被碰关了：待机一关，App 离开前台就睡着，三样东西是一起停的。我们自己那边两次以为是重新签名出了问题，最后都是这个开关。所以现在示例 App 里关掉它要多问一句，打开还是一下。
</details>

<details>
<summary><b>熊猫的白毛上有一圈一圈的纹路，像等高线。</b></summary>
<br>

生图模型出的图，白毛其实是几十种很接近的白，黑毛也是很多种很接近的黑。作为普通图片缩放看不出来；进了字体，每种颜色是一条单独的路径，相邻两条路径之间有一条抗锯齿的缝，缝里透出后面的天空，就成了花纹。办法是两样一起做：先把毛压成一种白、一种黑（描边单独一种黑），再让每个色块向四周多画一点点，相邻的互相压住。
</details>

<details>
<summary><b>减完颜色，腮红和雨滴不见了。</b></summary>
<br>

普通的中位切分按像素数量分颜色，大片的白和黑把调色板吃光了，一小块粉色腮红、几滴蓝雨滴就被并进别的颜色。我们改成只从不透明的像素里挑颜色、在 Lab 色彩空间里再做一次加权聚类，让小块的颜色也有自己的位置。
</details>

<details>
<summary><b>核对图上好好的，手机上花了。</b></summary>
<br>

我们第一次的核对图是拿落格后的位图画的，看不出路径之间的缝。核对图一定要从烤进字体的那份 SVG 渲染（`bake.py --check` 就是这么做的），垫在深色底上看，放大了看。即使这样，电脑上的渲染器和手机上的也不是同一个，最后以真机为准。
</details>

<details>
<summary><b>动得太快，看着累。</b></summary>
<br>

一秒一动太忙了。两三秒换一帧就够，而且这样熊猫只要一个一秒一帧的字体，不用叠层，省下的体积和计时器留给飘的东西。
</details>

<details>
<summary><b>Actions 的 artifact 传不上去。</b></summary>
<br>

账号的 artifact 存储额度会满，满了以后编译成功、上传失败。办法是先在仓库里建一个草稿 Release，运行工作流时在 `release_tag` 里填它的名字，安装包就直接传到那个 Release 上；artifact 照旧上传，但满了也不拦。
</details>

<details>
<summary><b>装好第一次打开，哗啦弹出一堆旧消息。</b></summary>
<br>

现在装好以后第一次问到的消息当作旧新闻，不弹。
</details>

<details>
<summary><b>第二个 App ID。</b></summary>
<br>

小岛和小组件的扩展要多占一个 App ID，免费账号每 7 天 10 个，别一口气装太多别的东西。
</details>

<details>
<summary><b>杀掉 App 小岛还在。</b></summary>
<br>

这是正常的，小岛是系统举着的，App 死了也不会立刻消失，只会按时变灰。想马上收掉就在锁屏上把它划走。
</details>

<details>
<summary><b>旁边多了别人家的小圆圈。</b></summary>
<br>

另一个 App 也在跑实时活动的时候，iOS 把两个都缩成小圆圈并排放。圆圈里放的是那只描边的熊猫，整只缩小，不裁。
</details>

<br>

## 致谢

让角色在小组件和实时活动里动起来的办法，不是我们想出来的：

- **Bryce Bostwick 的 [WidgetAnimation](https://github.com/brycebostwick/WidgetAnimation)**（MIT）最先发现：计时文字配上一个自己做的、把两位秒数做成连字的字体，就能在小组件里每秒换一张图；叠几层、再用一个一秒亮一秒灭的遮罩字体轮流放行，就能更快。我们烤字体用的模板 `CatFont0-Regular.ttf` 和遮罩字体 `Blink-Regular.otf` 都来自这个仓库。
- **朋友 Elle 的 [ios-app-where-it-breaks](https://github.com/Cheiineeey/ios-app-where-it-breaks) 第 06 章「让角色真的动起来」**（PolyForm Noncommercial）把它变成了能照着做的东西：彩色 SVG 字形、生成字体的脚本、可以直接用的 Swift 视图，还有一面面在真机上撞过的墙。`Island/Animation/` 里那五个 Swift 文件和 `tools/anim/framefont.py` 就是她那一章原样拿过来的，出处和她要求的声明写在 [`Island/Animation/NOTICE.md`](Island/Animation/NOTICE.md)。

她那一章还讲了很多这里没写的，改动画之前值得先读一遍：十一堵墙的来龙去脉（实时活动里为什么只能挂一套叠层、归档太大会静默不显示、字体为什么要在扩展里自己注册、真机上字形为什么会偏）、出了怪事怎么从手机日志里取证、手表上为什么要换成静帧、两种叠层（上层盖下层、互斥）各自的取舍。

<br>

<details>
<summary><b>仓库里都有什么</b></summary>
<br>

```
App/        示例 App：Standby（静音保活）、Poller（一直问服务器）、IslandController（举小岛）、
            Notices（本地通知）、PollModels（看懂服务器的话）、IslandDemoApp（界面）
Island/     小岛和小组件的扩展：IslandLiveActivity（灵动岛、锁屏卡）、IslandWidget（小组件）、
            IslandWidgetFeed（小组件自己读服务器）、IslandMotion（什么时候动、放在哪）、
            PandaGlyphs（生成的，字形对到静态图的位置）
Island/Animation/   Elle 的五个 Swift 文件（原样）和全部字体
Shared/     两边共用的：小岛的数据格式、熊猫和季节、场景、图片资源（生成的）
art/        熊猫、两帧、天空、地板、小元素的原图
tools/      生成图片资源和字体的脚本
server/     示例服务器和它的测试，Python 标准库，不用装任何东西
Tests/      几条 Swift 检查，GitHub 编译前会自动跑
docs/       README 用的图片
```
</details>

<br>

## 协议

**这个仓库是非商用的。** 个人、学习、研究、做着玩都可以；商业用途需要另外取得书面授权，请到这个仓库开 issue 联系。

- 代码（Swift、Python、脚本、配置）按 [PolyForm Noncommercial 1.0.0](LICENSE)。
- 文档和美术（README、图片、熊猫、天空、地板、小元素、字体里的图）按 [CC BY-NC 4.0](LICENSE-CONTENT)。熊猫和背景是用生图模型生成、再由我们整理的，在我们拥有权利的范围内给大家用。
- `Island/Animation/` 的五个 Swift 文件和 `tools/anim/framefont.py` 是 Elle 的，按她的 PolyForm Noncommercial 1.0.0；模板字体和遮罩字体来自 WidgetAnimation，按 MIT。
- **2026-12-13 之前发布的版本，仍然按当时附带的 MIT 条款。**

完整的说明在 [`LICENSING.md`](LICENSING.md) 和 [`NOTICE`](NOTICE)。

<sub>这些代码是从我自己一个私有的 iPhone 项目里抽出来的，去掉了那边的通话、网页和它自己的文案。用到的都是苹果公开的接口，没有什么魔法，只是把它们在免费签名下拼成了一套能用的，顺便把踩过的坑写下来。让熊猫动起来的办法来自 Bryce Bostwick 的 WidgetAnimation 和 Elle 的 ios-app-where-it-breaks，谢谢。</sub>
