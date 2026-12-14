# -*- coding: utf-8 -*-
"""界面多语言完整性（第 176 项）：别再有「英文占位」和「少一个 {n}」。

踩过的坑：新面板的键只加进了中文和英文，西/葡/印地的值直接抄英文占位。
键集合是齐的，preflight 的键对齐查不出来；用户切成印地语看到整页英文，
反馈「为什么只有英语和中文」。所以这里按**值**盯，而不是按键。
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / 'web/src/lib/i18n.ts'

Q = r"""('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")"""
# 西语里这几个词本来就和英文同形，允许相同
# 第 278 项：品牌名/字段名本来就不翻译（MyMemory、DeepSeek、DeepL、API Key、APP ID…）
SAME_OK = {'kind_audio', 'care_title',
           'sub_pdf', 'sub_word', 'sub_excel', 'sub_ppt', 'sub_md',
           'te_mymemory', 'te_youdao', 'te_baidu', 'te_iciba', 'te_deepseek', 'te_deepl',
           'te_deepseek_hint', 'te_field_api_key', 'te_field_appid',
           'ai_client_doubao',
           'ai_client_deepseek', 'ai_client_kimi', 'ai_client_workbuddy',
           # 第 435 项文件类型表：格式名（PDF/Word/Excel/HTML/WPS…）与 OCR 本来就不翻译
           'ft_ocr', 'ft_t_md', 'ft_t_pdf', 'ft_t_word', 'ft_t_ppt',
           'ft_t_excel', 'ft_t_html', 'ft_t_wps', 'ft_t_audio',
           # 设置页行高示例故意统一用英文，展示国际化；不是漏翻
           'row_h_sample_name', 'row_h_sample_snip'}


def dicts():
    s = I18N.read_text(encoding='utf-8')
    out = {}
    for n in ('ZH', 'EN', 'ES', 'PT', 'HI'):
        m = re.search(r'const %s\s*:\s*Dict\s*=\s*\{(.*?)\n\}' % n, s, re.S)
        d = {}
        if m:
            for mm in re.finditer(r"^  ([A-Za-z0-9_]+)\s*:\s*((?:%s\s*\n?\s*)+)" % Q,
                                  m.group(1), re.M):
                d[mm.group(1)] = ''.join(p[1:-1] for p in re.findall(Q, mm.group(2)))
        out[n] = d
    return out


class TestI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.D = dicts()

    def test_file_parsed(self):
        # 解析器失效会静默返回空字典，让后面几条全部「通过」—— 这条是自保
        # 610 = 第 275 项「最近记录显示几条」之后；第 277 项又加「深度体检」2 键
        # 616 → 652：第 278 项聚合翻译引擎名/自带密钥卡/翻译弹窗共 +36 键
        # 652 → 657：第 279 项 BYOK 补 Google 云翻译 / OpenAI 兼容，共 +5 键
        # 657 → 687：第 281 项剪贴板面板 / 标题栏副标题 / 截图预览 / 设置页语言下拉共 +30 键
        # 687 → 697：第 281 项（B）体检卡「全库校验」那一行 + 按钮，共 +10 键
        # 697 → 698：第 281 项（三次）错误上报失败时给普通用户的「已存本机，稍后重试」
        # 698 → 700：第 294 项「网络位置需 Pro」提示 + 拒绝文案，共 +2 键
        # 700 → 709：第 294 项（B）网络位置独立区块（标题/计数/空态/标签/占位/
        #              按钮/怎么拿到地址/格式提醒），共 +9 键
        # 717 → 724：第 294 项（G/H）范围书签 6 键 + 识别整本说明 1 键
# 724 → 737：第 295 项聚合翻译 —— 腾讯引擎名/说明 2 键 + 跳过原因与代理状态 10 键 + 徽标 1 键
# 738：第 295 项补一句代理说明（trans_proxy_tip）
# 753：第 296 项高级五块说明 5 键 + 卸载卡 10 键
        # 709 → 713：第 294 项（E）保存后「立即按新范围更新」4 个键
        #              （按钮/更新中/完成/起不来）
        # 800：第 299 项代理 27 键 + 第 300 项快捷键一览 4 键 + 第 307 项 blank_jump 2 键
        # + 第 308 项索引横幅 6 键，共 800 键 ×5 语言
        # 801：第 319 项「定位失败」与「浏览器里没有定位」分开，+1 键（ctx_reveal_fail）
        # 802：第 320 项「索引在忙」提示（db_busy），+1 键
        # 803：第 322 项「ext: 与侧栏类型没有交集」提示（ext_no_match），+1 键
        # 811：第 324 项左栏类型子分类 + 文件夹分组，共 +7 键（folders / sub_* 6 个）
        # 815：第 325 项预览展开 / 收起 / 上下页，共 +4 键
        # 824：第 327 项左栏设置页（nav_sidebar + sb_group/tip + 三块标题与说明），共 +9 键
        # 827：338 的计数开关 +2 键、341 的代理直连提示 +1 键
        # 第 346 项：+2 引导页空库提示 + 3 朗读 + 2 自带密钥折叠 = 834
        # 837：第 356 项帮助弹窗「命令（第一个词）」分区 +3 键（help_cmd / cd1 说明 / cd5 小字）
        # 839：第 358 项帮助并进设置 —— 删 help_kb（快捷键并到热键页），
        #      +help_intro / help_kb_hint / sc_more_go 三键
        # 846：第 362 项壁纸「画面位置/放大/生效范围」+8 键（ap_wall_*）
        # 849：第 364 项壁纸块可收放 +3 键（expand / collapse / empty_hint）
        # 859：第 366 项整理索引库 +10 键（maint_compact* / compact_banner / e_compact_busy）
        # 863：第 369 项截图翻译三入口 +4 键（snip_trans_btn / snip_menu_pure / snip_menu_trans / snip_menu_hint）
        # 878：第 380 项关于页「开源组件」+15 键（oss_* 清单 / 列头 / 模型指纹 / 目录 / 复制）
        # 881：第 386 项详情栏「默认展开」+3 键（dtl_expand / _label / _tip）
        # 882：第 401 项多表 xlsx 表头「命中行」+1 键（dtl_sheet_hit_row）
        # 894：第 404 项标签栏性能监控 +12 键（perf_*）
        # 899：第 411 项结果行高设置 +5 键（row_h / tip / compact / standard / loose）
        # 919：第 413 项预览失败三态 + 诊断编号 + 清空缓存，共 +20 键
        # 920：再补「文件已被移动/删除」一种可读原因
        # 930：第 414 项预览诊断列表 + 并发上限，共 +10 键
        # 933：第 415 项行高设置旁实时示例，共 +3 键
        # 935：第 416 项 Office 导出失败 / 引擎忙两种可读原因，共 +2 键
        # 937：第 418 项补 OFFICE_CONVERT / FILE_BUSY 两种可读原因，共 +2 键
        # 952：第 422 项自带密钥「获取密钥 / 官方教程 / 测试连接」，共 +15 键
        # 969：第 432 项 AI 接入（MCP/REST + 令牌管理），共 +17 键
        # 970：配置串里没有密钥时的占位提示也走界面语言，+1 键
        # 972：补豆包客户端模板 + 密钥行「复制密钥」按钮，+2 键
        # 975：补 DeepSeek Harness / Kimi Code / WorkBuddy 模板，+3 键
        # 989：AI 接入设置页内置「使用教程」，+14 键
        # 994：测试连接显示工具数/耗时/协议版本，+5 键
        # 995：补「测试连接只验证本地 MCP」说明，+1 键
        # 996：测试结果标出所用密钥名，+1 键
        # 1036：最近调用 5 + 复制安装 4 + 审批/写入/验证 14 + 客户端指南 11
        # 1060：第 434 项「AI 集成」照 Gety 改成应用卡片墙 —— 12 个应用说明 +
        #       提示词牌（标题/复制/说明/模板/豆包补充/curl 补充）+ 手动配置/密钥/关闭，共 +24
        # 1086：第 435 项「文件类型」表 —— 15 个类型名 + 表头/数量/正文/OCR/
        #       全选/全部取消/不支持/已保存/说明，共 +26
        # 1085：同一项收尾 —— 撤掉「点文件夹」开关（blank_jump 2 键），
        #       维护工具加「更多维护」1 键
        # 1098：第 445 项「一键连接」—— 查看/已连接/没检测到/连接成功/失败/
        #       无密钥/提示词弹窗标题/说明/复制/应用未安装，共 +9
        # 1103：第 446 项补 Claude Desktop / Codex 两张卡说明（+2），
        #       另把三个语言的示意文件名本地化（键数不变）
        # 1108：第 447 项局域网访问卡片，+5
        # 1109：补回被覆盖掉的 Claude Code 卡片说明
        # 1110：第 448 项 ZCode 卡片说明
        # 1128：第 452 项使用场景补 17 个 sce_* 文案
        # 1135：第 454 项自定义唤出键 7 个文案（选项/录制提示/缺修饰键/冲突/非法/已生效）
        # 1140：第 456 项动作快捷键精简为只保留屏幕截图（每语言移除 2 键）
        # 1144：第 458 项双击 Alt 唤出详细搜索 4 个文案（标题/说明/选项/一览）
        # 1145：第 458 项两处唤出键重复时的专用提示（hotkey_same）
        # 1186：第 459 项任意来源 / 自定义连接器 41 个文案（数据来源开关/浏览器/
        #       NAS/自定义连接器表单/外部来源分组）
        # 1190：第 460 项 Claude Desktop 免登录自检 4 个文案
        # 1219：第 460 项 Claude Desktop 免登录自检 4 个文案
        # 1221：第 480 项混合结果「文件名 / 正文」两个来源标签
        # 1285：第 474 项补齐 AI 数据来源官方连接器 17 键 + 文档预览/命中 28 键
        #       + AI 审计 3 键 + 更新检查失败 1 键（实为 64 键）
        # 1299：语义标签、体检标题/动作、版面预览、帮助键名、截图提示后缀 14 键
        # 1312：关于页赞助档位话术 13 键
        # 1330：第 481 项数据来源独立页 +1
        # 1341：第 487 项本地语义检索卡片 +9、语义命中标签 +1（+10），
        #       外加「不上传」说明 +1
        # 1342：第 489 项本地语义检索迁到「文件搜索 → 搜索设置」+1（section_search）
        # 1350：第 492 项文件诊断工具 8 键
        # 1351：文件诊断设置卡说明 +1
        # 1406：第 493 项 Listary 命令页 14 条命令 + 分组/提示/错误/完成文案 55 键
        # 1425：第 494 项匿名使用统计开关 + 状态 + 预览 19 键
        # 1567：macOS v0.9.96 —— 索引范围提示 / Quick Look / 完全磁盘访问 /
        #       登录启动 / 关闭双击热键；旧检查值 1425 已落后于实际词条，
        #       本次五语言各新增 11 键后统一到 1567。
        # 1569：macOS v0.9.97 —— 聚合翻译新增免密钥 Bing/Edge 引擎
        #       （te_edge / te_edge_note 两个键）。
        self.assertEqual(1569, len(self.D['ZH']))
        for n in ('EN', 'ES', 'PT', 'HI'):
            self.assertEqual(len(self.D['ZH']), len(self.D[n]), n)

    def test_key_sets_match(self):
        zh = set(self.D['ZH'])
        for n in ('EN', 'ES', 'PT', 'HI'):
            self.assertEqual(set(), set(self.D[n]) ^ zh, n)

    def test_no_english_placeholder(self):
        en = self.D['EN']
        left = []
        for n in ('ES', 'PT', 'HI'):
            for k, v in self.D[n].items():
                if en.get(k) and v == en[k] and k not in SAME_OK:
                    left.append('%s.%s' % (n, k))
        self.assertEqual([], left, '这些键还是英文占位（未翻译）：%s' % left[:10])

    def test_placeholders_match_english(self):
        en = self.D['EN']
        for n in ('ES', 'PT', 'HI'):
            for k, v in self.D[n].items():
                self.assertEqual(sorted(re.findall(r'\{\w+\}', en.get(k, ''))),
                                 sorted(re.findall(r'\{\w+\}', v)), '%s.%s' % (n, k))

    def test_india_uses_devanagari(self):
        """印地语至少得是梵文天城体，不能是拉丁字母 —— 防止整块被英文覆盖。"""
        dev = sum(1 for v in self.D['HI'].values() if re.search(r'[\u0900-\u097F]', v))
        self.assertGreater(dev, 380, '印地语里只有 %d 条含天城体' % dev)


if __name__ == '__main__':
    unittest.main()
