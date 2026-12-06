import type React from 'react';
import {Easing, interpolate} from 'remotion';

export const C = {
  pink: '#f07090',
  pinkSoft: '#ff9db4',
  purple: '#b28cff',
  blue: '#5aa9ff',
  dark: '#161823',
  dark2: '#10121c',
  panel: '#1e2130',
  light: '#f7f7fb',
  textDark: '#f5f5f8',
  textLight: '#1a1a2e',
};

export const FONT =
  "'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', 'Segoe UI', 'Hiragino Sans GB', sans-serif";
export const FONT_EN = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

export const SPRING = {damping: 20, stiffness: 120, mass: 0.9};
export const SPRING_SOFT = {damping: 26, stiffness: 90, mass: 1};

/** 每幕内容自身的呼吸式淡入淡出（背景极光常驻，不随之消失）。 */
export const sceneEnvelope = (frame: number, duration: number, fade = 12): number =>
  interpolate(
    frame,
    [0, fade, duration - fade, duration],
    [0, 1, 1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}
  );

/**  cinematic 镜头缓动 */
export const camEase = Easing.inOut(Easing.cubic);

/** 线性插值辅助 */
export const lerp = (a: number, b: number, p: number) => a + (b - a) * p;

/** 玻璃卡片通用样式 */
export const glass = (light = false): React.CSSProperties => ({
  background: light ? 'rgba(255,255,255,0.72)' : 'rgba(255,255,255,0.06)',
  backdropFilter: 'blur(16px)',
  WebkitBackdropFilter: 'blur(16px)',
  border: `1px solid ${light ? 'rgba(20,20,40,0.08)' : 'rgba(255,255,255,0.10)'}`,
  borderRadius: 20,
  boxShadow: light
    ? '0 12px 40px rgba(30,30,60,0.10)'
    : '0 12px 40px rgba(0,0,0,0.28)',
});
