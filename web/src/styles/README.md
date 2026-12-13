# Styles

## Overview
Tailwind v4 的 token 层。`theme.css` 定义 beUI 语义色、字体、圆角、缓动与玻璃质感工具类；应用仍保留一份位于 `src/global.css` 的旧样式（页面骨架、登录页、对话页等），新组件应优先使用本目录 token。

## Interface
- 语义色 token：`--background`、`--foreground`、`--card`、`--popover`、`--primary`、`--secondary`、`--muted-foreground`、`--destructive`、`--border`、`--ring` 及 success/warning/danger/neon/violet — [theme.css::root]
- 玻璃层级：`--glass-bg`、`--glass-border`、`--glass-strong-bg`、`--glass-thin-bg` — [theme.css::root]
- `@theme inline`：字体 `--font-sans`/`--font-mono`、圆角 `--radius-sm|md|lg|xl`、缓动 `--ease-out|in-out|drawer`，并把 token 映射为 `--color-*` 工具类 — [theme.css:@theme inline]
- 动画：`--animate-marquee`、`--animate-marquee-vertical`、`--animate-shimmer` 及对应 keyframes — [theme.css:@theme]
- 工具类：`.scrollbar-hide`、`.mask-radial-fade`、`.mask-b-fade`、`.glass`、`.glass-strong`、`.glass-thin` — [theme.css:@layer utilities]
- `@custom-variant dark`：以 `.dark` 类启用暗色变体 — [theme.css:@custom-variant]

## Invariants
- 不定义 `--muted`/`--accent` 根变量，避免与旧 CSS 的文本/品牌变量重名；工具类取值只用 `@theme` 的 `--color-muted`/`--color-accent` — [theme.css:注释]
- layer 顺序固定为 `theme, base, components, utilities`；Tailwind theme/preflight/utilities 分别导入对应 layer — [theme.css:@layer]
- preflight 后统一恢复 `button { cursor: pointer }`，禁用态为 `not-allowed` — [theme.css:@layer base]
- 缓动 token 与 `src/lib/ease.ts` 的 `EASE_OUT`/`EASE_IN_OUT`/`EASE_DRAWER` 保持一致，改动需同步两处 — [theme.css:@theme inline], [../lib/ease.ts:EASE_OUT]
- `src/global.css` 是未迁移旧样式，注释明确“新组件走 theme.css 的 token”；新增样式不要继续堆进旧文件 — [../global.css:1]

## Side Effects
- 纯 CSS：无网络、存储或脚本副作用；`backdrop-filter`、`mask-image` 与动画由浏览器渲染层承担。
- `global.css` 含全站级选择器（`body`、滚动条、`.login-*`、侧栏织纹等），会影响所有页面 — [../global.css:body]

## Verification
- Run: `pnpm build`（在 `web/` 下执行；Tailwind 在 Vite 构建期处理）