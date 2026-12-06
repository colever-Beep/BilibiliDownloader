import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, FONT, FONT_EN, SPRING} from './theme';

/* 高仿 BilibiliDownloader 主界面：左侧导航 + 顶部输入 + 下载队列 */

type RowState = {name: string; progress: number; done?: boolean; speed?: string};

export const MainWindow: React.FC<{
  dark?: boolean;
  accent?: string;
  rows?: RowState[];
  url?: string;
  showQueue?: boolean;
  style?: React.CSSProperties;
}> = ({dark = true, accent = C.pink, rows = [], url = '', showQueue = true, style}) => {
  const bg = dark ? '#171821' : '#f5f6fa';
  const card = dark ? '#1e202b' : '#ffffff';
  const text = dark ? '#ececf2' : '#20222e';
  const sub = dark ? '#8b8d9c' : '#7a7d8c';
  const line = dark ? 'rgba(255,255,255,0.08)' : 'rgba(20,20,40,0.08)';
  return (
    <div style={{width: '100%', height: '100%', background: bg, display: 'flex', fontFamily: FONT, color: text, overflow: 'hidden', ...style}}>
      {/* 侧边栏 */}
      <div style={{width: 132, background: dark ? '#12131b' : '#eceef4', borderRight: `1px solid ${line}`, display: 'flex', flexDirection: 'column', padding: '18px 0', flexShrink: 0}}>
        <div style={{display: 'flex', alignItems: 'center', gap: 8, padding: '0 16px', marginBottom: 24}}>
          <div style={{width: 20, height: 20, borderRadius: 6, background: accent}} />
          <span style={{fontSize: 13, fontWeight: 600, color: text}}>BiliDownloader</span>
        </div>
        {['🏠 首页', '⬇ 下载', '📁 队列', '⚙ 设置'].map((item, i) => (
          <div key={item} style={{padding: '11px 18px', fontSize: 13, color: i === 1 ? accent : sub, background: i === 1 ? `${accent}1f` : 'transparent', borderLeft: i === 1 ? `3px solid ${accent}` : '3px solid transparent'}}>{item}</div>
        ))}
      </div>
      {/* 主区 */}
      <div style={{flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0}}>
        <div style={{height: 46, borderBottom: `1px solid ${line}`, display: 'flex', alignItems: 'center', padding: '0 18px', fontSize: 12, color: sub}}>视频下载</div>
        <div style={{padding: '16px 18px', display: 'flex', gap: 10}}>
          <div style={{flex: 1, height: 34, borderRadius: 8, border: `1px solid ${line}`, background: dark ? '#20222d' : '#fff', display: 'flex', alignItems: 'center', padding: '0 12px', fontSize: 12, color: sub, fontFamily: FONT_EN, overflow: 'hidden', whiteSpace: 'nowrap'}}>
            {url || '粘贴 B 站视频 / 番剧 / 直播链接…'}
          </div>
          <div style={{width: 70, height: 34, borderRadius: 8, background: accent, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, color: '#fff', fontWeight: 600}}>解析</div>
        </div>
        {showQueue && (
          <div style={{flex: 1, margin: '0 18px 18px', background: card, borderRadius: 10, border: `1px solid ${line}`, overflow: 'hidden'}}>
            <div style={{display: 'flex', padding: '10px 14px', fontSize: 11, color: sub, borderBottom: `1px solid ${line}`}}>
              <span style={{flex: 1}}>任务</span><span style={{width: 90}}>进度</span><span style={{width: 66, textAlign: 'right'}}>速度</span>
            </div>
            {rows.map((r, i) => (
              <div key={i} style={{display: 'flex', alignItems: 'center', padding: '10px 14px', borderBottom: `1px solid ${line}`, gap: 8}}>
                <div style={{width: 8, height: 8, borderRadius: 4, background: r.done ? '#4ec9a0' : accent, flexShrink: 0}} />
                <span style={{flex: 1, fontSize: 11, color: text, overflow: 'hidden', whiteSpace: 'nowrap', textOverflow: 'ellipsis'}}>{r.name}</span>
                <div style={{width: 78, height: 5, borderRadius: 3, background: dark ? '#2c2e3a' : '#e8e9f0', overflow: 'hidden'}}>
                  <div style={{width: `${r.progress * 100}%`, height: '100%', background: r.done ? '#4ec9a0' : accent}} />
                </div>
                <span style={{width: 60, textAlign: 'right', fontSize: 10, color: sub, fontFamily: FONT_EN}}>{r.done ? '完成' : r.speed ?? '等待'}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

/* 解析选择对话框：画质 / 封装 / 附加内容 */
export const SelectDialog: React.FC<{
  accent?: string;
  qualityIndex?: number;
  checked?: boolean[];
  dark?: boolean;
  style?: React.CSSProperties;
}> = ({accent = C.pink, qualityIndex = 1, checked = [true, true, false], dark = true, style}) => {
  const bg = dark ? '#20222d' : '#fff';
  const text = dark ? '#ececf2' : '#20222e';
  const sub = dark ? '#8b8d9c' : '#7a7d8c';
  const line = dark ? 'rgba(255,255,255,0.09)' : 'rgba(20,20,40,0.08)';
  const qualities = ['1080p', '4K', '8K', '杜比视界'];
  const extras = ['弹幕', '字幕', '封面 · 元数据'];
  return (
    <div style={{width: '100%', height: '100%', background: dark ? '#171821' : '#f0f1f6', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: FONT, ...style}}>
      <div style={{width: '86%', background: bg, borderRadius: 12, border: `1px solid ${line}`, padding: 20, color: text, boxShadow: '0 16px 40px rgba(0,0,0,0.25)'}}>
        <div style={{fontSize: 15, fontWeight: 600, marginBottom: 16}}>选择要下载的内容</div>
        <div style={{fontSize: 11, color: sub, marginBottom: 8}}>画质</div>
        <div style={{display: 'flex', gap: 8, marginBottom: 18}}>
          {qualities.map((q, i) => (
            <div key={q} style={{padding: '7px 14px', borderRadius: 7, fontSize: 11, background: i === qualityIndex ? accent : dark ? '#2b2d38' : '#eef0f5', color: i === qualityIndex ? '#fff' : sub}}>{q}</div>
          ))}
        </div>
        <div style={{fontSize: 11, color: sub, marginBottom: 8}}>附加内容</div>
        {extras.map((e, i) => (
          <div key={e} style={{display: 'flex', alignItems: 'center', gap: 10, padding: '7px 0', fontSize: 12}}>
            <div style={{width: 15, height: 15, borderRadius: 4, border: `1.5px solid ${checked[i] ? accent : sub}`, background: checked[i] ? accent : 'transparent', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff', fontSize: 10}}>{checked[i] ? '✓' : ''}</div>
            {e}
          </div>
        ))}
      </div>
    </div>
  );
};

/* 设置窗口：强调色与主题 */
export const SettingsWindow: React.FC<{accent?: string; light?: boolean; style?: React.CSSProperties}> = ({accent = C.pink, light = false, style}) => {
  const bg = light ? '#f7f7fb' : '#1b1d27';
  const text = light ? '#1a1a2e' : '#ececf2';
  const sub = light ? '#6b6e7d' : '#8b8d9c';
  return (
    <div style={{width: '100%', height: '100%', background: bg, fontFamily: FONT, color: text, padding: 22, ...style}}>
      <div style={{fontSize: 15, fontWeight: 600, marginBottom: 18}}>设置</div>
      <div style={{fontSize: 11, color: sub, marginBottom: 10}}>外观</div>
      {['浅色', '深色', '跟随系统'].map((t, i) => (
        <div key={t} style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 12px', borderRadius: 7, background: light ? '#fff' : '#242632', marginBottom: 8, fontSize: 11}}>
          <span>{t}</span><div style={{width: 12, height: 12, borderRadius: 6, border: `2px solid ${i === 1 ? accent : sub}`}} />
        </div>
      ))}
      <div style={{fontSize: 11, color: sub, margin: '16px 0 10px'}}>强调色</div>
      <div style={{display: 'flex', gap: 10}}>
        {[C.pink, C.purple, C.blue, '#4ec9a0'].map((col) => (
          <div key={col} style={{width: 20, height: 20, borderRadius: 10, background: col, boxShadow: col === accent ? `0 0 0 3px ${col}55` : 'none'}} />
        ))}
      </div>
    </div>
  );
};

/* 直播录制卡片 */
export const LiveCard: React.FC<{accent?: string; recording?: boolean; progress?: number; segments?: number; style?: React.CSSProperties}> = ({accent = C.pink, recording = false, progress = 0, segments = 0, style}) => {
  const frame = useCurrentFrame();
  const pulse = 0.4 + 0.6 * Math.abs(Math.sin(frame * Math.PI / 30));
  return (
    <div style={{width: '100%', height: '100%', background: '#171821', fontFamily: FONT, color: '#ececf2', padding: 24, display: 'flex', flexDirection: 'column', ...style}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 12, marginBottom: 22}}>
        <div style={{width: 12, height: 12, borderRadius: 6, background: accent, opacity: recording ? pulse : 0.3, boxShadow: recording ? `0 0 16px ${accent}` : 'none'}} />
        <span style={{fontFamily: FONT_EN, fontSize: 14, fontWeight: 700, color: accent, letterSpacing: 3}}>LIVE</span>
        <span style={{fontSize: 12, color: '#8b8d9c'}}>房间 21852 · 原画</span>
      </div>
      <div style={{display: 'flex', gap: 10, marginBottom: 22}}>
        <div style={{padding: '7px 14px', borderRadius: 7, background: `${accent}22`, color: accent, fontSize: 11}}>录制中</div>
        <div style={{padding: '7px 14px', borderRadius: 7, background: '#242632', color: '#8b8d9c', fontSize: 11}}>断流自动重连</div>
      </div>
      <div style={{height: 6, borderRadius: 3, background: '#2b2d38', overflow: 'hidden', marginBottom: 18}}>
        <div style={{width: `${progress * 100}%`, height: '100%', background: `linear-gradient(90deg, ${accent}, ${C.purple})`}} />
      </div>
      <div style={{display: 'flex', gap: 10}}>
        {[0, 1, 2].map((i) => (
          <div key={i} style={{flex: 1, padding: '10px', borderRadius: 7, background: '#20222d', fontSize: 10, color: i < segments ? '#ececf2' : '#5a5c6a', fontFamily: FONT_EN}}>
            stream_0{i + 1}.mp4
          </div>
        ))}
      </div>
    </div>
  );
};

/* 高仿笔记本样机：把界面嵌进屏幕 */
export const Laptop: React.FC<{
  children: React.ReactNode;
  width: number;
  style?: React.CSSProperties;
  rotateY?: number;
}> = ({children, width, style, rotateY = 0}) => {
  const screenH = width * 0.585;
  return (
    <div style={{width, transform: `perspective(1600px) rotateY(${rotateY}deg)`, ...style}}>
      <div style={{height: screenH, borderRadius: 12, border: '8px solid #2b2d38', background: '#000', overflow: 'hidden', boxShadow: '0 30px 80px rgba(0,0,0,0.35)'}}>
        {children}
      </div>
      <div style={{height: 10, margin: '0 -4%', borderRadius: '0 0 14px 14px', background: 'linear-gradient(180deg,#3a3d4a,#22242e)'}} />
    </div>
  );
};

/* 鼠标光标（白色箭头 + 粉色点击波纹） */
export const MouseCursor: React.FC<{x: number; y: number; click?: number; scale?: number}> = ({x, y, click = 0, scale = 1}) => {
  const ripple = click > 0 ? Math.min(1, click) : 0;
  return (
    <div style={{position: 'absolute', left: x, top: y, transform: `scale(${scale})`, zIndex: 100, pointerEvents: 'none'}}>
      <svg width="28" height="34" viewBox="0 0 28 34" fill="none">
        <path d="M3 2 L3 27 L10 20 L15 31 L20 29 L15 18 L25 17 Z" fill="#fff" stroke="#22242e" strokeWidth="1.6" strokeLinejoin="round" />
      </svg>
      {ripple > 0 && (
        <div style={{position: 'absolute', left: -2, top: -2, width: 22 + 26 * ripple, height: 22 + 26 * ripple, borderRadius: '50%', border: `2px solid ${C.pink}`, opacity: 1 - ripple, marginLeft: -(13 * ripple), marginTop: -(13 * ripple)}} />
      )}
    </div>
  );
};

/* 沿关键帧路径移动的光标：keys = [{f,x,y,click}] */
export const CursorPath: React.FC<{keys: {f: number; x: number; y: number; click?: boolean}[]; offset?: number}> = ({keys, offset = 0}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const f = frame - offset;
  if (keys.length === 0) return null;
  let x = keys[0].x, y = keys[0].y, click = 0;
  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i], b = keys[i + 1];
    if (f >= a.f && f < b.f) {
      const p = spring({frame: f - a.f, fps, config: {...SPRING, damping: 30}});
      x = a.x + (b.x - a.x) * p;
      y = a.y + (b.y - a.y) * p;
      if (a.click) click = interpolate(f - a.f, [0, 16], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
      break;
    }
  }
  if (f >= keys[keys.length - 1].f) { x = keys[keys.length - 1].x; y = keys[keys.length - 1].y; }
  return <MouseCursor x={x} y={y} click={click} />;
};
