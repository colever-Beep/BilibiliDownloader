"""设置窗口（qfluentwidgets MSFluentWindow）。

- 左侧：垂直导航（图标 + 文字），对应 bili23 的「垂直布局管理器」。
- 右侧：每个分类一个可滚动卡片组（SettingCardGroup + SettingCard）；切换分类时由
  MSFluentWindow 自带的抽屉式滑入动画呈现，对应 bili23 的「抽屉样式选项模式」。

与旧的 QTabWidget 版等价：保留全部 settings.json 键，并把「外观 / 强调色 / 语言」
的变化实时同步给主窗口（通过构造时传入的回调）。

i18n 约定：可见静态文本一律用 tr() 包裹；配置值 / 选项（"dark" / "1080p" /
"mp4" / "auto_rename" 等）只作为内部存储值，绝不在界面上翻译。
"""
from __future__ import annotations

import copy
import json
import os
import sys

from PySide6.QtCore import Qt, QUrl, QTimer
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QApplication, QFileDialog, QScrollArea, QWidget,
                             QVBoxLayout, QHBoxLayout, QLabel, QDialog,
                             QFormLayout, QDialogButtonBox)

from utils.i18n import tr, LANGUAGES, register
from utils.touch_scroll import enable_touch_scroll
from ui.icons import FluentIcon, icon_pixmap
from ui.theme import get_accent, set_accent
from utils.updater import (
    UpdateService, UpdateStatus, CHANNEL_STABLE, CHANNEL_BETA,
    UPDATE_MODE_NEVER, UPDATE_MODE_NOTIFY, UPDATE_MODE_DOWNLOAD, UPDATE_MODE_INSTALL,
    MIRRORS, MIRROR_GITHUB, MIRROR_CUSTOM,
)
from utils.version import APP_VERSION, GITHUB_HOMEPAGE
from config import DEFAULT_CONFIG

# qfluentwidgets 是本窗口的必需依赖；缺失时本窗口不可用（与 ui.icons 的降级策略一致）。
from qfluentwidgets import (
    MSFluentWindow, NavigationItemPosition, SettingCard, SettingCardGroup,
    SwitchButton, ComboBox, PushButton, PrimaryPushButton, SpinBox, LineEdit,
    ColorPickerButton, PushSettingCard, ExpandGroupSettingCard,
    ProgressBar, TextBrowser, InfoBar, InfoBarPosition,
)
from qfluentwidgets.components.settings.expand_setting_card import GroupWidget


class _ExpandCard(ExpandGroupSettingCard):
    """可展开分组卡（参照 bili23 的 ExpandGroupSettingCard 封装）。

    把一组相关设置收进一张卡片，展开后逐行呈现——替代整页平铺，
    用于「代理设置」这类多字段聚合场景。
    """

    def __init__(self, icon_name, title_key, content_key, parent=None):
        super().__init__(_icon(icon_name), tr(title_key),
                         tr(content_key) if content_key else None, parent)
        self._title_key = title_key
        self._content_key = content_key
        self._rows = []  # (GroupWidget, title_key, content_key)

    def add_row(self, icon_name, title_key, content_key, widget, stretch=0):
        g = GroupWidget(_icon(icon_name), tr(title_key),
                        tr(content_key) if content_key else "", widget, stretch)
        self.addGroupWidget(g)
        self._rows.append((g, title_key, content_key))
        return g

    def retranslate(self):
        _set_title(self, tr(self._title_key))
        if self._content_key:
            _set_content(self, tr(self._content_key))
        for g, tk, ck in self._rows:
            _set_title(g, tr(tk))
            if ck:
                _set_content(g, tr(ck))


def _icon(name):
    """取 FluentIcon 成员，缺失时回退到 SETTING，保证导航/卡片都有图标。"""
    return getattr(FluentIcon, name, FluentIcon.SETTING)


def _set_title(obj, text):
    """按「接口兜底链」设置标题。

    qfluentwidgets 同类部件的接口并不一致：``SettingCard`` 只有 ``setTitle``，
    ``SettingCardGroup`` 只有 ``titleLabel``，``ExpandGroupSettingCard`` 的标题在
    内层 ``card`` 上，``GroupWidget`` 又只有 ``setTitle``。只写其中一种，语言切换
    后就会有一部分标题停留在旧语言（且异常被 try/except 吞掉，表面看不出问题）。
    """
    for attempt in (
        lambda: obj.setTitle(text),
        lambda: obj.titleLabel.setText(text),
        lambda: obj.card.setTitle(text),
    ):
        try:
            attempt()
            return True
        except Exception:
            continue
    return False


def _set_content(obj, text):
    """内容副标题的兜底链（同上：setContent -> contentLabel -> card.contentLabel）。"""
    for attempt in (
        lambda: obj.setContent(text),
        lambda: obj.contentLabel.setText(text),
        lambda: obj.card.contentLabel.setText(text),
    ):
        try:
            attempt()
            return True
        except Exception:
            continue
    return False


class _SubInterface(QScrollArea):
    """右侧可滚动子界面容器（每个分类一个）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.view = QWidget()
        self.vbox = QVBoxLayout(self.view)
        self.vbox.setSpacing(16)
        self.vbox.setContentsMargins(26, 16, 26, 16)
        self.vbox.setAlignment(Qt.AlignTop)
        self.setWidget(self.view)
        enable_touch_scroll(self)

    def add_group(self, group):
        self.vbox.addWidget(group)


class SettingsWindow(MSFluentWindow):

    def __init__(self, parent, config, on_language_change, on_settings_changed, preview_theme,
                 on_open_logs=None, on_stay_on_top=None):
        # 必须以独立顶层窗口（parent=None）创建，否则在 Windows 下会成为主窗口的
        # 「被拥有窗口（owned window）」——最小化/关闭/拖动/任务栏都会和主界面耦合同步，
        # 表现为「设置页与主界面绑定、操作互相影响」。改为独立窗口后拥有自己的任务栏
        # 入口与独立的关闭/最小化/拖动行为；与主窗口的通信仍通过下方注入的回调完成。
        # main_window 引用仅用于未来可能需要的居中/对齐，不构成 Qt 父子关系。
        self.main_window = parent
        super().__init__(None)
        self.config = config
        self.on_language_change = on_language_change
        self.on_settings_changed = on_settings_changed
        self._preview_theme = preview_theme
        self.on_open_logs = on_open_logs          # 「查看日志」卡片回调（主窗口注入）
        self.on_stay_on_top = on_stay_on_top      # 置顶开关即时生效回调（主窗口注入）

        self._cards = []        # (card, title_key, content_key)
        self._groups = []       # (group, title_key)
        self._expand_cards = [] # _ExpandCard（可展开分组卡，多语言刷新）
        self._nav = []          # (routeKey, title_key)
        self._update_retrans = []  # 更新页需随语言刷新的静态文本控件
        self._combo_retrans = []
        self._lang_rev = {v: k for k, v in LANGUAGES.items()}

        # 主题（明暗 + 强调色）由 ui.theme 全局管理，主窗口启动时已 apply_theme，
        # qfluentwidgets 的 setTheme / setThemeColor 是全局状态，子窗口自动继承。
        # 早期这里同步调用 setTheme+setThemeColor（各约 200ms），导致设置窗口
        # 构造耗时 360ms+、打开明显卡顿——已移除，主题统一走 ui.theme 模块。

        self.setWindowTitle(tr("设置"))
        self.resize(900, 640)
        self.setMinimumSize(760, 560)
        # 高分辨率 / 高 DPI（如希沃一体机）适配：把尺寸与最小尺寸 clamp 到可用工作区
        # （availableGeometry 已扣除任务栏），避免被任务栏裁切 / 遮挡。
        try:
            screen = self.screen()
            if screen is None:
                app = QApplication.instance()
                screen = app.primaryScreen() if app is not None else None
            if screen is not None:
                avail = screen.availableGeometry()
                if not avail.isEmpty():
                    margin = 16
                    max_w = max(360, avail.width() - margin * 2)
                    max_h = max(240, avail.height() - margin * 2)
                    self.setMinimumSize(min(self.minimumWidth(), max_w),
                                        min(self.minimumHeight(), max_h))
                    self.resize(min(self.width(), max_w), min(self.height(), max_h))
        except Exception:
            pass

        # 分类子界面懒构建：首屏「基本设置」同步建好立即显示，其余四页放到
        # show() 之后的逐帧空闲时间构建（每帧一页 qfluentwidgets 卡片组，约 40ms）。
        # 五页同步全建的固有成本约 170ms，是设置窗口首次打开卡顿的主因；分帧后
        # 窗口能立刻显示首屏，后续页在用户阅读首屏期间后台补齐，感知延迟大幅降低。
        self._page_builders = {
            "basic": (self._build_basic, "SETTING", "基本设置"),
            "download": (self._build_download, "DOWNLOAD", "下载"),
            "options": (self._build_options, "DOCUMENT", "附加文件"),
            "advanced": (self._build_advanced, "DEVELOPER_TOOLS", "高级"),
            "update": (self._build_update, "UPDATE", "更新"),
        }
        self._built_pages = set()
        self._pages_pending = []

        # _nav 一次填全（retranslate 会遍历）；未构建页的导航项 widget 尚不存在，
        # _retranslate 里已用 try 保护，构建时再用当前语言 tr() 生成文字，最终一致。
        self._nav.extend([
            ("basic", "基本设置"), ("download", "下载"),
            ("options", "附加文件"), ("advanced", "高级"), ("update", "更新"),
        ])

        # 首屏 basic 立即构建注册
        self._build_and_register_page("basic")
        try:
            self.navigationInterface.setCurrentItem("basic")
        except Exception:
            pass

        # 其余页排队，show() 后逐帧构建
        self._pages_pending = ["download", "options", "advanced", "update"]

    def _build_and_register_page(self, route_key):
        """构建并注册单个分类页（供首屏同步调用 / 分帧懒构建调用）。"""
        if route_key in self._built_pages:
            return getattr(self, route_key, None)
        entry = self._page_builders.get(route_key)
        if entry is None:
            return None
        builder, icon_name, title_key = entry
        w = builder()
        w.setObjectName(route_key)
        # 属性名沿用外部契约：basic→self._basic, update→self._update ...
        setattr(self, "_" + route_key, w)
        self.addSubInterface(w, _icon(icon_name), tr(title_key),
                             position=NavigationItemPosition.SCROLL)
        self._built_pages.add(route_key)
        return w

    def _process_pending_pages(self):
        """事件循环空闲时每帧构建一页，直到队列清空。"""
        if not self._pages_pending:
            return
        route_key = self._pages_pending.pop(0)
        try:
            self._build_and_register_page(route_key)
        except Exception:
            pass
        if self._pages_pending:
            QTimer.singleShot(0, self._process_pending_pages)

    def ensure_all_pages_built(self):
        """同步构建所有尚未构建的页（供不经过 show() 的场景，如离屏烟测/脚本调用）。

        UI 正常路径下由 showEvent 分帧补齐，无需调用本方法。
        """
        pending = list(self._pages_pending)
        self._pages_pending.clear()
        for route_key in pending:
            try:
                self._build_and_register_page(route_key)
            except Exception:
                pass

    def showEvent(self, e):
        super().showEvent(e)
        # 首帧显示后启动分帧懒构建（只启动一次）
        if getattr(self, "_pages_pending", None):
            QTimer.singleShot(0, self._process_pending_pages)

    # ------------------------------------------------------------------ #
    # 构造辅助
    # ------------------------------------------------------------------ #
    def _group(self, title_key):
        g = SettingCardGroup(tr(title_key), self)
        self._groups.append((g, title_key))
        return g

    def _register_card(self, card, title_key, content_key):
        self._cards.append((card, title_key, content_key))

    def _display_for(self, options, value_map, cur):
        if isinstance(value_map, dict):
            inv = {v: k for k, v in value_map.items()}
            return inv.get(cur, cur)
        return cur if cur in options else (options[0] if options else "")

    def _value_for(self, options, value_map, text):
        if isinstance(value_map, dict):
            return value_map.get(text, text)
        return text

    def _combo_card(self, group, icon_name, title_key, content_key, config_key,
                    options, value_map=None, default=None, on_change=None,
                    option_keys=None):
        card = SettingCard(_icon(icon_name), tr(title_key), tr(content_key), self)
        cb = ComboBox()
        cb.addItems(options)
        option_values = [self._value_for(options, value_map, text) for text in options]
        cur = self.config.get(config_key, default)
        if cur in (None, ""):
            cur = default
        cb.setCurrentText(self._display_for(options, value_map, cur))
        if on_change is not None and option_keys is not None:
            cb.currentIndexChanged.connect(
                lambda i: on_change(option_values[i]) if 0 <= i < len(option_values) else None)
        elif on_change is not None:
            cb.currentTextChanged.connect(lambda t: on_change(self._value_for(options, value_map, t)))
        elif option_keys is not None:
            cb.currentIndexChanged.connect(
                lambda i: self._set(config_key, option_values[i])
                if 0 <= i < len(option_values) else None)
        else:
            cb.currentTextChanged.connect(
                lambda t: self._set(config_key, self._value_for(options, value_map, t)))
        cb.setMinimumWidth(150)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(cb)
        group.addSettingCard(card)
        self._register_card(card, title_key, content_key)
        if option_keys is not None:
            self._combo_retrans.append((cb, option_keys, option_values, config_key, default))
        return card, cb

    def _switch_card(self, group, icon_name, title_key, content_key, config_key,
                     default=False, on_change=None, val_true=None, val_false=None):
        card = SettingCard(_icon(icon_name), tr(title_key), tr(content_key), self)
        sw = SwitchButton()
        init = self.config.get(config_key, default)
        checked = (init == val_true) if val_true is not None else bool(init)
        sw.setChecked(checked)
        if on_change is not None:
            sw.checkedChanged.connect(lambda v: on_change(v))
        else:
            sw.checkedChanged.connect(lambda v: self._set(config_key, v))
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(sw)
        group.addSettingCard(card)
        self._register_card(card, title_key, content_key)
        return card, sw

    def _spin_card(self, group, icon_name, title_key, content_key, config_key,
                   minv, maxv, default):
        card = SettingCard(_icon(icon_name), tr(title_key), tr(content_key), self)
        sp = SpinBox()
        sp.setRange(minv, maxv)
        sp.setValue(int(self.config.get(config_key, default) or default))
        sp.valueChanged.connect(lambda v: self._set(config_key, v))
        sp.setMinimumWidth(110)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(sp)
        group.addSettingCard(card)
        self._register_card(card, title_key, content_key)
        return card

    def _path_card(self, group, icon_name, title_key, content_key, config_key,
                   file_mode=False, filter_text=""):
        card = SettingCard(_icon(icon_name), tr(title_key), tr(content_key), self)
        le = LineEdit()
        le.setText(self.config.get(config_key, "") or "")
        le.setMinimumWidth(240)
        le.setReadOnly(True)
        browse = PushButton(tr("浏览"))
        browse.clicked.connect(lambda: self._browse(browse, le, config_key, file_mode, filter_text))
        open_btn = PushButton(tr("打开"))
        open_btn.clicked.connect(lambda: self._open_target(le.text()))
        le.textChanged.connect(lambda t: self._set(config_key, t, callback=False))
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(le)
        card.hBoxLayout.addWidget(browse)
        card.hBoxLayout.addWidget(open_btn)
        group.addSettingCard(card)
        self._register_card(card, title_key, content_key)
        register(browse, "浏览")
        register(open_btn, "打开")
        return card

    def _text_card(self, group, icon_name, title_key, content_key, config_key,
                   placeholder=""):
        card = SettingCard(_icon(icon_name), tr(title_key), tr(content_key), self)
        edit = LineEdit()
        edit.setText(str(self.config.get(config_key, "") or ""))
        edit.setPlaceholderText(tr(placeholder) if placeholder else "")
        edit.setMinimumWidth(240)
        edit.editingFinished.connect(
            lambda: self._set(config_key, edit.text().strip()))
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(edit)
        group.addSettingCard(card)
        self._register_card(card, title_key, content_key)
        if placeholder:
            register(edit, placeholder, attr="placeholder_text")
        return card, edit

    def _accent_card(self, group):
        card = SettingCard(_icon("PALETTE"), tr("强调色"),
                           tr("主题强调色，应用于按钮与高亮"), self)
        self._accent_picker = ColorPickerButton(QColor(get_accent()), tr("选择颜色"), self)
        self._accent_picker.colorChanged.connect(self._on_accent)
        # 跟随系统：开启后强调色取 Windows 系统强调色，取色器禁用
        self._accent_sys_sw = SwitchButton(tr("跟随系统"))
        follow = self.config.get("accent_color", "") == "system"
        self._accent_sys_sw.setChecked(follow)
        self._accent_picker.setEnabled(not follow)
        self._accent_sys_sw.checkedChanged.connect(self._on_accent_follow)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(self._accent_sys_sw)
        card.hBoxLayout.addWidget(self._accent_picker)
        group.addSettingCard(card)
        self._register_card(card, "强调色", "主题强调色，应用于按钮与高亮")
        register(self._accent_sys_sw, "跟随系统")

    def _on_accent_follow(self, v):
        try:
            if v:
                cur = self.config.get("accent_color", "")
                if cur and cur != "system":
                    self.config.set("accent_color_custom", cur)
                self.config.set("accent_color", "system")
            else:
                self.config.set(
                    "accent_color",
                    self.config.get("accent_color_custom", "") or "#f07090")
        except Exception:
            pass
        try:
            set_accent(self.config.get("accent_color"))  # set_accent 内部解析 "system"
        except Exception:
            pass
        try:
            self._accent_picker.setEnabled(not v)
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # 分类构建
    # ------------------------------------------------------------------ #
    def _build_basic(self):
        w = _SubInterface(self)
        g = self._group("基本设置")
        w.add_group(g)

        # 界面语言
        card = SettingCard(_icon("LANGUAGE"), tr("界面语言"), tr("选择界面显示语言"), self)
        cb = ComboBox()
        cb.addItems(list(LANGUAGES.values()))
        cb.setCurrentText(LANGUAGES.get(self.config.get("language", "zh_CN"), "简体中文"))
        cb.currentTextChanged.connect(self._on_language)
        cb.setMinimumWidth(150)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(cb)
        g.addSettingCard(card)
        self._register_card(card, "界面语言", "选择界面显示语言")

        # 外观（明暗，支持跟随系统）
        self._combo_card(
            g, "BRUSH", "外观", "明暗主题", "appearance",
            [tr("跟随系统"), tr("深色"), tr("浅色")],
            {tr("跟随系统"): "system", tr("深色"): "dark", tr("浅色"): "light"},
            "dark", on_change=self._on_appearance)

        self._combo_card(
            g, "ZOOM", "界面缩放", "重启应用后生效", "display_scaling",
            [tr("跟随系统"), "100%", "125%", "150%", "175%", "200%"],
            {tr("跟随系统"): "system", "100%": "1.0", "125%": "1.25",
             "150%": "1.5", "175%": "1.75", "200%": "2.0"},
            "system", on_change=self._on_scaling_changed,
            option_keys=["跟随系统", "100%", "125%", "150%", "175%", "200%"])

        # 强调色
        self._accent_card(g)
        mica_card, _ = self._switch_card(
            g, "PALETTE", "Mica 效果", "Windows 11 22H2 及更新版本支持",
            "mica_effect", default=False)
        mica_supported = (
            os.name == "nt"
            and getattr(sys.getwindowsversion(), "build", 0) >= 22621
        )
        mica_card.setEnabled(mica_supported)

        # 窗口置顶（参照 bili23 WindowBehaviorSettingCard 的 stay_on_top）
        def _on_top(v):
            try:
                self.config.set("stay_on_top", v)
            except Exception:
                pass
            if callable(self.on_stay_on_top):
                try:
                    self.on_stay_on_top(v)
                except Exception:
                    pass
        self._switch_card(
            g, "PIN", "窗口置顶", "主窗口始终显示在其他窗口最前",
            "stay_on_top", default=bool(self.config.get("stay_on_top", False)),
            on_change=_on_top)

        # 显示下载选项对话框
        self._switch_card(
            g, "APPLICATION", "选择后弹出下载选项", "勾选视频后弹出下载选项对话框",
            "show_download_options_dialog", default=True)

        # 入队前检查视频可用性（失效 / 大会员付费）
        self._switch_card(
            g, "SEARCH", "入队前检查视频可用性", "加入队列前并发检查，跳过失效或需大会员的视频并弹窗通知",
            "check_video_availability", default=True)

        # 下载完成后打开目录
        self._switch_card(
            g, "FOLDER", "下载后打开目录", "下载完成后自动打开输出文件夹",
            "open_download_dir", default=True)

        behavior = self._group("行为")
        w.add_group(behavior)
        close_labels = [tr("每次询问"), tr("最小化到托盘"), tr("直接退出")]
        close_values = {
            tr("每次询问"): "ask",
            tr("最小化到托盘"): "tray",
            tr("直接退出"): "quit",
        }
        self._combo_card(
            behavior, "APPLICATION", "关闭主窗口时", "选择关闭窗口后的行为",
            "close_behavior", close_labels, close_values,
            self.config.get("close_behavior") or "ask",
            option_keys=["每次询问", "最小化到托盘", "直接退出"])
        self._switch_card(
            behavior, "APPLICATION", "静默启动", "启动后隐藏主窗口并在系统托盘继续运行",
            "silent_start", default=False)
        self._switch_card(
            behavior, "CLIPBOARD", "监听剪贴板", "复制 B 站链接后自动开始解析",
            "monitor_clipboard", default=False)
        self._switch_card(
            behavior, "HISTORY", "保存解析历史", "将解析过的链接保存到本地解析记录",
            "parse_history", default=True)
        auto_card = SettingCard(
            FluentIcon.SETTING, tr("解析后自动选择"),
            tr("可在选择窗口中取消或调整所选项目"), self)
        auto_mode = ComboBox()
        auto_mode_keys = ["手动选择", "自动全选", "按条件自动选择"]
        auto_mode_values = ["manual", "all", "conditional"]
        auto_mode.addItems([tr(key) for key in auto_mode_keys])
        current_mode = self.config.get("auto_select_mode", "manual")
        auto_mode.setCurrentIndex(
            auto_mode_values.index(current_mode)
            if current_mode in auto_mode_values else 0)
        auto_mode.setMinimumWidth(170)
        configure_conditions = PushButton(tr("设置条件"), self)
        configure_conditions.setEnabled(current_mode == "conditional")

        def _on_auto_mode_changed(index):
            if not 0 <= index < len(auto_mode_values):
                return
            value = auto_mode_values[index]
            self._set("auto_select_mode", value)
            configure_conditions.setEnabled(value == "conditional")

        auto_mode.currentIndexChanged.connect(_on_auto_mode_changed)
        configure_conditions.clicked.connect(self._show_auto_select_conditions)
        auto_card.hBoxLayout.addStretch(1)
        auto_card.hBoxLayout.addWidget(auto_mode)
        auto_card.hBoxLayout.addWidget(configure_conditions)
        behavior.addSettingCard(auto_card)
        self._register_card(auto_card, "解析后自动选择", "可在选择窗口中取消或调整所选项目")
        self._combo_retrans.append(
            (auto_mode, auto_mode_keys, auto_mode_values, "auto_select_mode", "manual"))
        self._update_retrans.append((configure_conditions, "设置条件"))
        self._combo_card(
            behavior, "LIST", "选择列表默认排序", "用于视频选择窗口",
            "select_sort",
            [tr("默认排序"), tr("按发布时间"), tr("按播放量"), tr("按时长"), tr("按标题")],
            {tr("默认排序"): "default", tr("按发布时间"): "pub",
             tr("按播放量"): "view", tr("按时长"): "duration",
             tr("按标题"): "title"}, "default",
            option_keys=["默认排序", "按发布时间", "按播放量", "按时长", "按标题"])
        self._switch_card(
            behavior, "LIST", "交替行颜色", "在选择列表中交替显示行背景",
            "select_alternate_row_colors", default=True)
        self._combo_card(
            behavior, "LIST", "列表布局", "详细或精简显示列表项目",
            "list_layout", [tr("详细"), tr("精简")],
            {tr("详细"): "detailed", tr("精简"): "compact"}, "detailed",
            on_change=self._on_list_layout_changed,
            option_keys=["详细", "精简"])
        return w

    def _show_auto_select_conditions(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("自动选择条件"))
        dialog.setMinimumWidth(420)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        rows = {}
        conditions = self.config.get("auto_select_conditions", {})
        if not isinstance(conditions, dict):
            conditions = {}
        for key, label, choices in (
            ("user_uploads", "解析投稿视频时",
             ["只选择与链接对应的视频", "选择全部视频"]),
            ("bangumi", "解析番剧或课程时",
             ["只选择与链接对应的分集", "选择全部分集"]),
            ("other", "解析其他类型时", ["手动选择", "自动全选"]),
        ):
            combo = ComboBox(dialog)
            combo.addItems([tr(choice) for choice in choices])
            choice = conditions.get(key, 0)
            combo.setCurrentIndex(
                choice if type(choice) is int and choice in (0, 1) else 0)
            form.addRow(tr(label), combo)
            rows[key] = combo
        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=dialog)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.config.set("auto_select_conditions", {
                key: combo.currentIndex() for key, combo in rows.items()
            })
        except (OSError, TypeError, ValueError) as exc:
            InfoBar.error(tr("设置保存失败"), str(exc), parent=self, duration=6000)

    def _build_download(self):
        w = _SubInterface(self)
        g = self._group("下载")
        w.add_group(g)

        # 下载路径
        self._path_card(g, "FOLDER", "下载路径", "视频与音频的保存目录", "download_path")

        # 同时下载数
        self._spin_card(g, "SPEED_HIGH" if hasattr(FluentIcon, "SPEED_HIGH") else "DOWNLOAD",
                        "同时下载数", "最大并行下载任务数", "max_workers", 1, 8, 3)

        # 画质
        self._combo_card(g, "VIDEO", "画质", "优先下载的清晰度", "quality",
                         ["8K", "4K", "1080p", "720p", "480p", "360p"], None, "1080p")

        # 视频编码
        self._combo_card(g, "VIDEO", "视频编码", "视频流编码格式", "video_codec",
                         ["H.264 (兼容性好)", "H.265 (体积更小)", "AV1 (实验性)"], None,
                         "H.264 (兼容性好)")

        # 合并格式
        self._combo_card(g, "DOCUMENT", "合并格式", "音视频合并后的封装格式", "merge_format",
                         ["mp4", "mkv", "mov", "webm"], None, "mp4")

        # 分离音视频
        self._switch_card(g, "MUSIC", "分离音视频", "不合并，分别保存音频与视频",
                          "audio_video_separate", default=False)

        # 仅音频
        self._switch_card(g, "MUSIC", "仅下载音频", "只下载音频流，不下载视频",
                          "audio_only", default=False)

        # 音频格式
        self._combo_card(g, "MUSIC", "音频格式", "音频流封装格式", "audio_format",
                         ["原始（不转换）", "m4a", "mp3", "aac", "flac", "wav", "opus"], None,
                         "原始（不转换）")

        # 音频码率
        self._combo_card(g, "MUSIC", "音频码率", "有损音频的目标码率", "audio_bitrate",
                         ["128k", "192k", "256k", "320k"], None, "192k")

        # 下载限速
        self._spin_card(g, "SPEED_HIGH" if hasattr(FluentIcon, "SPEED_HIGH") else "DOWNLOAD",
                        "下载限速", "0 表示不限速（KB/s）", "download_limit", 0, 102400, 0)
        self._spin_card(g, "FAST_FORWARD", "单任务分段数",
                        "单个下载任务的并发分段数", "download_threads", 1, 10, 4)
        self._text_card(g, "DOCUMENT", "文件名模板",
                        "支持 {title}、{uploader}、{category}、{number}、{url}",
                        "filename_template", "{title}")
        self._combo_card(
            g, "LIST", "编号模式", "控制文件名模板中的 {number} 编号",
            "numbering_type",
            [tr("每批从 1 开始"), tr("使用解析列表序号"), tr("全局连续编号")],
            {tr("每批从 1 开始"): "batch",
             tr("使用解析列表序号"): "parse",
             tr("全局连续编号"): "global"},
            "batch",
            option_keys=["每批从 1 开始", "使用解析列表序号", "全局连续编号"])
        self._spin_card(
            g, "LIST", "全局起始编号", "全局连续编号模式使用的下一编号",
            "global_starting_number", 1, 999999999, 1)

        # 建文件夹
        self._switch_card(g, "FOLDER", "按视频种类分文件夹", "按类型（视频/番剧/直播/音频…）自动归类到子目录保存",
                          "create_folder", default=True)

        # 同名处理
        self._combo_card(g, "DOCUMENT", "同名文件处理", "遇到同名文件时的策略",
                         "file_conflict_resolution",
                         [tr("自动重命名"), tr("覆盖")],
                         {tr("自动重命名"): "auto_rename", tr("覆盖"): "overwrite"},
                         "auto_rename")

        # 直播录制编码（B 站高清直播流常为 HEVC/AV1，直接封装 mp4 部分播放器无法解码）
        self._combo_card(g, "VIDEO", "直播录制编码", "转码可提升兼容性，但增加 CPU 占用",
                         "live_record_codec",
                         [tr("原始流（不转码）"), tr("H.264（兼容性好）"), tr("H.265（体积更小）")],
                         {tr("原始流（不转码）"): "copy",
                          tr("H.264（兼容性好）"): "h264",
                          tr("H.265（体积更小）"): "h265"},
                         "copy")

        handling = self._group("下载行为")
        w.add_group(handling)
        self._switch_card(
            handling, "NOTIFICATION", "下载系统通知", "下载开始和完成时显示系统托盘通知",
            "show_notification", default=True)
        self._combo_card(
            handling, "COPY", "重复任务处理", "队列中已存在相同链接时的处理方式",
            "duplicate_download_resolution",
            [tr("跳过重复项"), tr("仍然添加"), tr("每次询问")],
            {tr("跳过重复项"): "skip", tr("仍然添加"): "allow",
             tr("每次询问"): "ask"}, "skip",
            option_keys=["跳过重复项", "仍然添加", "每次询问"])
        return w

    def _build_options(self):
        w = _SubInterface(self)
        g = self._group("弹幕 / 字幕 / 封面 / 元数据")
        w.add_group(g)

        # 弹幕
        self._switch_card(g, "APPLICATION", "下载弹幕", "同时下载弹幕文件",
                          "download_danmaku", default=True)
        self._combo_card(g, "APPLICATION", "弹幕格式", "弹幕文件格式", "danmaku_format",
                         ["xml", "ass", "json"], None, "xml")
        self._text_card(g, "FONT", "弹幕字体", "ASS 弹幕样式使用的字体",
                        "danmaku_font", "微软雅黑")
        self._spin_card(g, "ZOOM", "弹幕字号", "ASS 弹幕字体大小",
                        "danmaku_font_size", 8, 120, 38)
        self._spin_card(g, "ZOOM", "弹幕不透明度", "ASS 弹幕不透明度（百分比）",
                        "danmaku_opacity", 10, 100, 85)
        self._spin_card(g, "ZOOM", "弹幕显示区域", "ASS 弹幕可用画面高度（百分比）",
                        "danmaku_display_area", 10, 100, 60)

        # 封面
        self._switch_card(g, "PHOTO", "下载封面", "同时下载视频封面图",
                          "download_cover", default=True)
        self._switch_card(g, "PHOTO", "内嵌封面", "把封面写入视频元数据",
                          "embed_cover", default=False)
        self._switch_card(g, "PHOTO", "内嵌后删除封面", "内嵌成功后删除单独的封面文件",
                          "delete_cover_after_attach", default=False)
        self._combo_card(g, "PHOTO", "封面格式", "封面文件格式", "cover_type",
                         ["jpg", "png", "webp", "avif"], None, "jpg")

        # 字幕
        self._switch_card(g, "APPLICATION", "下载字幕", "同时下载字幕文件",
                          "download_subtitle", default=False)
        self._combo_card(g, "APPLICATION", "字幕格式", "字幕文件格式", "subtitle_format",
                         ["srt", "ass", "lrc", "txt", "json"], None, "srt")
        self._combo_card(g, "APPLICATION", "字幕语言", "需要下载的字幕语言", "subtitle_lang",
                         ["全部语言", "仅中文", "仅英文"], None, "全部语言")
        self._text_card(g, "FONT", "字幕字体", "ASS 字幕样式使用的字体",
                        "subtitle_font", "微软雅黑")
        self._spin_card(g, "ZOOM", "字幕字号", "ASS 字幕字体大小",
                        "subtitle_font_size", 8, 120, 54)

        # 元数据
        self._switch_card(g, "APPLICATION", "下载元数据", "同时下载视频元数据",
                          "download_metadata", default=False)
        self._combo_card(g, "APPLICATION", "元数据格式", "元数据保存格式", "metadata_format",
                         ["json", "nfo", "内嵌到视频"], None, "json")
        return w

    def _build_advanced(self):
        w = _SubInterface(self)
        g = self._group("网络 / 代理 / FFmpeg")
        w.add_group(g)

        # ---- 代理设置（聚合为一张可展开卡片，参照 bili23 ProxySettingCard）----
        g.addSettingCard(self._build_proxy_expand())

        # FFmpeg 路径（过滤器按平台自适应：Windows 用 *.exe，Linux/macOS 无扩展名则不限）
        from utils.ffmpeg_provider import ffmpeg_exe_name
        self._path_card(g, "APPLICATION", "FFmpeg 路径", "自定义 ffmpeg（留空用内置）",
                        "ffmpeg_path", file_mode=True, filter_text=ffmpeg_exe_name())
        self._text_card(g, "GLOBE", "自定义 User-Agent",
                        "留空时使用应用默认值", "user_agent", "留空使用默认值")

        # 查看日志（参照 bili23 的 log_card：PushSettingCard 直接打开日志窗口）
        log_card = PushSettingCard(tr("查看"), _icon("HISTORY"), tr("日志"),
                                   tr("查看应用运行日志"), self)
        log_card.clicked.connect(self._on_open_logs)
        g.addSettingCard(log_card)
        self._register_card(log_card, "日志", "查看应用运行日志")

        # ---- 百宝箱：娱乐功能，与下载主流程无关（懒加载弹窗，避免拖慢设置窗口）----
        g2 = self._group("百宝箱")
        w.add_group(g2)

        dl_card = PushSettingCard(
            tr("打开"), _icon("DOWNLOAD"), tr("自定义链接下载"),
            tr("用 yt-dlp 下载任意链接（支持非 B 站站点）"), self)
        dl_card.clicked.connect(self._open_custom_download)
        g2.addSettingCard(dl_card)
        self._register_card(dl_card, "自定义链接下载", "用 yt-dlp 下载任意链接（支持非 B 站站点）")

        luck_card = PushSettingCard(
            tr("打开"), _icon("HEART"), tr("今日人品"),
            tr("测一测今天的手气（纯娱乐）"), self)
        luck_card.clicked.connect(self._open_luck)
        g2.addSettingCard(luck_card)
        self._register_card(luck_card, "今日人品", "测一测今天的手气（纯娱乐）")

        dnc_card = PushSettingCard(
            tr("打开"), _icon("FINGERPRINT"), tr("千万别点"),
            tr("一个不该点的按钮"), self)
        dnc_card.clicked.connect(self._open_dnc)
        g2.addSettingCard(dnc_card)
        self._register_card(dnc_card, "千万别点", "一个不该点的按钮")

        config_group = self._group("配置文件")
        w.add_group(config_group)
        for label, title, callback in (
            ("导入", "导入设置", self._import_config),
            ("导出", "导出设置", self._export_config),
            ("恢复默认", "恢复默认设置", self._reset_config),
        ):
            card = PushSettingCard(tr(label), _icon("SETTING"), tr(title),
                                   tr("导入、导出或恢复设置文件"), self)
            card.clicked.connect(callback)
            config_group.addSettingCard(card)
            self._register_card(card, title, "导入、导出或恢复设置文件")
            button = getattr(card, "button", None)
            if button is not None:
                register(button, label)
        return w

    # ------------------------------------------------------------------ #
    # 更新（参照 ClassIsland 的更新逻辑与界面）
    # ------------------------------------------------------------------ #
    def _build_update(self):
        """构建「更新」分类子界面，复刻 ClassIsland UpdateSettingsPage 的布局：

        - 状态头部：图标 + 状态消息（已是最新 / 发现新版本 / 检查中）+ 副文本；
        - 操作区：检查更新 / 下载并安装 / 打开下载文件 / 查看更新日志；
        - 进度区：进度条 + 速度/ETA + 取消；
        - 错误区：错误提示 + 重试；
        - 更新设置：更新模式（4 档）+ 更新通道（稳定版/测试版）；
        - 更新日志：Markdown 渲染的 Release 说明。
        """
        from PySide6.QtGui import QColor, QDesktopServices

        w = _SubInterface(self)

        # 更新服务（懒加载，避免无谓 import requests）
        if getattr(self, "_update_svc", None) is None:
            self._update_svc = UpdateService(self.config)
        self._update_info = None
        self._update_downloaded_path = None

        # ---- 状态头部卡片（复刻 ClassIsland 的「图标 + 状态消息 + 副文本」）----
        header = SettingCard(_icon("UPDATE"), tr("正在初始化…"), tr(""), self)
        self._update_header = header
        self._update_icon_lbl = header.iconLabel
        w.vbox.addWidget(header)

        # ---- 操作卡片 ----
        act = SettingCard(_icon("DOWNLOAD"), tr("更新操作"), tr("检查并安装最新版本"), self)
        self._update_act_card = act
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self._btn_check = PrimaryPushButton(tr("检查更新"), self)
        self._btn_check.clicked.connect(self._update_check)
        self._btn_download = PrimaryPushButton(tr("下载并安装"), self)
        self._btn_download.clicked.connect(lambda: self._update_download())
        self._btn_download.setVisible(False)
        self._btn_open = PushButton(tr("打开下载文件"), self)
        self._btn_open.clicked.connect(self._update_open_file)
        self._btn_open.setVisible(False)
        self._btn_log = PushButton(tr("查看更新日志"), self)
        self._btn_log.clicked.connect(self._update_scroll_to_log)
        btn_row.addStretch(1)
        btn_row.addWidget(self._btn_check)
        btn_row.addWidget(self._btn_download)
        btn_row.addWidget(self._btn_open)
        btn_row.addWidget(self._btn_log)
        act.hBoxLayout.addLayout(btn_row)
        w.vbox.addWidget(act)
        self._register_card(act, "更新操作", "检查并安装最新版本")

        # ---- 进度卡片（检查 / 下载时显示）----
        prog = SettingCard(_icon("SYNC"), tr("正在检查更新…"), tr(""), self)
        self._update_prog_card = prog
        self._update_prog_bar = ProgressBar(self)
        self._update_prog_bar.setRange(0, 0)
        self._update_prog_bar.setVisible(False)
        self._update_prog_text = QLabel("", self)
        self._btn_cancel = PushButton(tr("取消"), self)
        self._btn_cancel.clicked.connect(self._update_cancel)
        self._btn_cancel.setVisible(False)
        _pl = QHBoxLayout()
        _pl.setSpacing(10)
        _pl.addWidget(self._update_prog_bar, 1)
        _pl.addWidget(self._update_prog_text)
        _pl.addWidget(self._btn_cancel)
        prog.hBoxLayout.addLayout(_pl)
        prog.setVisible(False)
        w.vbox.addWidget(prog)
        self._register_card(prog, "正在检查更新…", "")

        # ---- 错误卡片（失败时显示）----
        # qfluentwidgets 的 FluentIcon 没有 WARNING 成员，用 INFO 代替
        # （_icon 的 getattr 兜底会退化成 SETTING 图标，语义不符）。
        err = SettingCard(_icon("INFO"), tr("更新时发生错误"), tr(""), self)
        self._update_err_card = err
        self._update_err_text = QLabel("", self)
        self._update_err_text.setWordWrap(True)
        self._btn_retry = PushButton(tr("重试"), self)
        self._btn_retry.clicked.connect(self._update_check)
        _el = QHBoxLayout()
        _el.setSpacing(10)
        _el.addWidget(self._update_err_text, 1)
        _el.addWidget(self._btn_retry)
        err.hBoxLayout.addLayout(_el)
        err.setVisible(False)
        w.vbox.addWidget(err)
        self._register_card(err, "更新时发生错误", "")

        # ---- 更新设置（复刻 ClassIsland 的「更新模式 / 更新通道」）----
        g = self._group("更新设置")
        w.add_group(g)
        self._combo_card(
            g, "SYNC", "更新模式", "发现新版本后的自动行为", "update_mode",
            [tr("从不自动更新"), tr("自动检查并通知"), tr("自动检查并下载"), tr("自动检查并安装")],
            {tr("从不自动更新"): UPDATE_MODE_NEVER,
             tr("自动检查并通知"): UPDATE_MODE_NOTIFY,
             tr("自动检查并下载"): UPDATE_MODE_DOWNLOAD,
             tr("自动检查并安装"): UPDATE_MODE_INSTALL},
            UPDATE_MODE_NOTIFY)
        self._combo_card(
            g, "GLOBE", "更新通道", "稳定版更可靠，测试版含新功能但可能不稳定", "update_channel",
            [tr("稳定版"), tr("测试版")],
            {tr("稳定版"): CHANNEL_STABLE, tr("测试版"): CHANNEL_BETA},
            CHANNEL_STABLE)

        # 更新下载镜像：GitHub 下载慢时可切换更快的反代（仅作用于下载）
        mirror_labels = {k: tr(v) for k, v in MIRRORS.items()}
        self._combo_card(
            g, "GLOBE", "下载镜像", "GitHub 下载缓慢时可切换加速镜像；失效请切回官方", "update_mirror",
            [mirror_labels[k] for k in MIRRORS],
            {mirror_labels[k]: k for k in MIRRORS},
            MIRROR_GITHUB, on_change=self._on_mirror_changed)
        # 自定义镜像模板输入框（仅选「自定义镜像」时启用）
        mc = SettingCard(_icon("LINK"), tr("自定义镜像模板"),
                         tr("含 {url} 占位符则替换，否则视为网址前缀"), self)
        self._mirror_custom_edit = LineEdit(mc)
        self._mirror_custom_edit.setText(self.config.get("update_mirror_custom", "") or "")
        self._mirror_custom_edit.setPlaceholderText("https://gh-proxy.com/{url}")
        self._mirror_custom_edit.setMinimumWidth(260)
        self._mirror_custom_edit.textChanged.connect(
            lambda t: self._set("update_mirror_custom", t, callback=False))
        mc.hBoxLayout.addStretch(1)
        mc.hBoxLayout.addWidget(self._mirror_custom_edit)
        g.addSettingCard(mc)
        self._register_card(mc, "自定义镜像模板", "含 {url} 占位符则替换，否则视为网址前缀")
        self._mirror_custom_card = mc
        self._on_mirror_changed(self.config.get("update_mirror", MIRROR_GITHUB))

        # ---- 更新日志（Markdown）----
        log_title = QLabel(tr("更新日志"))
        w.vbox.addWidget(log_title)
        self._update_browser = TextBrowser(self)
        self._update_browser.setMarkdown(tr("尚未检查更新，点击「检查更新」获取最新动态。"))
        self._update_browser.setMinimumHeight(200)
        w.vbox.addWidget(self._update_browser, 1)

        # 随语言切换刷新的静态文本
        self._update_retrans.extend([
            (self._btn_check, "检查更新"),
            (self._btn_download, "下载并安装"),
            (self._btn_open, "打开下载文件"),
            (self._btn_log, "查看更新日志"),
            (self._btn_cancel, "取消"),
            (self._btn_retry, "重试"),
            (log_title, "更新日志"),
        ])

        # 进入「更新」页即自动检查一次，避免状态头部一直停在「正在初始化…」
        # （此前只有点「检查更新」按钮才会刷新）。延迟到事件循环，确保构建完成。
        QTimer.singleShot(0, self._update_check)
        return w

    # ------------------------------------------------------------------ #
    # 更新：状态/交互回调
    # ------------------------------------------------------------------ #
    def _update_set_header(self, title, content="", icon_name="UPDATE"):
        try:
            self._update_header.titleLabel.setText(title)
        except Exception:
            pass
        try:
            self._update_header.contentLabel.setText(content)
        except Exception:
            pass
        try:
            self._update_icon_lbl.setFixedSize(28, 28)
            self._update_icon_lbl.setPixmap(
                icon_pixmap(_icon(icon_name), 28, QColor(get_accent())))
        except Exception:
            pass

    def _update_check(self):
        svc = getattr(self, "_update_svc", None)
        if svc is None:
            svc = self._update_svc = UpdateService(self.config)
        channel = self.config.get("update_channel", CHANNEL_STABLE)
        self._update_set_header(tr("正在检查更新…"), "", "SYNC")
        self._update_prog_card.setVisible(True)
        self._update_prog_bar.setRange(0, 0)
        self._update_prog_bar.setVisible(True)
        self._update_prog_text.setText(tr("正在连接更新服务器…"))
        self._btn_cancel.setVisible(True)
        self._update_err_card.setVisible(False)
        self._btn_check.setEnabled(False)
        self._btn_download.setVisible(False)
        self._btn_open.setVisible(False)
        try:
            svc.check_for_updates(channel,
                                  on_result=self._on_check_result,
                                  on_error=self._on_check_error)
        except Exception as e:  # noqa: BLE001
            self._on_check_error(e)

    def _on_check_result(self, status, info):
        self._btn_check.setEnabled(True)
        self._update_prog_card.setVisible(False)
        self._btn_cancel.setVisible(False)
        self._update_info = info
        if status == UpdateStatus.AVAILABLE and info is not None:
            self._update_set_header(tr("发现新版本 {}").format(info.version),
                                   tr("点击「下载并安装」获取此版本"), "DOWNLOAD")
            self._btn_download.setVisible(True)
            self._btn_open.setVisible(False)
            self._update_browser.setMarkdown(info.body or tr("该版本未提供更新说明。"))
            mode = self.config.get("update_mode", UPDATE_MODE_NOTIFY)
            if mode in (UPDATE_MODE_DOWNLOAD, UPDATE_MODE_INSTALL):
                self._update_download()
        elif status == UpdateStatus.UP_TO_DATE:
            self._update_set_header(tr("已是最新版本"),
                                   tr("当前版本 v{}").format(APP_VERSION), "CHECK")
            self._btn_download.setVisible(False)
            self._btn_open.setVisible(False)
            if info is not None:
                self._update_browser.setMarkdown(info.body or tr("您已在使用最新版本。"))
            else:
                self._update_browser.setMarkdown(tr("您已在使用最新版本，无需更新。"))
        else:
            self._update_set_header(tr("检查更新完成"), "", "INFO")

    def _on_check_error(self, e):
        self._btn_check.setEnabled(True)
        self._update_prog_card.setVisible(False)
        self._btn_cancel.setVisible(False)
        self._update_set_header(tr("检查更新失败"), "", "WARNING")
        msg = str(e) or tr("未知错误")
        if len(msg) > 200:
            msg = msg[:200] + "…"
        self._update_err_text.setText(tr("错误：{}").format(msg))
        self._update_err_card.setVisible(True)
        self._update_browser.setMarkdown(
            tr("检查更新时出现问题，请检查网络连接后重试。"))

    def _update_download(self):
        info = getattr(self, "_update_info", None)
        if info is None:
            self._update_check()
            return
        asset = info.default_asset
        if asset is None:
            try:
                InfoBar.warning(tr("无法更新"), tr("未找到可下载的更新文件。"), parent=self)
            except Exception:
                pass
            return
        import os
        import tempfile
        dest = os.path.join(tempfile.gettempdir(), "BilibiliDownloaderUpdate")
        self._update_downloaded_path = None
        self._update_prog_card.setVisible(True)
        self._update_prog_bar.setRange(0, 100)
        self._update_prog_bar.setValue(0)
        self._update_prog_bar.setVisible(True)
        self._update_prog_text.setText(tr("准备下载…"))
        self._btn_cancel.setVisible(True)
        self._btn_download.setEnabled(False)
        try:
            self._update_svc.download_asset(
                asset, dest,
                on_progress=self._on_dl_progress,
                on_done=self._on_dl_done,
                on_error=self._on_dl_error)
        except Exception as e:  # noqa: BLE001
            self._on_dl_error(e)

    def _on_dl_progress(self, downloaded, total, speed, eta):
        if total > 0:
            self._update_prog_bar.setRange(0, total)
            self._update_prog_bar.setValue(downloaded)
        else:
            self._update_prog_bar.setRange(0, 0)
        sp = downloaded / (1024 * 1024)
        tot = (total / (1024 * 1024)) if total else 0.0
        spd = speed / (1024 * 1024)
        self._update_prog_text.setText(
            tr("下载中：{:.1f} / {:.1f} MB（{:.2f} MB/s，剩余 {:.0f}s）").format(
                sp, tot, spd, eta))

    def _on_dl_done(self, path):
        self._update_downloaded_path = path
        self._update_prog_card.setVisible(False)
        self._btn_cancel.setVisible(False)
        self._btn_download.setEnabled(True)
        self._btn_download.setVisible(False)
        self._update_set_header(tr("下载完成"), tr("点击「打开下载文件」进行安装"), "CHECK")
        self._btn_open.setVisible(True)
        if path.lower().endswith(".exe"):
            self._btn_open.setText(tr("运行安装程序"))
        else:
            self._btn_open.setText(tr("打开下载文件夹"))
        try:
            InfoBar.success(tr("更新已下载"), tr("已下载到本地，点击操作完成更新。"),
                           parent=self)
        except Exception:
            pass

    def _on_dl_error(self, e):
        self._update_prog_card.setVisible(False)
        self._btn_cancel.setVisible(False)
        self._btn_download.setEnabled(True)
        self._update_set_header(tr("下载失败"), "", "INFO")
        msg = str(e) or tr("未知错误")
        if len(msg) > 200:
            msg = msg[:200] + "…"
        self._update_err_text.setText(tr("错误：{}").format(msg))
        self._update_err_card.setVisible(True)

    def _update_cancel(self):
        try:
            self._update_svc.cancel_download()
        except Exception:
            pass
        self._update_prog_card.setVisible(False)
        self._btn_cancel.setVisible(False)
        self._btn_download.setEnabled(True)
        self._update_set_header(tr("已取消"), "", "INFO")

    def _update_open_file(self):
        import os
        from PySide6.QtGui import QDesktopServices
        path = getattr(self, "_update_downloaded_path", None)
        if not path or not os.path.exists(path):
            return
        if path.lower().endswith(".exe") and os.name == "nt":
            try:
                os.startfile(path)  # Windows：直接运行安装程序
                return
            except Exception:
                pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))

    def _update_scroll_to_log(self):
        try:
            self._update.ensureWidgetVisible(self._update_browser, 0, 0)
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # 百宝箱（娱乐功能）入口：全部懒加载，未使用时零开销
    # ------------------------------------------------------------------ #
    def _open_custom_download(self):
        from ui.toolbox import CustomDownloadDialog
        CustomDownloadDialog(self, self.config).exec()

    def _open_luck(self):
        from ui.toolbox import LuckDialog
        LuckDialog(self, self.config).exec()

    def _open_dnc(self):
        from ui.toolbox import DoNotClickDialog
        DoNotClickDialog(self, self.config).exec()

    def _build_proxy_expand(self):
        """代理设置展开卡：类型 / 地址 / 端口 / 用户名 / 密码 收进一张卡片。"""
        card = _ExpandCard("LINK", "代理设置", "下载使用的代理服务器", self)
        self._expand_cards.append(card)

        cb = ComboBox()
        cb.addItem(tr("不使用"), userData="none")
        cb.addItem("HTTP", userData="http")
        cb.addItem("HTTPS", userData="https")
        cb.addItem("SOCKS5", userData="socks5")
        cur = self.config.get("proxy_type", "none")
        idx = cb.findData(cur)
        cb.setCurrentIndex(idx if idx >= 0 else 0)
        cb.setMinimumWidth(150)
        cb.currentTextChanged.connect(
            lambda: self._set("proxy_type", cb.currentData()))
        card.add_row("LINK", "代理类型", "下载使用的代理类型", cb)

        le_host = LineEdit()
        le_host.setPlaceholderText("127.0.0.1")
        le_host.setText(self.config.get("proxy_host", "") or "")
        le_host.setMinimumWidth(220)
        le_host.textChanged.connect(lambda t: self._set("proxy_host", t))
        card.add_row("LINK", "代理地址", "代理服务器主机名或 IP", le_host)

        le_port = LineEdit()
        le_port.setPlaceholderText("7890")
        le_port.setText(str(self.config.get("proxy_port", "") or ""))
        le_port.setMinimumWidth(220)
        le_port.textChanged.connect(lambda t: self._set("proxy_port", t))
        card.add_row("LINK", "代理端口", "代理服务器端口", le_port)

        le_user = LineEdit()
        le_user.setPlaceholderText(tr("需要认证时填写"))
        le_user.setText(self.config.get("proxy_user", "") or "")
        le_user.setMinimumWidth(220)
        le_user.textChanged.connect(lambda t: self._set("proxy_user", t))
        card.add_row("LINK", "代理用户名", "需要认证时填写", le_user)

        le_pass = LineEdit()
        le_pass.setEchoMode(LineEdit.EchoMode.Password)
        le_pass.setPlaceholderText(tr("需要认证时填写"))
        le_pass.setText(self.config.get("proxy_pass", "") or "")
        le_pass.setMinimumWidth(220)
        le_pass.textChanged.connect(lambda t: self._set("proxy_pass", t))
        card.add_row("LINK", "代理密码", "需要认证时填写", le_pass)

        return card

    def _on_open_logs(self):
        if callable(self.on_open_logs):
            try:
                self.on_open_logs()
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    # 交互回调
    # ------------------------------------------------------------------ #
    def _set(self, key, val, callback=True):
        try:
            self.config.set(key, val)
        except (OSError, TypeError, ValueError) as exc:
            InfoBar.error(tr("设置保存失败"), str(exc), parent=self, duration=6000)
            return
        if callback:
            try:
                self.on_settings_changed()
            except Exception as exc:
                InfoBar.error(tr("设置已保存"), tr("设置实时应用失败：{}").format(exc),
                              parent=self, duration=6000)

    def _on_mirror_changed(self, key):
        """镜像选择变化时，仅当选中「自定义」才启用自定义模板输入框。"""
        card = getattr(self, "_mirror_custom_card", None)
        if card is not None:
            card.setEnabled(key == MIRROR_CUSTOM)

    def _on_appearance(self, val):
        # 持久化外观选择（此前只预览不保存，重启后会回退旧主题）
        try:
            self.config.set("appearance", val)
        except Exception:
            pass
        # 主题切换统一走 ui.theme（_preview_theme → apply_appearance → 防抖提交）。
        # 早期此处又裸调 qfluentwidgets.setTheme（约 200ms 全量重绘），既绕过
        # 主题模块防抖又造成「切换一次重绘两遍」，是外观切换卡顿的根因——已移除。
        try:
            self._preview_theme({"appearance": val})
        except Exception:
            pass

    def _on_accent(self, color: QColor):
        hexv = color.name()
        try:
            self.config.set("accent_color", hexv)
            self.config.set("accent_color_custom", hexv)
        except Exception:
            pass
        try:
            # set_accent 内部已同步 qfluentwidgets setThemeColor（值未变时自动跳过），
            # 这里不再重复调用，避免二次全量 re-polish。
            set_accent(hexv)
        except Exception:
            pass

    def _on_language(self, display):
        code = self._lang_rev.get(display, display)
        try:
            self.on_language_change(code)
        except Exception:
            pass
        self._retranslate()

    def _on_scaling_changed(self, value):
        self._set("display_scaling", value)
        InfoBar.info(tr("需要重启"), tr("界面缩放将在下次启动时生效"),
                     parent=self, duration=4000)

    def _on_list_layout_changed(self, value):
        from ui.list_layout import set_mode
        set_mode(value)

    def _import_config(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("导入设置"), "", tr("JSON 设置文件 (*.json)"))
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as stream:
                imported = json.load(stream)
            if not isinstance(imported, dict):
                raise ValueError(tr("配置文件顶层必须是 JSON 对象"))
            for key, value in imported.items():
                if key not in DEFAULT_CONFIG:
                    continue
                default = DEFAULT_CONFIG[key]
                if isinstance(default, bool):
                    valid = isinstance(value, bool)
                elif isinstance(default, int):
                    valid = isinstance(value, int) and not isinstance(value, bool)
                elif isinstance(default, float):
                    valid = isinstance(value, (int, float)) and not isinstance(value, bool)
                else:
                    valid = isinstance(value, type(default))
                if not valid:
                    raise ValueError(tr("配置项类型不正确：{}").format(key))
            rules = imported.get("quality_rules")
            if rules is not None and not all(
                    isinstance(k, str) and isinstance(v, str)
                    for k, v in rules.items()):
                raise ValueError(tr("清晰度规则必须是字符串映射"))
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            InfoBar.error(tr("设置导入失败"), str(exc), parent=self, duration=6000)
            return
        if not MessageBox(tr("导入设置"),
                          tr("导入将替换当前配置，是否继续？"), self).exec():
            return
        previous = self.config.config
        self.config.config = {**copy.deepcopy(DEFAULT_CONFIG), **imported}
        try:
            self.config.save()
        except OSError as exc:
            self.config.config = previous
            InfoBar.error(tr("设置导入失败"), str(exc), parent=self, duration=6000)
            return
        self._notify_config_reload()

    def _export_config(self):
        path, _ = QFileDialog.getSaveFileName(
            self, tr("导出设置"), "settings.json", tr("JSON 设置文件 (*.json)"))
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as stream:
                json.dump(self.config.config, stream, indent=2, ensure_ascii=False)
        except OSError as exc:
            InfoBar.error(tr("设置导出失败"), str(exc), parent=self, duration=6000)
            return
        InfoBar.success(tr("设置已导出"), tr("设置文件已保存"), parent=self, duration=4000)

    def _reset_config(self):
        if not MessageBox(tr("恢复默认设置"),
                          tr("所有设置将恢复默认值，是否继续？"), self).exec():
            return
        previous = self.config.config
        self.config.config = copy.deepcopy(DEFAULT_CONFIG)
        try:
            self.config.save()
        except OSError as exc:
            self.config.config = previous
            InfoBar.error(tr("恢复设置失败"), str(exc), parent=self, duration=6000)
            return
        self._notify_config_reload()

    def _notify_config_reload(self):
        from ui.list_layout import set_config
        set_config(self.config)
        try:
            self.on_settings_changed()
        except Exception as exc:
            InfoBar.error(tr("设置已保存"), tr("部分设置需重启后生效：{}").format(exc),
                          parent=self, duration=6000)
            return
        InfoBar.success(tr("设置已保存"), tr("请重启应用以加载全部设置"),
                        parent=self, duration=5000)

    def _browse(self, btn, le, config_key, file_mode, filter_text):
        if file_mode:
            # Windows 下 ffmpeg 带 .exe 扩展名，可用 (*.exe) 过滤；其它平台无扩展名则不过滤
            ff_filter = f"FFmpeg (*.{filter_text})" if filter_text.endswith(".exe") else ""
            path, _ = QFileDialog.getOpenFileName(self, tr("选择 FFmpeg 可执行文件"),
                                                  le.text() or os.path.expanduser("~"),
                                                  ff_filter)
        else:
            path = QFileDialog.getExistingDirectory(self, tr("选择下载目录"),
                                                    le.text() or os.path.expanduser("~"))
        if path:
            le.setText(path)
            self._set(config_key, path, callback=False)

    def _open_target(self, path):
        if path and os.path.isdir(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ------------------------------------------------------------------ #
    # 多语言刷新（导航 / 卡片组 / 卡片标题）
    # ------------------------------------------------------------------ #
    @staticmethod
    def _set_card_title(card, text):
        try:
            card.setTitle(text)
            return
        except Exception:
            pass
        try:
            card.titleLabel.setText(text)
        except Exception:
            pass

    @staticmethod
    def _set_card_content(card, text):
        try:
            card.setContent(text)
            return
        except Exception:
            pass
        try:
            card.contentLabel.setText(text)
        except Exception:
            pass

    def _retranslate(self):
        for cb, keys, values, config_key, default in self._combo_retrans:
            blocked = cb.blockSignals(True)
            cb.clear()
            cb.addItems([tr(key) for key in keys])
            current = self.config.get(config_key, default)
            if current in (None, ""):
                current = default
            try:
                index = values.index(current)
            except ValueError:
                index = 0
            cb.setCurrentIndex(index)
            cb.blockSignals(blocked)
        for card, tk, ck in self._cards:
            if tk:
                self._set_card_title(card, tr(tk))
            if ck:
                self._set_card_content(card, tr(ck))
        for g, tk in self._groups:
            if tk:
                # SettingCardGroup 没有 setTitle（标题只在 titleLabel 上），
                # 走 _set_title 的兜底链，否则语言切换后分组标题不刷新。
                _set_title(g, tr(tk))
        for ec in self._expand_cards:
            try:
                ec.retranslate()
            except Exception:
                pass
        for rk, key in self._nav:
            try:
                self.navigationInterface.widget(rk).setText(tr(key))
            except Exception:
                pass
        # 更新页静态文本（按钮 / 分区标题）随语言刷新
        for wgt, key in self._update_retrans:
            try:
                wgt.setText(tr(key))
            except Exception:
                pass
