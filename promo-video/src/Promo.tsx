import React from 'react';
import {AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame} from 'remotion';
import {C} from './theme';
import {BrandScene, IntroScene, BatchScene, OptionsScene, DownloadScene, LiveScene, ThemeScene, PlatformScene, OpenSourceScene, MascotScene, OutroScene} from './scenes';

export const TOTAL_FRAMES = 1950; // 65s × 30fps

const SCENES = [
  {from: 0, dur: 180, Comp: BrandScene},       // Scene 01 · 0–6
  {from: 180, dur: 180, Comp: IntroScene},     // Scene 02 · 6–12
  {from: 360, dur: 210, Comp: BatchScene},     // Scene 03 · 12–19
  {from: 570, dur: 180, Comp: OptionsScene},   // Scene 04 · 19–25
  {from: 750, dur: 180, Comp: DownloadScene},  // Scene 05 · 25–31
  {from: 930, dur: 180, Comp: LiveScene},      // Scene 06 · 31–37
  {from: 1110, dur: 180, Comp: ThemeScene},    // Scene 07 · 37–43
  {from: 1290, dur: 150, Comp: PlatformScene}, // Scene 08 · 43–48
  {from: 1440, dur: 150, Comp: OpenSourceScene}, // Scene 09 · 48–53
  {from: 1590, dur: 150, Comp: MascotScene},   // Scene 10 · 53–58
  {from: 1740, dur: 210, Comp: OutroScene},    // Scene 11 · 58–65
];

export const Promo: React.FC = () => {
  const frame = useCurrentFrame();
  const volume = interpolate(frame, [0, 90, TOTAL_FRAMES - 120, TOTAL_FRAMES], [0, 0.9, 0.9, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <AbsoluteFill style={{backgroundColor: C.pink}}>
      {SCENES.map((s, i) => (
        <Sequence key={i} from={s.from} durationInFrames={s.dur} layout="none">
          <s.Comp duration={s.dur} />
        </Sequence>
      ))}
      <Audio src={staticFile('audio/bgm.wav')} volume={volume} />
    </AbsoluteFill>
  );
};
