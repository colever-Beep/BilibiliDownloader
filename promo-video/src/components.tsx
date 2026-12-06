import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, FONT, FONT_EN, SPRING, SPRING_SOFT, camEase, lerp, glass} from './theme';

/* ---------------- 极光背景 ---------------- */
const BLOBS = [
  {x: 0.22, y: 0.28, r: 640, color: C.pink, sp: 0.0031, ph: 0},
  {x: 0.78, y: 0.24, r: 560, color: C.purple, sp: 0.0024, ph: 1.7},
  {x: 0.62, y: 0.82, r: 620, color: C.blue, sp: 0.0028, ph: 3.2},
  {x: 0.12, y: 0.78, r: 480, color: C.pink, sp: 0.0020, ph: 4.6},
];

export const AuroraBackground: React.FC<{light?: boolean}> = ({light = false}) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: light ? C.light : C.dark, overflow: 'hidden'}}>
      {BLOBS.map((b, i) => {
        const dx = Math.sin(frame * b.sp + b.ph) * 90;
        const dy = Math.cos(frame * b.sp * 0.8 + b.ph) * 70;
        const breathe = 0.78 + 0.22 * Math.sin(frame * b.sp * 1.6 + b.ph);
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: b.x * 1920 - b.r / 2 + dx,
              top: b.y * 1080 - b.r / 2 + dy,
              width: b.r,
              height: b.r,
              borderRadius: '50%',
              background: `radial-gradient(circle, ${b.color} 0%, ${b.color}00 70%)`,
              opacity: (light ? 0.30 : 0.55) * breathe,
              filter: 'blur(70px)',
            }}
          />
        );
      })}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: light
            ? 'radial-gradient(circle at 50% 40%, rgba(255,255,255,0.35), rgba(247,247,251,0.0) 70%)'
            : 'radial-gradient(circle at 50% 45%, rgba(22,24,35,0.0) 20%, rgba(10,11,20,0.72) 100%)',
        }}
      />
    </AbsoluteFill>
  );
};

/* ---------------- 玻璃卡片 ---------------- */
export const GlassCard: React.FC<{
  children: React.ReactNode;
  style?: React.CSSProperties;
  light?: boolean;
  padding?: number | string;
}> = ({children, style, light = false, padding = 36}) => (
  <div style={{...glass(light), padding, ...style}}>{children}</div>
);

/* ---------------- 弹簧文字（逐词/逐段揭示） ---------------- */
export const SpringText: React.FC<{
  segments: string[];
  x?: number;
  y?: number;
  fontSize?: number;
  fontWeight?: number;
  color?: string;
  delay?: number;
  gap?: number;
  align?: 'left' | 'center' | 'right';
  font?: string;
  lineHeight?: number;
  letterSpacing?: number;
}> = ({
  segments,
  x = 0,
  y = 0,
  fontSize = 88,
  fontWeight = 500,
  color = C.textDark,
  delay = 0,
  gap = 7,
  align = 'left',
  font = FONT,
  lineHeight = 1.22,
  letterSpacing = 0,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return (
    <div
      style={{
        position: 'absolute',
        left: align === 'center' ? '50%' : x,
        top: y,
        transform: align === 'center' ? 'translateX(-50%)' : undefined,
        display: 'flex',
        flexDirection: 'column',
        alignItems: align === 'left' ? 'flex-start' : align === 'right' ? 'flex-end' : 'center',
      }}
    >
      {segments.map((seg, i) => {
        const p = spring({frame: frame - delay - i * gap, fps, config: SPRING});
        return (
          <div
            key={i}
            style={{
              fontFamily: font,
              fontSize,
              fontWeight,
              color,
              lineHeight,
              letterSpacing,
              opacity: p,
              transform: `translateY(${(1 - p) * 22}px)`,
              whiteSpace: 'nowrap',
            }}
          >
            {seg}
          </div>
        );
      })}
    </div>
  );
};

/* ---------------- 镜头运动（推拉 / 横移） ---------------- */
export const CameraRig: React.FC<{
  children: React.ReactNode;
  fromScale?: number;
  toScale?: number;
  fromX?: number;
  toX?: number;
  fromY?: number;
  toY?: number;
  duration: number;
  delay?: number;
}> = ({children, fromScale = 1, toScale = 1, fromX = 0, toX = 0, fromY = 0, toY = 0, duration, delay = 0}) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame - delay, [0, duration], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: camEase,
  });
  return (
    <AbsoluteFill
      style={{
        transform: `scale(${lerp(fromScale, toScale, p)}) translate(${lerp(fromX, toX, p)}px, ${lerp(fromY, toY, p)}px)`,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

/* ---------------- 图标 ---------------- */
export const TvIcon: React.FC<{size?: number; color?: string; style?: React.CSSProperties}> = ({
  size = 96,
  color = C.pink,
  style,
}) => (
  <svg width={size} height={size * 0.78} viewBox="0 0 120 94" fill="none" style={style}>
    <path d="M34 6 L52 24 M86 6 L68 24" stroke={color} strokeWidth="6" strokeLinecap="round" />
    <rect x="10" y="22" width="100" height="66" rx="17" fill={`${color}22`} stroke={color} strokeWidth="5" />
    <circle cx="43" cy="53" r="5" fill={color} />
    <circle cx="77" cy="53" r="5" fill={color} />
  </svg>
);

export const CheckMark: React.FC<{progress: number; color?: string; size?: number}> = ({
  progress,
  color = C.pink,
  size = 30,
}) => (
  <svg width={size} height={size} viewBox="0 0 32 32" fill="none">
    <path
      d="M7 17 L13 23 L25 9"
      stroke={color}
      strokeWidth="3.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeDasharray="36"
      strokeDashoffset={36 * (1 - progress)}
    />
  </svg>
);

export const StarIcon: React.FC<{size?: number; color?: string}> = ({size = 120, color = C.pink}) => (
  <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
    <path
      d="M50 8 L61 36 L91 38 L68 57 L76 87 L50 70 L24 87 L32 57 L9 38 L39 36 Z"
      fill={`${color}33`}
      stroke={color}
      strokeWidth="4"
      strokeLinejoin="round"
    />
  </svg>
);

export const PlatformGlyph: React.FC<{kind: 'windows' | 'macos' | 'linux'; size?: number; color?: string}> = ({
  kind,
  size = 64,
  color = C.textDark,
}) => {
  if (kind === 'windows') {
    return (
      <svg width={size} height={size} viewBox="0 0 64 64" fill="none">
        <path d="M8 12 L29 9 L29 30 L8 30 Z M33 8 L56 5 L56 30 L33 30 Z M8 34 L29 34 L29 55 L8 52 Z M33 34 L56 34 L56 59 L33 56 Z" fill={color} />
      </svg>
    );
  }
  if (kind === 'macos') {
    return (
      <svg width={size} height={size} viewBox="0 0 64 64" fill="none">
        <path d="M42 34 C42 26 48 23 49 22 C45 17 39 17 36 17 C30 17 26 21 23 21 C19 21 16 18 12 18 C7 18 3 21 1 26 C-3 34 0 46 4 52 C6 55 9 59 13 59 C16 59 18 57 22 57 C26 57 27 59 31 59 C35 59 38 56 40 53 C42 50 43 49 44 48 C38 46 42 34 42 34 Z M36 14 C39 10 41 5 40 1 C36 1 31 4 29 8 C27 11 26 16 29 19 C33 19 36 17 36 14 Z" fill={color} />
      </svg>
    );
  }
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none">
      <ellipse cx="32" cy="36" rx="20" ry="22" fill={color} />
      <ellipse cx="32" cy="21" rx="13" ry="12" fill={color} />
      <circle cx="27" cy="20" r="2.4" fill={C.dark} />
      <circle cx="37" cy="20" r="2.4" fill={C.dark} />
      <path d="M27 28 L32 32 L37 28 Z" fill="#f0a020" />
    </svg>
  );
};

/* ---------------- 胶囊标签 ---------------- */
export const Pill: React.FC<{
  text: string;
  x: number;
  y: number;
  delay: number;
  color?: string;
  fontSize?: number;
  light?: boolean;
}> = ({text, x, y, delay, color = C.textDark, fontSize = 26, light = false}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - delay, fps, config: SPRING_SOFT});
  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        padding: '12px 26px',
        ...glass(light),
        borderRadius: 999,
        fontFamily: FONT,
        fontSize,
        color,
        opacity: p,
        transform: `translateY(${(1 - p) * 14}px)`,
        whiteSpace: 'nowrap',
      }}
    >
      {text}
    </div>
  );
};

/* ---------------- 进度条 ---------------- */
export const ProgressBar: React.FC<{width: number; progress: number; color?: string; height?: number}> = ({
  width,
  progress,
  color = C.pink,
  height = 10,
}) => (
  <div style={{width, height, borderRadius: 999, background: 'rgba(255,255,255,0.10)', overflow: 'hidden'}}>
    <div
      style={{
        width: width * Math.max(0, Math.min(1, progress)),
        height,
        borderRadius: 999,
        background: `linear-gradient(90deg, ${color}, ${C.purple})`,
        boxShadow: `0 0 18px ${color}66`,
      }}
    />
  </div>
);

export {C, FONT, FONT_EN};
