import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, FONT, FONT_EN, SPRING} from './theme';

/** Win10 风格纯色底：默认品牌粉，可切蓝/白 */
export const SolidBG: React.FC<{color?: string; children: React.ReactNode}> = ({color = C.pink, children}) => {
  const frame = useCurrentFrame();
  const glow = 0.5 + 0.5 * Math.sin(frame * 0.012);
  return (
    <div style={{position: 'absolute', inset: 0, background: color, overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: -300, top: -300, width: 1000, height: 1000, borderRadius: '50%', background: 'rgba(255,255,255,0.10)', filter: 'blur(120px)', opacity: 0.3 + 0.2 * glow}} />
      <div style={{position: 'absolute', right: -260, bottom: -340, width: 900, height: 900, borderRadius: '50%', background: 'rgba(0,0,0,0.10)', filter: 'blur(120px)', opacity: 0.25 + 0.15 * glow}} />
      {children}
    </div>
  );
};

/** 超大白字标题：逐段弹出 */
export const BigTitle: React.FC<{
  lines: string[];
  y?: number;
  size?: number;
  delay?: number;
  color?: string;
  align?: 'left' | 'center';
  x?: number;
}> = ({lines, y = 200, size = 116, delay = 0, color = '#fff', align = 'left', x = 120}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return (
    <div style={{position: 'absolute', left: align === 'center' ? 0 : x, top: y, width: align === 'center' ? 1920 : undefined, textAlign: align === 'center' ? 'center' : 'left'}}>
      {lines.map((line, i) => {
        const p = spring({frame: frame - delay - i * 9, fps, config: SPRING});
        return (
          <div key={i} style={{fontFamily: FONT, fontSize: size, fontWeight: 700, color, lineHeight: 1.16, letterSpacing: 2, opacity: p, transform: `translateY(${(1 - p) * 40}px)`}}>
            {line}
          </div>
        );
      })}
    </div>
  );
};

/** 小标签（白色描边胶囊） */
export const WordPills: React.FC<{items: string[]; x: number; y: number; delay?: number; color?: string; vertical?: boolean}> = ({items, x, y, delay = 0, color = '#fff', vertical = false}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return (
    <div style={{position: 'absolute', left: x, top: y, display: 'flex', flexDirection: vertical ? 'column' : 'row', gap: vertical ? 20 : 18}}>
      {items.map((t, i) => {
        const p = spring({frame: frame - delay - i * 7, fps, config: SPRING});
        return (
          <div key={t} style={{fontFamily: FONT, fontSize: 34, fontWeight: 500, color, opacity: p, transform: `translateX(${(1 - p) * 24}px)`, borderBottom: `3px solid ${color}`, paddingBottom: 6}}>{t}</div>
        );
      })}
    </div>
  );
};

/** 色块强调的下划线扫过 */
export const Underline: React.FC<{x: number; y: number; width: number; delay?: number; color?: string; height?: number}> = ({x, y, width, delay = 0, color = '#fff', height = 8}) => {
  const frame = useCurrentFrame();
  const w = interpolate(frame - delay, [0, 20], [0, width], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return <div style={{position: 'absolute', left: x, top: y, width: w, height, background: color, borderRadius: height / 2}} />;
};

/** 英文小字说明 */
export const Caption: React.FC<{text: string; x: number; y: number; delay?: number; color?: string; size?: number; align?: 'left' | 'center'}> = ({text, x, y, delay = 0, color = 'rgba(255,255,255,0.82)', size = 30, align = 'left'}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - delay, fps, config: SPRING});
  return (
    <div style={{position: 'absolute', left: align === 'center' ? 0 : x, top: y, width: align === 'center' ? 1920 : undefined, textAlign: align, fontFamily: FONT_EN, fontSize: size, letterSpacing: 2, color, opacity: p, transform: `translateY(${(1 - p) * 14}px)`}}>
      {text}
    </div>
  );
};

/** 打字机文字 */
export const Typewriter: React.FC<{text: string; x: number; y: number; delay?: number; size?: number; color?: string; align?: 'left' | 'center'; font?: string}> = ({text, x, y, delay = 0, size = 40, color = '#fff', align = 'left', font = FONT_EN}) => {
  const frame = useCurrentFrame();
  const n = Math.floor(interpolate(frame - delay, [0, text.length * 1.6], [0, text.length], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  return (
    <div style={{position: 'absolute', left: align === 'center' ? 0 : x, top: y, width: align === 'center' ? 1920 : undefined, textAlign: align, fontFamily: font, fontSize: size, color, letterSpacing: 1}}>
      {text.slice(0, n)}<span style={{opacity: frame % 30 < 15 ? 1 : 0}}>|</span>
    </div>
  );
};
