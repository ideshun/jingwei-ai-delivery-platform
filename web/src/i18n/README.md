# i18n

## Overview
同步初始化的 i18next/react-i18next 引导层。语言在模块加载时确定（localStorage `vega_lang` 优先，其次 `navigator.language`），并在初始化及 `languageChanged` 时同步 `dayjs`、`<html lang>` 与 `document.title`。

## Interface
- `Lang`（`"zh" | "en"`）与 `MsgKey`（由 `zh` 递归推导的联合类型） — [index.ts:Lang], [index.ts:MsgKey]
- `setLang(lng)`：写 `vega_lang` 并调用 `i18n.changeLanguage` — [index.ts:setLang]
- `getLang()`：`resolvedLanguage === "en"` 时为 en，否则 zh — [index.ts:getLang]
- 默认导出：配置好的 i18n 实例 — [index.ts:default]
- `types.ts` 的 `DeepKeys`/`SameShape` 支撑 key 类型与英文结构校验 — [types.ts:DeepKeys]
- 模块增强 `i18next.d.ts` 把 `t()` 的 key 约束到 `zh` — [i18next.d.ts:CustomTypeOptions]

## Invariants
- 存储值必须恰为 `"zh"` 或 `"en"` 才采用；否则 `navigator.language` 以 `zh` 开头选中文，其余选英文 — [index.ts:12-20]
- 初始化同步（`initAsync: false`），`fallbackLng: "zh"`，`supportedLngs: ["zh","en"]`，`returnNull: false` — [index.ts:22-31]
- `apply` 同时注册在 `languageChanged` 并在 init 后立即执行一次，保证 html lang/title/dayjs 不漂移 — [index.ts:33-42]
- `MsgKey` 以中文为源；英文结构由 `locales/en.ts` 的 `satisfies SameShape<typeof zh>` 单独校验 — [index.ts:10]
- `index.ts` 必须在任何裸 `i18n.t()` 之前导入；`main.tsx` 在渲染 App 前导入 `./i18n` — [../main.tsx:import]
- `setLang` 是唯一持久化入口；未解析或非 en 的语言一律视为 zh — [index.ts:44-49]

## Side Effects
- 模块导入时读取 `localStorage.getItem("vega_lang")` 与 `navigator.language` — [index.ts:14]
- `setLang` 写 `localStorage.setItem("vega_lang", lng)` — [index.ts:44-47]
- `apply` 修改全局 dayjs locale、`document.documentElement.lang`、`document.title` — [index.ts:34-39]
- 模块加载时注册常驻 `languageChanged` 监听；DEV 下开启 i18next debug — [index.ts:41]

## Subdirectories
- locales: [./locales/README.md](./locales/README.md) — 中英文案与编译期结构校验。

## Verification
- Run: `pnpm build`（在 `web/` 下执行）