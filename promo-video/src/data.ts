// 宣传片文案（与 docs/promo-video-script.md 保持一致）

export const SCENES = {
  s1: {title: ['让收藏，', '更有安全感'], sub: 'BilibiliDownloader'},
  s2: {
    title: 'BilibiliDownloader',
    sub: '开源 · 免费 · 跨平台的 B 站内容下载工具',
    badges: ['v2.3.0', 'GPL-3.0', '4 Languages'],
  },
  s3: {
    lead: '重新想象，收藏这件事',
    cards: [
      {icon: 'save', title: '收藏，不再失效', desc: '把喜欢的视频，稳稳留在本地'},
      {icon: 'quality', title: '画质，随心选择', desc: '从流畅到 8K，由你决定'},
      {icon: 'live', title: '直播，完整留存', desc: '不错过任何一场精彩'},
    ],
  },
  s4: {
    title: '一网打尽，你想留住的每一种内容',
    tags: ['视频', '番剧', '直播', '音频', '歌单', '收藏夹', 'UP 主空间', '合集', '课程'],
  },
  s5: {
    title: '批量解析 · 分页浏览',
    links: [
      'https://www.bilibili.com/video/BV1xx411c7mD',
      'https://www.bilibili.com/video/BV1GJ411x7h7',
      'https://www.bilibili.com/bangumi/play/ep123456',
    ],
    rows: ['【官方 MV】示例视频 01', '技术分享：从零开始 02', '番剧 · 第 12 话 03', '合集 · 全部 24 集'],
    page: '第 2 / 8 页',
  },
  s6: {
    title: '8K 画质 · 弹幕字幕 · 一切尽在掌握',
    cards: [
      {title: '画质', items: ['8K', '4K', '1080p', '杜比视界']},
      {title: '封装与编码', items: ['MP4 / MKV', 'H.264 / H.265', 'AV1']},
      {title: '附加内容', items: ['弹幕', '字幕', '封面 · 元数据']},
    ],
  },
  s7: {title: '直播录制，断流自动重连', sub: '不错过每一秒', files: ['stream_01.mp4', 'stream_02.mp4', 'stream_03.mp4']},
  s8: {
    title: 'Fluent 设计 · 明暗主题 · 强调色随心换',
    sub: '赏心悦目，才是长期主义',
  },
  s9: {title: '三大平台 · 四种语言', platforms: ['Windows', 'macOS', 'Linux'], langs: ['简体中文', '繁體中文', 'English', '日本語']},
  s10: {title: 'GPL-3.0 开源 · 内置自动更新', steps: ['发现新版本', '下载中…', '已是最新版本']},
  s11: {
    title: '如果它帮到了你',
    sub: '欢迎请作者喝杯咖啡',
    note: '自愿赠与 · 不对应任何功能 · 不赞助也不影响使用',
  },
  s12: {repo: 'github.com/colever-Beep/BilibiliDownloader', sub: 'Star · 欢迎 Issue / PR'},
};
