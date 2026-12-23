# 历史 Bug → 属性测试映射

主台账：`mac版/文档/BUGS.md`（M-001 ~ M-042）。本目录的属性测试用
[Hypothesis](https://hypothesis.readthedocs.io/) 的 `@given` + `@settings`
随机生成输入，验证“修复后必须永远成立的不变量”，而不是只跑一个固定样例。

- `tests/test_property_core.py`（18 条）：桌面端核心历史修复（搜索语法、FTS/LIKE、文本清洗、RTF/CSV、URL 白名单、调色板、dev 门禁、版本比较）。
- `tests/test_property_mac.py`（37 条）：macOS 专项修复（首启扫描、QuietServer、热键仲裁、菜单、快搜窗几何、剪贴板、抽取重排、翻译/TTS 等）。
- 依赖：`tests/requirements-test.txt`（`hypothesis>=6.100`）；CI `macos.yml` 已加硬门禁步骤。
- 本地运行：
  `python -m pip install -r tests/requirements-test.txt`
  `python -m unittest tests.test_property_core tests.test_property_mac -v`

## macOS 台账逐条映射

| Bug | 属性测试 / 现有覆盖 | 不变量与边界说明 |
|---|---|---|
| M-001 `.app/Contents` 首启误扫 | `test_quick_names_never_descends_into_app_bundles` | 任意 .app 数量/大小写/层级，`os.walk` 永不进入 `.app/` 内部；`.app` 本身和普通文件保留 |
| M-002 `socket.getfqdn` 35s | `test_bind_never_resolves_fqdn` | `socket.getfqdn` 被替换成抛 `AssertionError` 仍能绑定任意 host:0，`server_name == host` |
| M-003 无 dev API | 代码契约：`dev_enabled` 属性测试 + `tests/test_plat_382` | `MEMEX_DEV.strip() == '1'` 才开；HTTP 端到端由既有矩阵脚本/手工验证覆盖 |
| M-004 状态栏图标不可见 | 既有 E2E/dev API 探针（`/api/dev/ui_state.status_item`） | 属 AppKit 真机可见性，无法用纯逻辑属性模拟；记录在矩阵测试 |
| M-005 双击 Ctrl/Alt 不唤出 | `test_double_tap_fires_iff_gaps_and_no_intervening_key`、`test_modifier_state_machine_is_total`、`test_fire_respects_cooldown` | 任意按住时长/间隔/按键计数，仅当释放间隔≤DOUBLE_GAP、总间隔≤2*DOUBLE_GAP 且中间无其他键才触发；冷却期内不触发；任意事件序列不抛异常 |
| M-006 聚合翻译无结果 | `test_auto_target_always_differs_from_supported_source`、`test_normalize_engines_is_unique_subset_and_nonempty`、`test_mask_secret_never_leaks_middle` | 纯逻辑覆盖目标语言/引擎归一化/密钥遮罩；真实引擎网络请求由线上手动验证 |
| M-007 WKWebView 滚轮/缩放 | 既有前端 E2E（dev eval `scrollTop`/`zoom`） | 原生事件桥，属真机交互，无纯逻辑属性 |
| M-008 设置外观主题配色 | 未改（open，待用户指明） | 非代码 bug；保留既有截图对比流程 |
| M-009 图标/GIF 不显示 | 既有资产爬虫 `tmp/asset_scan.py`（200 检查） | 依赖打包产物资源与 HTTP 服务，不纳入纯逻辑属性测试 |
| M-010 实时索引非实时 | `test_watch_skip_macos_filters_noise` | 纯逻辑覆盖 watch 过滤规则；FSEvents 3 秒内可查由 VM 真机验证 |
| M-011 双实例 8765 冲突 | 既有 E2E/部署规范（源码 8877、隧道 18765） | 环境端口约定，无纯函数 |
| M-012 Dock 图标空白 | 既有打包产物复核（icon.icns / Info.plist） | 打包资源检查 |
| M-013 TCC 每次重弹 | open（自签名证书夜间不做） | 未修复，不写属性 |
| M-014 Quick Look 预览 | 既有 `qlmanage` API 真机测试 | 依赖 macOS 系统进程 |
| M-015 原生菜单项缺失/错位 | `test_menu_tree_localizes_known_actions_idempotently` | 已知 action 必本地化、未知项原样、递归子菜单、第二次调用 0 改动；AppKit 菜单项创建本身由真机覆盖 |
| M-016 无桌面 ui_state 挂死 | 间接：`test_serve_mode_is_static_headless_contract` + 既有契约测试 | `_dev_state` 的 `gui=false` 提前返回属控制流约定；真机锁屏场景由 VM 验证 |
| M-017 mac 无快搜窗 | 既有真机/矩阵 E2E（`/mini` + QuickApi） | 窗口创建与原生桥，非纯逻辑 |
| M-018 正文队列进度报空闲 | `test_body_progress_and_status_state_promotion` | 任意 pending/done 组合下 total/pct/active 正确；空闲状态在 body active 时提升 busy/body；PROG busy 不被覆盖 |
| M-019 双击 Ctrl 用久失效 | `test_modifier_state_machine_is_total` + 现状源码检查（`_poll_loop` 有 try/except） | 任意事件序列不抛异常；轮询线程 try/except 由静态/真机覆盖 |
| M-020 双实例一起弹 | `test_hotkey_arbitration_priority_and_permutation_invariance` | 任意 peer 组合下全局只有一个 owner |
| M-021 快搜窗下方空白 | `test_quick_ns_rect_keeps_window_inside_visible_frame` | 窗口尺寸不被抬高，任意屏幕/位置夹在可见区内；页面求和高度由前端 E2E 覆盖 |
| M-022 `/mini` 500 `_Null & int` | `test_system_ui_lang_never_raises_on_weird_langid`、`test_system_ui_lang_windows_mapping_is_total`、`test_system_ui_lang_mac_locale_branch` | 任意非整数/None/对象返回值不抛异常并回退 `en`；Windows LANGID 与 mac locale 分支全覆盖 |
| M-023 快搜窗重开保留上次词 | 既有前端 E2E（`__onShow`） | JS 事件桥，非纯逻辑 |
| M-024 mac AI 接入判没装/`%APPDATA%` | `test_mac_ai_client_paths_have_no_windows_placeholders` | darwin 实际路径断言；非 darwin 静态断言源码存在 `Library/Application Support/Claude` 且无 `%APPDATA%` |
| M-025 mac TTS 缺 pythoncom | `test_mac_voice_selection_never_picks_junk` | 任意音色列表/语言下绝不选 junk 音色、只选列表内非 junk；无可用返回空串；`say` 子进程由真机覆盖 |
| M-026 mac 截图无权限静默取消 | 既有 `snip_ocr` 单测/真机 | 需 macOS TCC 权限状态 |
| M-027 快搜窗管理员链接死链 | 既有 `quick_eval` / 契约测试 | 页面 DOM 输出，属前端模板检查 |
| M-028 mac 无剪贴板历史 | `test_mac_pasteboard_skip_only_sensitive_types`、`test_clipboard_image_preview_is_localized_and_keeps_size`、`test_clipboard_text_detail_count`、`test_clipboard_dedupe_and_prune_keep_pinned` | 仅敏感类型跳过；图片/文本格式随语言本地化；重复不新增行；prune 保留置顶；NSPasteboard 轮询本身由真机覆盖 |
| M-029 Ctrl+A 全选 | 既有前端 E2E / 源码检查 | 键盘事件属浏览器层 |
| M-030 启动脚本 shell 误占热键 | `test_hotkey_arbitration_priority_and_permutation_invariance`、`test_lstart_mismatch_kills_reused_pid` | 身份仲裁不再依赖命令行；lstart 不一致判 stale |
| M-031 快搜窗拖不动 | `test_quick_ns_rect_keeps_window_inside_visible_frame` + 既有 `QuickApi.drag_*` 契约 | 坐标夹取不变量；原生拖拽事件由真机验证 |
| M-032 Spotlight 覆盖差异 | 非 bug/调研 | 不写属性测试 |
| M-033 热键身份仲裁 + CI 身份 | `test_hotkey_arbitration_priority_and_permutation_invariance`、`test_lstart_mismatch_kills_reused_pid`、`test_privacy_manifest_and_versions_are_consistent` + 既有 `tests/test_mac_extract.py` | peer 顺序无关、app 优先 dev、同 kind 最早启动胜、lstart 复用 PID 不参与、owner 不为自己；CI 脚本身份规则由静态契约与真实产物验证 |
| M-034 mac 设置无命令页/系统动作 | `test_mac_sys_cmd_never_returns_windows_commands`、`test_mac_hosts_command_quotes_path`、`test_mac_shell_open_only_allows_cmd` | 任意 kind 不生成 Windows 命令；hosts 路径经 `shlex.quote` 传入 `__term_script__`；shell_open 仅认 cmd；前端页面显示由真机覆盖 |
| M-035 mac 顶栏无快搜按钮 | 既有代码/矩阵检查（`open_mini` 复用 `show_quick`） | UI 入口复制，属冒烟/E2E |
| M-036 mac 无悬浮球/翻译面板 | 既有 `mac_ball` 契约 + `_img_alpha_ratio` 属性测试 | 透明像素 alpha 比例计算任意像素网格精确（四舍五入 3 位）；Cocoa 窗口点击命中由真机验证 |
| M-037 旧格式抽取失败 | `test_text_extraction_clean_and_case_insensitive_extension`、`test_rtf_uppercase_extension_goes_through_in_process_rtf_parser`、`test_serve_mode_is_static_headless_contract` | 任意 txt/md 内容（含控制字符/中文/空行）大小写后缀都能抽取；`.RTF` 走内置 RTF 解析而非 OLE_EXTS；`--serve` 走 `headless=True` |
| M-038 大写目录被 lower 成范围外 | 既有 `tests/test_mac_extract.py` 静态 + 核心路径单测 | 修复在 `index()` 的 normcase 处理，已有 `test_mac_extract` 断言未再 `.lower()` 比较 |
| M-039 旧库失败记录不重试 | `test_retry_stale_mac_failures_only_once_and_exact_reasons` | 仅删两类旧 reason、写 kv 标记、重复调用 0 且不再删新增记录；非 darwin 返回 0 |
| M-040 CI frozen 冒烟 busy / `--serve` 误触 TCC | `test_serve_mode_is_static_headless_contract`、`test_delayed_tcc_rescan_gates` | `_start_backend` 默认 `headless=False` 且只有 `if not headless:` 才安排 TCC；marker/无权限/小库/大库四分支正确 |
| M-041 privacy 46 问题 | `test_privacy_manifest_and_versions_are_consistent` | brain/setup/version.json 三处版本一致且 `tools/check_public.py` 本地 PASS；新增 `tests/requirements-test.txt` 在 `sync tests/` 清单覆盖内 |
| M-042 `_decode_text` 误砍短 GBK / 截断 UTF-8（本次属性测试新发现） | `tests/test_property_core.py` 的文本解码相关断言 + 新增边界样例 | 严格先 UTF-8 解码，仅在 `unexpected end of data` 且 `e.start > 0` 时回退截尾；短 GBK `字` 与行尾 GBK 不再被砍 |

## 桌面端核心历史修复（`test_property_core.py`）

台账里的 M-001 ~ M-042 偏 macOS；Windows 桌面端历史上还修过一整类搜索/安全/配置问题，统一用属性测试固化：

| 领域 | 属性测试 | 覆盖的历史回归类型 |
|---|---|---|
| 搜索语法 `parse_qsyn` | `test_ext_syntax_spellings_equivalent`、`test_size_syntax_spellings_equivalent`、`test_unknown_prefix_stays_keyword`、`test_quoted_folder_keeps_spaces` | 全/半角冒号、大小写、空白、`ext/type`、`*.pdf`、`size>N`/`size:N`；`sizechart`/`dmg`/`c语言` 不被误吞；带空格引号目录 |
| 大小过滤 | `test_size_filter_uses_z_field_for_all_sizes` | `_sz_of` 优先 `s` 再 `z`；未知大小不误拦 |
| FTS5/LIKE | `test_fts_query_never_breaks_sqlite`、`test_fts_query_hits_document_containing_all_tokens`、`test_like_escape_matches_literally`、`test_ext_clause_normalizes_every_value` | 任意特殊字符不触发 FTS5 语法错；token 全含必命中；`%`/`_`/`\` 当字面量；扩展名列表规范化 |
| 文本处理 | `test_clean_text_is_idempotent_and_storable`、`test_rtf_unicode_escape_roundtrip`、`test_csv_rows_and_gbk_utf8_both_survive`、`test_cjk_grams_are_adjacent_unique_bigrams_no_cross_boundary` | 清洗幂等且可 UTF-8 编码、无 NUL/控制字符；RTF `\uN?` 往返；CSV UTF-8/GBK 行列保留；CJK 二元组不跨段 |
| 版本比较 | `test_version_tuple_is_numeric_total_order` | 数值全序，`0.10.2 > 0.9.99` |
| 安全白名单 | `test_safe_asset_url_requires_https_and_allowlisted_host`、`test_open_url_allowlist_is_boundary_exact` | 仅 https + 白名单主机（scheme 大小写不敏感）；`OFFICIAL_REPO` 精确及 `/` 子路径，拒绝 `-evil`/其他域 |
| 配置清理 | `test_palette_vars_canonicalize_or_reject` | 合法 6 键三元组归一化；越界/缺键整包拒绝 |
| dev 门禁 | `test_dev_enabled_requires_exact_one` | 仅 `MEMEX_DEV.strip() == '1'` |

## 未转化为属性测试的边界

纯 AppKit/Cocoa 可见性、系统 TCC/Quick Look/屏幕录制授权、WKWebView 滚轮与 JS 事件桥、真实网络翻译引擎、打包资源图标等，依赖真机或外部服务，不能诚实地写成确定性纯逻辑属性；这些仍由 `mac版/文档/BUGS.md` 的 VM 矩阵/E2E 记录与 `tests/test_mac_extract.py`、`tests/test_plat_382.py`、`tests/test_mac_m001_m002.py`、`tests/test_mac_hotkey_arb.py` 的既有无头测试覆盖。