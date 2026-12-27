"""加载遮罩：在列表区域中央显示转圈动画 + 说明文字，并以动画呈现错误态。

用于替代原先散落在状态栏左下角的「加载中... / 正在加载第 N 页...」纯文字提示。
用法：把需要覆盖的列表用 ``LoadingOverlay.wrap(list_widget)`` 包一层，得到
容器 + overlay；加载时 ``overlay.show_loading(text)``（或旧接口 set_text+show），
完成 ``overlay.hide()``，失败 ``overlay.show_error(text)``。

设计要点：
- **半透明遮罩背景**：盖住底层列表内容，避免动画与已有条目文字重叠、糊成一团；
  背景色跟随明暗主题（浅色用浅灰白、深色用深灰），约 72% 不透明度——既能遮挡
  内容又透出轮廓，不会纯白/纯黑刺眼；
- **加载态**：qfluentwidgets ``IndeterminateProgressRing``，颜色跟随主题强调色；
- **错误态**：红叉图标 + 错误文案，配「淡入 → 高亮 → 回落」的闪烁动画，让失败
  有明显反馈（所有页面共用同一套，见 _animate_error）；
- 两种状态切换都带淡入动画；overlay 随容器 resize 自动居中；
- 文字通过 tr() 包一层，切换语言时调 ``set_text()`` 更新。
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QVBoxLayout, QWidget,
)

from qfluentwidgets import CaptionLabel, FluentIcon, ImageLabel, IndeterminateProgressRing

from utils.i18n import tr
from ui.theme import is_dark

# 错误文案色（错误态统一用偏红，明暗主题都清晰）
_ERROR_COLOR = "#e81123"


def _mask_stylesheet() -> str:
    """半透明遮罩背景色，跟随当前明暗主题。"""
    # 浅色主题：柔和浅灰白；深色主题：柔和深灰。alpha≈0.72，盖住内容但仍透出轮廓。
    return ("LoadingOverlay { background-color: rgba(245, 245, 247, 184); }"
            if not is_dark()
            else "LoadingOverlay { background-color: rgba(32, 32, 34, 190); }")


class LoadingOverlay(QFrame):
    """覆盖在目标控件上的加载 / 错误动画层（带半透明遮罩）。"""

    def __init__(self, parent: QWidget, text: str | None = None):
        super().__init__(parent)
        # 允许 stylesheet 背景生效（QFrame 默认绘制，但显式声明更稳妥）
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(_mask_stylesheet())
        self._state = "idle"          # idle | loading | error
        self._animation = None

        # 内容整体包一层，便于用 opacity effect 做淡入 / 错误闪烁动画
        self._content = QWidget(self)
        content_lay = QVBoxLayout(self._content)
        content_lay.setContentsMargins(0, 0, 0, 0)
        content_lay.setSpacing(12)

        self._ring = IndeterminateProgressRing(self._content)
        self._ring.setFixedSize(42, 42)

        self._error_icon = ImageLabel(self._content)
        self._error_icon.setFixedSize(42, 42)
        try:
            self._error_icon.setImage(FluentIcon.CLOSE.icon().pixmap(42, 42))
        except Exception:
            pass
        self._error_icon.hide()

        self._label = CaptionLabel(text or tr("加载中..."), self._content)
        self._label.setAlignment(Qt.AlignHCenter)

        content_lay.addWidget(self._ring, alignment=Qt.AlignHCenter)
        content_lay.addWidget(self._error_icon, alignment=Qt.AlignHCenter)
        content_lay.addWidget(self._label, alignment=Qt.AlignHCenter)

        self._effect = QGraphicsOpacityEffect(self._content)
        self._content.setGraphicsEffect(self._effect)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addStretch(1)
        lay.addWidget(self._content, alignment=Qt.AlignHCenter)
        lay.addStretch(1)

        # 默认隐藏；由调用方在加载态 show_loading()/错误态 show_error() 显示
        self.hide()

    # ------------------------------------------------------------------ #
    # 对外接口
    # ------------------------------------------------------------------ #
    def refresh_theme(self):
        """主题切换后刷新遮罩底色（布局/文字由全局 QSS 自动处理，仅背景需手动同步）。"""
        self.setStyleSheet(_mask_stylesheet())

    def set_text(self, text: str):
        """更新说明文字（已由调用方 tr() 翻译）；兼容旧调用。"""
        self._label.setText(text or "")

    def set_ring_size(self, size: int):
        self._ring.setFixedSize(size, size)

    def show_loading(self, text: str | None = None):
        """进入加载态：转圈动画 + 说明文字（带淡入）。"""
        self._state = "loading"
        self._ring.show()
        self._error_icon.hide()
        self._label.setStyleSheet("")
        if text is not None:
            self._label.setText(text)
        self._show_with_fade()

    def show_error(self, text: str):
        """进入错误态：红叉图标 + 错误文案 + 闪烁动画。"""
        self._state = "error"
        self._ring.hide()
        self._error_icon.show()
        self._label.setText(text or tr("加载失败"))
        self._label.setStyleSheet(f"color: {_ERROR_COLOR};")
        self._show_with_fade(error=True)

    def hide(self):  # noqa: A003 - 与 QWidget.hide 同签名，重置状态
        self._state = "idle"
        self._stop_animation()
        super().hide()

    # ------------------------------------------------------------------ #
    # 动画
    # ------------------------------------------------------------------ #
    def _stop_animation(self):
        animation = self._animation
        if animation is not None:
            animation.stop()
            animation.deleteLater()
            self._animation = None

    def _show_with_fade(self, error=False):
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(0, 0, parent.width(), parent.height())
        self.setStyleSheet(_mask_stylesheet())
        self._stop_animation()
        self.show()
        self.raise_()

        anim = QPropertyAnimation(self._effect, b"opacity", self)
        if error:
            # 错误：淡入 → 高亮 → 略暗 → 回满，形成一次明显的「闪烁」反馈
            anim.setDuration(460)
            anim.setKeyValueAt(0.0, 0.0)
            anim.setKeyValueAt(0.45, 1.0)
            anim.setKeyValueAt(0.72, 0.5)
            anim.setKeyValueAt(1.0, 1.0)
        else:
            anim.setDuration(160)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation = anim

        def finish():
            if self._animation is not anim:
                return
            self._animation = None
            anim.deleteLater()

        anim.finished.connect(finish)
        anim.start()

    # ------------------------------------------------------------------ #
    # 布局事件
    # ------------------------------------------------------------------ #
    def resizeEvent(self, e):
        # 覆盖整个父控件区域并居中内容
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(0, 0, parent.width(), parent.height())
        super().resizeEvent(e)

    def showEvent(self, e):
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(0, 0, parent.width(), parent.height())
        # 遮罩颜色在显示时重取一次，确保主题切换后正确
        self.setStyleSheet(_mask_stylesheet())
        super().showEvent(e)


def wrap(widget: QWidget, text: str | None = None):
    """把 ``widget`` 包进一个带 LoadingOverlay 的容器。

    返回 ``(container, overlay)``。调用方把 container 加到布局中代替原 widget；
    overlay 覆盖在 widget 之上，加载 / 错误时显示对应动画。
    """
    container = QWidget(widget.parent())
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    lay.addWidget(widget)
    overlay = LoadingOverlay(container, text)
    return container, overlay
