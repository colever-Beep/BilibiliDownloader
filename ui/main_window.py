"""主窗口（PySide6 版）。

完整保留原业务逻辑（链接解析、批量解析、分页拉取、下载控制、语言切换等），
仅将 UI 壳从 CustomTkinter 替换为 PySide6：QMainWindow + QWidget 布局 +
QListView 队列 + QSystemTrayIcon 托盘 + QSS 主题。

未在本轮迁移的子对话框（设置/搜索/历史/直播中心/关注/追番/批量解析/登录/关于等）
以信息框占位，保证所有按钮可点、程序不崩；这些对话框将在后续轮次逐个迁移。
视频/分集选择已分别用专属窗口（SelectDialog / EpisodeSelectDialog）实现，关注用
FollowingDialog，确认下载前可按设置弹出 DownloadOptionsDialog；解析多视频流程可走通。
"""
import os
import re
import sys
import threading

from PySide6.QtCore import Qt, QTimer, QEvent, QSize
from utils.main_thread import init_main_thread_bridge, run_on_main
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QMenu, QFrame, QApplication, QStackedWidget,
)
from qfluentwidgets import (
    FluentIcon, LineEdit, PrimaryPushButton, ProgressBar, PushButton,
)

from ui.sidebar import NavigationBar
from ui.queue_view import QueueView, _set_progress_bar
from ui.select_dialog import PaginatedSelectDialog
from ui.sequential_select import SequentialSelectSession
from ui.download_options_dialog import DownloadOptionsDialog
from ui.fluent_dialog import (
    ChoiceDialog, msg_info, msg_warn, msg_error, msg_confirm, msg_success,
    msg_warn_scrollable,
)
from utils.window_helpers import bring_to_foreground
from ui.dialogs import AboutDialog, LoginDialog, ParseRecordsDialog, BatchParseDialog, LogWindow
from ui.live_record_window import LiveRecordWindow
from ui.content_pages import (
    BrowsePage, FollowingPage, FavFolderPage, LiveCenterPage,
)
from ui.feedback_page import FeedbackPage
from ui.theme import set_accent, apply_appearance, DEFAULT_ACCENT
from ui.list_layout import LayoutModeToggle
from utils.i18n import tr, register, set_language, retranslate_all
from utils.helpers import (
    resolve_short_url, duration_to_seconds, add_history_entry,
    open_in_browser, send_windows_notification,
)
from utils.auto_select import annotate_auto_select_items
from utils.tray import SystemTray


class _AppMainWindow(QMainWindow):
    """主窗口壳：把关闭事件转发给控制器，实现『关闭到托盘 / 退出』。

    控制器 ``MainWindow`` 是普通 Python 类，其 ``closeEvent`` 不会被 Qt 直接
    调用；此前 ``self.window`` 是裸 ``QMainWindow``，点击 X 走默认 ``closeEvent``
    （直接接受关闭），配合默认的 ``quitOnLastWindowClosed=True`` 会直接退出、托盘
    随之失效（main.py 已将该标志设为 False 修复）。这里用最小子类把 ``Close`` 事件
    转发给控制器，由其决定最小化到托盘还是退出。
    """

    def __init__(self, controller):
        super().__init__()
        # 仅保存引用，不在构造期回调控制器（此时控制器尚未初始化完）
        self._controller = controller

    def closeEvent(self, ev):
        try:
            self._controller.closeEvent(ev)
        except Exception:
            # 极端异常下退化为默认行为，避免窗口卡死无法关闭
            super().closeEvent(ev)


class MainWindow:
    def __init__(self, config, logger, api, engine):
        # 必须在主线程初始化跨线程桥接器（MainWindow 在 main 线程构造）
        init_main_thread_bridge()
        self.config = config
        self.logger = logger
        self.api = api
        self.engine = engine
        self._live_windows = {}  # room_id -> LiveRecordWindow（去重常驻）
        self._live_manual = []   # 手动输入（无 room_id）的窗口，仅用于保活
        self._season_list_loading = False
        self.window = _AppMainWindow(self)
        self.window.setWindowTitle("BilibiliDownloader")
        self.window.resize(1100, 800)
        self.window.setMinimumSize(900, 650)
        # 窗口置顶（设置窗口可实时切换；启动时按配置恢复）
        self._apply_stay_on_top(bool(config.get("stay_on_top", False)))

        # 捕获未处理异常，避免静默丢失 / 吓到用户
        sys.excepthook = self._excepthook

        # 跟随系统主题轮询：appearance/accent 为 "system" 时，10s 内跟随
        # Windows 明暗模式 / 强调色变化（值未变化时 apply_theme 内部直接跳过）
        self._sys_theme_timer = QTimer(self.window)
        self._sys_theme_timer.timeout.connect(self.apply_theme_from_config)
        self._sys_theme_timer.start(10000)

        self.is_downloading = False
        self._quitting = False
        self._fitted_once = False  # 高 DPI 适配仅在首次显示时做一次，避免托盘恢复打乱用户摆放
        self._task_speeds = {}

        self.build_ui()

        self._last_clipboard_link = ""
        self._clipboard_monitor_timer = QTimer(self.window)
        self._clipboard_monitor_timer.setSingleShot(True)
        self._clipboard_monitor_timer.timeout.connect(self._process_clipboard_link)
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

        # 托盘
        self.tray = SystemTray(self.window, config, logger, on_quit=self.quit_app)
        QTimer.singleShot(100, self.tray.run)

        # 引擎 / 日志回调（切回主线程刷新 UI）
        self.engine.status_callbacks.append(
            lambda q: run_on_main(lambda: self._on_queue_status(q)))
        self.engine.progress_callbacks.append(
            lambda url, p, s: run_on_main(lambda: self._on_task_progress(url, p, s)))
        self.engine.finish_callbacks.append(
            lambda c, f, ca: run_on_main(lambda: self.on_download_finished(c, f, ca)))
        self.engine.stop_callbacks.append(
            lambda: run_on_main(self._sync_download_buttons))
        self.logger.ui_callbacks.append(
            lambda msg: run_on_main(lambda: self._route_log(msg)))

        try:
            self.update_login_hint()
        except Exception:
            pass

    # ---------- 构建 UI ----------
    def build_ui(self):
        central = QWidget()
        central.setObjectName("mainCentral")
        self.window.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        self.sidebar = NavigationBar(central, self.api, self.on_nav_click,
                                     config=self.config, on_language_change=self.on_language_change,
                                     on_login=self.open_login, on_about=self.open_about,
                                     on_settings=self.open_settings)
        root.addWidget(self.sidebar)

        self.main_panel = QWidget()
        self.main_panel.setObjectName("mainContent")
        mp = QVBoxLayout(self.main_panel)
        mp.setContentsMargins(0, 0, 0, 0)
        mp.setSpacing(10)
        # 主内容区改为「首页(下载) + 内联页」堆叠：导航点击切换页而非弹窗(2.1.0)
        self.content_stack = QStackedWidget()
        self.content_stack.setObjectName("contentStack")
        self.content_stack.addWidget(self.main_panel)  # index 0 = 首页
        root.addWidget(self.content_stack, 1)

        # ---- 顶部操作区：链接解析 + 常用工具 ----
        toolbar = QFrame()
        toolbar.setObjectName("mainToolbar")
        toolbar_layout = QVBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(12, 10, 12, 10)
        toolbar_layout.setSpacing(8)

        url_frame = QWidget()
        url_frame.setObjectName("toolbarUrlRow")
        uf = QHBoxLayout(url_frame)
        uf.setContentsMargins(0, 0, 0, 0)
        uf.setSpacing(10)
        self.url_entry = LineEdit(self.main_panel)
        self.url_entry.setPlaceholderText(tr("粘贴B站链接（视频/合集/番剧/课程/音频/每周必看…）"))
        self.url_entry.setFixedHeight(38)
        uf.addWidget(self.url_entry, 1)
        register(self.url_entry, "粘贴B站链接（视频/合集/番剧/课程/音频/每周必看…）", attr="placeholder_text")

        self.clip_btn = self._secondary_button(tr("粘贴"), self.paste_from_clipboard)
        self.clip_btn.setIcon(FluentIcon.PASTE.icon())
        self.clip_btn.setIconSize(QSize(16, 16))
        self.clip_btn.setFixedHeight(38)
        uf.addWidget(self.clip_btn)
        register(self.clip_btn, "粘贴")

        parse_frame = QFrame()
        parse_frame.setObjectName("parseButtonGroup")
        pf = QHBoxLayout(parse_frame)
        pf.setContentsMargins(0, 0, 0, 0)
        pf.setSpacing(0)
        self.add_btn = PrimaryPushButton(self.main_panel)
        self.add_btn.setText(tr("解析"))
        self.add_btn.setIcon(FluentIcon.SEARCH.icon())
        self.add_btn.setIconSize(QSize(16, 16))
        self.add_btn.setFixedSize(88, 38)
        self.add_btn.clicked.connect(self.add_from_entry)
        pf.addWidget(self.add_btn)
        register(self.add_btn, "解析")
        self.parse_dropdown = PushButton(self.main_panel)
        self.parse_dropdown.setIcon(FluentIcon.CHEVRON_DOWN_MED.icon())
        self.parse_dropdown.setIconSize(QSize(12, 12))
        self.parse_dropdown.setFixedSize(36, 38)
        self.parse_dropdown.setStyleSheet("padding:0px;")
        self.parse_dropdown.clicked.connect(self._open_parse_menu)
        pf.addWidget(self.parse_dropdown)
        uf.addWidget(parse_frame)

        toolbar_layout.addWidget(url_frame)

        # 次级操作集中放置；搜索和设置由侧边栏提供唯一入口。
        extra_frame = QFrame()
        extra_frame.setObjectName("toolbarActionsRow")
        ef = QHBoxLayout(extra_frame)
        ef.setContentsMargins(0, 0, 0, 0)
        ef.setSpacing(8)
        self.history_btn = self._secondary_button(tr("解析记录"), self.show_history)
        self.history_btn.setIcon(FluentIcon.HISTORY.icon())
        ef.addWidget(self.history_btn)
        register(self.history_btn, "解析记录")
        self.open_dir_btn = self._secondary_button(tr("打开下载目录"), self.open_download_dir)
        self.open_dir_btn.setIcon(FluentIcon.FOLDER.icon())
        ef.addWidget(self.open_dir_btn)
        register(self.open_dir_btn, "打开下载目录")
        self.record_btn = self._secondary_button(tr("录制直播"), self.open_live_recorder)
        self.record_btn.setIcon(FluentIcon.VIDEO.icon())
        ef.addWidget(self.record_btn)
        register(self.record_btn, "录制直播")
        # 与「解析记录」等同行的右侧：详细 / 精简 列表布局切换（仅图标），避免底部单独成行突兀
        self.layout_toggle = LayoutModeToggle(self.main_panel)
        ef.addWidget(self.layout_toggle)
        ef.addStretch(1)
        toolbar_layout.addWidget(extra_frame)
        mp.addWidget(toolbar)

        # ---- 队列视图 ----
        self.queue_view = QueueView(self.main_panel, self.engine, self.config)
        self.queue_view.setObjectName("queueCard")
        self.queue_view.setAttribute(Qt.WA_StyledBackground, True)
        mp.addWidget(self.queue_view, 1)

        # ---- 总进度 ----
        overall_frame = QFrame()
        overall_frame.setObjectName("progressCard")
        ov = QVBoxLayout(overall_frame)
        ov.setContentsMargins(14, 10, 14, 10)
        ov.setSpacing(6)
        head_row = QHBoxLayout()
        self.overall_title_label = QLabel(tr("总进度"))
        self.overall_title_label.setStyleSheet("font-weight:bold;")
        head_row.addWidget(self.overall_title_label)
        register(self.overall_title_label, "总进度")
        self.overall_percent_label = QLabel("0%")
        head_row.addStretch(1)
        head_row.addWidget(self.overall_percent_label)
        ov.addLayout(head_row)

        self.overall_bar = ProgressBar()
        self.overall_bar.setFixedHeight(8)
        self.overall_bar.setValue(0)
        ov.addWidget(self.overall_bar)

        foot_row = QHBoxLayout()
        self.speed_label = QLabel(tr("空闲"))
        foot_row.addWidget(self.speed_label)
        self.overall_count_label = QLabel("")
        foot_row.addStretch(1)
        foot_row.addWidget(self.overall_count_label)
        ov.addLayout(foot_row)
        mp.addWidget(overall_frame)

        # ---- 控制按钮 ----
        ctrl_frame = QFrame()
        ctrl_frame.setObjectName("actionCard")
        cf = QHBoxLayout(ctrl_frame)
        cf.setContentsMargins(12, 8, 12, 8)
        cf.setSpacing(8)
        self.start_btn = PrimaryPushButton(self.main_panel)
        self.start_btn.setText(tr("开始下载"))
        self.start_btn.setIcon(FluentIcon.DOWNLOAD.icon())
        self.start_btn.setIconSize(QSize(16, 16))
        self.start_btn.setFixedHeight(38)
        self.start_btn.clicked.connect(self.start_download)
        register(self.start_btn, "开始下载")
        self.cancel_btn = PushButton(self.main_panel)
        self.cancel_btn.setText(tr("取消"))
        self.cancel_btn.setIcon(FluentIcon.CANCEL.icon())
        self.cancel_btn.setIconSize(QSize(16, 16))
        self.cancel_btn.setFixedHeight(38)
        self.cancel_btn.clicked.connect(self.cancel_download)
        self.cancel_btn.setEnabled(False)
        register(self.cancel_btn, "取消")
        self.clear_btn = PushButton(self.main_panel)
        self.clear_btn.setText(tr("清空队列"))
        self.clear_btn.setIcon(FluentIcon.DELETE.icon())
        self.clear_btn.setIconSize(QSize(16, 16))
        self.clear_btn.setFixedHeight(38)
        self.clear_btn.clicked.connect(self.clear_queue)
        register(self.clear_btn, "清空队列")
        for b in (self.start_btn, self.cancel_btn, self.clear_btn):
            cf.addWidget(b, 1)
        mp.addWidget(ctrl_frame)

        self.apply_theme_from_config()
        self._build_content_pages()

    # ---------- 内联内容页（2.1.0）----------
    def _build_content_pages(self):
        """创建内联内容页并加入 content_stack（首页=下载视图在 index 0）。"""
        self.browse_page = BrowsePage(parent=self.content_stack,
                                     on_confirm=self._browse_confirm,
                                     on_back=self._show_home)
        # 「添加到下载队列」按钮文案随选中项类型切换（文案与路由判定同源）
        self.browse_page.set_add_text_resolver(self._resolve_add_text)
        self.content_stack.addWidget(self.browse_page)

        self.following_page = FollowingPage(parent=self.content_stack,
                                           on_open_space=self.load_uploader_videos,
                                           on_back=self._show_home)
        self.content_stack.addWidget(self.following_page)

        self.favfolder_page = FavFolderPage(parent=self.content_stack,
                                           api=self.api,
                                           on_select=self.load_folder_videos,
                                           on_back=self._show_home)
        self.content_stack.addWidget(self.favfolder_page)

        self.livecenter_page = LiveCenterPage(parent=self.content_stack,
                                              api=self.api,
                                              on_record=self._start_live_record,
                                              on_open_room=self._open_live_room,
                                              on_back=self._show_home)
        self.content_stack.addWidget(self.livecenter_page)

        # 反馈页：软件内收集 Bug 反馈 / 功能建议，提交到 GitHub Issues
        self.feedback_page = FeedbackPage(parent=self.content_stack,
                                          config=self.config,
                                          on_back=self._show_home)
        self.content_stack.addWidget(self.feedback_page)

        self.content_stack.setCurrentWidget(self.main_panel)

    def _switch_to(self, widget):
        """切换到指定内联内容页。"""
        self.content_stack.setCurrentWidget(widget)

    def _show_home(self):
        """返回首页（下载视图）；清除导航栏高亮。

        qfluentwidgets 的 NavigationInterface 没有公开的 clearCurrentItem，
        setCurrentItem(None) 又会原样返回；这里直接清除所有导航项选中态并复位
        当前路由键，使返回首页时侧边栏无高亮项。
        """
        self.content_stack.setCurrentWidget(self.main_panel)
        try:
            panel = getattr(self.sidebar, "panel", None)
            if panel is None:
                return
            for _key, item in list(getattr(panel, "items", {}).items()):
                w = getattr(item, "widget", None)
                if w is not None and hasattr(w, "setSelected"):
                    try:
                        w.setSelected(False)
                    except Exception:
                        pass
            if hasattr(panel, "_currentRouteKey"):
                try:
                    panel._currentRouteKey = None
                except Exception:
                    pass
        except Exception:
            pass

    def _browse_confirm(self, selected):
        """浏览页默认确认：勾选视频/分集 → 下载选项 → 入队 → 回首页。

        多类型混合勾选（同时含「有分集容器」与「无分集视频」）时：
          - 无分集视频照常处理；
          - 有分集容器按勾选顺序**依次**解析、依次让用户勾选分集，底部按钮
            切换为「上一个 / 下一个」，全部走完才恢复「加入下载队列」并统一入队。
        这修复了旧实现「每个容器各起线程、各自覆写同一个选集页 → 只剩最后一个
        容器的分集、前面选择全丢」的问题。

        单个有分集容器（非混合）仍走原来的单段选集流程，避免改变既有习惯。
        """
        if not selected:
            self._show_home()
            return
        containers = [it for it in selected if self._is_episode_container(it)]
        if not containers:
            self._on_videos_selected(selected)
            self._show_home()
            return
        normals = [it for it in selected if it not in containers]
        if len(containers) == 1 and not normals:
            # 单容器：沿用既有单段解析流程
            self._resolve_container_to_episodes(containers[0])
            return
        # 多段 / 混合类型：进入顺序选集会话
        self._start_sequential_selection(containers, normals)

    # ── 顺序选集会话（多类型混合 / 多个有分集容器） ──
    def _start_sequential_selection(self, containers, normals=None):
        """为每个有分集容器建立一个段，按顺序解析并让用户逐个勾选分集。

        无分集视频（normals）暂存于会话，待全部段完成后随分集一并入队。
        """
        session = SequentialSelectSession(containers, normals)
        self._seq_session = session
        self.logger.log(
            f"进入顺序选集：{session.total} 个待选段（有分集 / UP主空间） + "
            f"{len(session.normals)} 个普通视频")
        self._seq_render_current()

    @staticmethod
    def _seq_title_spec(seg):
        """返回当前段的页头标题（翻译键 + 格式化参数）。

        - UP主空间段：``“UP主名”的个人空间``
        - 有分集容器段：``选择你想下载“父视频标题”的分集``
        """
        name = seg.title or tr("未命名")
        if getattr(seg, "kind", "episodes") == "space":
            return "“{}”的个人空间", (name,)
        return "选择你想下载“{}”的分集", (name,)

    def _seq_render_current(self):
        """渲染当前段：解析（带缓存）→ 填充选集页 → 刷新导航按钮。"""
        session = getattr(self, "_seq_session", None)
        if session is None:
            return
        seg = session.current
        if seg is None:
            self._seq_finish()
            return
        index, total = session.index, session.total
        title_key, title_args = self._seq_title_spec(seg)

        def show(episodes):
            # 回到主线程填充当前段的分集列表（配置会重置勾选态，随后恢复本段快照）
            def _render():
                cur = getattr(self, "_seq_session", None)
                if cur is None or cur.index != index:
                    return  # 用户已切换段，丢弃过期渲染
                seg.episodes = episodes
                self.browse_page.set_on_confirm(None)
                self.browse_page.configure_oneshot(title_key)
                self.browse_page.fill(list(episodes))
                # 恢复本段此前勾选（key -> 原 item 需按当前 episodes 重新对齐）
                checked = getattr(seg, "checked", set()) or set()
                live = set()
                for it in episodes:
                    key = it.get("url") or it.get("bvid") or id(it)
                    if key in checked:
                        live.add(key)
                self.browse_page._checked_keys.clear()
                self.browse_page._checked_keys.update(live)
                self.browse_page._selected.clear()
                for it in episodes:
                    key = it.get("url") or it.get("bvid") or id(it)
                    if key in live:
                        self.browse_page._selected[key] = it
                self.browse_page._update_count()
                # 标题带格式化参数（UP主名 / 父视频标题），语言切换自动刷新
                self.browse_page.set_header_title(title_key, *title_args)
                self.browse_page.set_sequential_nav(
                    True, self._seq_prev, self._seq_next)
                self.browse_page.update_sequential_nav(index, total)
                self._switch_to(self.browse_page)
            run_on_main(_render)

        if seg.episodes is not None:
            show(seg.episodes)
            return
        # 批量解析已拿到分集列表：直接填充，避免重复解析
        pre = seg.source.get("_preloaded_episodes")
        if pre is not None:
            seg.episodes = list(pre)
            show(seg.episodes)
            return
        # 未解析：后台线程解析，UI 先显示加载态
        url = seg.source.get("url") or ""
        if not url and getattr(seg, "kind", "episodes") == "space":
            mid = seg.source.get("mid")
            if mid:
                url = f"https://space.bilibili.com/{mid}"
        self.browse_page.set_on_confirm(None)
        self.browse_page.configure_oneshot(title_key)
        self.browse_page.set_header_title(title_key, *title_args)
        self.browse_page.set_loading(True)
        self.browse_page.set_sequential_nav(True, self._seq_prev, self._seq_next)
        self.browse_page.update_sequential_nav(index, total)
        self._switch_to(self.browse_page)

        def worker():
            try:
                video_list, title, err, _ep, fetch = self._resolve_videos(url)
            except Exception as e:  # noqa: BLE001
                video_list, title, err, fetch = None, "", str(e), None
            # UP主空间 / 可翻页来源：_resolve_videos 只返回 fetch，须先取第一页
            if fetch is not None and not video_list and not err:
                try:
                    res = fetch(1, 50)
                    video_list = (res[0] if isinstance(res, tuple) else res) or []
                except Exception:
                    video_list = []
            if err or not video_list:
                self.logger.log(f"顺序选集第 {index + 1} 段解析失败：{err or '无分集'}")
                run_on_main(lambda: show([]))
                return
            if title and not seg.title:
                seg.title = title
            run_on_main(lambda v=list(video_list): show(v))

        threading.Thread(target=worker, daemon=True).start()

    def _seq_snapshot_current(self):
        """离开当前段前保存勾选态。"""
        session = getattr(self, "_seq_session", None)
        if session is None or session.current is None:
            return
        checked = set(self.browse_page._checked_keys)
        selected = list(self.browse_page._selected.values())
        session.snapshot(checked, selected)

    def _seq_prev(self):
        self._seq_snapshot_current()
        session = getattr(self, "_seq_session", None)
        if session is not None and session.move_prev():
            self._seq_render_current()

    def _seq_next(self):
        self._seq_snapshot_current()
        session = getattr(self, "_seq_session", None)
        if session is None:
            return
        if session.move_next():
            self._seq_render_current()
        else:
            # 最后一段「下一个」→ 汇总所有段勾选 + 普通视频，恢复按钮并入队
            self._seq_finish()

    def _seq_finish(self):
        session = getattr(self, "_seq_session", None)
        self._seq_session = None
        if session is None:
            self._show_home()
            return
        final = session.final_items()
        self.logger.log(f"顺序选集完成：共 {len(final)} 项待入队")
        # 恢复常规底部按钮
        self.browse_page.set_sequential_nav(False)
        if not final:
            msg_info(self.window, tr("未勾选任何分集"), tr("提示"))
            self._show_home()
            return
        self._on_videos_selected(final)
        self._show_home()

    def _resolve_add_text(self, selected):
        """按选中项类型给出「添加到下载队列」按钮应显示的文案翻译键。

        与 :meth:`_route_search_selected` / :meth:`_browse_confirm` 的分流判定同源，
        保证「按钮写什么」与「点了会做什么」一致：

        - 仅 UP主（单个）→ 浏览TA的个人空间（单段入口）
        - 仅有分集容器（单个）→ 浏览该视频的分集（单段入口）
        - 多段 / 混合类型（UP主 + 视频 / 容器 + 视频 / 多个容器）→ 下一步（顺序选集）
        - 纯普通视频（含多个）→ 添加到下载队列
        """
        if not selected:
            return "添加到下载队列"
        segments = [it for it in selected
                    if it.get("type") == "user" or self._is_episode_container(it)]
        if not segments:
            return "添加到下载队列"
        if len(segments) == 1 and len(selected) == 1:
            only = segments[0]
            return ("浏览TA的个人空间" if only.get("type") == "user"
                    else "浏览该视频的分集")
        return "下一步"

    def _is_episode_container(self, item):
        """判断列表项是否为「多分集容器」（番剧 / 影视 / 课程 / 合集），需先选集再下载。"""
        if not item:
            return False
        url = item.get("url", "") or ""
        if re.search(r"bangumi/(?:play|media)/ep\d+", url):
            return False
        if item.get("type") == "bangumi":
            return True
        if item.get("season_id"):
            return True
        if re.search(r"bangumi/(?:play|media)/(?:ss|md)\d+", url):
            return True
        if re.search(r"(?:cheese|bilibili\.com/cheese)", url):
            return True
        return False

    def _resolve_container_to_episodes(self, item):
        """解析容器（番剧等）的分集；解析完成后在主线程打开选集界面（复用既有逻辑）。"""
        url = item.get("url") or ""
        if not url:
            return
        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
        except Exception:
            pass

        def worker():
            try:
                video_list, title, err, episode_like, fetch = self._resolve_videos(url)
            except Exception as e:  # noqa: BLE001
                run_on_main(self._end_container_cursor)
                self.logger.log(f"容器解析异常: {e}")
                return
            run_on_main(lambda: self._on_container_resolved(
                video_list, title, err, episode_like, fetch))

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _end_container_cursor():
        try:
            QApplication.restoreOverrideCursor()
        except Exception:
            pass

    def _on_container_resolved(self, video_list, title, err, episode_like, fetch):
        self._end_container_cursor()
        if err:
            msg_error(self.window, tr("解析失败：{err}").format(err=err), tr("错误"))
            return
        if not video_list:
            msg_info(self.window, tr("该番剧 / 合集下没有可下载的分集"), tr("提示"))
            return
        if fetch is not None:
            self._pull_all_and_show(title, fetch)
        elif len(video_list) == 1:
            self._add_videos_direct(video_list)
        elif episode_like:
            self.show_episode_select(video_list, parent_title=title)
        else:
            try:
                self.api.enrich_videos(video_list)
            except Exception:
                pass
            self.show_video_select(video_list)

    def _secondary_button(self, text, command):
        """创建 Fluent 次要操作按钮。"""
        b = PushButton(self.main_panel)
        b.setText(text)
        b.clicked.connect(command)
        return b

    # ---------- 日志路由 ----------
    def _route_log(self, msg):
        # 日志已由 logger 落盘；独立日志窗口将在后续轮次迁移
        pass

    def open_log_window(self):
        LogWindow(self.window, logger=self.logger).exec()

    def _apply_stay_on_top(self, on):
        """主窗口置顶开关（设置窗口实时切换；setWindowFlags 会隐藏窗口需重新 show）。

        Windows 经典坑：setWindowFlags 若未显式包含 SystemMenu/Min/Max/Close
        等 Hint，系统标题栏的按钮提示位会丢失，表现为「关闭按钮置灰」。
        因此这里显式构造完整 flag 集合，且状态未变化时绝不动 flags。
        """
        on = bool(on)
        if getattr(self, "_stay_on_top_applied", None) == on:
            return
        self._stay_on_top_applied = on
        try:
            from PySide6.QtCore import Qt
            w = self.window
            flags = (Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint
                     | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint
                     | Qt.WindowCloseButtonHint)
            if on:
                flags |= Qt.WindowStaysOnTopHint
            was_visible = w.isVisible()
            w.setWindowFlags(flags)
            if was_visible:
                w.show()
        except Exception:
            pass

    # ---------- 总进度条 ----------
    def _on_queue_status(self, queue):
        self.queue_view.update_view(queue)
        self.refresh_overall_progress()
        self._sync_download_buttons()

    def _sync_download_buttons(self):
        running = getattr(self.engine, "is_running", False)
        self.is_downloading = running
        if running:
            self.start_btn.setEnabled(False)
            self.start_btn.setText(tr("下载中..."))
            self.cancel_btn.setEnabled(True)
            self.cancel_btn.setText(tr("取消"))
            self.clear_btn.setEnabled(False)
        else:
            self.start_btn.setEnabled(True)
            self.start_btn.setText(tr("开始下载"))
            self.cancel_btn.setEnabled(False)
            self.cancel_btn.setText(tr("取消"))
            self.clear_btn.setEnabled(True)

    def _on_task_progress(self, url, percent, speed):
        self.queue_view.update_task_progress(url, percent, speed)
        self._task_speeds[url] = speed or 0
        self.refresh_overall_progress()

    def refresh_overall_progress(self):
        bar = getattr(self, "overall_bar", None)
        if bar is None:
            return
        try:
            queue = list(self.engine.queue)
        except Exception:
            queue = []
        if not queue:
            _set_progress_bar(bar, 0)
            self.overall_percent_label.setText("0%")
            self._set_label_color(self.speed_label, "sub")
            self.speed_label.setText(tr("空闲"))
            self.overall_count_label.setText("")
            return
        finished_states = ("completed", "failed", "cancelled")
        acc = 0.0
        done = 0
        speed_sum = 0.0
        downloading = 0
        for t in queue:
            st = t.get("status")
            if st in finished_states:
                acc += 1.0
                done += 1
            elif st == "downloading":
                acc += max(0.0, min(1.0, t.get("progress") or 0))
                downloading += 1
                speed_sum += self._task_speeds.get(t.get("url"), 0) or 0
        frac = max(0.0, min(1.0, acc / len(queue)))
        _set_progress_bar(bar, frac)
        self.overall_percent_label.setText(f"{frac * 100:.1f}%")
        self.overall_count_label.setText(tr("{}/{} 已完成").format(done, len(queue)))
        if downloading and speed_sum > 0:
            self._set_label_color(self.speed_label, "#42a5f5")
            self.speed_label.setText(f"⬇️ {self._format_speed(speed_sum)}")
        elif self.is_downloading:
            self._set_label_color(self.speed_label, "sub")
            self.speed_label.setText(tr("准备中…"))
        elif done >= len(queue):
            self._set_label_color(self.speed_label, "#66bb6a")
            self.speed_label.setText(tr("全部结束"))
        else:
            self._set_label_color(self.speed_label, "sub")
            self.speed_label.setText(tr("空闲"))

    def _set_label_color(self, label, color):
        if color == "sub":
            from ui.theme import palette
            color = palette()["sub"]
        label.setStyleSheet(f"color:{color};")

    @staticmethod
    def _format_speed(bps):
        if bps >= 1024 * 1024:
            return f"{bps / 1024 / 1024:.2f} MB/s"
        if bps >= 1024:
            return f"{bps / 1024:.1f} KB/s"
        return f"{bps:.0f} B/s"

    def _excepthook(self, exc, val, tb):
        import traceback as _tb
        # Ctrl+C / 正常退出流程不算程序异常：不弹错误弹窗，
        # 转入优雅退出（取消下载、停托盘后 os._exit）。
        if isinstance(val, KeyboardInterrupt):
            if not getattr(self, "_quitting", False):
                self.quit_app()
            return
        if isinstance(val, SystemExit):
            return
        # 退出异常不弹模态框（会冻住界面），退出由 quit_app finally 兜底，仅打印日志。
        if getattr(self, "_quitting", False):
            import traceback as _tb2
            print("[退出阶段异常]", "".join(_tb2.format_exception(exc, val, tb)))
            return
        msg = "".join(_tb.format_exception(exc, val, tb))
        try:
            self.logger.log(f"[UI异常] {msg}")
        except Exception:
            print("[UI异常]", msg)
        try:
            msg_error(self.window, f"{tr('发生未处理的界面异常：')}\n\n{msg[-800:]}", tr("程序异常"))
        except Exception:
            pass

    # ---------- 关闭 / 最小化 ----------
    def changeEvent(self, ev):
        if ev.type() == QEvent.WindowStateChange:
            if self.window.isMinimized():
                self.on_minimize()
        super().changeEvent(ev) if hasattr(super(), "changeEvent") else None

    def on_minimize(self):
        if getattr(self, "_quitting", False):
            return
        self.window.hide()
        self.tray.hide_window()

    def closeEvent(self, ev):
        # 绝不在 closeEvent 内 exec() 模态框（嵌套事件循环会冻住界面）：
        # 未设置关闭方式时先 ignore，再用 singleShot 在主线事件循环弹询问窗。
        behavior = self.config.get("close_behavior", "")
        if behavior == "tray":
            ev.ignore()
            self.minimize_to_tray()
        elif behavior == "quit":
            # 直接退出：os._exit 兜底，不依赖 ev.accept 走整棵控件树销毁（避免卡顿）
            self.quit_app()
        elif behavior == "ask":
            ev.ignore()
            QTimer.singleShot(0, self._ask_close_behavior)
        else:
            ev.ignore()
            QTimer.singleShot(0, self._ask_close_behavior)

    def _ask_close_behavior(self):
        """主线事件循环内弹「关闭方式」询问窗（不嵌套于 closeEvent）。

        取消（点标题栏 X）时 value 保持默认 "tray"，与首次进入时的默认一致；
        选「直接退出」走 quit_app（os._exit 兜底），选「最小化到托盘」走 minimize_to_tray。
        """
        dlg = ChoiceDialog(self.window, tr("关闭方式"), tr("关闭程序时："),
                           options=[(tr("直接退出"), "quit"),
                                    (tr("最小化到托盘"), "tray")],
                           default="tray", radio=True)
        dlg.exec()
        choice = dlg.value or "tray"
        if self.config.get("close_behavior", "") != "ask":
            try:
                self.config.set("close_behavior", choice)
            except Exception:
                pass
        if choice == "tray":
            self.minimize_to_tray()
        else:
            self.quit_app()

    def on_closing(self):
        # 兼容旧调用点；实际关闭由 closeEvent 驱动
        self.window.close()

    def minimize_to_tray(self):
        try:
            # 设置窗口已改为独立顶层窗口；隐藏主窗口时一并收起，避免它「孤儿」般悬浮
            sw = getattr(self, "settings_window", None)
            if sw is not None:
                try:
                    if not sw.isHidden():
                        sw.hide()
                except Exception:
                    pass
            self.window.hide()
            self.tray.hide_window()
            self.logger.log("已最小化到系统托盘，后台继续运行")
        except Exception as e:
            self.logger.log(f"最小化到托盘失败：{e}")

    def _fit_window_to_screen(self):
        """高分辨率 / 高 DPI（如希沃一体机）适配：把主窗口尺寸与最小尺寸都 clamp 到
        当前屏幕的「可用工作区」(availableGeometry，已扣除任务栏 /  Dock)，并居中。

        否则在高缩放比下，默认 1100x800 可能超过逻辑分辨率，导致底部被任务栏遮挡；
        更糟的是 setMinimumSize(900,650) 的下限若大于可用高度，窗口永远塞不下。
        """
        win = self.window
        screen = win.screen()
        if screen is None:
            app = QApplication.instance()
            screen = app.primaryScreen() if app is not None else None
        if screen is None:
            return
        avail = screen.availableGeometry()
        if avail.isEmpty():
            return

        margin = 16
        max_w = max(360, avail.width() - margin * 2)
        max_h = max(240, avail.height() - margin * 2)

        # 当前期望尺寸（尊重用户已手动缩放后的大小作为上限）
        cur_w = min(win.width() or 1100, max_w)
        cur_h = min(win.height() or 800, max_h)
        # 最小尺寸同样不能超出可用区，否则窗口必然被任务栏遮
        min_w = min(win.minimumWidth(), max_w)
        min_h = min(win.minimumHeight(), max_h)

        win.setMinimumSize(min_w, min_h)
        win.resize(cur_w, cur_h)
        x = avail.x() + (avail.width() - cur_w) // 2
        y = avail.y() + (avail.height() - cur_h) // 2
        win.move(x, y)

    def quit_app(self):
        if getattr(self, "_quitting", False):
            return
        self._quitting = True
        # 先隐藏窗口并让托盘菜单的当前事件返回，避免同步清理期间主界面/菜单卡住。
        try:
            self.window.hide()
        except Exception:
            pass
        QTimer.singleShot(0, self._finish_quit)

    def _finish_quit(self):
        """完成退出清理；由事件循环调度，避免阻塞关闭/托盘菜单回调。"""
        try:
            try:
                self.logger.log("程序退出中...")
            except Exception:
                pass
            try:
                if self.engine.is_running:
                    self.engine.cancel()
            except Exception:
                pass
            try:
                self.tray.stop()
            except Exception:
                pass
            app = QApplication.instance()
            if app is not None:
                app.quit()
        finally:
            os._exit(0)

    # ---------- 通知 ----------
    def _alert(self, title, message, level="warning"):
        self.logger.log(message)
        box = {"error": msg_error, "warning": msg_warn,
               "info": msg_info}.get(level, msg_warn)
        try:
            box(self.window, message, title)
        except Exception:
            pass

    # ---------- 下载控制 ----------
    def start_download(self):
        if self.is_downloading:
            self._alert(tr("提示"), tr("下载正在进行中"), "info")
            return
        pending = self.engine.pending_tasks
        if not pending:
            self._alert(tr("提示"), tr("队列为空，请先添加视频"), "warning")
            return
        if not self.engine._get_ffmpeg_path():
            self._alert(tr("错误"),
                       tr("未找到 FFmpeg，无法合并音视频（可在「设置」中指定路径，或留空使用 bin/ffmpeg）"),
                       "error")
            return
        self.tray.set_downloading()
        self.tray.update_menu()
        task_count = len(pending)
        if self.config.get("show_notification", True):
            send_windows_notification(
                tr("B站下载器"),
                "开始下载 {} 个视频\n{}".format(task_count, self.config.get('download_path')),
                duration=3)
        self.is_downloading = True
        self.start_btn.setEnabled(False)
        self.start_btn.setText(tr("下载中..."))
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setText(tr("取消"))
        self.clear_btn.setEnabled(False)
        self._task_speeds.clear()
        self.refresh_overall_progress()
        self.logger.log("===== 开始批量下载 =====")
        self.engine.start()
        if not self.engine.is_running:
            self.is_downloading = False
            self.start_btn.setEnabled(True)
            self.start_btn.setText(tr("开始下载"))
            self.cancel_btn.setEnabled(False)
            self.cancel_btn.setText(tr("取消"))
            self.clear_btn.setEnabled(True)
            self._alert(tr("提示"),
                       tr("没有等待中的任务，请对暂停/失败的任务点击『继续/重试』"), "warning")

    def cancel_download(self):
        if not self.is_downloading:
            return
        self.logger.log("用户请求取消下载...")
        self.engine.cancel()
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setText(tr("取消中..."))
        self.logger.log("正在取消下载...")
        self.tray.set_error()
        self.tray.update_menu()

    def on_download_finished(self, completed, failed, cancelled):
        self.is_downloading = False
        self.start_btn.setEnabled(True)
        self.start_btn.setText(tr("开始下载"))
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setText(tr("取消"))
        self.clear_btn.setEnabled(True)
        self._task_speeds.clear()
        self.refresh_overall_progress()
        # 先打开下载目录，再弹完成提示：MessageBox 是模态阻塞的，若先弹窗，
        # 用户必须关闭弹窗才会执行到打开目录，资源管理器被弹窗挡住、顺序不合逻辑。
        if completed > 0 and self.config.get("open_folder_after_download", True):
            self.open_download_dir()
        msg_success(self.window, tr("下载结束：完成{}，失败{}，取消{}\n保存路径: {}").format(
                completed, failed, cancelled, self.config.get('download_path')), tr("下载完成"))
        if failed > 0:
            self.tray.set_error()
        else:
            self.tray.set_idle()
        self.tray.update_menu()
        if cancelled > 0:
            self.logger.log(f"下载结束：完成{completed}，失败{failed}，取消{cancelled}")
        else:
            self.logger.log(f"下载完成：成功{completed}，失败{failed}")
        remaining = [t for t in self.engine.queue if t["status"] in ("failed", "cancelled")]
        if remaining:
            self.logger.log(f"队列中还有 {len(remaining)} 个失败/取消的任务")

    def clear_queue(self):
        if self.is_downloading:
            self._alert(tr("提示"), tr("下载进行中，无法清空队列"), "warning")
            return
        if not self.engine.queue:
            self.logger.log("队列已为空")
            return
        res = msg_confirm(
            self.window,
            tr("确定要清空队列中的 {} 个任务吗？").format(len(self.engine.queue)),
            tr("确认清空"))
        if res:
            self.engine.queue.clear()
            try:
                self.engine.save_tasks()
            except Exception:
                pass
            self._task_speeds.clear()
            self._on_queue_status(self.engine.queue)
            self.refresh_overall_progress()
            self.logger.log("队列已清空")

    def paste_from_clipboard(self):
        try:
            import pyperclip
            text = pyperclip.paste().strip()
            if "bilibili.com" in text or "b23.tv" in text:
                self.url_entry.clear()
                self.url_entry.setText(text)
                self.logger.log(f"从剪贴板粘贴：{text}")
            else:
                self.logger.log("剪贴板内容非B站链接")
        except Exception as e:
            self.logger.log(f"粘贴失败：{str(e)}")

    def _on_clipboard_changed(self):
        if self.config.get("monitor_clipboard", False):
            self._clipboard_monitor_timer.start(350)

    def _process_clipboard_link(self):
        if not self.config.get("monitor_clipboard", False):
            return
        text = QApplication.clipboard().text().strip()
        if not text or text == self._last_clipboard_link:
            return
        match = re.search(r"(?:https?://)?(?:www\.)?(?:b23\.tv|bili2233\.cn|bilibili\.com)/\S+",
                          text, re.IGNORECASE)
        if not match:
            return
        link = match.group(0).rstrip(".,;，。；）】")
        if not link.lower().startswith(("http://", "https://")):
            link = "https://" + link
        self._last_clipboard_link = text
        self.url_entry.setText(link)
        self.logger.log(f"剪贴板监控发现 B 站链接：{link}")
        self.add_from_entry()

    def add_from_entry(self):
        url = self.url_entry.text().strip()
        if not url:
            return
        real_url = resolve_short_url(url)
        if not real_url:
            self._alert(tr("提示"), tr("链接解析失败，请确认输入的是有效的 B 站链接"), "warning")
            return
        self.add_btn.setEnabled(False)
        self.add_btn.setText(tr("解析中..."))
        threading.Thread(target=self._parse_and_add, args=(real_url,), daemon=True).start()

    def show_history(self):
        ParseRecordsDialog(self.window, on_add=self._add_record_to_queue).exec()

    def _add_record_to_queue(self, url, title):
        if not url:
            return
        self.logger.log(f"从解析记录加入队列：{title} ({url})")
        threading.Thread(target=self._parse_and_add, args=(url,), daemon=True).start()

    def open_download_dir(self):
        path = self.config.get("download_path")
        if os.path.exists(path):
            open_in_browser(path)
        else:
            self.logger.log("下载目录不存在，请检查设置")

    # ---------- 链接解析（业务逻辑，原样保留）----------
    def _resolve_url_to_videos(self, url):
        import re
        url = (url or "").strip()
        if not url:
            return None, "", "链接为空", False
        if "b23.tv" in url or "bili2233.cn" in url:
            real = resolve_short_url(url)
            if real and real != url:
                self.logger.log(f"短链跳转: {url} -> {real}")
                url = real
        m_cheese = re.search(r'cheese/play/(ss|ep)(\d+)', url)
        if m_cheese:
            kind, val = m_cheese.group(1), m_cheese.group(2)
            self.logger.log(f"识别到课程 cheese，{kind}{val}")
            vlist = (self.api.get_cheese_episodes(ssid=int(val))
                     if kind == "ss" else self.api.get_cheese_episodes(epid=int(val)))
            if vlist:
                return vlist, f"课程 {kind}{val}", None, True
            return None, "", "课程解析失败", False
        if "audio" in url or "music.bilibili" in url:
            m_audio = re.search(r'(am|au)(\d+)', url)
            if m_audio:
                kind, val = m_audio.group(1), m_audio.group(2)
                self.logger.log(f"识别到音频，{kind}{val}")
                vlist = (self.api.get_audio_list(amid=int(val))
                         if kind == "am" else self.api.get_audio_list(auid=int(val)))
                if vlist:
                    return vlist, f"音频 {kind}{val}", None, False
                return None, "", "音频解析失败", False
        if "v/popular" in url or "popular/series" in url:
            m_num = re.search(r'num=(\d+)', url)
            num = int(m_num.group(1)) if m_num else None
            self.logger.log(f"识别到每周必看（第 {num if num else '最新'} 期），加载中...")
            vlist = self.api.get_popular_weekly(number=num)
            if vlist:
                return vlist, "每周必看", None, False
            return None, "", "每周必看解析失败", False
        if "bilibili.com/festival" in url:
            self.logger.log("识别到活动页，提取内嵌视频...")
            bvid = self.api.get_festival_bvid(url)
            if bvid:
                try:
                    info = self.api.get_video_pages(bvid)
                    single = info.get("single")
                    if single:
                        if info.get("collection"):
                            return info["collection"], single["title"], None, True
                        if len(info.get("pages", [])) > 1:
                            return info["pages"], single["title"], None, True
                        return [single], single["title"], None, False
                except Exception as e:
                    self.logger.log(f"活动页内嵌视频解析失败，回退: {e}")
            return self._yt_dlp_resolve(url, "活动页")
        m_season = re.search(r'space\.bilibili\.com/(\d+)/lists/(\d+)', url)
        if m_season:
            mid, season_id = m_season.group(1), m_season.group(2)
            self.logger.log(f"识别到空间合集，mid={mid} season_id={season_id}")
            vlist = self.api.get_space_season_videos(mid, season_id)
            if vlist:
                return vlist, f"合集 {season_id}", None, False
            return None, "", "合集解析失败", False
        m_series = re.search(r'space\.bilibili\.com/(\d+)/series/(\d+)', url)
        if m_series:
            mid, series_id = m_series.group(1), m_series.group(2)
            self.logger.log(f"识别到空间系列，mid={mid} series_id={series_id}")
            vlist = self.api.get_space_series_videos(mid, series_id)
            if vlist:
                return vlist, f"系列 {series_id}", None, False
            return None, "", "系列解析失败", False
        up_match = re.search(r'space\.bilibili\.com/(\d+)', url)
        if up_match:
            mid = up_match.group(1)
            if "/dynamic" in url:
                self.logger.log(f"识别到动态，mid={mid}，提取视频...")
                vlist = self.api.get_dynamic_videos(mid)
                if vlist:
                    return vlist, f"动态 {mid}", None, False
                return None, "", "动态解析失败", False
            self.logger.log(f"识别到UP主空间，mid={mid}，按需翻页拉取（与收藏夹/稍后再看统一）...")
            def fetch(pn, ps):
                res = self.api.get_uploader_videos(mid, pn=pn, ps=ps) or {}
                items = res.get("items", []) or []
                self.api.enrich_videos(items)
                for index, item in enumerate(items, start=(pn - 1) * ps + 1):
                    item["_auto_select_group"] = "user_uploads"
                    item["_auto_select_target"] = False
                    item.setdefault("index", index)
                total = res.get("total", 0)
                total_pages = (total + ps - 1) // ps if total else None
                return items, res.get("has_more", False), total_pages
            return None, f"UP主空间 {mid}", None, False, fetch
        ep_match = re.search(r'bangumi/(?:play|media)/ep(\d+)', url)
        ss_match = re.search(r'bangumi/(?:play|media)/(?:ss|md)(\d+)', url)
        if ep_match or ss_match:
            if ep_match:
                epid = ep_match.group(1)
                self.logger.log(f"识别到番剧分集，epid={epid}")
                vlist = self.api.get_season_episodes(epid=epid)
                t = f"番剧 ep{epid}"
            else:
                sid = ss_match.group(1)
                is_md = "md" in ss_match.group(0)
                self.logger.log(f"识别到番剧，{'md'+sid if is_md else 'ss'+sid}")
                vlist = (self.api.get_season_episodes(mdid=sid)
                         if is_md else self.api.get_season_episodes(ssid=sid))
                t = f"番剧 {'md'+sid if is_md else 'ss'+sid}"
            if vlist:
                return vlist, t, None, True
            return self._yt_dlp_resolve(url, t)
        bvid_match = (re.search(r'/video/(BV[0-9A-Za-z]+)', url)
                      or re.search(r'[?&]bvid=(BV[0-9A-Za-z]+)', url)
                      or re.search(r'(BV[0-9A-Za-z]+)', url))
        bvid = bvid_match.group(1) if bvid_match else None
        if bvid:
            self.logger.log(f"识别到视频 bvid={bvid}，解析合集/分P...")
            try:
                info = self.api.get_video_pages(bvid)
                single = info.get("single")
                if single:
                    if info.get("collection"):
                        self.logger.log(f"命中合集，共 {len(info['collection'])} 个视频")
                        return info["collection"], single["title"], None, True
                    if len(info.get("pages", [])) > 1:
                        self.logger.log(f"命中多分P，共 {len(info['pages'])} 个分P")
                        return info["pages"], single["title"], None, True
                    return [single], single["title"], None, False
            except Exception as e:
                self.logger.log(f"原生解析失败，回退 yt_dlp: {e}")
            return self._yt_dlp_resolve(url, bvid)
        return self._yt_dlp_resolve(url, "")

    def _resolve_videos(self, url):
        """统一解析入口：把 _resolve_url_to_videos 的返回规范为 5 元组
        ``(video_list, title, err, episode_like, fetch)``。

        - 可翻页来源（如 UP 主空间）返回 ``fetch`` 回调（``(pn, ps) -> (items, has_more)``），
          调用方据此弹统一的「分页选择」对话框，按需翻页拉取，而非一次性拉全。
        - 非翻页来源 ``fetch`` 为 ``None``，沿用原有的整列表展示逻辑。
        """
        r = self._resolve_url_to_videos(url)
        fetch = r[4] if len(r) > 4 else None
        return r[0], r[1], r[2], r[3], fetch

    def _yt_dlp_resolve(self, url, fallback_title=""):
        import yt_dlp
        try:
            opts = {"quiet": True, "no_warnings": True, "extract_flat": False,
                    "cookiefile": "cookies.txt" if os.path.exists("cookies.txt") else None}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    return None, "", "无数据", False
                playlist_title = info.get("title", fallback_title or "合集")
                if "entries" in info and info["entries"]:
                    video_list = []
                    for entry in info["entries"]:
                        if not entry:
                            continue
                        video_list.append({
                            "url": entry.get("webpage_url") or entry.get("url") or url,
                            "title": entry.get("title", "未知分P"),
                            "duration": entry.get("duration", 0),
                            "thumbnail": entry.get("thumbnail", "") or info.get("thumbnail", ""),
                            "view_count": entry.get("view_count", 0) or 0,
                            "like_count": entry.get("like_count", 0) or 0,
                            "favorite_count": entry.get("favorite_count", 0) or 0,
                            "publish_time": self._fmt_yt_date(entry.get("upload_date", "")),
                            "uploader": entry.get("uploader", "") or info.get("uploader", ""),
                        })
                    return video_list, playlist_title, None, False
                else:
                    title = info.get("title", "未知标题")
                    return [{
                        "url": url, "title": title, "duration": info.get("duration", 0),
                        "thumbnail": info.get("thumbnail", ""),
                        "view_count": info.get("view_count", 0) or 0,
                        "like_count": info.get("like_count", 0) or 0,
                        "favorite_count": info.get("favorite_count", 0) or 0,
                        "publish_time": self._fmt_yt_date(info.get("upload_date", "")),
                        "uploader": info.get("uploader", "") or info.get("channel", ""),
                    }], title, None, False
        except Exception as e:
            return None, "", f"解析失败: {str(e)}", False

    def _parse_and_add(self, url):
        try:
            video_list, title, err, episode_like, fetch = self._resolve_videos(url)
            if err:
                self._add_done(False, err)
                return
            self._add_done(True, f"解析：{title or ''}")
            if fetch is not None:
                # 可翻页来源（UP 主空间等）：复用统一的「分页选择」对话框，
                # 先弹窗、仅拉第 1 页、按需翻页，不再一次性分页拉全。
                run_on_main(lambda t=title, f=fetch: self._pull_all_and_show(t, f))
                return
            if not video_list:
                self._add_done(False, "无数据")
                return
            annotate_auto_select_items(video_list, url)
            if len(video_list) == 1:
                self._add_videos_direct(video_list)
            elif episode_like:
                run_on_main(lambda t=title: self.show_episode_select(video_list, parent_title=t))
            else:
                try:
                    self.api.enrich_videos(video_list)
                except Exception:
                    pass
                run_on_main(lambda: self.show_video_select(video_list))
        except Exception as e:
            # 异常变量 e 在 except 结束即被删除，延迟回调须当场绑定字符串
            run_on_main(lambda err=str(e): self._add_done(False, err))

    def _fmt_yt_date(self, d):
        if d and len(str(d)) == 8:
            d = str(d)
            return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        return str(d) if d else ""

    def load_season_videos(self, ssid):
        self.logger.log(f"加载番剧视频... ssid={ssid}")
        threading.Thread(target=self._load_season_videos_thread, args=(ssid,), daemon=True).start()

    def _load_season_videos_thread(self, ssid):
        try:
            video_list = self.api.get_season_episodes(ssid=ssid)
            if not video_list:
                import yt_dlp
                self.logger.log("原生番剧解析失败，回退 yt-dlp")
                opts = {"quiet": True, "no_warnings": True}
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(f"https://www.bilibili.com/bangumi/play/ss{ssid}", download=False)
                    if not info:
                        run_on_main(lambda: self.logger.log("番剧解析失败"))
                        return
                    entries = info.get('entries', [])
                    if not entries:
                        run_on_main(lambda: self.logger.log("该番剧没有视频"))
                        return
                    video_list = [{
                        "url": ep.get('webpage_url') or ep.get('url'),
                        "title": ep.get('title', '未知分P'),
                        "duration": ep.get('duration', 0),
                        "thumbnail": ep.get('thumbnail', ''),
                        "view_count": 0, "like_count": 0, "favorite_count": 0,
                        "publish_time": ep.get('upload_date', ''),
                        "uploader": info.get('uploader', '番剧')
                    } for ep in entries]
            if not video_list:
                run_on_main(lambda: self.logger.log("该番剧没有视频"))
                return
            run_on_main(lambda n=len(video_list): self.logger.log(f"已加载 {n} 个番剧分集"))
            run_on_main(lambda: self.show_episode_select(video_list))
        except Exception as e:
            run_on_main(lambda err=e: self.logger.log(f"加载番剧视频失败：{str(err)}"))

    def _add_done(self, success, msg):
        self.add_btn.setEnabled(True)
        self.add_btn.setText(tr("解析"))
        if success:
            self.logger.log(msg)
        else:
            self.logger.log(f"添加失败：{msg}")

    # ---------- 解析下拉菜单 / 批量解析 ----------
    def _open_parse_menu(self):
        try:
            menu = QMenu(self.window)
            menu.addAction(tr("批量解析（一行一个链接，自动识别类型）"), self.open_batch_parse)
            menu.exec(self.parse_dropdown.mapToGlobal(self.parse_dropdown.rect().bottomLeft()))
        except Exception:
            pass

    def open_batch_parse(self):
        BatchParseDialog(self.window, on_parse=self.batch_parse_links).exec()

    def batch_parse_links(self, lines):
        if not lines:
            self.logger.log("批量解析：没有有效链接")
            return
        threading.Thread(target=self._batch_parse_thread, args=(lines,), daemon=True).start()

    def _batch_parse_thread(self, links):
        # 有分集容器（番剧/课程/合集/多分P）按链接建段，供后续顺序选集；
        # 无分集视频汇总；可翻页来源各自弹「按需分页」选择框。
        episodic = []             # [(url, title, vlist)]，每项一个分集容器
        normals = []              # 无分集视频
        pending_dialogs = []      # (title, fetch)
        failed = 0
        for raw in links:
            url = resolve_short_url(raw) or raw
            try:
                vlist, title, err, ep_like, fetch = self._resolve_videos(url)
                if err or (not vlist and fetch is None):
                    failed += 1
                    self.logger.log(f"批量解析失败：{raw}")
                    continue
                if fetch is not None:
                    pending_dialogs.append((title, fetch))
                elif ep_like and vlist:
                    # 有分集容器：作为一个段，复用已解析结果
                    episodic.append((url, title or url, list(vlist)))
                elif vlist:
                    normals.extend(vlist)
            except Exception as e:
                failed += 1
                self.logger.log(f"批量解析失败：{raw} {e}")
        if failed:
            self.logger.log(f"批量解析：{failed} 个链接解析失败")

        # 有分集容器 → 顺序选集（内联页适配）：逐个让用户勾选，底部「上一个/下一个」；
        # 无分集视频随最后一段一起入队。多段或混合类型都会进入顺序流程。
        if episodic:
            containers = [{"url": u, "title": t, "_preloaded_episodes": v}
                          for u, t, v in episodic]
            self.logger.log(
                f"批量解析：{len(containers)} 个分集容器进入顺序选集，"
                f"{len(normals)} 个普通视频")
            run_on_main(lambda: self._start_sequential_selection(containers, normals))
        elif normals:
            self.logger.log(f"批量解析：共 {len(normals)} 个视频，请在弹窗中勾选")
            run_on_main(lambda v=list(normals): self.show_video_select(v))
        # 可翻页来源各自弹统一的「按需分页」选择框
        for title, fetch in pending_dialogs:
            run_on_main(lambda t=title, f=fetch: self._pull_all_and_show(t, f))
        if not episodic and not normals and not pending_dialogs and not failed:
            self.logger.log("批量解析：未获取到任何视频")

    def open_settings(self):
        # 设置窗口基于 qfluentwidgets.MSFluentWindow（modeless，自带抽屉式切换动画）。
        # 懒加载，避免在未打开设置时引入 qfluentwidgets。
        from ui.settings_window import SettingsWindow
        if getattr(self, "settings_window", None) is not None:
            try:
                if not self.settings_window.isHidden():
                    bring_to_foreground(self.settings_window)
                    return
            except Exception:
                pass
        self.settings_window = SettingsWindow(
            self.window, self.config, self.on_language_change,
            self.on_settings_changed, self._preview_theme,
            on_open_logs=self.open_log_window,
            on_stay_on_top=self._apply_stay_on_top)
        # 居中到主窗口：默认 show() 由窗口系统级联定位，会偏左上，需手动居中
        pw = self.window
        self.settings_window.move(
            pw.x() + (pw.width() - self.settings_window.width()) // 2,
            pw.y() + (pw.height() - self.settings_window.height()) // 2)
        self.settings_window.show()
        # 独立窗口用 bring_to_foreground 抢焦点，避免裸 raise_() 的前台锁与「叮」声。
        bring_to_foreground(self.settings_window)

    # ---------- 开机自动检查更新（参照 ClassIsland 更新逻辑与界面）----------
    def _maybe_auto_check_update(self):
        """按 update_mode 配置在后台静默检查更新（never 模式跳过）。"""
        from utils.updater import UpdateService, UpdateStatus, UPDATE_MODE_NEVER
        if self.config.get("update_mode", "notify") == UPDATE_MODE_NEVER:
            return
        svc = UpdateService(self.config)
        try:
            svc.check_for_updates(
                self.config.get("update_channel", "stable"),
                on_result=self._on_auto_update_result,
                on_error=self._on_auto_update_error)
        except Exception:
            pass

    def _on_auto_update_result(self, status, info):
        from utils.updater import (
            UpdateStatus, UPDATE_MODE_NOTIFY, UPDATE_MODE_DOWNLOAD, UPDATE_MODE_INSTALL,
        )
        if status != UpdateStatus.AVAILABLE or info is None:
            return
        mode = self.config.get("update_mode", "notify")
        title = tr("发现新版本 {}").format(info.version)
        message = tr("点击查看更新详情或下载。")
        # 「通知」模式：弹出 Windows 系统通知（托盘气泡），点击可打开更新详情；
        # 系统通知不可用（托盘被禁用 / 不支持）时回退到应用内 InfoBar，避免完全收不到提醒。
        if mode == UPDATE_MODE_NOTIFY:
            sent = False
            try:
                from utils.helpers import send_windows_notification
                sent = send_windows_notification(
                    title, message, duration=8,
                    on_clicked=lambda: self._open_update_dialog(info))
            except Exception:
                pass
            if not sent:
                try:
                    from qfluentwidgets import InfoBar, InfoBarPosition
                    from PySide6.QtWidgets import QPushButton
                    bar = InfoBar.info(
                        title, message, parent=self.window,
                        position=InfoBarPosition.TOP, duration=8000)
                    btn = QPushButton(tr("查看"))
                    btn.clicked.connect(lambda: self._open_update_dialog(info))
                    bar.addWidget(btn)
                except Exception:
                    pass
            return
        # 下载 / 安装模式：应用内顶部提示引导 + 发现即自动下载
        try:
            from qfluentwidgets import InfoBar, InfoBarPosition
            from PySide6.QtWidgets import QPushButton
            bar = InfoBar.info(
                title, message,
                parent=self.window, position=InfoBarPosition.TOP, duration=8000)
            btn = QPushButton(tr("查看"))
            btn.clicked.connect(lambda: self._open_update_dialog(info))
            bar.addWidget(btn)
        except Exception:
            pass
        if mode in (UPDATE_MODE_DOWNLOAD, UPDATE_MODE_INSTALL):
            self._auto_download_update(info)

    def _on_auto_update_error(self, e):
        # 静默失败：自动检查不应打扰用户
        pass

    def _open_update_dialog(self, info):
        from ui.update_dialog import UpdateDialog
        from utils.updater import UpdateService
        svc = UpdateService(self.config)
        UpdateDialog(self.window, info, svc).exec()

    def _auto_download_update(self, info):
        import os
        import tempfile
        from utils.updater import UpdateService
        asset = info.default_asset
        if asset is None:
            return
        dest = os.path.join(tempfile.gettempdir(), "BilibiliDownloaderUpdate")
        try:
            svc = UpdateService(self.config)
            svc.download_asset(asset, dest,
                               on_done=self._on_auto_download_done,
                               on_error=lambda e: None)
        except Exception:
            pass

    def _on_auto_download_done(self, path):
        # Windows 系统通知：下载完成后即使用户最小化也能看到
        try:
            from utils.helpers import send_windows_notification
            send_windows_notification(
                tr("更新已下载"), tr("点击运行安装程序完成更新。"), duration=8,
                on_clicked=lambda: self._update_open_path(path))
        except Exception:
            pass
        try:
            from qfluentwidgets import InfoBar, InfoBarPosition
            from PySide6.QtWidgets import QPushButton
            bar = InfoBar.success(
                tr("更新已下载"), tr("点击运行安装程序完成更新。"),
                parent=self.window, position=InfoBarPosition.TOP, duration=10000)
            btn = QPushButton(tr("运行安装程序") if path.lower().endswith(".exe")
                             else tr("打开下载文件夹"))
            btn.clicked.connect(lambda: self._update_open_path(path))
            bar.addWidget(btn)
        except Exception:
            pass

    def _update_open_path(self, path):
        import os
        from PySide6.QtGui import QDesktopServices, QUrl
        if path.lower().endswith(".exe") and os.name == "nt":
            try:
                os.startfile(path)
                return
            except Exception:
                pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))

    def open_login(self):
        def on_success():
            try:
                self.sidebar.refresh()
            except Exception:
                pass
            try:
                self.update_login_hint()
            except Exception:
                pass
            try:
                self.logger.log(f"登录成功：{self.api.nickname}")
            except Exception:
                pass
            # 每次登录成功后都弹出温馨提示（标题含用户名，正文首句固定）
            self._show_login_welcome()
            # 首次登录成功后展示一次「接口频率限制」提醒（持久化，之后不再弹）
            self._maybe_show_login_api_warning()
        LoginDialog(self.window, self.api, on_success=on_success).exec()

    # ---------- 登录成功：温馨提示（每次登录都弹）----------
    def _show_login_welcome(self):
        """每次登录成功后弹出的温馨提示。

        标题格式：``欢迎，（用户名）!(*^@^*)``；正文首句固定为 ``欢迎使用bilibildownloader!``。
        """
        name = (getattr(self.api, "nickname", None)
                or self.config.get("last_login_name", None)
                or tr("用户"))
        title = tr("欢迎，{}!(*^@^*)").format(name)
        body = "\n\n".join((
            tr("欢迎使用bilibildownloader!"),
            tr("已为你刷新登录态，祝你下载愉快～"),
            tr("《用户协议》要点"),
            tr("本软件仅供个人学习、研究与非商业用途，不得用于公开传播、分享、转售或牟利。"),
            tr("请仅访问本人账号已获授权的内容；不得绕过付费、会员限制或技术保护措施。"),
            tr("禁止批量抓取、未经授权再分发，或违反目标平台服务条款的行为。"),
            tr("使用本软件及其获取内容所产生的责任与风险由使用者承担。"),
            tr("完整协议可在「关于」中的「用户协议」查看。"),
        ))
        try:
            msg_info(self.window, body, title)
        except Exception as e:  # noqa: BLE001
            try:
                self.logger.log(f"登录欢迎弹窗失败：{e}")
            except Exception:
                pass

    # ---------- 首次登录：接口频率限制警告（仅展示一次）----------
    def _maybe_show_login_api_warning(self):
        """登录成功后展示一次 B 站接口频率限制提醒，由 login_api_warned 持久化避免重复弹窗。"""
        if self.config.get("login_api_warned", False):
            return
        try:
            msg_warn(
                self.window,
                tr("登录成功！温馨提示：B 站接口存在频率限制，短时间内大量解析或请求可能触发风控，"
                   "导致接口失败甚至 IP 封禁。请适度使用，避免频繁批量操作。"),
                tr("温馨提示"),
            )
            self.config.set("login_api_warned", True)
        except Exception as e:
            self.logger.log(f"首次登录警告弹窗失败：{e}")

    def open_about(self):
        AboutDialog(self.window, self.config).exec()

    def on_settings_changed(self):
        self.apply_theme_from_config()
        self.api.set_user_agent(self.config.get("user_agent", ""))
        self._apply_mica()
        if self.config.get("monitor_clipboard", False):
            self._on_clipboard_changed()
        self.logger.log("设置已更新")

    def _apply_mica(self):
        if sys.platform != "win32" or sys.getwindowsversion().build < 22621:
            return
        try:
            import ctypes
            value = ctypes.c_int(
                2 if self.config.get("mica_effect", False) else 1)
            result = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                int(self.window.winId()), 38, ctypes.byref(value), ctypes.sizeof(value))
            if result != 0:
                self.logger.log(f"应用 Mica 窗口效果失败：HRESULT {result:#x}")
        except (AttributeError, OSError, TypeError, ValueError) as exc:
            self.logger.log(f"应用 Mica 窗口效果失败：{exc}")

    def apply_theme_from_config(self):
        # 合并应用强调色+明暗避免双倍 re-polish；"system" 跟随 Windows，配合轮询自动切换。
        from ui.theme import apply_theme
        changed = apply_theme(self.config.get("accent_color", DEFAULT_ACCENT),
                              self.config.get("appearance", "dark"))
        # 导航栏图标随明暗/强调色自绘，主题变化后强制重绘
        if changed and getattr(self, "sidebar", None) is not None:
            self.sidebar.update()
        self.parse_dropdown.setIcon(FluentIcon.CHEVRON_DOWN_MED.icon())

    def _preview_theme(self, values):
        if values is None:
            self.apply_theme_from_config()
            return
        if "accent" in values:
            set_accent(values["accent"])
        if "appearance" in values:
            apply_appearance(values["appearance"])
        self.parse_dropdown.setIcon(FluentIcon.CHEVRON_DOWN_MED.icon())
        if getattr(self, "sidebar", None) is not None:
            self.sidebar.update()

    def on_nav_click(self, nav_type, data):
        # 在导航栏中高亮当前项（非导航项如 logout 会被忽略）
        if getattr(self, "sidebar", None) is not None:
            self.sidebar.setCurrentItem(nav_type)
        if nav_type == "folder":
            self.load_folder_videos(data)
        elif nav_type == "toview":
            self.load_toview()
        elif nav_type == "history":
            self.load_history()
        elif nav_type == "logout":
            self.logout()
        elif nav_type == "login_changed":
            self.update_login_hint()
        elif nav_type == "following":
            self.load_following()
        elif nav_type == "season":
            self.load_season_list()
        elif nav_type == "popular":
            self.load_popular()
        elif nav_type == "ranking":
            self.load_ranking()
        elif nav_type == "search":
            self.open_search()
        elif nav_type == "music":
            self.open_music_search()
        elif nav_type == "live_center":
            self.open_live_center()
        elif nav_type == "feedback":
            self._switch_to(self.feedback_page)

    def load_folder_videos(self, media_id, folder_title=None):
        # media_id 为 None 时先让用户选收藏夹再拉取；folder_title 用于页头标题。
        if not media_id:
            self._select_favorite_folder()
            return
        self.logger.log(f"加载收藏夹视频列表（media_id={media_id}）...")
        def fetch(pn, ps):
            res = self.api.get_favorite_list(media_id, pn=pn, ps=ps) or {}
            items = self._map_folder_items(res.get("items", []))
            self.api.enrich_videos(items)
            total = res.get("total", 0)
            total_pages = (total + ps - 1) // ps if total else None
            return items, res.get("has_more", False), total_pages
        self.browse_page.set_on_confirm(self._browse_confirm)
        self.browse_page.configure_paginated(
            folder_title or "收藏夹", fetch, ps=20,
            empty_msg="收藏夹为空，没有可下载的视频")
        self._switch_to(self.browse_page)

    def _select_favorite_folder(self):
        if not getattr(self.api, 'uid', None):
            msg_warn(self.window, tr("登录后才能查看收藏夹"), tr("未登录"))
            return
        # 2.1.0：不再弹子窗口，直接切换到主界面内的收藏夹选择页
        self.favfolder_page.load()
        self._switch_to(self.favfolder_page)

    def _map_folder_items(self, raw):
        video_list = []
        for v in raw:
            bvid = v.get("bvid")
            if not bvid:
                continue
            video_list.append({
                "url": f"https://www.bilibili.com/video/{bvid}",
                "title": v.get("title", "未知标题"),
                "duration": duration_to_seconds(v.get("duration", 0)),
                "thumbnail": v.get("thumbnail") or v.get("pic") or "",
                "view_count": v.get("play", 0) or 0,
                "like_count": v.get("like", 0) or 0,
                "favorite_count": v.get("fav", 0) or 0,
                "publish_time": v.get("publish_time") or self.api.format_timestamp(v.get("pubdate") or v.get("ctime")),
                "favorite_time": v.get("favorite_time", ""),
            })
        return video_list

    def load_history(self):
        if not getattr(self.api, 'uid', None):
            msg_warn(self.window, tr("登录后才能查看历史记录"), tr("未登录"))
            return
        self.logger.log("加载浏览历史记录...")
        def fetch(pn, ps):
            res = self.api.get_history_search(pn=pn, ps=ps) or {}
            items = self._map_history_items(res.get("items", []))
            self.api.enrich_videos(items)
            total = res.get("total", 0)
            total_pages = (total + ps - 1) // ps if total else None
            return items, res.get("has_more", False), total_pages
        # 2.1.0：历史记录内联到主界面（不再弹分页选择子窗口）
        self.browse_page.set_on_confirm(self._browse_confirm)
        self.browse_page.configure_paginated(
            "历史记录", fetch, ps=20,
            empty_msg="历史记录为空，没有可下载的视频")
        self._switch_to(self.browse_page)

    def _map_history_items(self, raw):
        video_list = []
        for item in raw:
            hist = item.get("history", {})
            bvid = hist.get("bvid") or item.get("bvid")
            if not bvid:
                continue
            title = item.get("title", "未知标题")
            cover = item.get("cover", "")
            view_at = item.get("view_at") or hist.get("view_at")
            pub_time = ""
            if view_at:
                try:
                    from datetime import datetime
                    pub_time = datetime.fromtimestamp(view_at).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    pass
            video_list.append({
                "url": f"https://www.bilibili.com/video/{bvid}",
                "title": title, "duration": 0, "thumbnail": cover,
                "view_count": 0, "like_count": 0, "favorite_count": 0,
                "publish_time": pub_time,
            })
        return video_list

    def load_following(self):
        if not getattr(self.api, 'uid', None):
            msg_warn(self.window, tr("请先登录以查看关注列表"), tr("未登录"))
            return
        self.logger.log("加载关注列表...")
        threading.Thread(target=self._load_following_thread, daemon=True).start()

    def _load_following_thread(self):
        try:
            follows = self.api.get_following_list()
            if not follows:
                run_on_main(lambda: (self.logger.log("关注列表为空"),
                                              msg_info(self.window, tr("关注列表为空"), tr("提示"))))
                return
            run_on_main(lambda: self.show_following_dialog(follows))
        except Exception as e:
            run_on_main(lambda err=e: (self.logger.log(f"加载关注列表失败：{str(err)}"),
                                                 msg_error(self.window, tr("加载关注列表失败：{}").format(str(err)), tr("错误"))))

    def show_following_dialog(self, follows):
        if not follows:
            self.logger.log("关注列表为空")
            msg_info(self.window, tr("关注列表为空"), tr("提示"))
            return
        # 2.1.0：关注列表内联到主界面
        self.following_page.set_data(follows)
        self._switch_to(self.following_page)

    def load_uploader_videos(self, mid, name=None):
        self.logger.log(f"加载UP主空间视频... (mid={mid})")
        def fetch(pn, ps):
            res = self.api.get_uploader_videos(mid, pn=pn, ps=ps) or {}
            items = res.get("items", []) or []
            self.api.enrich_videos(items)
            total = res.get("total", 0)
            total_pages = (total + ps - 1) // ps if total else None
            return items, res.get("has_more", False), total_pages
        self.browse_page.set_on_confirm(self._browse_confirm)
        title_key = "“{}”的个人空间" if name else "UP主空间"
        self.browse_page.configure_paginated(
            title_key, fetch, ps=30,
            empty_msg="该UP主暂无可下载视频")
        if name:
            self.browse_page.set_header_title(title_key, name)
        self._switch_to(self.browse_page)

    def load_season_list(self):
        if not getattr(self.api, 'uid', None):
            msg_warn(self.window, tr("请先登录以查看追番列表"), tr("未登录"))
            return
        if getattr(self, "_season_list_loading", False):
            return
        self._season_list_loading = True
        self.logger.log("加载追番列表...")
        try:
            threading.Thread(target=self._load_season_thread, daemon=True).start()
        except Exception:
            self._season_list_loading = False
            raise

    def _load_season_thread(self):
        try:
            video_list = self.api.get_season_list()
            run_on_main(lambda result=video_list: self._on_season_list_loaded(result))
        except Exception as e:
            run_on_main(lambda err=e: self._on_season_list_failed(err))

    def _on_season_list_loaded(self, season_list):
        try:
            self.show_season_select(season_list)
        finally:
            self._season_list_loading = False

    def _on_season_list_failed(self, error):
        try:
            self.logger.log(f"加载追番列表失败：{str(error)}")
            msg_error(self.window,
                      tr("加载追番列表失败：{}").format(str(error)), tr("错误"))
        finally:
            self._season_list_loading = False

    def load_toview(self):
        if not getattr(self.api, 'uid', None):
            msg_warn(self.window, tr("请先登录B站账号，否则无法获取稍后再看列表。"), tr("未登录"))
            return
        self.logger.log("加载稍后再看列表...")
        def fetch(pn, ps):
            res = self.api.get_toview(pn=pn, ps=ps) or {}
            items = self._map_toview_items(res.get("items", []))
            self.api.enrich_videos(items)
            total = res.get("total", 0)
            total_pages = (total + ps - 1) // ps if total else None
            return items, res.get("has_more", False), total_pages
        self.browse_page.set_on_confirm(self._browse_confirm)
        self.browse_page.configure_paginated(
            "稍后再看", fetch, ps=20,
            empty_msg="稍后再看列表为空，没有可下载的视频")
        self._switch_to(self.browse_page)

    def _map_toview_items(self, raw):
        video_list = []
        for v in raw:
            bvid = v.get("bvid")
            if not bvid:
                continue
            video_list.append({
                "url": f"https://www.bilibili.com/video/{bvid}",
                "title": v.get("title", "未知标题"),
                "duration": duration_to_seconds(v.get("duration", 0)),
                "thumbnail": v.get("thumbnail") or v.get("cover") or v.get("pic") or "",
                "view_count": 0, "like_count": 0, "favorite_count": 0,
                "publish_time": v.get("publish_time") or self.api.format_timestamp(v.get("view_at") or v.get("pubdate") or v.get("ctime")),
            })
        return video_list

    def load_popular(self):
        self.logger.log("加载每周必看（最新一期）...")
        self.browse_page.set_on_confirm(self._browse_confirm)
        self.browse_page.configure_oneshot("每周必看")
        seq = self.browse_page.current_seq()
        self._switch_to(self.browse_page)
        def _worker():
            try:
                video_list = self.api.get_popular_weekly()
                if not self.browse_page.is_current(seq):
                    return  # 用户已切走，丢弃过期结果
                if not video_list:
                    run_on_main(lambda: self.browse_page.set_loading(
                        False, message_key="每周必看为空或获取失败")
                        if self.browse_page.is_current(seq) else None)
                    return
                self.api.enrich_videos(video_list)
                run_on_main(lambda n=len(video_list): self.logger.log(
                    f"已加载 {n} 个每周必看视频"))
                run_on_main(lambda: self.browse_page.fill(video_list)
                            if self.browse_page.is_current(seq) else None)
            except Exception as e:
                run_on_main(lambda err=str(e): self.browse_page.show_error(
                    "", "加载每周必看失败：{}", err)
                    if self.browse_page.is_current(seq) else None)
        threading.Thread(target=_worker, daemon=True).start()

    def load_ranking(self):
        self.logger.log("加载排行榜（全站）...")
        self.browse_page.set_on_confirm(self._browse_confirm)
        self.browse_page.configure_oneshot("排行榜")
        seq = self.browse_page.current_seq()
        self._switch_to(self.browse_page)
        def _worker():
            try:
                video_list = self.api.get_ranking(rid=0)
                if not self.browse_page.is_current(seq):
                    return  # 用户已切走，丢弃过期结果，避免与新页面视频重叠串台
                if not video_list:
                    run_on_main(lambda: self.browse_page.set_loading(
                        False, message_key="排行榜为空或获取失败")
                        if self.browse_page.is_current(seq) else None)
                    return
                self.api.enrich_videos(video_list)
                run_on_main(lambda n=len(video_list): self.logger.log(
                    f"已加载 {n} 个排行榜视频"))
                run_on_main(lambda: self.browse_page.fill(video_list)
                            if self.browse_page.is_current(seq) else None)
            except Exception as e:
                run_on_main(lambda err=str(e): self.browse_page.show_error(
                    "", "加载排行榜失败：{}", err)
                    if self.browse_page.is_current(seq) else None)
        threading.Thread(target=_worker, daemon=True).start()

    def _record_history(self, video_list, source="manual"):
        if not self.config.get("parse_history", True):
            return
        try:
            for item in video_list:
                add_history_entry(
                    item.get("url", ""),
                    item.get("title", "") or (video_list[0].get("title", "") if video_list else ""),
                    source=source)
        except Exception:
            pass

    def _do_enqueue(self, video_list):
        """真正把视频列表写入下载队列（不含可用性检查）。"""
        if not video_list:
            return
        self._record_history(video_list, source="manual")
        tasks = []
        for item in video_list:
            tasks.append((
                item.get("url", ""), item.get("title", ""), item.get("duration", 0),
                item.get("publish_time", ""), item.get("view_count", 0),
                item.get("like_count", 0), item.get("favorite_count", 0),
                item.get("thumbnail", ""), item.get("uploader", ""), item.get("category", ""),
                item.get("number", item.get("index", ""))))
        duplicate_mode = self.config.get("duplicate_download_resolution", "skip")
        allow_duplicates = duplicate_mode == "allow"
        if duplicate_mode == "ask" and self.engine.has_active_duplicates(tasks):
            allow_duplicates = msg_confirm(
                self.window,
                tr("队列中已有相同链接的任务，是否仍然添加？"),
                tr("重复下载"),
                ok_text=tr("仍然添加"),
                cancel_text=tr("跳过重复项"),
            )
        add_cnt = self.engine.add_tasks_batch(tasks, allow_duplicates=allow_duplicates)
        self.logger.log(f"已添加 {add_cnt} 个视频到下载队列")
        self._on_queue_status(self.engine.queue)

    def _enqueue_with_check(self, video_list):
        """入队前按设置检查可用性：跳过失效 / 无权视频并弹窗，其余正常入队。

        检查在后台线程进行（并发请求 WBI 视频信息），不阻塞 UI；结果回主线程
        弹窗 + 入队。网络异常导致的检查失败会保守放行，不误伤正常视频。
        """
        if not video_list:
            return
        if not self.config.get("check_video_availability", True):
            self._do_enqueue(video_list)
            return
        self.logger.log(f"入队前检查 {len(video_list)} 个视频的可用性...")

        def worker():
            try:
                problems = self.api.check_videos_availability(video_list)
            except Exception as e:
                self.logger.log(f"可用性检查异常，跳过检查直接入队：{e}")
                run_on_main(lambda: self._do_enqueue(video_list))
                return
            if not problems:
                run_on_main(lambda: self._do_enqueue(video_list))
                return

            bad_indices = {p['index'] for p in problems}
            good = [v for i, v in enumerate(video_list) if i not in bad_indices]

            def finish():
                # 全部被跳过的视频放进只读滚动框，弹窗高度封顶
                lines = [f"• {p['title']}：{tr(p['reason'])}" for p in problems]
                intro = tr("检测到 {} 个视频无权获取或已失效，已跳过：").format(len(problems))
                msg_warn_scrollable(self.window, intro, lines, tr("部分视频已跳过"))
                self.logger.log(f"可用性检查跳过 {len(problems)} 个视频，入队 {len(good)} 个")
                if good:
                    self._do_enqueue(good)

            run_on_main(finish)

        threading.Thread(target=worker, daemon=True).start()

    def _add_videos_direct(self, video_list):
        self._enqueue_with_check(video_list)

    def _open_search_page(self, source="all"):
        """综合搜索与 bilibili音乐 本质相同（WBI 视频搜索），合并为同一搜索页，
        通过来源下拉切换；侧边栏两个入口都进入此页并选中对应来源。
        """
        self.browse_page.set_on_confirm(self._route_search_selected)
        self.browse_page.configure_search(
            "搜索 B站", self.api.get_search_results,
            "输入关键词后回车或点击搜索",
            source_key=source,
            source_choices=[
                ("all", "搜索 B站", self.api.get_search_results),
                ("music", "bilibili音乐", self.api.get_music_search_results),
            ])
        # 两个来源共用同一联想接口（联想词为通用热词）
        self.browse_page.set_suggest_fn(self.api.get_search_suggest)
        self._switch_to(self.browse_page)

    def open_search(self):
        self._open_search_page("all")

    def open_music_search(self):
        self._open_search_page("music")

    def _route_search_selected(self, selected):
        if not selected:
            self.logger.log("未勾选任何结果")
            return
        videos, segments = [], []
        for s in selected:
            if s.get("type") == "user" or self._is_episode_container(s):
                # UP主空间与有分集容器都作为「待选择段」，进入顺序选集流程。
                segments.append(s)
            else:
                videos.append(s)
        if not segments:
            # 纯无分集视频：维持原行为，直接入队回首页。
            self._add_selected_to_queue(videos)
            self._show_home()
            return
        # 单个段且无其它视频：沿用各自的单段入口（保留既有习惯），
        # 但 UP主空间入口会带上名称作为内联标题。
        if len(segments) == 1 and not videos:
            only = segments[0]
            if only.get("type") == "user":
                self.load_uploader_videos(only.get("mid"),
                                          name=only.get("title") or only.get("uploader"))
            else:
                self._resolve_container_to_episodes(only)
            return
        # 多段 / 混合类型（UP主 + 视频 / 番剧 + 视频）：顺序选集，
        # 底部按钮切换为「上一个 / 下一个」，全部选完统一入队。
        self._start_sequential_selection(segments, videos)

    def _add_videos_via_options(self, video_list):
        if not video_list:
            return
        self._on_videos_selected(video_list)

    # ========== 选择对话框 ==========
    def _pull_all_and_show(self, title, fetch, ps=30, skip_if_empty_msg=None):
        """打开分页选择对话框：立即弹窗，仅先拉第 1 页，后续按需翻页拉取。

        原先是「拉完全部再弹窗」，数据多时弹窗空白很久、体验差；现改为
        PaginatedSelectDialog，构造即显示，上/下一页或跳转时才拉对应页。
        fetch 回调返回 (items, has_more)，已在各调用点内部完成 enrich_videos。

        skip_if_empty_msg: 非空时做「空预检」——先拉第 1 页，若为空则**不弹列表窗**，
        直接提示 skip_if_empty_msg 并结束；仅非空时才打开分页选择框。
        用于收藏夹/稍后再看/历史记录：列表为空时没必要弹出一个空窗口。
        """
        if skip_if_empty_msg is None:
            self.logger.log(f"打开「{title}」分页选择（每页 {ps} 条，按需拉取）")
            dlg = PaginatedSelectDialog(
                self.window, fetch, ps,
                on_confirm=self._on_videos_selected,
                title=title,
            )
            dlg.set_add_text_resolver(self._resolve_add_text)
            dlg.exec()
            return

        # 空预检：先拉第 1 页，空则不弹列表窗
        self.logger.log(f"预检「{title}」是否为空...")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        def _work():
            try:
                res = fetch(1, ps)
            except Exception as e:
                run_on_main(lambda err=str(e): self._precheck_fail(title, err))
                return
            if res is None:
                items = []
            elif isinstance(res, tuple):
                items = (res[0] or []) if len(res) >= 1 else []
            else:
                items = res or []
            run_on_main(lambda: self._precheck_done(title, fetch, ps, items, skip_if_empty_msg))
        threading.Thread(target=_work, daemon=True).start()

    def _precheck_fail(self, title, err):
        QApplication.restoreOverrideCursor()
        self.logger.log(f"预检「{title}」失败：{err}")
        msg_error(self.window, tr("加载{title}失败：{err}").format(title=title, err=err))

    def _precheck_done(self, title, fetch, ps, items, empty_msg):
        QApplication.restoreOverrideCursor()
        if not items:
            self.logger.log(f"「{title}」为空，不弹列表窗")
            msg_info(self.window, empty_msg, tr("提示"))
            return
        self.logger.log(f"打开「{title}」分页选择（每页 {ps} 条，按需拉取）")
        dlg = PaginatedSelectDialog(
            self.window, fetch, ps,
            on_confirm=self._on_videos_selected,
            title=title,
        )
        dlg.set_add_text_resolver(self._resolve_add_text)
        dlg.exec()

    def show_video_select(self, video_list):
        if not video_list:
            self.logger.log("该分类下无视频")
            msg_info(self.window, tr("该分类下无视频"), tr("提示"))
            return
        self.browse_page.set_on_confirm(self._browse_confirm)
        self.browse_page.configure_oneshot("选择视频")
        self._switch_to(self.browse_page)
        self.browse_page.fill(video_list)

    def show_episode_select(self, episode_list, parent_title=None):
        if not episode_list:
            self.logger.log("该分类下无分集")
            msg_info(self.window, tr("该分类下无分集"), tr("提示"))
            return
        for item in episode_list:
            item.setdefault("_auto_select_group", "bangumi")
            item.setdefault("_auto_select_target", False)
        # 2.1.0：分集选择内联到主界面；标题显示所属视频标题（如有）
        self.browse_page.set_on_confirm(self._browse_confirm)
        if parent_title:
            title_key = "选择你想下载“{}”的分集"
            self.browse_page.configure_oneshot(title_key)
            self.browse_page.set_header_title(title_key, parent_title)
        else:
            self.browse_page.configure_oneshot("选择分集")
        self._switch_to(self.browse_page)
        self.browse_page.fill(episode_list)

    def show_season_select(self, season_list):
        if not season_list:
            self.logger.log("追番列表为空")
            msg_info(self.window, tr("追番列表为空"), tr("提示"))
            return
        # 2.1.0：追番选择内联到主界面；确认后展开分集（再次内联切换）
        self.browse_page.set_on_confirm(self._expand_seasons_to_episodes)
        self.browse_page.configure_oneshot("我的追番")
        self._switch_to(self.browse_page)
        self.browse_page.fill(season_list)

    def _expand_seasons_to_episodes(self, series_list):
        series_list = list(series_list)
        self.logger.log(f"正在解析 {len(series_list)} 个番剧的分集…")
        total = len(series_list)

        def worker():
            all_episodes = []
            failed = []
            for s in series_list:
                sid = s.get("season_id")
                season_kind = "ss"
                if not sid:
                    m = re.search(r"(ss|md|season_id[=/])(\d+)", s.get("url", ""))
                    if m:
                        season_kind, sid = m.group(1), m.group(2)
                if not sid:
                    failed.append(s.get("title", "未知番剧"))
                    continue
                try:
                    if season_kind == "md":
                        eps = self.api.get_season_episodes(mdid=sid)
                    else:
                        eps = self.api.get_season_episodes(ssid=sid)
                except Exception as e:
                    failed.append(f"{s.get('title', '')}: {e}")
                    continue
                if not eps:
                    failed.append(s.get("title", "未知番剧"))
                    continue
                all_episodes.extend(eps)
            if not all_episodes:
                def _show_error():
                    self.logger.log("未解析到任何分集")
                    detail = "（" + "，".join(str(f) for f in failed) + "）" if failed else ""
                    msg_error(self.window, tr("未解析到任何分集") + detail, tr("错误"))
                run_on_main(_show_error)
                return
            self.logger.log(f"已汇总 {len(all_episodes)} 个分集（来自 {total} 个番剧）")
            parent = (series_list[0].get("title") if len(series_list) == 1 else None)
            run_on_main(lambda p=parent: self.show_episode_select(all_episodes, parent_title=p))

        threading.Thread(target=worker, daemon=True).start()

    def _on_videos_selected(self, selected):
        if not selected:
            self.logger.log("未勾选任何视频")
            return
        # 选择视频/分集后，按设置决定是否弹出「下载选项」对话框（参照 bili23）
        if self.config.get("show_download_options_dialog", True):
            DownloadOptionsDialog(
                self.window, self.config, len(selected),
                on_confirm=lambda: self._add_selected_to_queue(selected),
            ).exec()
        else:
            self._add_selected_to_queue(selected)

    def _add_selected_to_queue(self, selected):
        self._enqueue_with_check(selected)

    def _nav_load_done(self, msg):
        self.logger.log(msg)
        self._on_queue_status(self.engine.queue)

    def logout(self):
        self.api.uid = None
        self.api.nickname = None
        self.api.session.cookies.clear()
        try:
            if os.path.exists("cookies.txt"):
                os.remove("cookies.txt")
                self.logger.log("已删除 cookies.txt")
        except Exception as e:
            self.logger.log(f"删除 cookies.txt 失败：{e}")
        self.sidebar.refresh()
        self.logger.log("已登出")
        self.update_login_hint()

    def update_login_hint(self):
        try:
            if getattr(self, "sidebar", None) is not None:
                self.sidebar.refresh()
        except Exception:
            pass

    def open_live_recorder(self):
        """打开直播录制监控窗口（非模态，可随时启停）。无预填目标时由用户手动输入。"""
        self._open_live_record_window(None)

    def _open_live_record_window(self, target=None):
        """打开（或聚焦已存在的）直播录制监控窗口。

        target 可为 room dict / 房间链接 / 房间号；提供则预填并自动开始录制。
        同一 room_id 的窗口只保留一个（已开则聚焦），避免重复录制。
        """
        rid = None
        if target is not None:
            rid = self._resolve_room_id(target)
        if rid is not None and rid in self._live_windows:
            w = self._live_windows[rid]
            if w.isVisible():
                bring_to_foreground(w)
                return
        w = LiveRecordWindow(parent=self.window, api=self.api,
                             config=self.config, logger=self.logger, target=target)

        def remove(r):
            self._live_windows.pop(r, None)
            if w in self._live_manual:
                self._live_manual.remove(w)
        w._registry_remove = remove
        if rid is not None:
            self._live_windows[rid] = w
        else:
            self._live_manual.append(w)  # 保活，避免局部变量回收导致窗口闪退
        w.show()  # 非模态：不阻塞主窗口

    def open_live_center(self):
        # 2.1.0：直播中心内联到主界面
        self._switch_to(self.livecenter_page)
        self.livecenter_page.load_hot()

    # ---------- 直播录制 ----------
    def _resolve_room_id(self, target):
        """从房间链接或纯数字房间号里提取 roomid。"""
        import re
        if isinstance(target, dict):
            return target.get("roomid")
        target = (target or "").strip()
        m = re.search(r"live\.bilibili\.com/?(\d+)", target)
        if m:
            return int(m.group(1))
        m = re.search(r"(\d+)", target)
        return int(m.group(1)) if m else None

    def _start_live_record(self, target):
        """直播中心「录制」按钮的回调：打开监控窗口并自动开始（不弹确认框）。"""
        self._open_live_record_window(target)

    def _open_live_room(self, room):
        room_id = room.get("roomid") if isinstance(room, dict) else None
        if room_id:
            import webbrowser
            webbrowser.open(f"https://live.bilibili.com/{room_id}")

    # ---------- 语言切换 ----------
    def on_language_change(self, lang):
        set_language(lang)
        try:
            self.config.set("language", lang)
        except Exception:
            pass
        self.window.setWindowTitle("BilibiliDownloader")
        retranslate_all()
        try:
            self.refresh_overall_progress()
        except Exception:
            pass
        try:
            self.sidebar.refresh()
            self.sidebar.retranslate()
            self.sidebar.set_language_display(lang)
        except Exception:
            pass
        try:
            self.queue_view.retranslate()
        except Exception:
            pass
        # 2.1.0 内联内容页多语言刷新
        for _pg in (getattr(self, "browse_page", None),
                    getattr(self, "following_page", None),
                    getattr(self, "favfolder_page", None),
                    getattr(self, "livecenter_page", None),
                    getattr(self, "feedback_page", None)):
            if _pg is not None:
                try:
                    _pg.retranslate()
                except Exception:
                    pass
        try:
            self.tray.update_menu()
        except Exception:
            pass

    def run(self):
        # 高分辨率 / 高 DPI 屏幕（如希沃一体机）：首次显示前把窗口尺寸/最小尺寸 clamp 到
        # 可用工作区并居中，避免被任务栏遮挡；仅做一次，托盘恢复时尊重用户已摆放的位置。
        if not self._fitted_once:
            try:
                self._fit_window_to_screen()
            except Exception as e:
                self.logger.log(f"窗口自适应屏幕失败：{e}")
            self._fitted_once = True
        from PySide6.QtWidgets import QSystemTrayIcon
        if (self.config.get("silent_start", False)
                and self.config.get("accepted_terms", False)
                and QSystemTrayIcon.isSystemTrayAvailable()):
            self.window.hide()
            self.tray.hide_window()
        else:
            self.window.show()
        self._apply_mica()
        # 首次启动（尚未同意《用户协议》）先弹协议，不接受则退出
        if not self.config.get("accepted_terms", False):
            QTimer.singleShot(0, self.show_terms_of_use)
            return
        # 已同意过：启动时若已处于登录态且尚未展示过警告，则补一次
        # （覆盖通过 cookies.txt 持久登录、未走「登录」弹窗的情况；仅首次）
        if getattr(self.api, "uid", None):
            QTimer.singleShot(0, self._maybe_show_login_api_warning)
        # 开机自动检查更新（update_mode 为「从不自动更新」时跳过）；延迟启动，
        # 避免与登录态校验、首屏渲染抢占资源（参照 ClassIsland 后台静默检查）。
        QTimer.singleShot(2000, self._maybe_auto_check_update)

    def show_terms_of_use(self):
        """弹出《用户协议》窗口；不接受则退出程序（首次启动场景）。

        从「关于」窗口打开时为只读查看，拒绝/关闭不会退出程序。
        """
        from ui.terms_dialog import TermsOfUseDialog

        # 传入语言切换回调：协议弹窗内点选语言时即时重译主界面并持久化
        dlg = TermsOfUseDialog(self.window, self.config,
                               on_language_change=self.on_language_change)
        if not dlg.exec():
            # 用户不接受使用协议 → 关闭程序
            self.logger.log("用户未接受《用户协议》，程序退出")
            self.quit_app()
            return
        self.logger.log("用户已同意《用户协议》")
        # 同意后续：登录态补一次接口限制警告（仅首次）
        if getattr(self.api, "uid", None):
            QTimer.singleShot(0, self._maybe_show_login_api_warning)
