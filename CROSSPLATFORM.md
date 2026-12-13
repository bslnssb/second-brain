# Memex 跨平台（mac / linux）定案与施工计划

> 第 382 项。用户问题：「支持 mac 和 linux 难不难？别人 Electron+TS 半天就复刻了。」
> 定案时间 2026-11-21。优先级：**Windows 基线 > mac > linux**。

## 一、定案：不换框架，继续 pywebview

三条硬理由（都已量化，不是感觉）：

1. **换外壳省不了工期，只是把痛点换个地方。** 扫过一遍：38 个 Python 模块里 18 个含
   Win32 / WinForms / COM，前端有 76 处 HTTP fetch，而 pywebview 桥只有 **9 个方法**
   （`ocr_image / open_mini / open_path / pick_file / pick_folder / read_clipboard_image /
   reveal / set_dark / trigger_snip`）。也就是说壳本来就薄——真正要跨平台的是
   「托盘、热键、剪贴板、3 个 WinForms 覆盖窗、标题栏」，这几样换成 Electron/Tauri
   一样得重做一遍（还得再写一套 TS 的 Win32 等价物）。
2. **Electron 直接毁掉体积属性。** 现装 242 MB（exe 11.8 + `_internal` 230）；
   Electron 打包后 420–470 MB，Tauri 210–220 MB。用户对体积零容忍。
3. **Windows 上已经踩平的坑要重来。** DWM caption 带、WebView2 冷激活吞首击、
   `WM_NCCALCSIZE` 顶边归零——这些在 pywebview 里已经变成可用状态；换框架等于清零。

Tauri 留作后手（真到了要「一个二进制 + 系统 webview」那天再说）。

## 二、真正的阻塞（不是代码）

| 阻塞 | 影响 | 现状（2026-11-21 已核实） |
|---|---|---|
| PyInstaller 不能跨平台编译 | Windows 上永远出不了 mac/linux 包 | ✅ 已解决：仓库是 **public**，GitHub Actions 公开仓库**不限时长**；仓库里本来就有 `privacy.yml` 在跑，说明 Actions 是通的 |
| mac 不公证会被 Gatekeeper 拦 | 用户双击提示「无法验证开发者」 | ⚠️ **没有 Apple Developer 账号**（$99/年）→ 走「不公证 + ad-hoc 签名 + 首次打开说明」，见下 |
| 用户只有 Windows 机器 | 三平台都得靠 CI 出包 | ✅ 同一套 CI 方案 |

### 没有 Apple Developer 时，mac 版怎么发（定案）

1. **不公证**，但在 CI 里做 **ad-hoc 签名**：`codesign --force --deep --sign - Memex.app`
   （没有证书也能签，作用是让二进制有稳定的代码签名页，避免每次都提示「已损坏」）。
2. 分发 `.dmg`（`hdiutil create`）。
3. 首次打开两条路，写进 README / 官网下载页：
   - 图形：Finder 里 **右键 → 打开**（不是双击）；或「系统设置 → 隐私与安全性」点「仍要打开」。
   - 命令行：`xattr -dr com.apple.quarantine /Applications/Memex.app`。
4. **什么时候才值得买 $99**：等「有非技术用户量 > 20 人」或者「开始收商业授权费」时。
   之前靠文档 + 一条命令就够，别为 0 个 mac 用户先交年费。
5. 反过来说，**没有公证就是没有自动更新签名校验**：mac 版更新只能走「下载新 dmg 手动覆盖」，
   别指望静默升级（Windows 那边第 377 项的验签逻辑不能照搬）。


## 三、平台层约定（`plat/`，第 382 项已开工）

```
plat/
  __init__.py    对外只暴露 data_dir / install_dir / open_path / reveal / platform_name
  paths.py       platform_name()、data_dir()、install_dir()
  shell.py       open_argv / reveal_argv（纯函数，可单测）+ open_path / reveal（真跑）
```

三条铁律：
1. **只收「本机特有动作」，不碰业务**：不读 DB、不 import brain、不碰 web。
2. **Windows 行为一个字节不许变**——现在装机版就是基线，新增分支只能是 mac/linux。
3. 每条命令都要能单测「在哪个平台派发哪条命令」（所以 `_argv` 是纯函数）。

目录语义已经先分开了（这是 mac 移植的第一道坎）：

| | Windows（现状，不动） | mac | linux |
|---|---|---|---|
| 程序目录 | `%LOCALAPPDATA%\Memex\App` | `.app/Contents/MacOS` | 解包目录 |
| 数据目录 | 同上（装哪存哪） | `~/Library/Application Support/Memex` | `$XDG_DATA_HOME/memex` |

mac 上必须分开：往 `.app` 里写 `brain.db` 会破坏签名，Gatekeeper 会当篡改。

## 四、施工分期

| 期 | 范围 | 风险 | 验收 |
|---|---|---|---|
| **P1（本项已完成）** | `plat/` 骨架；`open_path` / `reveal` / 打开数据目录 三处接线；17 条契约测试 | 低（Windows 走原路径） | 全量单测 + 装机版 `/api/open_dir` 真实返回 |
| **P2** | 路径收口：`app_dir()` 全量换成 `plat.paths`；`brain.db` / `settings.json` / `webview-profile` / `error_reports` 改走 `data_dir()` | 低（Windows 两值相同） | Windows 装机版零 diff（文件位置不变） |
| **P3** | 单实例 + 全局热键：Win32 mutex / `RegisterHotKey` → mac `flock` + `pynput`/CGEventTap | 中（热键在 mac 需辅助功能授权） | Windows 行为不变 + mac 单测（无 mac 机时可只测派发） |
| **P4** | 剪贴板：`clipboard_mgr.py`（736 行、26 处 Win32）→ 先只做「读剪贴板图片」这一条（截图 OCR 依赖它） | 中 | 截图 OCR 链路在 Windows 不回归 |
| **P5** | 窗口层：`snip_overlay` / `snip_card` / `floating_ball` / `quick_switch`（4 个 WinForms 窗）改 pywebview 透明 HTML 窗；tray 走 mac `NSStatusItem`（PyObjC） | **高**（这是最贵的一块） | Windows 两版并存对照截图 |
| **P6a（已完成）** | CI 探测器 `.github/workflows/macos.yml`：`macos-15`(arm64) / `macos-15-intel`(x86_64) / `ubuntu` 三台跑 `tests.test_plat_382`（硬门禁）+ 全量单测 + import 冒烟，结论打成公开可读的 annotation | 无（report-only，不拦 push） | ✅ 已跑通，见下方基线数字 |

### 已测出的基线（2026-11-21，run #4 `a8d8204`）

| 平台 | 平台层契约 17 条 | 全量单测 | import 冒烟 |
|---|---|---|---|
| Windows（基线） | 17/17 | **1132 全绿** | 17/17 |
| macos-15 (arm64) | 17/17 | 收集到 **685**，53 条失败/错误 | 15/17 |
| macos-15-intel | 17/17 | 685，53 条 | 15/17 |
| ubuntu | 17/17 | 685，54 条 | 15/17 |

三条结论决定了后面怎么排：

1. `plat/` 层成立 —— 派发逻辑已经平台无关，以后每搬一块都按这个规格补契约测试。
2. **mac 与 linux 的失败集几乎相同**（53 vs 54），可以合成一类「非 Windows」推进，不必分两条线。
3. **最大的缺口不是 53 条失败，而是 1132 → 685**：约 447 条测试在 import 阶段就拉 Win32
   （`ctypes.windll`、WinForms），loader 记成 `_FailedTest`，等于非 Windows 上「看不见」。
   所以 P3~P5 的第一件事不是修断言，而是**把模块级 Win32 依赖推迟到函数内**（能 import 才谈得上测）。
4. 只有 `hotkey`、`app_window` 两个模块目前 import 就炸；`tray` / `clipboard_mgr` / `snip_*` /
   `floating_ball` / `quick_switch` 都能 import（Win32 调用是懒加载的）—— 这比原先估计的轻。

| **P6b（MVP 已完成，2026-12-12 复测）** | `app_mac.py` 薄壳 + `second-brain-app-macos.spec`（BUNDLE → `.app`）+ ad-hoc 签名 + dmg；第一版只出 Apple Silicon | 中（第一次盲写 spec，靠 CI 日志迭代；无 mac 实机） | ✅ run `48835321489` 全绿：arm64 dmg、frozen `.app` 后端、`/web/`、API、真实文件索引/搜索冒烟均通过；全量 1470 条 report-only，37F/17E/16S；窗口/托盘/热键/截图待真机验收 |
| **P6c** | linux 只发 `tar.gz` / AppImage，**不承诺**（用户优先级最后） | 低 | 能起来就够 |

> P6b 的边界（2026-12-12 复测）：公开仓分支 `mac-port-p6b`，最终 commit `2f5f57d`；CI `macos-build`
> run `48835321489` 全绿，已从「只看页面」扩到 API + 真实写文件 → 建索引 → 搜索，输出
> `macOS frozen search smoke OK: ['mac_smoke_needle.txt']`。本轮修了公开仓缺 OCR 路由、mac 上
> `safe_scope_list()` 只认 Windows 盘符两个真实问题。产物 `Memex-macOS-arm64.dmg`
> 161,212,477 B / SHA-256 `F3C9CA2B…545D`，位于 `构建产物/macOS/run48835321489/`。
> CI 仍不能证明 pywebview 主窗、Gatekeeper 双击、菜单栏、Dock、Retina/多屏、睡眠唤醒；
> 这些必须真实 Mac 或云 Mac 验收，不能把 CI 绿当成真机全过。Intel 版因 onnxruntime mac x64 停在
> 1.19.2、需退 NumPy 1.x，暂未出，等 arm64 真机验收后再补。

P5 是唯一的「真的贵」：3 个 WinForms 窗口（`tray.py` 295 行 85 处 Win32、
`snip_overlay+snip_card` 1536 行 37 处、`floating_ball` 789 行 8 处、
`quick_switch` 565 行 10 处；`app_window.py` 6015 行 139 处但大多可保留）。
折中方案：这几个覆盖窗改成 pywebview 的透明 HTML 窗后，**Windows 也跟着用同一套**，
这样只维护一份；代价是覆盖窗的重绘/穿透要重新调。

## 五、判定标准（什么算「mac 版可交付」）

1. 核心链路在 mac 上跑通：索引 → 搜索 → 详情 → PDF/OCR → 打开/定位。
2. 托盘、热键、截图 OCR 三个「常驻能力」至少各有一个可用实现（可降级但不能崩）。
3. `py -3.12 -m unittest discover -s tests` 在 mac 上全绿（当前 1132 条，其中 Win32 相关
   断言必须改成「按平台跳过」而不是删掉）。
4. 安装包能装、能升级、能卸载，Gatekeeper 不拦。
5. 体积不回退：mac 版 dmg 目标 ≤ 260 MB（现在 Windows 242 MB，mac 少了 WinForms 相关
   但多了 PyObjC，估计持平）。
## 六、OCR 加速（第 553 项）的跨平台定案

> 2026-12-11。用户把「显卡 OCR 做不做、怎么做」的决定权交给开发侧，要求同时考虑
> 产品用途、用户视角、开发者维护成本，以及后续 Linux / macOS 移植。结论不是「每个平台都上一套 GPU」，
> 而是：**Windows 保留可选加速；macOS 走系统自带能力；Linux 先 CPU，等移植稳定再按需加包。**

### 6.1 产品判断：加速是「批量扫描件」的可选档，不是主路径

Memex 的 OCR 主用途是给扫描 PDF / 图片补正文，供搜索命中；大多数用户每天只碰几页到几十页。
本机 P0 实测（20 页 A4、150DPI、中文密集正文）：

| 方案 | 20 页平均 | 20 页最慢 | 相对 CPU | 额外下载 / 装完 | 常驻内存 |
|---|---:|---:|---:|---:|---:|
| CPU ONNX（默认，永远保留） | 2.261s | 2.481s | 1.0x | 0 / 0 | 148MB |
| DirectML 固定宽度 + 预热 | 0.387s | 0.524s | **5.8x** | 23.8MB / 66.5MB | 647MB |
| OpenVINO GPU 固定宽度 + 预热 | 0.213s | 0.575s | **10.6x** | 97MB / 249.7MB | 641MB |

换算成用户能感知的时间：5 页 CPU 约 11s、GPU 约 2s，省 9s，不值得让用户找运行时；
100 页 CPU 约 226s、GPU 约 39s，省 3 分钟，才值得。所以：

- **不把运行时塞进安装包**，不因为多数人不用而让所有人多背 67MB；
- **不默认开启**，用户导入运行时后才启用；
- **永远保留 CPU 兜底**，驱动不支持、worker 崩溃、超时都立即回 CPU；
- 设置页只做「可选高级项」，不做首次启动弹窗、不打扰普通用户。

### 6.2 平台矩阵（当前与后续）

| 平台 | 现在 | 后续 | 理由 |
|---|---|---|---|
| **Windows** | DirectML 1.23 可选包，已实现并装机验证 | 保持；不追加 CUDA/TensorRT 包 | DirectML 走 DX12，N/A/I 的独显/核显同一套包；CUDA 要用户装 CUDA/cuDNN、包体 200MB+，N 卡用户也未必愿意；TensorRT 更重。P0 在 B580 上 5.8x，已够用 |
| **macOS** | 不提供 GPU 包；OCR 走现有 CPU（移植后可用） | 优先 **CoreML EP**：官方 onnxruntime macOS wheel 自带 CoreML，不需要额外运行时包；用同一套 RapidOCR 模型 + 固定 48x320 宽度；失败回 CPU | Apple Vision 零依赖、中文可用，但第三方中文基准里 PP-OCRv6 small 的中文准确率高于 Vision（0.965 vs 0.912，搜索场景准确率优先）；CoreML 保留同一模型，避免换引擎导致搜索结果差异。Vision 可作为截图 OCR / 无模型时的降级方案，不作为文档索引主引擎 |
| **Linux** | 不提供 GPU 包；OCR 走现有 CPU | Linux 版稳定后，再按 provider 分可选包：NVIDIA → CUDA；Intel → OpenVINO；AMD → 不跟 ROCm（ONNX Runtime 已标 deprecated） | Linux 的驱动/发行版碎片化最大；在 Linux 版本身还没交付前做 GPU 包，维护成本大于收益。先保证 CPU 全绿，再按真实用户需求开口 |

### 6.3 代码契约（这次已经落的跨平台地基）

1. **运行时/配置不写 `.app`**：`ocr_accel.app_dir()` 在 frozen 的 mac/linux 上走
   `plat.paths.pick_data_dir()`（mac `~/Library/Application Support/Memex`，Linux XDG）；
   Windows 仍保持「装哪存哪」，装机版路径不变。
2. **manifest 带平台锁**：新增可选 `os` / `arch` 字段；包声明了就必须匹配，旧包没有字段时
   仍按 Windows/dml 兼容。`install_zip()` 先过 `_provider_supported()`，manifest 不能自说自话。
3. **provider 不写死在 worker 入口**：`ocr_worker.py --provider dml|coreml`；
   `WorkerClient.start()` 从 manifest 读 provider 再传给 worker。当前只允许 dml，
   mac 的 coreml 分支已留好参数位，等移植时在 `_provider_supported()` 显式开口。
4. **非 Windows 不再 import 就炸**：`os.add_dll_directory()` 只在 Windows 调；
   Linux/macOS 改用 `LD_LIBRARY_PATH` / `DYLD_LIBRARY_PATH` 兜底。
5. **显卡探测分平台**：Windows 继续 PowerShell CIM；macOS 用 `system_profiler -json`；
   Linux 用 `lspci -mm`；取不到就返回空，不影响 OCR。
6. **测速字体分平台**：Windows msyh、macOS PingFang/Hiragino、Linux Noto CJK/DejaVu，
   找不到用 PIL 默认字体，避免 `self_test()` 在非 Windows 直接失败。

### 6.4 还没做、也刻意不现在做

- macOS 的 CoreML worker 实跑与签名/打包（等 P6b mac spec；没有 mac 实机，不能假装验证过）。
- Linux 的 CUDA / OpenVINO 包（等 Linux 版交付后按需求做；现在做等于给不存在的用户维护驱动矩阵）。
- 运行时包自动下载 / 自动更新（当前只支持本地导入；未来上 CDN 前必须加 SHA-256 清单和签名校验，
  否则等于让应用加载任意 DLL/so）。
- N 卡 / A 卡实机倍率（只有 B580 实测；DirectML 是通用 DX12 路径，未验证的卡必须允许回 CPU，
  不能写死「N 卡一定 5.8x」）。

### 6.5 未来验收线（做 mac/linux 加速时）

1. 该平台 CPU OCR 先全绿，GPU 只是可选分支，不能成为启动依赖。
2. 安装包体积不因 GPU 增加；运行时仍单独下载，默认不装。
3. provider 的 manifest、平台/架构校验、失败回 CPU 三条单测齐全。
4. 至少一台真实机器跑「导入 → 预热 → 测速 → 真实 OCR → 关闭 → 删除」全链路；
   CI 只能证明 import/参数，不替代真机。
5. macOS 若走 CoreML：不破坏 `.app` 签名（运行时/配置在 `data_dir()`），
   dmg 体积不因 CoreML 明显上涨（官方 wheel 已带 EP，不额外打包）。
