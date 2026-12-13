"""基于 WinForms 的自主全屏遮罩截图器（uTools / 微信截图交互风格）。

特性：
1. 毫秒级冻结当前全屏画面，置顶半透明黑色遮罩，绝不调用外部系统截图；
2. 十字准星光标，鼠标左键拖拽高亮选区，实时显示选区尺寸；
3. 双击选区或按 Enter 确认裁剪（无选区双击则截取全屏），按 Esc 或右键随时退出；
4. 纯本地原生渲染，绑定 .NET Public Events 确保 100% 触发重绘与按键事件；
5. 针对高 DPI 与多显示器进行像素级校准，杜绝位移与缩放模糊。
"""

import breadcrumb  # 第 543 项：遮罩窗的失败要留痕（这块最容易「静默白屏」）
import io
import os
import tempfile
import threading
import time
from PIL import Image, ImageGrab

try:
    import clr
    clr.AddReference('System.Windows.Forms')
    clr.AddReference('System.Drawing')
    import System
    from System.Windows.Forms import (
        Form, FormBorderStyle, FormStartPosition, Cursors, Screen,
        MouseButtons, Keys, DialogResult, SystemInformation, ControlStyles, Timer
    )
    from System.Drawing import (
        Color, SolidBrush, Pen, Rectangle, Bitmap, Graphics, Point, Size, Font, FontStyle, Brushes
    )
    # 第 538 项：背景位图改成「句柄关闭即删」的文件流（见 SnipOverlayForm.__init__）
    from System.IO import FileStream, FileMode, FileAccess, FileShare, FileOptions
    HAS_WINFORMS = True
except Exception:
    HAS_WINFORMS = False

# 第 531 项：静置自动退出。以前浮层会一直挂在全屏置顶位置，用户去干别的回来发现
# 桌面被一张半透明遮罩压着，只能右键关（主线程忙的时候连右键都要等）。
# 现在 12 秒没有任何鼠标/键盘动作就自己撤，左上角常驻一行「Esc 取消」的小字。
# 第 535 项：原来是 5 秒 —— 用户框选前盯着屏幕找目标，一停就超时，浮层自己没了；
# 再按一次热键又弹一次，来回几次就成了「截图一直在弹」。12 秒足够决定框哪块，
# 真走开也不会一直挂着一层全屏遮罩。
IDLE_LIMIT = 12.0

# 第 369 项：最近一次框选的屏幕矩形 (x, y, w, h)，WinForms 屏幕坐标（= DIP）。
# 截图翻译要把译文卡片贴在选区原位，必须知道选区在哪 —— 以前只回图，位置信息随窗销毁丢了。
LAST_RECT = None


if HAS_WINFORMS:
    class SnipOverlayForm(Form):
        def __init__(self, pil_bg):
            super().__init__()
            self.pil_bg = pil_bg
            self.cropped_pil = None

            # 转换为 .NET Bitmap（通过 BMP 临时文件内存映射，耗时仅 20ms，彻底根治 MemoryStream 的 3.7 秒 COM 阻塞）
            tmp_dir = os.path.join(tempfile.gettempdir(), 'MemexSnip')
            os.makedirs(tmp_dir, exist_ok=True)
            self._tmp_bmp = os.path.join(tmp_dir, f'snip_bg_{os.getpid()}_{int(time.time()*1000)}.bmp')
            pil_bg.save(self._tmp_bmp, format='BMP')
            # 第 538 项：DeleteOnClose。以前只在 Dispose 里 os.unlink，而部署时
            # Stop-Process -Force 不会走 Dispose —— 一天就在 %TEMP%\MemexSnip 里
            # 攒下 573 个文件 / 974 MB，每张还是 24.8 MB 的 2560×1440 全屏位图。
            # 改成「句柄关闭即删」：进程正常退出、被杀、崩溃，文件都由系统回收。
            self._bmp_stream = FileStream(self._tmp_bmp, FileMode.Open, FileAccess.Read,
                                          FileShare.Read, 4096, FileOptions.DeleteOnClose)
            self.bg_bmp = Bitmap(self._bmp_stream)

            # 开启双缓冲防闪烁 + 自定义绘制
            self.SetStyle(
                ControlStyles.AllPaintingInWmPaint |
                ControlStyles.UserPaint |
                ControlStyles.OptimizedDoubleBuffer,
                True
            )
            self.UpdateStyles()

            # 窗体属性：无边框、全屏置顶、黑色底色（防白闪）、无任务栏图标、十字光标
            self.FormBorderStyle = getattr(FormBorderStyle, 'None')
            self.StartPosition = FormStartPosition.Manual
            self.BackColor = Color.Black
            vs = SystemInformation.VirtualScreen
            self.Location = Point(vs.X, vs.Y)
            self.Size = Size(vs.Width, vs.Height)
            self.TopMost = True
            self.ShowInTaskbar = False
            self.DoubleBuffered = True
            self.Cursor = Cursors.Cross

            # 校正位图 DPI，与屏幕实际渲染 DPI 保持 1:1，杜绝 GDI+ 自动缩放模糊/位移
            try:
                g_tmp = self.CreateGraphics()
                self.bg_bmp.SetResolution(g_tmp.DpiX, g_tmp.DpiY)
                g_tmp.Dispose()
            except Exception:
                pass

            self.start_p = None
            self.cur_p = None
            self.is_dragging = False
            self.has_rect = False
            self.sel_x = 0
            self.sel_y = 0
            self.sel_w = 0
            self.sel_h = 0

            # 样式笔刷
            self.mask_brush = SolidBrush(Color.FromArgb(95, 0, 0, 0))
            self.border_pen = Pen(Color.FromArgb(255, 79, 110, 247), 2)
            self.tip_brush = SolidBrush(Color.FromArgb(220, 24, 27, 33))
            self.hint_brush = SolidBrush(Color.FromArgb(190, 24, 27, 33))
            self.font = Font("Segoe UI", 9.0, FontStyle.Regular)
            self.small_font = Font("Segoe UI", 8.5, FontStyle.Regular)

            # 第 531 项：静置计时。last_active 在每次鼠标/键盘动作时刷新，
            # 计时器 250ms 走一次，够 5 秒没动静就自己关掉，免得遮罩赖在屏幕上。
            self.last_active = time.monotonic()
            self._idle_left = int(IDLE_LIMIT)
            self.timer = Timer()
            self.timer.Interval = 250
            self.timer.Tick += self._handle_tick

            # 必须绑定 .NET public events（Python.NET 中无法直接重写 C# protected virtual 方法）
            self.Paint += self._handle_paint
            self.MouseDown += self._handle_mouse_down
            self.MouseMove += self._handle_mouse_move
            self.MouseUp += self._handle_mouse_up
            self.MouseDoubleClick += self._handle_double_click
            self.KeyDown += self._handle_key_down
            self.Shown += self._handle_shown

        def _handle_shown(self, sender, e):
            try:
                self.Activate()
                self.Focus()
            except Exception:
                pass
            self.last_active = time.monotonic()
            try:
                self.timer.Start()
            except Exception:
                pass

        def _touch(self):
            self.last_active = time.monotonic()
            if self._idle_left < int(IDLE_LIMIT):
                self._idle_left = int(IDLE_LIMIT)
                self.Invalidate()

        def _handle_tick(self, sender, e):
            try:
                # 正在拖拽 = 用户在场，不计静置（手按着不放不代表人走了）
                if self.is_dragging:
                    self.last_active = time.monotonic()
                    return
                left = IDLE_LIMIT - (time.monotonic() - self.last_active)
                if left <= 0:
                    self.timer.Stop()
                    self.DialogResult = DialogResult.Cancel
                    self.Close()
                    return
                n = max(1, int(left + 0.999))
                if n != self._idle_left:
                    self._idle_left = n
                    self.Invalidate()
            except Exception:
                pass

        def _calc_rect(self):
            if not self.start_p or not self.cur_p:
                return 0, 0, 0, 0
            x = min(self.start_p.X, self.cur_p.X)
            y = min(self.start_p.Y, self.cur_p.Y)
            w = abs(self.cur_p.X - self.start_p.X)
            h = abs(self.cur_p.Y - self.start_p.Y)
            return x, y, w, h

        def _handle_paint(self, sender, e):
            try:
                g = e.Graphics
                cw = self.ClientSize.Width
                ch = self.ClientSize.Height

                # 1. 直接贴 1:1 原图（将整张底图映射到全屏客户区，自适应任何 DPI 与多显示器）
                rect_screen = Rectangle(0, 0, cw, ch)
                g.DrawImage(self.bg_bmp, rect_screen, 0, 0, self.bg_bmp.Width, self.bg_bmp.Height, System.Drawing.GraphicsUnit.Pixel)

                # 2. 几何 4 块半透明遮罩围绕选区（上、下、左、右），中间选区镂空高亮
                x, y, w, h = self._calc_rect()
                if w > 2 and h > 2:
                    cx = max(0, min(cw, x))
                    cy = max(0, min(ch, y))
                    sel_w = min(w, cw - cx)
                    sel_h = min(h, ch - cy)

                    # 上方遮罩
                    if cy > 0:
                        g.FillRectangle(self.mask_brush, 0, 0, cw, cy)
                    # 下方遮罩
                    bot_y = cy + sel_h
                    if bot_y < ch:
                        g.FillRectangle(self.mask_brush, 0, bot_y, cw, ch - bot_y)
                    # 左侧遮罩
                    if cx > 0 and sel_h > 0:
                        g.FillRectangle(self.mask_brush, 0, cy, cx, sel_h)
                    # 右侧遮罩
                    right_x = cx + sel_w
                    if right_x < cw and sel_h > 0:
                        g.FillRectangle(self.mask_brush, right_x, cy, cw - right_x, sel_h)

                    # 选区高亮矩形边框
                    sel_rect = Rectangle(cx, cy, sel_w, sel_h)
                    g.DrawRectangle(self.border_pen, sel_rect)

                    # 3. 绘制尺寸标签与操作提示（换算为物理像素真实尺寸展示）
                    sx = float(self.pil_bg.width) / float(max(1, cw))
                    sy = float(self.pil_bg.height) / float(max(1, ch))
                    phys_w = int(round(w * sx))
                    phys_h = int(round(h * sy))
                    tip = f" {phys_w} × {phys_h}   松开鼠标完成截图 · Esc / 右键取消 "
                    sz = g.MeasureString(tip, self.font)
                    tip_y = y - int(sz.Height) - 6
                    if tip_y < 5:
                        tip_y = y + 6
                    tip_x = max(5, min(x, cw - int(sz.Width) - 10))
                    g.FillRectangle(self.tip_brush, tip_x, tip_y, int(sz.Width) + 6, int(sz.Height) + 4)
                    g.DrawString(tip, self.font, Brushes.White, tip_x + 3, tip_y + 2)
                else:
                    # 未拖拽选区时全屏半透明遮罩
                    g.FillRectangle(self.mask_brush, rect_screen)

                # 4. 第 531 项：左上角常驻提示 —— 遮罩一出来就告诉用户怎么撤，
                # 以前只有拖出选区才看得到操作提示，什么都不做只能干等或右键摸索。
                #    末尾带倒计时，用户知道它会不会自己消失。
                hint = f"Esc 取消 · 右键取消 · {self._idle_left}s 无操作自动退出"
                hs = g.MeasureString(hint, self.small_font)
                g.FillRectangle(self.hint_brush, 12, 12, int(hs.Width) + 12, int(hs.Height) + 8)
                g.DrawString(hint, self.small_font, Brushes.White, 18, 16)
            except Exception:
                pass

        def _handle_mouse_down(self, sender, e):
            self._touch()
            if e.Button == MouseButtons.Right:
                self.DialogResult = DialogResult.Cancel
                self.Close()
                return
            if e.Button == MouseButtons.Left:
                self.start_p = e.Location
                self.cur_p = e.Location
                self.is_dragging = True
                self.has_rect = False
                self.Capture = True
                self.Invalidate()

        def _handle_mouse_move(self, sender, e):
            self._touch()
            if self.is_dragging:
                self.cur_p = e.Location
                self.Invalidate()

        def _handle_mouse_up(self, sender, e):
            self._touch()
            if e.Button == MouseButtons.Left and self.is_dragging:
                self.is_dragging = False
                self.Capture = False
                self.cur_p = e.Location
                x, y, w, h = self._calc_rect()
                if w > 8 and h > 8:
                    # 框选松开鼠标即刻确认截图，彻底免除二次按 Enter 或双击的麻烦！
                    self._confirm(x, y, w, h)
                else:
                    self.Invalidate()

        def _handle_double_click(self, sender, e):
            self._touch()
            if e.Button == MouseButtons.Left:
                x, y, w, h = self._calc_rect()
                if w > 8 and h > 8:
                    self._confirm(x, y, w, h)
                else:
                    # 未拖拽选区直接双击：截取全屏
                    self.cropped_pil = self.pil_bg.copy()
                    self.DialogResult = DialogResult.OK
                    self.Close()

        def _handle_key_down(self, sender, e):
            self._touch()
            if e.KeyCode == Keys.Escape:
                self.DialogResult = DialogResult.Cancel
                self.Close()
            elif e.KeyCode == Keys.Enter:
                x, y, w, h = self._calc_rect()
                if w > 8 and h > 8:
                    self._confirm(x, y, w, h)
                else:
                    # 未拖拽选区直接按 Enter：截取全屏
                    self.cropped_pil = self.pil_bg.copy()
                    self.DialogResult = DialogResult.OK
                    self.Close()

        def _confirm(self, x, y, w, h):
            global LAST_RECT
            try:
                self.timer.Stop()
            except Exception:
                pass
            try:
                cw = max(1, self.ClientSize.Width)
                ch = max(1, self.ClientSize.Height)
                sx = float(self.pil_bg.width) / float(cw)
                sy = float(self.pil_bg.height) / float(ch)

                real_x = int(round(x * sx))
                real_y = int(round(y * sy))
                real_w = int(round(w * sx))
                real_h = int(round(h * sy))

                # 边界保护
                real_x = max(0, min(self.pil_bg.width - 1, real_x))
                real_y = max(0, min(self.pil_bg.height - 1, real_y))
                real_w = max(1, min(self.pil_bg.width - real_x, real_w))
                real_h = max(1, min(self.pil_bg.height - real_y, real_h))
                self.cropped_pil = self.pil_bg.crop((real_x, real_y, real_x + real_w, real_y + real_h))
                # 记下选区在屏幕上的位置（无边框窗体，客户区原点即窗体原点）
                LAST_RECT = (int(self.Left + x), int(self.Top + y), int(w), int(h))
            except Exception:
                self.cropped_pil = None
            self.DialogResult = DialogResult.OK
            self.Close()

        def Dispose(self, disposing=True):
            try:
                if getattr(self, 'timer', None):
                    self.timer.Stop()
                    self.timer.Dispose()
            except Exception:
                pass
            try:
                if self.mask_brush: self.mask_brush.Dispose()
                if self.border_pen: self.border_pen.Dispose()
                if self.tip_brush: self.tip_brush.Dispose()
                if getattr(self, 'hint_brush', None): self.hint_brush.Dispose()
                if self.font: self.font.Dispose()
                if getattr(self, 'small_font', None): self.small_font.Dispose()
                if self.bg_bmp: self.bg_bmp.Dispose()
            except Exception:
                pass
            # 第 538 项：位图先释放，再关文件流 —— DeleteOnClose 在这个句柄关闭时
            # 就把 snip_bg_*.bmp 删掉，不必依赖下面那次 os.unlink（那条清理一次
            # 都没跑成过：文件被 GDI+ 锁着时 unlink 必然失败）。
            try:
                if getattr(self, '_bmp_stream', None) is not None:
                    self._bmp_stream.Dispose()
                    self._bmp_stream = None
            except Exception:
                pass
            try:
                if hasattr(self, '_tmp_bmp') and os.path.exists(self._tmp_bmp):
                    os.unlink(self._tmp_bmp)
            except Exception:
                pass
            try:
                super().Dispose(disposing)
            except Exception:
                pass


def cleanup_stale(bmp_age=3600.0, png_age=21600.0):
    """第 538 项：清掉历史版本留在 %TEMP%\\MemexSnip 的垃圾。

    旧版把全屏位图写成文件、只靠 Dispose 里的 unlink 删，进程被强杀就永久留着：
    实测一天攒到 **573 个文件 / 974 MB**。新版有 DeleteOnClose 兜底，但旧文件不会
    自己消失，所以启动预热时顺手扫一遍。

    只动这个目录、只删自己命名的 snip_bg_*.bmp / snip_*.png，且分两档：
    - bmp：超过 1 小时就删（它只服务于那一次截图，早就没用了）；
    - png：超过 6 小时才删（这张图可能是剪贴板 CF_HDROP 的落点，
      用户半小时内还在粘贴的话不能动）。
    """
    try:
        d = os.path.join(tempfile.gettempdir(), 'MemexSnip')
        if not os.path.isdir(d):
            return 0
        now = time.time()
        n = 0
        for name in os.listdir(d):
            if name.startswith('snip_bg_') and name.endswith('.bmp'):
                age = bmp_age
            elif name.startswith('snip_') and name.endswith('.png'):
                age = png_age
            else:
                continue
            p = os.path.join(d, name)
            try:
                if os.path.isfile(p) and (now - os.path.getmtime(p)) > age:
                    os.unlink(p)
                    n += 1
            except OSError:
                pass
        return n
    except Exception:
        return 0


def prewarm():
    """在后台线程预热 WinForms / GDI+，消除首次截图时的加载延迟。"""
    try:
        cleanup_stale()
    except Exception:
        pass
    try:
        if HAS_WINFORMS:
            _ = SystemInformation.VirtualScreen
    except Exception:
        pass


def capture_with_overlay():
    """抓取全屏并启动全屏置顶选区遮罩窗。返回裁剪后的 PIL Image（若取消则返回 None）。"""
    if not HAS_WINFORMS:
        return None

    # 1. 抓取当前全屏
    try:
        full_img = ImageGrab.grab(all_screens=True)
    except Exception as e:
        return None

    # 2. 必须在拥有 Windows STA 消息循环的线程中运行 Form.ShowDialog()
    res = {'img': None}

    try:
        import System.Threading as ST

        def worker():
            try:
                form = SnipOverlayForm(full_img)
                ret = form.ShowDialog()
                if ret == DialogResult.OK:
                    res['img'] = form.cropped_pil
                form.Dispose()
            except Exception as e:
                # 遮罩窗构造/ShowDialog 失败 = 用户按了截图键但什么都没出现，
                # 这是最容易被报成「截图坏了」却查不到的一条，必须留痕
                breadcrumb.fail('overlay_dialog', e)

        th = ST.Thread(ST.ThreadStart(worker))
        th.SetApartmentState(ST.ApartmentState.STA)
        th.Start()
        th.Join()
    except Exception:
        def worker2():
            try:
                form = SnipOverlayForm(full_img)
                ret = form.ShowDialog()
                if ret == DialogResult.OK:
                    res['img'] = form.cropped_pil
                form.Dispose()
            except Exception as e:
                breadcrumb.fail('overlay_dialog_fb', e)
        t = threading.Thread(target=worker2)
        t.start()
        t.join()

    return res['img']
