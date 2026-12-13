# Island/Animation — 这几个文件是 Elle 的

`Blink.swift`、`FrameAnimation.swift`、`FrameAnimation1.swift`、`FrameFonts.swift`、`LastCharacter.swift`
这五个文件原样来自 Elle（Cheiineeey）的仓库 **ios-app-where-it-breaks**，第 06 章「让角色真的动起来」的 `Swift/` 目录：

- 仓库：https://github.com/Cheiineeey/ios-app-where-it-breaks
- 这一章：https://github.com/Cheiineeey/ios-app-where-it-breaks/tree/main/06-animated-character
- 取自 commit `87ef0c044213172bf98d4903ed3845dc82904d0b`
- 协议：**PolyForm Noncommercial 1.0.0**（文件头的 SPDX 行保留着），一个字都没改。

同样来自她那一章、原样未改的还有 `tools/anim/framefont.py`（生成字体的脚本，`tools/anim/bake.py` 用了它的几个函数）。

她仓库要求保留的声明，原样照抄：

```
Required Notice: Copyright (c) 2026 Cheiineeey and contributors.
Required Notice: Commercial use requires a separate written license from Cheiineeey. Contact https://github.com/Cheiineeey.
```

`Fonts/Blink-Regular.otf`（一秒亮一秒灭的遮罩字体）和 `tools/anim/CatFont0-Regular.ttf`（我们烤字体用的模板）来自
Bryce Bostwick 的 WidgetAnimation（https://github.com/brycebostwick/WidgetAnimation，MIT，`Fonts/LICENSE-WidgetAnimation`）。
`Blink-Regular.otf` 是她那一章里改过名字表的版本，字形和连字没动。
`Fonts/` 里其余的 `Panda*`、`Fx*` 字体是我们用 `tools/anim/bake.py` 从 `art/` 里的图烤出来的；字体里来自模板的部分仍按 MIT。

她那一章还讲了很多这里没写的：十一堵真机上撞过的墙、怎么取证、手表上为什么要静帧、`exclusive` 叠层的取舍。要改动画的接法，先去读原文。
