export type Locale = 'zh-CN' | 'zh-TW' | 'en' | 'ja';

export const localeLabels: Record<Locale, string> = {
  'zh-CN': '简体中文',
  'zh-TW': '繁體中文',
  en: 'English',
  ja: '日本語',
};

export const messages: Record<Locale, Record<string, string>> = {
  'zh-CN': {},
  'zh-TW': {},
  en: {},
  ja: {},
};

Object.assign(messages['zh-CN'], {
  'nav.home': '首页',
  'nav.docs': '使用文档',
  'nav.lite': '精简版',
  'nav.faq': '常见问题',
  'nav.changelog': '更新日志',
  'nav.download': '下载',
  'nav.theme': '切换深色 / 浅色主题',
  'nav.themeDark': '切换深色模式',
  'nav.language': '选择语言',
  'hero.badge': '开源 · GPL-3.0 · 跨平台',
  'hero.sub': '跨平台的 B 站内容下载工具，视频 / 番剧 / 直播 / 音频 一键解析下载。',
  'hero.download': '下载最新版',
  'hero.docs': '使用文档',
  'hero.mirror': '无法访问GitHub？',
  'hero.proxy': '使用gh-proxy.com加速',
  'hero.alt': 'BilibiliDownloader 主界面：左侧导航、顶部链接解析框、下载队列与总进度条',
  'index.title': 'BilibiliDownloader — B 站内容下载器',
  'index.description': 'BilibiliDownloader — 开源 B 站内容下载器，支持 Windows / macOS / Linux，视频、番剧、直播、音频一键解析下载。',
  'index.features': '功能特性',
  'index.featuresSub': '一个工具，覆盖 B 站绝大多数内容类型的解析与下载。',
  'index.why': '为什么选择我们',
  'index.whySub': '开源、跨平台、无广告，专注把「下载」这件事做好。',
  'feature.parse.title': '多类型解析',
  'feature.parse.desc': '视频、番剧、直播、音频、歌单、收藏夹、UP 主、合集、课程一键解析下载。',
  'feature.batch.title': '批量解析',
  'feature.batch.desc': '一次粘贴多个链接，各来源分页选择框各自处理，省去重复操作。',
  'feature.live.title': '直播录制',
  'feature.live.desc': '支持 B 站直播实时录制，保存为本地视频文件，不漏掉任何精彩瞬间。',
  'feature.sort.title': '自动归类',
  'feature.sort.desc': '按视频种类自动分文件夹存放，下载路径整洁有序，秒找文件。',
  'feature.theme.title': '主题与强调色',
  'feature.theme.desc': '明暗主题 + 可自定义强调色（默认品牌粉），切换做了防抖优化更顺滑。',
  'feature.i18n.title': '多语言',
  'feature.i18n.desc': '界面支持简体中文、繁体中文、English、日本語，全球用户无障碍使用。',
  'screens.title': '界面预览',
  'screens.sub': '真实软件截图，浅色 / 深色随站点主题自动切换。',
  'screen.settings.title': '设置中心',
  'screen.settings.desc': '语言、外观、强调色、托盘行为与下载选项集中在同一页，改完即生效。',
  'screen.update.title': '内置更新',
  'screen.update.desc': '稳定版 / 测试版双通道检查，发现新版本可查看更新日志并一键下载安装。',
  'download.title': '下载',
  'download.sub': '所有平台安装包均在 GitHub Releases 发布，开源免费。',
  'download.cta': '前往 GitHub Releases 下载',
  'footer.docs': '使用文档',
  'footer.lite': '精简版',
  'footer.faq': '常见问题',
  'footer.changelog': '更新日志',
  'footer.download': '下载',
  'footer.derived': '衍生开发 · 仅供学习研究使用',
  'footer.license': '以 GPL-3.0 许可证发布',
  'lite.title': '精简版 — BilibiliDownloader',
  'lite.badge': '轻量 · 专注 · 开箱即下',
  'lite.hero': 'BilibiliDownloader 精简版',
  'lite.sub': '面向「粘贴链接 → 立即下载」的用户：砍掉进阶入口，保留核心能力，更轻、更快、更省心。',
  'lite.download': '下载精简版',
  'lite.source': '查看源码（slim 分支）',
  'lite.keep': '保留的核心能力',
  'lite.keepSub': '精简，但不缩水 —— 下载该有的都在。',
  'lite.trimmed': '相比完整版，少了什么',
  'lite.trimmedSub': '把不常用的进阶入口移走，让主界面更清爽。',
  'docs.title': '使用文档',
  'docs.description': 'BilibiliDownloader 是一款基于 PySide6 + qfluentwidgets 的 B 站内容下载桌面工具。',
  'faq.title': '常见问题',
  'faq.sub': '使用过程中遇到的典型问题及排查办法，按症状快速定位。',
  'changelog.title': '更新日志',
  'changelog.sub': '近期重要变更汇总；完整版本记录请查看 GitHub Releases。',
});

Object.assign(messages['zh-TW'], {
  'nav.home': '首頁', 'nav.docs': '使用文件', 'nav.lite': '精簡版', 'nav.faq': '常見問題',
  'nav.changelog': '更新日誌', 'nav.download': '下載', 'nav.theme': '切換深色／淺色主題',
  'nav.themeDark': '切換深色模式', 'nav.language': '選擇語言',
  'hero.badge': '開源 · GPL-3.0 · 跨平台',
  'hero.sub': '跨平台的 B 站內容下載工具，影片 / 動畫 / 直播 / 音訊 一鍵解析下載。',
  'hero.download': '下載最新版本', 'hero.docs': '使用文件', 'hero.mirror': '無法存取 GitHub？',
  'hero.proxy': '使用 gh-proxy.com 加速',
  'index.title': 'BilibiliDownloader — B 站內容下載器',
  'index.description': 'BilibiliDownloader — 開源 B 站內容下載器，支援 Windows / macOS / Linux，影片、動畫、直播、音訊一鍵解析下載。',
  'index.features': '功能特色', 'index.featuresSub': '一個工具，涵蓋 B 站絞大多數內容類型的解析與下載。',
  'index.why': '為什麼選擇我們', 'index.whySub': '開源、跨平台、無廣告，專注把「下載」做好。',
  'feature.parse.title': '多類型解析', 'feature.parse.desc': '影片、動畫、直播、音訊、歌單、收藏夾、UP 主、合輯、課程一鍵解析下載。',
  'feature.batch.title': '批量解析', 'feature.batch.desc': '一次貼上多個連結，各來源分頁選擇框各自處理，省去重複操作。',
  'feature.live.title': '直播錄製', 'feature.live.desc': '支援 B 站直播即時錄製，儲存為本機影片檔案。',
  'feature.sort.title': '自動分類', 'feature.sort.desc': '依影片類型自動分資料夾存放，下載路徑整潔有序。',
  'feature.theme.title': '主題與強調色', 'feature.theme.desc': '淺色／深色主題與可自訂強調色，切換經過防抖優化。',
  'feature.i18n.title': '多語言', 'feature.i18n.desc': '支援簡體中文、繁體中文、English、日本語。',
  'screens.title': '介面預覽', 'screens.sub': '真實軟體截圖，淺色／深色會隨網站主題切換。',
  'screen.settings.title': '設定中心', 'screen.settings.desc': '語言、外觀、強調色、系統匣與下載選項集中在同一頁。',
  'screen.update.title': '內建更新', 'screen.update.desc': '穩定版／測試版雙通道，發現新版本可查看更新日誌並一鍵安裝。',
  'download.title': '下載', 'download.sub': '所有平台安裝包均發布於 GitHub Releases，開源免費。',
  'download.cta': '前往 GitHub Releases 下載',
  'footer.docs': '使用文件', 'footer.lite': '精簡版', 'footer.faq': '常見問題', 'footer.changelog': '更新日誌',
  'footer.download': '下載', 'footer.derived': '衍生開發 · 僅供學習研究使用', 'footer.license': '以 GPL-3.0 授權發布',
  'lite.title': '精簡版 — BilibiliDownloader', 'lite.badge': '輕量 · 專注 · 開箱即用',
  'lite.hero': 'BilibiliDownloader 精簡版', 'lite.sub': '面向「貼上連結 → 立即下載」的使用者，保留核心能力，更輕、更快、更省心。',
  'lite.download': '下載精簡版', 'lite.source': '查看原始碼（slim 分支）',
  'lite.keep': '保留的核心能力', 'lite.keepSub': '精簡，但不減少下載所需功能。',
  'lite.trimmed': '相比完整版，少了什麼', 'lite.trimmedSub': '移除不常用的進階入口，讓主介面更清爽。',
  'docs.title': '使用文件', 'docs.description': 'BilibiliDownloader 是以 PySide6 + qfluentwidgets 建構的 B 站內容下載桌面工具。',
  'faq.title': '常見問題', 'faq.sub': '使用期間遇到的典型問題及排查方法。',
  'changelog.title': '更新日誌', 'changelog.sub': '近期重要變更摘要；完整版本紀錄請查看 GitHub Releases。',
});

Object.assign(messages.en, {
  'nav.home': 'Home', 'nav.docs': 'Documentation', 'nav.lite': 'Lite', 'nav.faq': 'FAQ',
  'nav.changelog': 'Changelog', 'nav.download': 'Download', 'nav.theme': 'Toggle dark / light theme',
  'nav.themeDark': 'Toggle dark mode', 'nav.language': 'Language',
  'hero.badge': 'Open source · GPL-3.0 · Cross-platform',
  'hero.sub': 'A cross-platform Bilibili downloader for videos, anime, live streams, and audio.',
  'hero.download': 'Download latest', 'hero.docs': 'Documentation', 'hero.mirror': 'Cannot access GitHub?',
  'hero.proxy': 'Accelerate via gh-proxy.com',
  'index.title': 'BilibiliDownloader — Bilibili Content Downloader',
  'index.description': 'BilibiliDownloader is an open-source Bilibili downloader for Windows, macOS, and Linux.',
  'index.features': 'Features', 'index.featuresSub': 'One tool for parsing and downloading most types of Bilibili content.',
  'index.why': 'Why choose us', 'index.whySub': 'Open source, cross-platform, and ad-free.',
  'feature.parse.title': 'Multiple content types', 'feature.parse.desc': 'Parse and download videos, anime, live streams, audio, playlists, favorites, creators, collections, and courses.',
  'feature.batch.title': 'Batch parsing', 'feature.batch.desc': 'Paste several links at once and handle paginated sources without repeated operations.',
  'feature.live.title': 'Live recording', 'feature.live.desc': 'Record Bilibili live streams in real time and save them as local video files.',
  'feature.sort.title': 'Automatic sorting', 'feature.sort.desc': 'Automatically place downloads into folders based on content type.',
  'feature.theme.title': 'Themes and accent colors', 'feature.theme.desc': 'Light and dark themes, custom accent colors, and smooth debounced switching.',
  'feature.i18n.title': 'Multilingual', 'feature.i18n.desc': 'Simplified Chinese, Traditional Chinese, English, and Japanese.',
  'screens.title': 'Interface preview', 'screens.sub': 'Real screenshots that follow the website light / dark theme.',
  'screen.settings.title': 'Settings', 'screen.settings.desc': 'Language, appearance, accent color, tray behavior, and download options in one place.',
  'screen.update.title': 'Built-in updater', 'screen.update.desc': 'Stable and beta channels with changelogs and one-click installation.',
  'download.title': 'Download', 'download.sub': 'Packages for every platform are published on GitHub Releases and are free to use.',
  'download.cta': 'Go to GitHub Releases',
  'footer.docs': 'Documentation', 'footer.lite': 'Lite', 'footer.faq': 'FAQ', 'footer.changelog': 'Changelog',
  'footer.download': 'Download', 'footer.derived': 'Derived project · For study and research only',
  'footer.license': 'Licensed under GPL-3.0',
  'lite.title': 'Lite — BilibiliDownloader', 'lite.badge': 'Lightweight · Focused · Ready to use',
  'lite.hero': 'BilibiliDownloader Lite', 'lite.sub': 'For users who simply paste a link and download: keep the essentials and remove extra navigation.',
  'lite.download': 'Download Lite', 'lite.source': 'View source (slim branch)',
  'lite.keep': 'Core features retained', 'lite.keepSub': 'Lean, but complete where downloading matters.',
  'lite.trimmed': 'What is different from the full edition', 'lite.trimmedSub': 'Less-used advanced entry points are removed for a cleaner interface.',
  'docs.title': 'Documentation', 'docs.description': 'BilibiliDownloader is a Bilibili content downloader for desktop, built with PySide6 and qfluentwidgets.',
  'faq.title': 'Frequently Asked Questions', 'faq.sub': 'Common issues and troubleshooting guides.',
  'changelog.title': 'Changelog', 'changelog.sub': 'Summary of recent changes. See GitHub Releases for the complete version history.',
});

Object.assign(messages.ja, {
  'nav.home': 'ホーム', 'nav.docs': 'ドキュメント', 'nav.lite': 'Lite版', 'nav.faq': 'よくある質問',
  'nav.changelog': '更新履歴', 'nav.download': 'ダウンロード', 'nav.theme': 'ダーク／ライトテーマを切り替え',
  'nav.themeDark': 'ダークモードを切り替え', 'nav.language': '言語',
  'hero.badge': 'オープンソース · GPL-3.0 · クロスプラットフォーム',
  'hero.sub': 'Bilibili の動画・アニメ・ライブ配信・音声を解析してダウンロードするクロスプラットフォームツール。',
  'hero.download': '最新版をダウンロード', 'hero.docs': 'ドキュメント', 'hero.mirror': 'GitHubにアクセスできませんか？',
  'hero.proxy': 'gh-proxy.comで高速化',
  'index.title': 'BilibiliDownloader — Bilibili コンテンツダウンローダー',
  'index.description': 'Windows・macOS・Linux対応のオープンソースBilibiliダウンロードツール。',
  'index.features': '機能', 'index.featuresSub': 'ほとんどのBilibiliコンテンツを解析・ダウンロードできるツール。',
  'index.why': '選ばれる理由', 'index.whySub': 'オープンソース、クロスプラットフォーム、広告なし。',
  'feature.parse.title': '複数のコンテンツ形式', 'feature.parse.desc': '動画、アニメ、ライブ配信、音声、プレイリスト、お気に入り、UP主、コレクション、講座を解析。',
  'feature.batch.title': '一括解析', 'feature.batch.desc': '複数のリンクをまとめて貼り付け、繰り返し操作なしで処理できます。',
  'feature.live.title': 'ライブ録画', 'feature.live.desc': 'Bilibiliライブ配信をリアルタイムで録画し、ローカル動画として保存します。',
  'feature.sort.title': '自動分類', 'feature.sort.desc': 'コンテンツ種類に応じてダウンロード先フォルダを自動分類します。',
  'feature.theme.title': 'テーマとアクセント色', 'feature.theme.desc': 'ライト／ダークテーマとアクセント色をカスタマイズできます。',
  'feature.i18n.title': '多言語', 'feature.i18n.desc': '簡体中文、繁体中文、English、日本語に対応。',
  'screens.title': '画面プレビュー', 'screens.sub': '実際のソフトウェア画面。サイトのテーマに合わせて切り替わります。',
  'screen.settings.title': '設定センター', 'screen.settings.desc': '言語、外観、アクセント色、トレイ、ダウンロード設定を一箸所で管理。',
  'screen.update.title': '組み込みアップデーター', 'screen.update.desc': '安定版／ベータ版の更新確認とワンクリックインストール。',
  'download.title': 'ダウンロード', 'download.sub': '全プラットフォームのパッケージはGitHub Releasesで公開されています。',
  'download.cta': 'GitHub Releasesへ',
  'footer.docs': 'ドキュメント', 'footer.lite': 'Lite版', 'footer.faq': 'よくある質問', 'footer.changelog': '更新履歴',
  'footer.download': 'ダウンロード', 'footer.derived': '派生プロジェクト · 学習・研究目的のみ',
  'footer.license': 'GPL-3.0 ライセンスで公開',
  'lite.title': 'Lite版 — BilibiliDownloader', 'lite.badge': '軽量 · 集中 · すぐ使える',
  'lite.hero': 'BilibiliDownloader Lite版', 'lite.sub': 'リンクを貼ってすぐダウンロードできるよう、不要な導線を削減した軽量版です。',
  'lite.download': 'Lite版をダウンロード', 'lite.source': 'ソースコードを表示（slimブランチ）',
  'lite.keep': '残された主要機能', 'lite.keepSub': '軽量でも、ダウンロードに必要な機能は揃っています。',
  'lite.trimmed': 'フル版との違い', 'lite.trimmedSub': 'あまり使わない詳細機能を外して、画面をすっきり保っています。',
  'docs.title': 'ドキュメント', 'docs.description': 'BilibiliDownloaderはPySide6とqfluentwidgetsで構築されたBilibiliコンテンツダウンロードツールです。',
  'faq.title': 'よくある質問', 'faq.sub': '使用中に発生しやすい問題と対処方法です。',
  'changelog.title': '更新履歴', 'changelog.sub': '最近の主な変更一覧です。完全な履歴はGitHub Releasesをご覧ください。',
});

export function normalizeLocale(value: string | null | undefined): Locale {
  if (!value) return 'zh-CN';
  const v = value.toLowerCase();
  if (v.startsWith('zh-tw') || v.startsWith('zh-hk') || v.startsWith('zh-mo')) return 'zh-TW';
  if (v.startsWith('ja')) return 'ja';
  if (v.startsWith('en')) return 'en';
  return 'zh-CN';
}

export function initI18n() {
  let locale: Locale = 'zh-CN';
  try {
    const saved = localStorage.getItem('locale');
    locale = saved && saved in messages ? (saved as Locale) : normalizeLocale(navigator.language);
  } catch {
    locale = normalizeLocale(navigator.language);
  }

  document.documentElement.lang = locale;
  document.querySelectorAll<HTMLElement>('[data-i18n]').forEach((el) => {
    const key = el.dataset.i18n;
    if (key && messages[locale][key]) el.textContent = messages[locale][key];
  });
  document.querySelectorAll<HTMLElement>('[data-i18n-title]').forEach((el) => {
    const key = el.dataset.i18nTitle;
    if (key && messages[locale][key]) el.title = messages[locale][key];
  });
  document.querySelectorAll<HTMLElement>('[data-i18n-alt]').forEach((el) => {
    const key = el.dataset.i18nAlt;
    if (key && messages[locale][key]) el.alt = messages[locale][key];
  });
  const meta = document.querySelector<HTMLMetaElement>('meta[name="description"]');
  if (meta) meta.content = messages[locale]['index.description'] || meta.content;
  const ogDescription = document.querySelector<HTMLMetaElement>('meta[property="og:description"]');
  if (ogDescription) ogDescription.content = messages[locale]['index.description'] || ogDescription.content;
  window.dispatchEvent(new CustomEvent('localechange', { detail: { locale } }));

  const select = document.getElementById('locale-select') as HTMLSelectElement | null;
  if (select) {
    select.value = locale;
    select.addEventListener('change', () => {
      try { localStorage.setItem('locale', select.value); } catch {}
      location.reload();
    });
  }
}
