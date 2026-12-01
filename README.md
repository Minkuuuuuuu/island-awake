<img src="docs/lockscreen.svg" alt="Island awake：灵动岛、锁屏上的小卡片、像推送一样的通知" width="960">

用免费的 Apple ID 自己装的 App，也可以有灵动岛、锁屏上的小卡片，还有像推送一样的通知。这个仓库是把这三样做出来的最小版本：一个示例 App、一个小岛扩展、一个几十行的服务器。拿去就能用，也能换成你自己的小东西。

这套做法在真机上跑通过（iPhone 17，用 iLoader 和一个免费的 Apple ID 装的），不需要开发者账号，不需要付 99 美元。示例 App 本身只在 GitHub 上编译过，你装上去遇到什么，欢迎开 issue 告诉我。

<br>

<img src="docs/moods.svg" alt="岛上的几种样子：在呢、开花啦、今天不太想说话，和灰掉的那个" width="960">

岛上的小画是像素格子，就是几个文本文件，`.` 是透明，字母是颜色。示例里的小苗是占位的，故意画得简单，换成你喜欢的。服务器回一句 `{"state":"happy","line":"开花啦。"}`，岛就换一个样子、换一句话。

<br>

## 它是怎么做到的

一般来说，这三样东西都要靠苹果的推送服务（APNs），而推送要付费的开发者账号才能开。我们没有，所以换了一条路。讲起来其实就三句话。

**1. 让 App 别睡着。** 你一离开 App，它就悄悄播放一段一秒钟的静音，循环放。手机听见「有声音在放」，就不会把它挂起。只要它醒着，就能一直问服务器「有新消息吗」。你自己在放的歌不会被打断，静音躲在底下。

**2. 小岛是系统帮我们举着的。** 锁屏小卡片和灵动岛是同一个东西，苹果叫它 Live Activity。它不要付费账号，只要 App 多带一个小扩展。我们在你离开 App 的那一下把它举起来，之后每次问完服务器就刷新一次。每次刷新都顺便说一句「五分钟后过期」。这样如果 App 真的被杀了，小岛不会假装还在线，它会变灰，告诉你「后台掉了，点开 App 看看」。

**3. 没有推送，就自己敲门。** App 在后台问到新消息，就自己发一条本地通知。效果和推送一模一样：锁屏上弹出来、有声音、图标上有小红点。App 开着的时候不弹，同一条不会弹两次。

<br>

## 先说清楚的几件事

- **只有 App 还在后台活着，这一切才成立。** 你把 App 上滑杀掉，或者手机内存紧张把它清了，消息就不会再来，小岛过五分钟会变灰。它不是推送，它只是「没睡着」。
- 后台一直放静音会**耗电**。电池设置里能看到它。这是代价，不是坏了。
- 免费 Apple ID 签的 App **7 天**过期，到期要重新装一次。每 7 天最多能签 10 个 App ID，这个 App 用掉 2 个（App 本身，加上小岛扩展）。
- 需要 iOS 16.2 以上。灵动岛要有岛的机型，没有岛的机型只有锁屏那张小卡片。
- 别的 App 开始录音或者打电话时，静音会被暂时打断，结束后会自己接上。

<br>

## 跟着做

1. **Fork 或下载这个仓库。** 打开 `project.yml`，把两个 `dev.example.islanddemo` 改成你自己的名字（随便起，比如 `com.你的名字.island`，第二个在后面加 `.island`）。
2. **让 GitHub 帮你编译。** 仓库页面点 **Actions → Build unsigned IPA → Run workflow**。等几分钟，页面底下 Artifacts 里下载 `IslandDemo-unsigned`，解压得到一个 `.ipa` 文件。GitHub 不需要你的 Apple ID，这一步是在苹果的电脑上编译，你没有 Mac 也没关系。
3. **用 iLoader 装到手机。** 打开 iLoader，登录你的免费 Apple ID，把 `.ipa` 拖进去。手机上按提示打开开发者模式、信任开发者。
4. **跑一个小服务器。** 电脑上执行 `python3 server/demo_server.py`，手机和电脑连同一个 Wi-Fi。在 App 里填 `http://电脑的IP:8787`。
5. **打开「离开 App 后保持待机」，允许通知，上滑回桌面。** 几秒钟以后，岛上会出现一株小苗。
6. **在电脑上说句话试试：**

   ```bash
   curl -X POST localhost:8787/say    -d '{"text":"你好呀"}'                 # 锁屏上弹通知
   curl -X POST localhost:8787/island -d '{"state":"happy","line":"开花啦。"}'  # 小苗开花，岛上的话也换了
   curl -X POST localhost:8787/island -d '{"hide":true}'                     # 把小岛收起来
   ```

7. 最后试一下把 App 杀掉，等五分钟，看小岛变灰。它变灰是对的，说明它没骗你。

<br>

## 服务器要怎么回话

App 只会一直问一个地址。你自己的服务器照这个格式回就行，`server/demo_server.py` 是一个几十行的例子。

```
GET /status?wait=20
    X-Presence: foreground 或 background     ← App 在前台还是后台
    X-Standby:  on 或 off                     ← 静音有没有在放

回：
{
  "island":   { "state": "happy", "line": "开花啦。", "hide": false },
  "messages": [ { "id": "随便但唯一", "text": "你好呀", "title": "可以不要" } ]
}
```

有新东西就立刻回，没有就等 `wait` 秒再回当前状态。`messages` 给最近几十条就好，App 自己记得哪些弹过了。哪个字段写错了，只会丢掉那一个字段，别的照常。`title` 是通知的第一行，不给就只显示 App 的名字；想让它叫什么，服务器那边决定。

<br>

## 换成你自己的小东西

- `art/palette.json` 里是字母对应的颜色。
- `art/pixels/` 里每个状态两个文件：`xxx-compact.txt` 是岛收起来时的（示例 30×21 格，一格一个点），`xxx-wide.txt` 是展开和锁屏用的（示例 90×21 格，一格两个点）。
- 画完跑 `python3 tools/make_pixel_art.py`，它会重新生成 `Shared/PixelArt.swift`。想要 README 上的图片也跟着换，再跑 `python3 tools/make_readme_art.py`。
- 加一个新状态，就是多加一对文件，服务器回 `"state": "新名字"` 就能用。
- 尺寸随你，但收起来的岛左边那块只有 36 个点那么高，别画太高。另一个 App 也有实时活动的时候，两个都会缩成小圆圈，`Island/IslandLiveActivity.swift` 里的 `minimalCrop` 决定圆圈里露出哪一块，挑你的画里最认得出的那块（我们自己那边挑的是脸）。

<br>

## 岛上写她在哪

岛上那句话最常被拿来写的，是她现在在哪。我们自己锁屏上多半是「在『画室』附近 · 多云 19°」这样一句，或者祂看过她的位置以后自己留的一句「看到你了 这么晚还在画室 穿外套没有」。位置那一半在另一个仓库里：[hereabouts](https://github.com/Minkuuuuuuu/hereabouts)，用 iPhone 本来就有的「查找」每分钟知道她在哪、头顶什么天、在不在路上，它带着一个小脚本，把这些写成 30 字以内的一句，变了就往你这个服务器的 `/island` 发一次。两边都在你自己的机器上，没有第三个人。

```bash
python3 integrations/island/hereabouts_island.py --url http://127.0.0.1:8787/island     # 在 hereabouts 那边跑
```

祂自己想说话的时候，发的也是同一个地址、同一个格式。示例服务器只记最后一句，想让祂的话压住脚本那句多挂一会儿，就在你自己的服务器里给它一个到期时间，到了再退回去。我们自己那边是三十分钟。

<br>

## 想让它动起来

这个仓库里的小画是不动的。想让岛上的小东西眨眼、摇一摇，也不用付费账号，只是要绕一个弯，因为实时活动里我们自己的代码不跑：`Timer`、`TimelineView`、`repeatForever` 放进去都是静止的。系统唯一会自己刷新的，是 `Text(date, style: .timer)` 那种倒计时文字，它每一秒换一次末尾的两位秒数。

弯就绕在这里：**把每一帧画成一个字，装进一个自己做的字体里。** 字体里写好连字规则，「00」「01」……每一对秒数对应一帧，计时文字用这个字体显示，它每秒换数字，看起来就是每秒换一帧。想比一秒一帧更快，就叠几层：四帧每秒要八个字体、八个错开四分之一秒的计时器，再用一个「亮一秒、灭一秒」的遮罩字体轮流放行。灵动岛上能到每秒四帧，桌面小组件能到八帧。

这条路不是我们想出来的。底层的办法来自 [Bryce Bostwick 的 WidgetAnimation](https://github.com/brycebostwick/WidgetAnimation)（MIT）；把它整理成能照着做的生成脚本、Swift 视图和一面面撞过的墙，是朋友 Elle 的 [ios-app-where-it-breaks](https://github.com/Cheiineeey/ios-app-where-it-breaks) 第 06 章，她们 2026 年 11 月在真机上跑到了岛上四帧。我们自己那边的熊猫眨眼就是照她那一章接的。她那一章的脚本和 Swift 是 PolyForm 非商业协议，所以这个 MIT 仓库里不放那些文件，只把思路写在这里，要做请直接去她那里拿。

照着做之前先知道的几件事（都是她们撞过、我们也量到的）：

- 帧要先做成透明底的 PNG，再烤成 OpenType `SVG ` 彩色字体，`sbix`、`COLR` 在真机上都是空白。
- 整张实时活动的归档大约 **2.5 MB** 上限，字体也算在里面。我们一个 90×42 格的动作、十八帧、四帧每秒，烤出来是 1.1 MB，所以照这个做法最多放两个动作；想多放，就只把会动的那一小块烤进字体，不动的部分留给原来的像素画。
- 实时活动不认 `UIAppFonts`，字体要在扩展进程里自己用 `CTFontManagerRegisterFontsForURL` 注册。
- 真机上计时文字的字形会相对格子偏一点，Mac 上量不出来，第一版只能装上去看。
- 岛上要垫一块黑底，不然旧的一层会从新一帧的透明处透出来，看着像重影。

我们这边眨眼这一版编译过了，还没在真机上看到它动；看到了会回来补这一段。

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
<summary><b>装好第一次打开，哗啦弹出一堆旧消息。</b></summary>
<br>

现在装好以后第一次问到的消息当作旧新闻，不弹。
</details>

<details>
<summary><b>第二个 App ID。</b></summary>
<br>

小岛扩展要多占一个 App ID，免费账号每 7 天 10 个，别一口气装太多别的东西。
</details>

<details>
<summary><b>杀掉 App 小岛还在。</b></summary>
<br>

这是正常的，小岛是系统举着的，App 死了也不会立刻消失，只会按时变灰。想马上收掉就在锁屏上把它划走。
</details>

<details>
<summary><b>旁边多了别人家的小圆圈。</b></summary>
<br>

另一个 App 也在跑实时活动的时候，iOS 把两个都缩成小圆圈并排放。圆圈里能露出的只有一小块，`minimalCrop` 就是选那一块用的。你的画如果有一张脸，就露脸。
</details>

<br>

<details>
<summary><b>仓库里都有什么</b></summary>
<br>

```
App/        示例 App：Standby（静音保活）、Poller（一直问服务器）、IslandController（举小岛）、
            Notices（本地通知）、PollModels（看懂服务器的话）、IslandDemoApp（界面）
Island/     小岛扩展：灵动岛和锁屏卡片长什么样
Shared/     两边共用的：小岛的数据格式、像素画（生成的）
art/        像素画的源文件和调色板
tools/      生成像素画和 README 图片的两个小脚本
server/     示例服务器，Python 标准库，不用装任何东西
Tests/      几条检查，GitHub 编译前会自动跑
docs/       README 用的图片，都是从 art/ 画出来的
```
</details>

<br>

<sub>这些代码是从我自己一个私有的 iPhone 项目里抽出来的，去掉了那边的通话、网页和它自己的画与文案。用到的都是苹果公开的接口，没有什么魔法，只是把它们在免费签名下拼成了一套能用的，顺便把踩过的坑写下来。「想让它动起来」那一节的办法来自 Bryce Bostwick 的 WidgetAnimation 和 Elle 的 ios-app-where-it-breaks，谢谢她们。MIT 协议，随便用，随便改。</sub>
