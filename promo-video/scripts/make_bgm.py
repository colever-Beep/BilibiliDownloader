# -*- coding: utf-8 -*-
"""为宣传片程序化合成 65s 氛围 BGM（无版权、可循环、Win11 宣传片风格）。
输出 public/audio/bgm.wav (44.1kHz / 16bit / stereo)。
"""
import math
import os
import struct
import wave

import numpy as np

SR = 44100
DUR = 65.0
BPM = 84.0
BEAT = 60.0 / BPM
N = int(SR * DUR)
t = np.arange(N, dtype=np.float64) / SR
rng = np.random.default_rng(20261206)


def midi(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def add_note(buf, start, dur, freq, amp, kind="pad", pan=0.0):
    """把单个音符叠加进立体声 buffer。"""
    i0 = int(start * SR)
    i1 = min(N, i0 + int(dur * SR))
    if i0 >= N or i1 <= i0:
        return
    local = np.arange(i1 - i0, dtype=np.float64) / SR
    if kind == "pad":
        env = np.minimum(local / 0.28, 1.0) * np.minimum((dur - local) / 0.45, 1.0)
        env = np.clip(env, 0, 1)
        tone = (np.sin(2 * np.pi * freq * local)
                + 0.30 * np.sin(2 * np.pi * freq * 2 * local)
                + 0.10 * np.sin(2 * np.pi * freq * 3 * local))
        det = np.sin(2 * np.pi * freq * 1.003 * local) + 0.25 * np.sin(2 * np.pi * freq * 0.997 * local)
        sig = (tone * 0.7 + det * 0.5) * env
    elif kind == "pluck":
        env = np.exp(-5.0 * local) * np.minimum(local / 0.006, 1.0)
        sig = (np.sin(2 * np.pi * freq * local)
               + 0.42 * np.sin(2 * np.pi * freq * 2 * local)) * env
    elif kind == "bass":
        env = np.minimum(local / 0.02, 1.0) * np.exp(-2.2 * local)
        sig = (np.sin(2 * np.pi * freq * local)
               + 0.18 * np.sin(2 * np.pi * freq * 2 * local)) * env
    elif kind == "bell":
        env = np.exp(-3.2 * local) * np.minimum(local / 0.004, 1.0)
        sig = (np.sin(2 * np.pi * freq * local)
               + 0.5 * np.sin(2 * np.pi * freq * 2.01 * local)
               + 0.25 * np.sin(2 * np.pi * freq * 3.98 * local)) * env
    else:
        sig = np.sin(2 * np.pi * freq * local)
    sig *= amp
    l = np.sqrt((1.0 - pan) / 2.0)
    r = np.sqrt((1.0 + pan) / 2.0)
    buf[0, i0:i1] += sig * l
    buf[1, i0:i1] += sig * r


buf = np.zeros((2, N), dtype=np.float64)

# 4 小节和弦循环（Am9 - Fmaj7 - Cmaj9 - Gadd9），每小节 4 拍
chords = [
    [57, 60, 64, 67, 71],   # Am9
    [53, 57, 60, 64, 67],   # Fmaj9
    [48, 52, 55, 59, 62],   # Cmaj7 (低把位)
    [55, 59, 62, 66, 69],   # Gadd9
]
bass_roots = [45, 41, 36, 43]  # A2 F2 C2 G2

bar_dur = BEAT * 4
total_bars = int(math.ceil(DUR / bar_dur))

for b in range(total_bars):
    bar_start = b * bar_dur
    if bar_start > DUR:
        break
    ch = chords[b % 4]
    root = bass_roots[b % 4]

    # Pad：整小节铺底，两个八度轻微 detune
    for j, m in enumerate(ch[1:]):
        f = midi(m)
        add_note(buf, bar_start, bar_dur + 0.3, f, 0.055, "pad", pan=(-0.35 + 0.18 * j))
        add_note(buf, bar_start, bar_dur + 0.3, f / 2, 0.030, "pad", pan=(0.30 - 0.15 * j))

    # Bass：每小节第 1、3 拍
    for beat_idx in (0, 2):
        f = midi(root - (12 if beat_idx == 2 else 0))
        add_note(buf, bar_start + beat_idx * BEAT, BEAT * 1.6, f, 0.16, "bass")

    # 琶音：8 分音符，走和弦音（含高八度）
    arp_notes = [midi(m + 12) for m in ch[1:]] + [midi(ch[-1] + 24)]
    for k in range(8):
        st = bar_start + k * (BEAT / 2)
        if st > DUR:
            break
        f = arp_notes[k % len(arp_notes)]
        add_note(buf, st, BEAT * 0.9, f, 0.075, "pluck", pan=(-0.5 if k % 2 else 0.5))

    # 柔和铃音：每小节第 1 拍点缀
    if b % 2 == 0:
        add_note(buf, bar_start, BEAT * 2.2, midi(ch[-1] + 12), 0.045, "bell", pan=0.15)

# 极简打击：轻 kick（1、3 拍）+ 轻 hat（8 分反拍）
for b in range(total_bars):
    bar_start = b * bar_dur
    if bar_start > DUR:
        break
    for beat_idx in (0, 1, 2, 3):
        st = bar_start + beat_idx * BEAT
        if st > DUR:
            break
        i0 = int(st * SR)
        i1 = min(N, i0 + int(0.22 * SR))
        if i1 <= i0:
            continue
        local = np.arange(i1 - i0) / SR
        amp = 0.16 if beat_idx in (0, 2) else 0.085
        freq = 115 - 70 * (local / 0.22)
        kick = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-16 * local) * amp
        buf[:, i0:i1] += kick
    for k in range(8):
        st = bar_start + k * (BEAT / 2) + BEAT / 4
        if st > DUR:
            break
        i0 = int(st * SR)
        i1 = min(N, i0 + int(0.05 * SR))
        if i1 <= i0:
            continue
        local = np.arange(i1 - i0) / SR
        noise = rng.standard_normal(i1 - i0)
        hp = np.diff(np.concatenate(([0], noise)))
        hat = hp * np.exp(-70 * local) * 0.020
        buf[:, i0:i1] += hat

# 空气感 texture：极轻噪声 + 缓慢呼吸
noise_layer = rng.standard_normal(N)
# 简易低通（滑动平均）制造柔和风声
kernel = np.ones(220) / 220
soft = np.convolve(noise_layer, kernel, mode="same")
lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t)
buf[0] += soft * lfo * 0.010
buf[1] += np.roll(soft, 37) * lfo * 0.010

# 简易混响：多抽头延迟叠加
def reverb(x, taps=((0.031, 0.30), (0.057, 0.22), (0.089, 0.16), (0.131, 0.11), (0.197, 0.07))):
    out = x.copy()
    for delay, g in taps:
        d = int(delay * SR)
        out[d:] += x[:-d] * g
    return out

buf[0] = reverb(buf[0])
buf[1] = reverb(buf[1])

# 首尾淡入淡出（3s 淡入，3.5s 淡出，循环点落在光斑幕）
fade_in = int(3.0 * SR)
fade_out = int(3.5 * SR)
buf[:, :fade_in] *= np.linspace(0, 1, fade_in)
buf[:, -fade_out:] *= np.linspace(1, 0, fade_out)

# 归一化防削波
peak = np.max(np.abs(buf))
buf = buf / peak * 0.90

# 写 16bit 立体声 wav
out_path = os.path.join(os.path.dirname(__file__), "..", "public", "audio", "bgm.wav")
out_path = os.path.abspath(out_path)
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with wave.open(out_path, "w") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    frames = np.int16(np.clip(buf.T, -1, 1) * 32767).tobytes()
    wf.writeframes(frames)

print("BGM written:", out_path, "duration:", round(N / SR, 2), "s", "size:", round(os.path.getsize(out_path) / 1e6, 2), "MB")
