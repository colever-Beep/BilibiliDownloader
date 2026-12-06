# BilibiliDownloader 宣传片脚本（Remotion 版 · Windows 11 风格）

## 一、风格定位：Windows 11 宣传片

参考 Windows 11 官方宣传片（"A new era" / "Designed for you"）的视觉语言：不靠快切和强刺激，靠**空间感、材质感和从容的节奏**建立高级感。

| 特征 | 本片做法 |
|---|---|
| **Mica / Aurora 背景** | 深灰蓝底上，粉紫双色光斑像极光一样缓慢流动、呼吸，全程不静止 |
| **玻璃卡片** | 半透明圆角面板（`rgba(255,255,255,0.06)` + 模糊 + 细描边 + 柔和投影）承载内容 |
| **镜头语言** | 用整体容器的缩放/平移模拟推、拉、横移；卡片分层视差，制造纵深 |
| **spring 动效** | 统一 `spring({damping: 20, stiffness: 120})`，有重量感、轻微回弹，杜绝线性生硬 |
| **大字体与留白** | 标题 80–96px、字重 400/500，大量呼吸空间，文案精练 |
| **正向叙事** | 不出现红色警示、碎裂、抖动；把"痛点"改写成"可能性" |
| **转场** | `TransitionSeries` + `springTiming`，柔和交叉淡入 + 轻微缩放，不硬切 |

**节奏原则**：每幕开头留 8–12 帧"呼吸"（仅背景光斑流动），主体动效再缓缓进入；幕间切换落在 BGM 强拍上。

---

## 二、概述

| 项目 | 设定 |
|---|---|
| 主题 | BilibiliDownloader —— 开源、跨平台、现代化的 B 站内容下载工具 |
| 时长 | 65 秒（12 幕） |
| 画幅 | 1920×1080（16:9）+ 兼容 1080×1920（9:16 竖屏版） |
| 帧率 | 30 fps（Remotion `fps: 30`） |
| 配音 | 默认无旁白，字幕 + 音乐驱动；旁白文案附后，可选 |
| 发布场景 | GitHub README 置顶、B 站投稿、社交媒体转发 |

**信息层级**：亮相 → 可能性 → 能下什么 → 下得多好 → 直播 → 好用 → 开源可信 → 支持作者。

---

## 三、视觉规范

**配色**（品牌粉为主，辅以 Win11 风格的柔和紫蓝）
- 主色 `#f07090`（软件默认强调色）
- 辅光 `#b28cff`（柔紫）、`#5aa9ff`（柔蓝）
- 深底 `#161823` / 面板 `#1e2130`（Mica 质感）
- 浅底 `#f7f7fb`（主题对比幕）
- 文字：深底 `#f5f5f8` / 浅底 `#1a1a2e`

**玻璃卡片通用样式**（Remotion 内联样式）
```
background: rgba(255,255,255,0.06)
backdrop-filter: blur(20px)
border: 1px solid rgba(255,255,255,0.10)
border-radius: 20px
box-shadow: 0 12px 40px rgba(0,0,0,0.25)
```

**字体**
- 英文/数字：Inter（`@remotion/google-fonts`），字重 400/500
- 中文：Noto Sans SC，字重 400/500
- 标题 80–96px / 正文 36–44px / 标签 24–28px

**素材**（均来自仓库，无需新生成）
- `docs/assets/banner.png`、`ui/assets/brand/icon.png`
- `ui/assets/mascot/mascot_success.png` 等四表情
- `ui/assets/brand/reward_qrcode.png`（片尾可选）

---

## 四、分镜表

### 幕 1 · 开始（0:00–0:06｜180 帧）

- **画面**：深灰蓝 Mica 底，粉紫光斑如极光缓慢流动呼吸。小电视图标从光晕中缓缓浮现，带轻微 3D 倾斜（rotateY -12°→0°）。镜头缓缓推近。
- **字幕**：大标题「让收藏，更有安全感」逐词柔和淡入；下方小字「BilibiliDownloader」。
- **动效**：光斑 `blur(80px)` + `opacity` 呼吸循环；图标 `spring` 缩放 + 3D 旋转；文字 `opacity + translateY 20→0` 逐词延迟 8 帧。
- **音效**：空气感 pad 渐入 + 一声轻盈玻璃碰撞音。

### 幕 2 · 认识它（0:06–0:12｜180 帧）

- **画面**：镜头拉远，露出完整 banner——以圆角玻璃卡片悬浮于 Mica 背景，带柔和投影与轻微视差。标题与副标题在卡片下方。三个胶囊徽章（`v2.3.0` / `GPL-3.0` / `4 Languages`）如浮标依次浮现。
- **动效**：banner `scale 0.94→1 + opacity 0→1`（spring damping 20）；徽章 stagger 6 帧，`translateY 12→0`。
- **音效**：柔和三音上行。

### 幕 3 · 重新想象（0:12–0:18｜180 帧）

- **画面**：三张半透明玻璃卡片以轻微 3D 角度错落悬浮，各带柔和图标与一句话：「收藏，不再失效」「画质，随心选择」「直播，完整留存」。镜头缓慢横移扫过，焦点依次落在每张卡片上，其余轻微降透明度。
- **注意**：不用警示色、不用碎裂——Win11 风格是"呈现可能性"，不是"制造焦虑"。
- **动效**：卡片依次 `spring` 浮现；焦点切换用 `opacity 0.5→1` + 轻微 `blur` 渐变。
- **音效**：柔和 whoosh + 三次轻点。

### 幕 4 · 一网打尽（0:18–0:25｜210 帧）

- **画面**：中心图标周围，9 个玻璃质感标签呈环形悬浮：视频 / 番剧 / 直播 / 音频 / 歌单 / 收藏夹 / UP 主空间 / 合集 / 课程。镜头轻微仰角，标签分层视差，极细半透明粉线从中心生长连接。
- **字幕**：「一网打尽，你想留住的每一种内容」。
- **动效**：标签沿半径 `spring` 依次弹出；连线 `stroke-dashoffset` 平滑生长；整体极缓慢旋转 ±3°。
- **音效**：连续柔和 pop（间隔 6 帧）。

### 幕 5 · 一次搞定（0:25–0:31｜180 帧）

- **画面**：一张模拟软件界面的玻璃卡片以轻微 3D 透视悬浮。链接逐条流入输入框，右侧视频列表如瀑布逐行展开；分页选择框「第 2 / 8 页」柔和浮现，页码平滑滚动。
- **字幕**：「批量解析 · 分页浏览」。
- **动效**：typewriter → 列表 `translateY 16→0 + opacity` stagger → 页码 `interpolate` 平滑滚动。
- **音效**：轻柔键盘音 + 卡片滑动。

### 幕 6 · 尽在掌握（0:31–0:37｜180 帧）

- **画面**：三张玻璃卡片以扇形轻微展开（rotateY -8° / 0° / 8°）依次翻入：画质（8K/4K/1080p…）、封装与编码（mp4/mkv · H.264/H.265）、附加内容（弹幕/字幕/封面/元数据）。每项勾选时绘制柔和粉色对勾。
- **字幕**：「8K 画质 · 弹幕字幕 · 一切尽在掌握」。
- **动效**：`rotateY 90→0` spring 翻转 + 对勾 SVG path 绘制。
- **音效**：柔和 tick 连击。

### 幕 7 · 不错过每一秒（0:37–0:43｜180 帧）

- **画面**：深色直播玻璃卡片，柔粉 LIVE 圆点缓慢脉冲；「原画 / 4K / 杜比」胶囊标签；右侧「断流自动重连」徽章 + 分段文件 01/02/03.mp4 如纸片轻轻落下堆叠；底部进度条平滑推进。
- **字幕**：「直播录制，断流自动重连」。
- **动效**：`opacity 1→0.4→1` 脉冲（2s 循环）+ 文件 stagger spring 下落 + 进度条宽度插值。
- **音效**：柔和录制提示 + 节奏垫底。

### 幕 8 · 赏心悦目（0:43–0:49｜180 帧）

- **画面**：左右两片玻璃窗口卡片，左深色、右浅色，悬浮于 Mica 背景。镜头缓慢横移，中间强调色滑杆从品牌粉滑到柔蓝再回粉，两侧窗口强调色同步变化；侧边栏平滑展开/折叠（48 ↔ 220）。
- **字幕**：「Fluent 设计 · 明暗主题 · 强调色随心换」。
- **动效**：主题 `crossfade` + 轻微 `scale`；滑杆 `translateX` 平滑；侧边栏 `width` spring。
- **音效**：柔和 whoosh。

### 幕 9 · 无处不在（0:49–0:54｜150 帧）

- **画面**：Windows / macOS / Linux 三个玻璃图标卡片以轻微 3D 角度依次浮现；下方四种语言「简体中文 / 繁體中文 / English / 日本語」柔和轮播高亮。
- **字幕**：「三大平台 · 四种语言」。
- **动效**：stagger spring + `opacity` 轮播。
- **音效**：三音上行。

### 幕 10 · 开源，值得信赖（0:54–0:58｜120 帧）

- **画面**：GitHub 星标图标从灰变粉、柔和弹跳；右侧更新卡片平滑滑入，状态柔和切换：「发现新版本」→「下载中…」→「已是最新版本」。
- **字幕**：「GPL-3.0 开源 · 内置自动更新」。
- **动效**：`scale` spring 弹跳 + 卡片 `slide + fade`。
- **音效**：轻盈成功音。

### 幕 11 · 一份心意（0:58–1:02｜120 帧）

- **画面**：看板娘 `mascot_success.png` 从右侧柔和滑入，带轻微上下呼吸浮动；左侧文案「如果它帮到了你，欢迎请作者喝杯咖啡」；赞赏码以小尺寸玻璃卡片淡入。
- **字幕**：「自愿赠与 · 不对应任何功能 · 不赞助也不影响使用」。
- **动效**：`spring slide-in` + 浮动 ±6px（3s 循环）+ 二维码 `fade`。
- **音效**：温暖和弦。

### 幕 12 · 尾声（1:02–1:05｜90 帧）

- **画面**：回到开场光斑背景，图标居中，仓库地址 `github.com/colever-Beep/BilibiliDownloader` 打字机出现；下方「Star · 欢迎 Issue / PR」。整体缓慢淡出，光斑继续呼吸。
- **动效**：typewriter + `opacity` 渐隐。
- **音效**：收尾长音渐弱。

---

## 五、音乐与音效

- **BGM**：舒缓的电子氛围 / lo-fi，90–110 BPM，无人声，带空气感 pad，避免强鼓点。65 秒循环点对齐幕 1 与幕 12。选无版权曲（Pixabay / YouTube Audio Library）放 `public/audio/bgm.mp3`，用 `<Audio>` 引入并加淡入淡出。
- **音效**：统一柔和 UI 音（glass tap / soft pop / whoosh / chime），放 `public/sfx/`；暂缺素材时先只用 BGM + 节奏卡点。
- **卡点**：幕切换落在 BGM 强拍；每幕开头 8–12 帧呼吸留白。

---

## 六、旁白文案（可选，默认不用）

> 让收藏，更有安全感。
> BilibiliDownloader，开源免费的 B 站内容下载工具。
> 视频、番剧、直播、音频、歌单、收藏夹、UP 主空间——你想留住的，一网打尽。
> 8K 画质、弹幕字幕、封面元数据，批量解析、分页浏览，一切尽在掌握。
> 直播录制支持原画与杜比，断流自动重连，不错过每一秒。
> Fluent 现代界面，明暗主题、强调色随心换；三大平台，四种语言。
> GPL-3.0 开源，内置自动更新。
> 如果它帮到了你，欢迎自愿请作者喝杯咖啡。

---

## 七、Remotion 实现映射

- 单个 `Composition`：1950 帧（65s × 30fps），12 幕用 `<Sequence from durationInFrames>` 切分，幕间用 `TransitionSeries` + `springTiming`。
- 组件拆分：`StartScene` / `RevealScene` / `ImagineScene` / `TypesScene` / `BatchScene` / `OptionsScene` / `LiveScene` / `ThemeScene` / `PlatformScene` / `OpenSourceScene` / `MascotScene` / `OutroScene`。
- 共用基础组件：`AuroraBackground`（光斑循环）、`GlassCard`（玻璃质感）、`SpringText`（逐词淡入）、`CameraRig`（推拉平移 + 视差）。
- 动效工具：`interpolate` + `spring`；`staticFile()` 引入素材；`@remotion/google-fonts` 加载字体。
- 数据驱动：12 幕文案抽到 `src/data/script.ts`，多语言宣传片用 `--props` 传不同语言包复用同一模板。
- 竖屏适配：`calculateMetadata` 按 `ratio` 输出 1080×1920，布局用百分比/弹性，避免硬编码坐标。

---

## 八、交付规格（v2 · Windows 10 风格 + 鼠标演示）

> 当前成片为 v2。旧版（Aurora 玻璃风 + README banner）已弃用。
> 完整分镜脚本见项目根 `video-spec.md`。

- 主产物：`docs/assets/promo-16x9.mp4`（1920×1080，30fps，H.264 + AAC，**65.05 秒 / 6.7MB**）
- 封面：`docs/assets/promo-cover.png`（界面初现幕静帧）
- **视觉**：品牌粉 `#f07090` 纯色底 + 超大白字 + 笔记本样机 + 高仿可交互软件界面；鼠标逐步演示批量解析 / 画质勾选 / 下载进度 / 直播录制 / 明暗主题；**无 README banner**
- **实现文件**：`promo-video/src/win10.tsx`（纯色大字组件）、`promo-video/src/MockUI.tsx`（高仿界面 + 鼠标光标）、`promo-video/src/scenes.tsx`（11 幕）、`promo-video/src/Promo.tsx`（合成）
- 工程：`promo-video/`（`npm start` 预览、`npm run render` 重渲染）
- BGM：`promo-video/public/audio/bgm.wav` —— 由 `promo-video/scripts/make_bgm.py` 程序化生成（85 BPM，Am9–Fmaj9–Cmaj7–Gadd9 循环，pad + 琶音 + 极简低频 + 空气感混响，首尾淡入淡出），无版权风险
- 渲染环境：因国内网络下载 Chrome Headless Shell 缓慢，`remotion.config.ts` 指定系统 Edge 作为浏览器；并发设为 2（并发 4 时 Edge 会在 784 帧附近崩溃）；`--codec=h264`
- 参考视频：`promo-video/refs/`（BV16ptbzME1Q Win10 宣传片、BV1yUHP6rEjU 排座位软件宣传片），仅作风格参考
- 可选：`out/promo-9x16.mp4`（1080×1920）
