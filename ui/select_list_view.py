"""可复用的「勾选选择」列表组件（参照 bili23 的 CheckListView / EntryListItem 风格）。

供「视频选择对话框」(SelectDialog / PaginatedSelectDialog) 与「分集选择对话框」
(EpisodeSelectDialog) 共用，统一视觉与交互：

- 每行：圆角封面（异步加载，无图显示占位图）+ 勾选框 + 标题 + 副信息
  （UP主 · 时长 · 播放 · 点赞 · 收藏）+ 类型徽标。
- 没有封面 / 统计字段时（如分集）自动进入紧凑模式：仅显示 # / 标题 / 时长。
- 整行悬停高亮（bili23 的 _drawBackground）。
- 点击整行即切换勾选（bili23 CheckListView 行为），勾选态由调用方持有的
  `checked_keys` 集合驱动，因此跨翻页 / 过滤天然保持一致。
- 原生虚拟化（QListView + QAbstractListModel），几千条也不卡。

使用方只需：构造 `SelectListView(checked_keys, parent)`，连接 `rowClicked` 信号，
调用 `set_items(...)`；勾选态读取 `checked_keys` 集合即可，列表只负责绘制与交互。
"""
import threading
import queue as pyq
from io import BytesIO

import requests
from PIL import Image

from PySide6.QtCore import (
    Qt, QAbstractListModel, QModelIndex, QSize, QRect, QByteArray, Signal, QEvent,
)
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QPen, QFontMetrics, QPainterPath
from PySide6.QtWidgets import (
    QListView, QAbstractItemView, QStyledItemDelegate, QStyleOptionViewItem,
    QToolTip,
)

from utils.helpers import (
    optimize_thumbnail_url, format_duration, format_count, open_in_browser,
)
from utils.i18n import tr
from utils.touch_scroll import enable_touch_scroll
from ui.theme import palette, is_dark, get_accent
from ui.list_icons import (
    draw_check, draw_placeholder, category_badge_color,
)
from ui.list_layout import manager, is_compact
from ui.icons import icon_pixmap
from qfluentwidgets import FluentIcon


def _key_of(item):
    if not item:
        return None
    return item.get("url") or item.get("bvid") or id(item)


def _derive_url(item):
    """从 item 字段推导「在浏览器中打开」的目标链接（通用兜底，供所有列表复用）。

    优先用显式 ``url``；否则按 bvid / mid / season_id / epid / aid 拼装 B 站对应页面。
    返回 None 表示该行不显示打开按钮。宿主也可通过 ``set_open_url_fn`` 显式覆盖。
    """
    if not item:
        return None
    url = item.get("url")
    if url:
        return url
    if item.get("bvid"):
        return f"https://www.bilibili.com/video/{item['bvid']}"
    if item.get("mid"):
        return f"https://space.bilibili.com/{item['mid']}"
    if item.get("season_id"):
        return f"https://www.bilibili.com/bangumi/play/ss{item['season_id']}"
    if item.get("epid"):
        return f"https://www.bilibili.com/bangumi/play/ep{item['epid']}"
    if item.get("aid"):
        return f"https://www.bilibili.com/video/av{item['aid']}"
    return None


class SelectListModel(QAbstractListModel):
    def __init__(self, checked_keys):
        super().__init__()
        self._items = []
        self._checked_keys = checked_keys  # 调用方持有的 set，作为唯一勾选真值源

    def set_items(self, items):
        self.beginResetModel()
        self._items = list(items)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role):
        if not index.isValid():
            return None
        if role == Qt.UserRole:
            return self._items[index.row()]
        return None

    def item_at(self, row):
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def is_checked(self, index):
        it = self.item_at(index.row())
        key = _key_of(it)
        return key in self._checked_keys


class SelectItemDelegate(QStyledItemDelegate):
    ROW_H = 70

    def __init__(self, view):
        super().__init__()
        self._view = view
        self._hover_row = -1
        self._icon_hover_row = -1   # 当前鼠标悬停在「在浏览器中打开」图标上的行
        self._press_on_icon = -1    # 在图标上按下、等待释放的行的行号（-1 表示无）
        self._press_global = None   # 鼠标/触摸按下时的全局坐标（用于区分点击与滑动）
        self._link_cache = {}       # 链接图标按颜色缓存的 QPixmap

    # ------------------------------------------------------------------ #
    # 交互
    # ------------------------------------------------------------------ #
    def editorEvent(self, event, model, option, index):
        etype = event.type()
        # ---- 鼠标移动：处理悬停高亮 + 图标悬停 ----
        if etype == QEvent.Type.MouseMove:
            row = index.row()
            if self._hover_row != row:
                prev = self._hover_row
                self._hover_row = row
                self._view.viewport().update(self._view.visualRect(index))
                if prev != -1:
                    prev_index = self._view.model().index(prev, 0)
                    self._view.viewport().update(self._view.visualRect(prev_index))
            # 图标悬停检测（仅当该项有可打开的链接时）
            icon_hover = bool(
                self._url_for(index.data(Qt.UserRole))
                and self._icon_rect(option.rect).contains(event.pos())
            )
            if icon_hover != (self._icon_hover_row == row):
                self._icon_hover_row = row if icon_hover else -1
                self._view.viewport().update(self._view.visualRect(index))
            return False
        # ---- 鼠标离开：清除悬停态 ----
        if etype == QEvent.Type.Leave:
            prev = self._hover_row
            self._hover_row = -1
            self._icon_hover_row = -1
            if prev != -1:
                prev_index = self._view.model().index(prev, 0)
                self._view.viewport().update(self._view.visualRect(prev_index))
            return False
        # ---- 鼠标按下：命中图标区域则吞掉，避免触发整行勾选 ----
        if etype == QEvent.Type.MouseButtonPress and \
                event.button() == Qt.MouseButton.LeftButton:
            item = index.data(Qt.UserRole)
            if self._url_for(item) and \
                    self._icon_rect(option.rect).contains(event.pos()):
                self._press_on_icon = index.row()
                return True
            # 记录按下位置：用于区分「点击勾选」与「触屏滑动列表」
            self._press_global = event.globalPos()
            return False
        # ---- 鼠标释放：图标上释放→打开浏览器；否则整行切换勾选 ----
        if etype == QEvent.Type.MouseButtonRelease and \
                event.button() == Qt.MouseButton.LeftButton:
            if getattr(self, "_press_on_icon", -1) == index.row():
                self._press_on_icon = -1
                url = self._url_for(index.data(Qt.UserRole))
                if url:
                    open_in_browser(url)
                return True
            # 触屏滚动保护：按下到释放位移过大（视为滑动列表而非点击），不切换整行勾选
            pg = getattr(self, "_press_global", None)
            self._press_global = None
            if pg is not None and (event.globalPos() - pg).manhattanLength() > 12:
                return True
            self._view.rowClicked.emit(index)
            return True
        return False

    # ------------------------------------------------------------------ #
    # 「在浏览器中打开」链接图标（行尾）
    # ------------------------------------------------------------------ #
    def _icon_rect(self, rect):
        """行尾链接图标的命中 / 绘制区域（viewport 坐标，paint 与事件共用）。"""
        size = 18
        return QRect(rect.right() - size - 8,
                     rect.center().y() - size // 2, size, size)

    def _url_for(self, item):
        """返回该项的可打开链接，无则返回 None（不绘制图标 / 不响应点击）。

        未显式设置回调时按 item 字段自动推导（见 ``_derive_url``），
        因此各列表（收藏夹 / 历史 / UP主 / 稍后再看 / 排行榜 / 追番 / 分集 / 搜索）
        只要有 url/bvid/mid/season_id/epid/aid 即自动带「在浏览器中打开」按钮。
        """
        fn = self._view._open_url_fn
        try:
            url = fn(item) if fn is not None else _derive_url(item)
        except Exception:
            return None
        return url if url else None

    def _link_pixmap(self, color):
        key = color.name()
        pm = self._link_cache.get(key)
        if pm is None:
            pm = icon_pixmap(FluentIcon.LINK, 16, color)
            self._link_cache[key] = pm
        return pm

    def _paint_open_icon(self, painter, rect, row, sub_color):
        ir = self._icon_rect(rect)
        if row != -1 and self._icon_hover_row == row:
            painter.save()
            painter.setPen(Qt.NoPen)
            c = 255 if is_dark() else 0
            painter.setBrush(QColor(c, c, c, 45 if is_dark() else 30))
            painter.drawRoundedRect(ir.adjusted(-3, -3, 3, 3), 5, 5)
            painter.restore()
        color = QColor(get_accent()) if (
            self._hover_row == row or self._icon_hover_row == row
        ) else sub_color
        # 用固定逻辑尺寸（16）构造目标矩形绘制：QIcon.pixmap 在 HiDPI 屏会返回带
        # devicePixelRatio 的高分辨率 pixmap（pm.width() 为物理像素而非逻辑像素），
        # 若用 pm.width() 做居中会把图标推出命中区导致错位；drawPixmap(目标矩形, pm)
        # 会按目标矩形自适应缩放，居中且清晰，不受 DPR 影响。
        LOGICAL = 16
        tx = ir.x() + (ir.width() - LOGICAL) // 2
        ty = ir.y() + (ir.height() - LOGICAL) // 2
        painter.drawPixmap(QRect(tx, ty, LOGICAL, LOGICAL), self._link_pixmap(color))

    def helpEvent(self, event, view, option, index):
        """鼠标悬停在链接图标上时显示「在浏览器中打开」提示。"""
        if self._url_for(index.data(Qt.UserRole)) and \
                self._icon_rect(option.rect).contains(event.pos()):
            QToolTip.showText(view.mapToGlobal(event.pos()),
                              tr("在浏览器中打开"), view)
            return True
        return super().helpEvent(event, view, option, index)

    # ------------------------------------------------------------------ #
    # 绘制
    # ------------------------------------------------------------------ #
    def paint(self, painter, option, index):
        item = index.data(Qt.UserRole)
        if item is None:
            return
        rect = option.rect
        pal = palette()
        config = manager.get_config()
        alternate_rows = (
            config.get("select_alternate_row_colors", True)
            if config is not None else True
        )
        bg = QColor(
            pal["panel2"]
            if alternate_rows and index.row() % 2
            else pal["panel"]
        )
        painter.fillRect(rect, bg)

        if self._hover_row == index.row():
            painter.save()
            painter.setPen(Qt.NoPen)
            c = 255 if is_dark() else 0
            painter.setBrush(QColor(c, c, c, 18 if is_dark() else 12))
            painter.drawRoundedRect(rect.adjusted(4, 2, -4, -2), 5, 5)
            painter.restore()

        checked = self._view.model().is_checked(index)
        fg = QColor(pal["fg"])
        sub = QColor(pal["sub"])
        accent = QColor(get_accent())

        # 行尾「在浏览器中打开」图标：该项可推导出链接即显示
        # （url/bvid/mid/season_id/epid/aid 自动推导，或显式回调；_url_for 已处理 None 回调兜底）
        show_icon = bool(self._url_for(item))

        x = rect.x() + 10
        # 勾选框
        cb = QRect(x, rect.center().y() - 11, 22, 22)
        draw_check(painter, cb, checked, accent, QColor(pal["sub"]))
        x += 30

        # ---- 精简布局：仅展示 标题 + UP + 时长（隐藏封面 / 徽标 / 统计）----
        if is_compact():
            self._paint_compact(painter, item, rect, x, fg, sub, index.row())
            return

        has_thumb = bool(item.get("thumbnail"))
        if has_thumb:
            is_user = item.get("type") == "user"
            cover_size = 56
            cover_width = cover_size if is_user else 100
            cover = QRect(x, rect.y() + (rect.height() - cover_size) // 2,
                          cover_width, cover_size)
            pm = self._view.thumbnail_for(item)
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            if is_user:
                path = QPainterPath()
                path.addEllipse(cover)
                painter.setClipPath(path)
            else:
                painter.setClipPath(QPainterPath_rrect(cover, 6))
            if pm is not None:
                painter.drawPixmap(cover, pm)
            else:
                draw_placeholder(painter, cover, sub)
            painter.restore()
            painter.save()
            painter.setPen(QPen(QColor(pal["border"]), 1))
            painter.setBrush(Qt.NoBrush)
            if is_user:
                painter.drawEllipse(cover)
            else:
                painter.drawRoundedRect(cover, 6, 6)
            painter.restore()
            x = cover.right() + 12
        else:
            # 紧凑模式：显示序号 #
            painter.setPen(sub)
            painter.setFont(QFont("Microsoft YaHei UI", 12))
            painter.drawText(QRect(x, rect.y(), 26, rect.height()),
                             Qt.AlignCenter, str(index.row() + 1))
            x += 30

        # 文本块（行尾若有「在浏览器中打开」图标，则右侧预留空间避免文字与图标重叠）
        tx = x
        if show_icon:
            tw = self._icon_rect(rect).left() - 10 - tx
        else:
            tw = rect.right() - tx - 14
        title = item.get("title", tr("未知"))
        # 类型徽标
        badge, badge_color = category_badge_color(item.get("category", ""))
        painter.setFont(QFont("Microsoft YaHei UI", 13, QFont.Bold))
        if badge:
            bw = painter.fontMetrics().horizontalAdvance(badge) + 12
            painter.save()
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(badge_color))
            painter.drawRoundedRect(tx + 2, rect.y() + 10, bw, 18, 4, 4)
            painter.setPen(QColor("#ffffff"))
            painter.setFont(QFont("Microsoft YaHei UI", 9, QFont.Bold))
            painter.drawText(tx + 8, rect.y() + 23, badge)
            painter.restore()
            title_x = tx + 2 + bw + 6
        else:
            title_x = tx + 2
        painter.setPen(fg)
        painter.setFont(QFont("Microsoft YaHei UI", 13, QFont.Bold))
        # 标题右侧预留「在浏览器中打开」图标空间，避免长标题与之重叠
        title_max_right = (self._icon_rect(rect).left() - 6) if show_icon else (rect.right() - 6)
        title_w = max(0, title_max_right - title_x)
        painter.drawText(QRect(title_x, rect.y() + 8, title_w, 22),
                         Qt.AlignLeft | Qt.AlignTop,
                         QFontMetrics(painter.font()).elidedText(
                             title, Qt.ElideRight, title_w))

        # 副信息：UP主 · 时长 · 播放 · 点赞 · 收藏
        parts = []
        up = item.get("uploader", "")
        if up:
            parts.append(up)
        dur = item.get("duration", 0)
        if dur:
            parts.append(format_duration(dur))
        vc = item.get("view_count", 0)
        if vc:
            parts.append(f"{tr('播放')} {format_count(vc)}")
        lc = item.get("like_count", 0)
        if lc:
            parts.append(f"{tr('点赞')} {format_count(lc)}")
        fc = item.get("favorite_count", 0)
        if fc:
            parts.append(f"{tr('收藏')} {format_count(fc)}")
        if parts:
            painter.setPen(sub)
            painter.setFont(QFont("Microsoft YaHei UI", 10))
            painter.drawText(QRect(tx + 2, rect.y() + 38, tw, 18),
                             Qt.AlignLeft | Qt.AlignVCenter,
                             QFontMetrics(painter.font()).elidedText(
                                 " · ".join(parts), Qt.ElideRight, tw))
        elif has_thumb:
            # 有封面但无副信息：底部留白即可
            pass

        # 行尾「在浏览器中打开」图标（悬停时高亮，点击跳转）
        if show_icon:
            self._paint_open_icon(painter, rect, index.row(), QColor(pal["sub"]))

    def sizeHint(self, option, index):
        return QSize(0, self.ROW_H)

    # ------------------------------------------------------------------ #
    # 精简布局：标题 + UP + 时长（无封面 / 徽标 / 统计）
    # ------------------------------------------------------------------ #
    def _paint_compact(self, painter, item, rect, x, fg, sub, row):
        tx = x
        show_icon = bool(self._url_for(item))
        right_edge = (self._icon_rect(rect).left() - 10) if show_icon else (rect.right() - 14)
        tw = right_edge - tx
        if tw <= 0:
            return
        title = item.get("title", tr("未知"))

        # 标题（加粗，单行省略）
        painter.setPen(fg)
        painter.setFont(QFont("Microsoft YaHei UI", 13, QFont.Bold))
        painter.drawText(
            QRect(tx, rect.y() + 8, tw, 22),
            Qt.AlignLeft | Qt.AlignTop,
            QFontMetrics(painter.font()).elidedText(title, Qt.ElideRight, tw))

        # 第二行：UP · 时长（分集无 UP，仅显示时长）
        up = item.get("uploader", "")
        dur = item.get("duration", 0)
        parts = []
        if up:
            parts.append(up)
        if dur:
            parts.append(format_duration(dur))
        if parts:
            painter.setPen(sub)
            painter.setFont(QFont("Microsoft YaHei UI", 10))
            painter.drawText(
                QRect(tx, rect.y() + 38, tw, 18),
                Qt.AlignLeft | Qt.AlignVCenter,
                QFontMetrics(painter.font()).elidedText(
                    " · ".join(parts), Qt.ElideRight, tw))

        # 行尾「在浏览器中打开」图标
        if show_icon:
            self._paint_open_icon(painter, rect, row, sub)


def QPainterPath_rrect(rect, r):
    p = QPainterPath()
    p.addRoundedRect(rect, r, r)
    return p


class SelectListView(QListView):
    rowClicked = Signal(QModelIndex)

    def __init__(self, checked_keys, parent=None):
        super().__init__(parent)
        self._closed = False
        self._thumbs = {}
        self._pending = set()
        self._open_url_fn = None   # 行尾「在浏览器中打开」回调：item -> url 或 None
        self._thumb_q = pyq.Queue()
        self._model = SelectListModel(checked_keys)
        self.setModel(self._model)
        self._delegate = SelectItemDelegate(self)
        self.setItemDelegate(self._delegate)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        enable_touch_scroll(self)
        self.setSpacing(0)
        self.setMouseTracking(True)
        self._start_loaders()
        # 全局布局模式切换时实时重绘（跨窗口同步）
        self._unsub = manager.connect(lambda _mode: self._repaint_all())

    def _repaint_all(self):
        if getattr(self, "_closed", False):
            return
        try:
            self.viewport().update()
        except Exception:
            pass

    # ---------- 数据 ----------
    def set_items(self, items):
        self._model.set_items(items)

    def set_open_url_fn(self, fn):
        """设置行尾「在浏览器中打开」回调：``fn(item) -> url 或 None``。

        - 回调返回非空 url 时，对应行显示链接图标并响应点击跳转；
        - 设为 None（默认）则按 item 字段自动推导链接（url/bvid/mid/season_id/epid/aid），
          所有 B 站内容列表因此自动带该按钮；
        - 传入 ``lambda item: None`` 可强制关闭该按钮。
        """
        self._open_url_fn = fn
        self._repaint_all()

    def items(self):
        return self._model._items

    def refresh_row(self, index):
        self._model.dataChanged.emit(index, index)

    # ---------- 缩略图异步加载 ----------
    def thumbnail_for(self, item):
        url = item.get("thumbnail", "")
        if not url:
            return None
        pm = self._thumbs.get(url)
        if pm is not None:
            return pm
        if url not in self._pending:
            self._pending.add(url)
            self._thumb_q.put(url)
        return None

    def _start_loaders(self):
        for _ in range(3):
            threading.Thread(target=self._loader, daemon=True).start()

    def _loader(self):
        while not self._closed:
            try:
                url = self._thumb_q.get(timeout=1)
            except pyq.Empty:
                continue
            try:
                thumb = optimize_thumbnail_url(url)
                resp = requests.get(thumb, timeout=4)
                img = Image.open(BytesIO(resp.content)).convert("RGB")
                img.thumbnail((200, 120))
                ba = QByteArray()
                buf = BytesIO()
                img.save(buf, format="PNG")
                ba.append(buf.getvalue())
                self._on_loaded(url, ba)
            except Exception:
                self._pending.discard(url)

    def _on_loaded(self, url, ba):
        pm = QPixmap()
        if pm.loadFromData(ba):
            self._thumbs[url] = pm
        self._pending.discard(url)
        # 通知主线程刷新所有含该封面的行
        try:
            run_on_main_safe(lambda: self._repaint_thumb(url))
        except Exception:
            self._repaint_thumb(url)

    def _repaint_thumb(self, url):
        for i, it in enumerate(self._model._items):
            if it.get("thumbnail") == url:
                idx = self._model.index(i, 0)
                self._model.dataChanged.emit(idx, idx)

    def closeEvent(self, ev):
        self._closed = True
        try:
            if getattr(self, "_unsub", None) is not None:
                self._unsub()
        except Exception:
            pass
        super().closeEvent(ev)


def run_on_main_safe(fn):
    """优先切回主线程执行 UI 刷新；若主线程辅助不可用则就地执行。"""
    try:
        from utils.main_thread import run_on_main
        run_on_main(fn)
    except Exception:
        fn()
