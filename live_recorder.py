import subprocess
import os
import threading
import time
import re

from utils.helpers import safe_filename, resolve_filename_collision, send_windows_notification
from config import normalize_download_path
from utils.i18n import tr


# B 站直播 CDN 强制校验 Referer/UA：ffmpeg 默认 UA 为 Lavf 且无 Referer，
# 直接用 playUrl 接口返回的地址拉流会得到 403 Forbidden（退出码 3436169992）。
_BILI_LIVE_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
_BILI_LIVE_HEADERS = (
    f"Referer: https://live.bilibili.com/\r\n"
    f"User-Agent: {_BILI_LIVE_UA}\r\n"
)


# 直播「录制起点」选项：显示文案 -> 存储值（存储值是不翻译的配置值）。
# 存储值为 "live"（当前位置）/ 正整数（N 分钟前）/ "start"（从直播开始）。
def get_live_start_mode_options():
    return [
        (tr("当前位置（直播最前沿）"), "live"),
        (tr("5 分钟前"), 5),
        (tr("15 分钟前"), 15),
        (tr("30 分钟前"), 30),
        (tr("1 小时前"), 60),
        (tr("2 小时前"), 120),
        (tr("从直播开始"), "start"),
    ]


def resolve_record_start_ts(api, room_id, mode):
    """根据「录制起点」模式计算时移时间戳 ts（Unix 秒），返回 None 表示直播最前沿。

    - "live" / None           -> None（不时移，从当前位置录制）
    - "start"                 -> 开播时间；拿不到则回退到 3 小时前（尽力时移，
                                 CDN 会钳到可回溯起点）
    - 正整数 N                -> 当前时间 - N 分钟
    """
    if mode is None or mode == "live":
        return None
    if mode == "start":
        start_time = None
        if api is not None:
            try:
                start_time = api.get_live_start_time(room_id)
            except Exception:
                start_time = None
        if start_time:
            return int(start_time)
        # 兜底：开播时间未知时尽力往前回溯 3 小时（时移窗口通常有限）
        return int(time.time()) - 3 * 3600
    try:
        minutes = int(mode)
    except (TypeError, ValueError):
        return None
    if minutes <= 0:
        return None
    return int(time.time()) - minutes * 60



class LiveRecorder:
    """直播录制器（参照视频下载引擎的成熟基础设施重写）。

    与旧版差异（对齐 download_engine.py 的做法）：
    1. ffmpeg 不再强依赖系统 PATH，而是走 ``utils.ffmpeg_provider.ensure_ffmpeg``：
       本地 bin/ 优先，缺失则后台下载（约 80MB，下载完自动开始），与「视频下载」一致。
    2. 输出文件名用 safe_filename 清洗 + file_conflict_resolution（auto_rename）处理同名，
       并带「标题 + 时间戳」，与下载产物命名规则一致。
    3. 断流自动重连时通过 ``refetch`` 回调重新获取「新鲜」流地址（直播 URL 约几分钟即过期），
       而不是盲目复用早已失效的旧地址。
    4. 开始 / 停止 / 自动重连 时发送 Windows 原生通知（与下载完成通知同款体验）。
    """

    def __init__(self, config=None, output_dir=None, logger=None):
        self.config = config
        # 日志器：由调用方传入（与下载引擎一致），未传则为 None（静默）
        self.logger = logger
        # output_dir 优先级：显式传入 > 配置 download_path > 当前目录
        if output_dir:
            self.output_dir = output_dir
        elif config is not None:
            self.output_dir = normalize_download_path(
                config.get("download_path")) or os.getcwd()
        else:
            self.output_dir = os.getcwd()
        # 是否用户显式指定了目录：仅当使用默认（配置 download_path）时才自动归类子目录，
        # 避免覆盖用户在录制对话框里手动选择的路径。
        self._explicit_dir = bool(output_dir)
        self.proc = None
        self.thread = None
        self.running = False
        self.stop_requested = False
        self.current_outpath = None
        self.ffmpeg_path = None
        self._thread_started = False

    def _resolve_out_dir(self):
        out = self.output_dir or os.getcwd()
        # 按视频种类分文件夹：直播统一归入『直播』子目录
        # （仅当用户未自定义目录、且开启 create_folder 时生效）
        if (self.config is not None
                and self.config.get("create_folder", True)
                and not self._explicit_dir):
            out = os.path.join(out, "直播")
        try:
            os.makedirs(out, exist_ok=True)
        except Exception:
            pass
        return out

    def _default_ext(self):
        """录制封装格式对应的文件扩展名（来自「直播录制封装格式」设置）。"""
        fmt = "mp4"
        if self.config is not None:
            fmt = self.config.get("live_record_format", "mp4") or "mp4"
        return f".{fmt}" if fmt else ".mp4"

    def _make_outpath(self, filename):
        """生成最终输出路径：safe_filename + 同名冲突处理（auto_rename）。

        filename 为空时自动生成 ``标题_时间戳.mp4``（标题由调用方通过 filename 传入）。
        """
        out_dir = self._resolve_out_dir()
        if not filename:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"live_record_{timestamp}{self._default_ext()}"
        base, ext = os.path.splitext(filename)
        base = safe_filename(base)
        ext = (ext or "").lower()
        if ext not in (".mp4", ".mkv", ".flv", ".ts"):
            ext = ".mp4"
        mode = "auto_rename"
        if self.config is not None:
            mode = self.config.get("file_conflict_resolution", "auto_rename") or "auto_rename"
        if mode == "auto_rename":
            base, _ = resolve_filename_collision(out_dir, base, (ext,))
        return os.path.join(out_dir, base + ext)

    def _build_segment_name(self, title_hint=None):
        """断流重连后生成新的分段文件名（带时间戳，避免覆盖上一段）。"""
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        prefix = safe_filename(title_hint) if title_hint else "live_record"
        return f"{prefix}_{timestamp}{self._default_ext()}"

    def start(self, stream_url, filename=None, auto_reconnect=True, refetch=None,
              title_hint=None):
        """开始录制。

        - stream_url: 首个片段使用的流地址（通常由对话框选中的清晰度决定）。
        - refetch: 断流重连时调用的回调，返回「新鲜」流地址（或 None 表示复用旧地址）。
        - title_hint: 用于自动生成文件名 / 分段名（一般传主播名或房间标题）。
        """
        if self.is_recording():
            raise RuntimeError("已在录制中")
        if not filename:
            prefix = safe_filename(title_hint) if title_hint else "live_record"
            filename = f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}{self._default_ext()}"
        outpath = self._make_outpath(filename)
        self.current_outpath = outpath
        self.stop_requested = False
        self.running = True
        self._thread_started = False
        self._pending = (stream_url, outpath, auto_reconnect, refetch, title_hint)

        # ---- ffmpeg 解析：复用下载引擎同款供应器（本地优先 + 运行时下载）----
        from utils.ffmpeg_provider import ensure_ffmpeg
        ffmpeg = ensure_ffmpeg(self.logger, on_done=self._begin)
        if ffmpeg is not None:
            # 本地已存在，直接开始（on_done 不会被调用，避免重复启动）
            self._begin(ffmpeg)
        return outpath

    def _begin(self, ffmpeg_path):
        """ffmpeg 就绪后真正启动录制线程（可能被 ensure_ffmpeg 的回调异步触发）。"""
        if not self.running or self.stop_requested:
            return
        if self._thread_started:
            return
        self._thread_started = True
        self.ffmpeg_path = ffmpeg_path
        self.thread = threading.Thread(
            target=self._record_loop, args=self._pending, daemon=True)
        self.thread.start()
        name = os.path.basename(self.current_outpath or "")
        self.logger and self.logger.log(f"开始录制直播：{name}")
        send_windows_notification(
            "🎬 B站下载器 - 直播录制",
            f"开始录制：{name}\n📂 {os.path.dirname(self.current_outpath or '')}",
            duration=4)

    def _build_ffmpeg_cmd(self, stream_url, outpath):
        """根据「直播录制编码」设置构建 ffmpeg 命令。

        - copy : 原始流直接封装（CPU 占用最低；HEVC/AV1 源在部分播放器
                 会提示「解码不受支持」）。
        - h264 : 实时转码为 H.264（兼容性最好，CPU 占用较高）。
        - h265 : 实时转码为 H.265（体积更小，需播放器支持 HEVC）。

        另加 ``-loglevel error``：ffmpeg 会持续向 stderr 刷进度行，而录制线程
        并不消费 PIPE；长录制时 PIPE 缓冲区写满会导致 ffmpeg 卡死，error 级别
        日志量极小，可安全保留 PIPE 用于排错。
        """
        codec = "copy"
        if self.config is not None:
            codec = self.config.get("live_record_codec", "copy") or "copy"
        # 注意：不要加 -nostdin——stop() 需要通过 stdin 发送 "q" 让 ffmpeg
        # 优雅收尾并写入 MP4 索引（moov box），否则强杀进程会产生打不开的文件。
        cmd = [self.ffmpeg_path, "-y", "-loglevel", "error",
               # 关键：直播 CDN 校验 Referer（否则 403 Forbidden）。
               # -headers 必须放在 -i 之前，只作用于该输入的 HTTP 请求。
               "-headers", _BILI_LIVE_HEADERS, "-i", stream_url]
        if codec == "h264":
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-c:a", "aac", "-b:a", "160k"]
        elif codec == "h265":
            cmd += ["-c:v", "libx265", "-preset", "veryfast", "-crf", "26",
                    "-c:a", "aac", "-b:a", "160k"]
        else:
            cmd += ["-c", "copy"]
        # MP4/MOV 是 moov-at-end 封装：正常退出才会把索引写进文件尾。加 faststart
        # 让索引落到文件头，配合 stop() 的优雅退出，中途停止也能正常播放。
        ext = os.path.splitext(outpath)[1].lower()
        if ext in (".mp4", ".mov"):
            cmd += ["-movflags", "+faststart"]
        cmd.append(outpath)
        return cmd

    def _record_loop(self, stream_url, outpath, auto_reconnect, refetch, title_hint):
        current_url = stream_url
        while self.running and not self.stop_requested:
            try:
                cmd = self._build_ffmpeg_cmd(current_url, outpath)
                self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                             stdout=subprocess.DEVNULL,
                                             stderr=subprocess.PIPE)
                self.proc.wait()
                if self.proc.returncode not in (0, None) and not self.stop_requested:
                    # ffmpeg 非 0 退出：读取 error 级日志帮助定位（编码器缺失、
                    # 流地址失效等），避免静默失败。
                    try:
                        err = (self.proc.stderr.read() or b"").decode(
                            "utf-8", "replace").strip()
                    except Exception:
                        err = ""
                    # ffmpeg 打开失败时会先打印整条带签名的 URL（数百字符），
                    # 干扰排查；只保留真正的错误行。
                    err_lines = [
                        ln.strip() for ln in err.splitlines()
                        if ln.strip() and "://" not in ln
                    ]
                    brief = " | ".join(err_lines[-3:]) or "<无错误输出>"
                    self.logger and self.logger.log(
                        f"ffmpeg 退出码 {self.proc.returncode}：{brief}")
                if self.stop_requested or not self.running:
                    break
                if auto_reconnect:
                    # ---- 重新获取新鲜流地址（直播 URL 会过期）----
                    new_url = None
                    if callable(refetch):
                        try:
                            new_url = refetch()
                        except Exception as e:
                            self.logger and self.logger.log(f"重连获取流地址失败：{e}")
                            new_url = None
                    if not new_url:
                        new_url = current_url  # 兜底：沿用旧地址
                    current_url = new_url
                    # 新分段文件（带时间戳，避免覆盖上一段）
                    outpath = self._make_outpath(
                        self._build_segment_name(title_hint))
                    self.current_outpath = outpath
                    self.logger and self.logger.log(f"直播中断，尝试重连，新文件：{os.path.basename(outpath)}")
                    send_windows_notification(
                        "🎬 B站下载器 - 直播录制",
                        f"直播中断，自动重连中…\n📄 {os.path.basename(outpath)}",
                        duration=4)
                    time.sleep(3)
                else:
                    break
            except Exception as e:
                if self.stop_requested or not self.running:
                    break
                self.logger and self.logger.log(f"录制异常：{e}")
                if auto_reconnect:
                    time.sleep(3)
                else:
                    break

    def stop(self):
        """停止录制。

        关键：绝不能直接 ``terminate()`` 强杀 ffmpeg。MP4/MOV 的索引（moov box）
        在文件尾，进程被强杀时索引没写完，文件会「能看大小却打不开」。正确做法
        是往 stdin 写 ``q``，让 ffmpeg 正常收尾、写完索引后再退出；只有在优雅
        退出超时（流卡死）时才降级为强杀，并提示该文件可能损坏。
        """
        self.stop_requested = True
        proc = self.proc
        graceful = False
        if proc and proc.poll() is None:
            # 1) 优雅退出：q 是 ffmpeg 的「退出并写完当前文件」指令
            try:
                if proc.stdin is not None:
                    proc.stdin.write(b"q")
                    proc.stdin.flush()
                    try:
                        proc.stdin.close()
                    except Exception:
                        pass
                proc.wait(timeout=6)
                graceful = True
            except Exception:
                # 2) 超时降级强杀（仅此情况可能产生索引缺失的文件）
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        self.proc = None
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=3)
        name = os.path.basename(self.current_outpath or "")
        if not graceful and name:
            self.logger and self.logger.log(
                f"警告：{name} 为强制停止，若无法播放可用 ffmpeg 修复索引。")
        self.logger and self.logger.log(f"已停止录制：{name}")
        send_windows_notification(
            "🎬 B站下载器 - 直播录制",
            f"已停止录制：{name}",
            duration=4)

    def is_recording(self):
        return self.running and (self.proc is None or self.proc.poll() is None)
