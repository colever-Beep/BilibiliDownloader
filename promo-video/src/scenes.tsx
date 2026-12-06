import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {SolidBG, BigTitle, WordPills, Underline, Caption, Typewriter} from './win10';
import {MainWindow, SelectDialog, LiveCard, Laptop, CursorPath} from './MockUI';
import {C, FONT, FONT_EN, SPRING, sceneEnvelope} from './theme';

const useEnv = (duration: number, fade = 6) => {
  const frame = useCurrentFrame();
  return {frame, opacity: sceneEnvelope(frame, duration, fade)};
};

/* ============ Scene 01 · 品牌亮相 0–6s ============ */
export const BrandScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const icon = spring({frame: frame - 20, fps, config: SPRING});
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['让收藏，', '更有安全感']} y={250} size={128} delay={6} />
        <div style={{position: 'absolute', left: 1530, top: 250, transform: `scale(${0.6 + 0.4 * icon})`, opacity: icon}}>
          <Img src={staticFile('assets/icon.png')} style={{width: 260, filter: 'brightness(0) invert(1)'}} />
        </div>
        <Caption text="BilibiliDownloader" x={120} y={720} size={38} delay={50} />
        <Underline x={120} y={782} width={520} delay={62} />
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 02 · 界面初现 6–12s ============ */
export const IntroScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - 8, fps, config: SPRING});
  const x = interpolate(p, [0, 1], [1180, 700]);
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <WordPills items={['开源', '免费', '跨平台']} x={110} y={280} delay={10} vertical />
        <div style={{position: 'absolute', left: x, top: 260, transform: `scale(${0.86 + 0.14 * p})`, opacity: p}}>
          <Laptop width={1080} rotateY={-6}>
            <MainWindow rows={[]} url="" />
          </Laptop>
        </div>
        <div style={{position: 'absolute', inset: 0}}>
          <CursorPath keys={[{f: 40, x: 1300, y: 470}, {f: 76, x: 1180, y: 380, click: true}]} />
        </div>
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 03 · 批量解析 12–19s ============ */
export const BatchScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - 6, fps, config: SPRING});
  const urls = ['https://b23.tv/BV1xx411c7mD', 'https://b23.tv/BV1GJ411x7h7', 'https://b23.tv/BV1uv411q7fM'];
  const typed = urls.map((u, i) => u.slice(0, Math.floor(interpolate(frame - 26 - i * 16, [0, 24], [0, u.length], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}))));
  const rows = [
    {name: '【官方 MV】示例视频 01', progress: 1, done: true},
    {name: '技术分享：从零开始 02', progress: 0.7, speed: '2.4 MB/s'},
    {name: '番剧 · 第 12 话 03', progress: 0.35, speed: '1.8 MB/s'},
  ];
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['批量解析，一次搞定']} y={90} size={82} delay={4} />
        <div style={{position: 'absolute', left: 300, top: 230, transform: `scale(${0.9 + 0.1 * p})`, opacity: p}}>
          <Laptop width={1320} rotateY={-3}>
            <MainWindow url={typed[2] || ''} rows={frame > 78 ? rows : []} />
          </Laptop>
        </div>
        <div style={{position: 'absolute', inset: 0}}>
          <CursorPath keys={[{f: 20, x: 720, y: 350, click: true}, {f: 50, x: 900, y: 350}, {f: 84, x: 960, y: 470, click: true}]} />
        </div>
        <Caption text="第 2 / 8 页" x={1480} y={880} size={26} delay={100} />
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 04 · 画质与封装 19–25s ============ */
export const OptionsScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - 6, fps, config: SPRING});
  const qi = frame > 100 ? 2 : frame > 60 ? 1 : 0;
  const checked = [frame > 70, frame > 90, frame > 120];
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['8K 画质 · 弹幕字幕', '一切尽在掌握']} y={84} size={76} delay={4} />
        <div style={{position: 'absolute', left: 460, top: 270, transform: `scale(${0.9 + 0.1 * p})`, opacity: p}}>
          <Laptop width={1000} rotateY={2}>
            <SelectDialog qualityIndex={qi} checked={checked} />
          </Laptop>
        </div>
        <div style={{position: 'absolute', inset: 0}}>
          <CursorPath keys={[{f: 24, x: 760, y: 470, click: true}, {f: 64, x: 920, y: 470, click: true}, {f: 96, x: 800, y: 620, click: true}, {f: 124, x: 800, y: 680, click: true}]} />
        </div>
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 05 · 下载进行 25–31s ============ */
export const DownloadScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - 6, fps, config: SPRING});
  const rows = [
    {name: '【4K】城市延时摄影 · 完整版', progress: interpolate(frame - 40, [0, 90], [0.1, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}), speed: '3.2 MB/s'},
    {name: '技术分享：从零开始 02', progress: interpolate(frame - 40, [0, 120], [0.05, 0.86], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}), speed: '1.9 MB/s'},
    {name: '番剧 · 第 12 话 03', progress: interpolate(frame - 40, [0, 140], [0.02, 0.62], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}), speed: '1.2 MB/s'},
  ];
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['稳稳下载，进度可见']} y={90} size={88} delay={4} />
        <div style={{position: 'absolute', left: 300, top: 240, transform: `scale(${0.9 + 0.1 * p})`, opacity: p}}>
          <Laptop width={1320} rotateY={-3}>
            <MainWindow rows={rows} url="已添加 3 个任务" />
          </Laptop>
        </div>
        <div style={{position: 'absolute', inset: 0}}>
          <CursorPath keys={[{f: 18, x: 1380, y: 330, click: true}, {f: 70, x: 1100, y: 520}]} />
        </div>
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 06 · 直播录制 31–37s ============ */
export const LiveScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - 6, fps, config: SPRING});
  const progress = interpolate(frame - 30, [0, 140], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const seg = frame > 130 ? 3 : frame > 90 ? 2 : frame > 50 ? 1 : 0;
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['直播录制，不错过每一秒']} y={84} size={80} delay={4} />
        <div style={{position: 'absolute', left: 560, top: 270, transform: `scale(${0.9 + 0.1 * p})`, opacity: p}}>
          <Laptop width={800} rotateY={2}>
            <LiveCard recording progress={progress} segments={seg} />
          </Laptop>
        </div>
        <div style={{position: 'absolute', inset: 0}}>
          <CursorPath keys={[{f: 22, x: 780, y: 520, click: true}, {f: 96, x: 1120, y: 660}]} />
        </div>
        <Caption text="断流自动重连" x={1480} y={860} size={26} delay={70} />
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 07 · 明暗主题 37–43s ============ */
export const ThemeScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - 6, fps, config: SPRING});
  const t = interpolate(frame - 20, [0, 100], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const accent = t < 0.5 ? C.pink : C.blue;
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['明暗主题，强调色随心换']} y={84} size={80} delay={4} />
        <div style={{position: 'absolute', left: 220, top: 290, transform: `scale(${0.9 + 0.1 * p})`, opacity: p}}>
          <Laptop width={720} rotateY={5}><MainWindow dark accent={accent} rows={[{name: '示例任务 01', progress: 0.8, speed: '2 MB/s'}]} /></Laptop>
        </div>
        <div style={{position: 'absolute', left: 980, top: 290, transform: `scale(${0.9 + 0.1 * p})`, opacity: p}}>
          <Laptop width={720} rotateY={-5}><MainWindow dark={false} accent={accent} rows={[{name: '示例任务 01', progress: 0.8, speed: '2 MB/s'}]} /></Laptop>
        </div>
        <div style={{position: 'absolute', inset: 0}}>
          <CursorPath keys={[{f: 20, x: 940, y: 700}, {f: 80, x: 1120, y: 700, click: true}]} />
        </div>
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 08 · 三平台四语言 43–48s ============ */
export const PlatformScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const langs = ['简体中文', '繁體中文', 'English', '日本語'];
  const active = Math.min(3, Math.floor((frame - 60) / 24));
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['三大平台', '四种语言']} y={160} size={132} delay={4} />
        <div style={{position: 'absolute', left: 360, top: 620, display: 'flex', gap: 80}}>
          {['Windows', 'macOS', 'Linux'].map((p, i) => {
            const s = spring({frame: frame - 40 - i * 10, fps, config: SPRING});
            return <div key={p} style={{fontFamily: FONT_EN, fontSize: 46, fontWeight: 700, color: '#fff', opacity: s, transform: `translateY(${(1 - s) * 30}px)`, borderBottom: '4px solid rgba(255,255,255,0.6)', paddingBottom: 10}}>{p}</div>;
          })}
        </div>
        <div style={{position: 'absolute', left: 0, top: 790, width: 1920, textAlign: 'center', fontFamily: FONT, fontSize: 32}}>
          {langs.map((l, i) => <span key={l} style={{margin: '0 26px', color: i === active ? '#fff' : 'rgba(255,255,255,0.45)', textDecoration: i === active ? 'underline' : 'none'}}>{l}</span>)}
        </div>
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 09 · 开源与更新 48–53s ============ */
export const OpenSourceScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const sp = spring({frame: frame - 8, fps, config: {damping: 12, stiffness: 140, mass: 0.8}});
  const step = Math.min(2, Math.floor((frame - 40) / 34));
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['GPL-3.0 开源', '内置自动更新']} y={180} size={112} delay={4} />
        <div style={{position: 'absolute', left: 1300, top: 300, transform: `scale(${0.7 + 0.3 * sp})`}}>
          <svg width="220" height="220" viewBox="0 0 100 100" fill="none">
            <path d="M50 8 L61 36 L91 38 L68 57 L76 87 L50 70 L24 87 L32 57 L9 38 L39 36 Z" fill="rgba(255,255,255,0.2)" stroke="#fff" strokeWidth="4" strokeLinejoin="round" />
          </svg>
        </div>
        <div style={{position: 'absolute', left: 1300, top: 590, fontFamily: FONT, fontSize: 34, color: '#fff'}}>
          {['发现新版本', '下载中…', '已是最新版本'][step]}
        </div>
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 10 · 支持作者 53–58s ============ */
export const MascotScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration);
  const {fps} = useVideoConfig();
  const p = spring({frame: frame - 8, fps, config: SPRING});
  const float = Math.sin(frame * 0.05) * 8;
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <BigTitle lines={['如果它帮到了你', '欢迎请作者喝杯咖啡']} x={110} y={210} size={72} delay={4} />
        <Caption text="自愿赠与 · 不对应任何功能 · 不赞助也不影响使用" x={114} y={540} size={28} delay={50} />
        <div style={{position: 'absolute', left: 1000, top: 220, transform: `translate(${(1 - p) * 160}px, ${float}px)`, opacity: p}}>
          <Img src={staticFile('assets/mascot_success.png')} style={{width: 420}} />
        </div>
        <div style={{position: 'absolute', left: 1500, top: 560, opacity: interpolate(frame - 50, [0, 16], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>
          <Img src={staticFile('assets/reward_qrcode.png')} style={{width: 180, borderRadius: 10}} />
        </div>
      </SolidBG>
    </AbsoluteFill>
  );
};

/* ============ Scene 11 · 尾声 58–65s ============ */
export const OutroScene: React.FC<{duration: number}> = ({duration}) => {
  const {frame, opacity} = useEnv(duration, 20);
  return (
    <AbsoluteFill style={{opacity}}>
      <SolidBG>
        <div style={{position: 'absolute', left: 0, top: 330, width: 1920, display: 'flex', justifyContent: 'center'}}>
          <Img src={staticFile('assets/icon.png')} style={{width: 180, filter: 'brightness(0) invert(1)'}} />
        </div>
        <Typewriter text="github.com/colever-Beep/BilibiliDownloader" x={0} y={620} delay={10} size={46} align="center" />
        <Caption text="Star · 欢迎 Issue / PR" x={0} y={710} size={28} delay={92} align="center" />
      </SolidBG>
    </AbsoluteFill>
  );
};
