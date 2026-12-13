# Motion Combobox

## Overview
单选 Combobox 复合组件。根节点统一管理 value/open/query 三套受控或非受控状态，触发器内嵌搜索输入框，列表按子序列匹配过滤选项并注册到根节点，弹层 portal 到 `document.body` 并做碰撞翻转与高度形变。

## Interface
- `Combobox` / `ComboboxProps`：`value`/`defaultValue`、`open`/`defaultOpen`、`query`/`defaultQuery` 及对应回调、`filter`、`disabled`、`className` — [context.tsx:Combobox]
- `useComboboxContext`：子部件读取的上下文；根节点外调用抛错 — [context.tsx:useComboboxContext]
- `ComboboxTrigger`、`ComboboxValue`、`ComboboxInput`：触发器、选中值展示、带 `role="combobox"` 的输入框 — [trigger.tsx:ComboboxTrigger], [trigger.tsx:ComboboxValue], [trigger.tsx:ComboboxInput]
- `ComboboxContent`：`side` 默认 bottom、`align` 默认 start、`sideOffset` 默认 6、`avoidCollisions` 默认 true — [content.tsx:ComboboxContent]
- `ComboboxList`/`ComboboxGroup`/`ComboboxLabel`/`ComboboxItem`/`ComboboxEmpty`/`ComboboxSeparator` — [list.tsx:ComboboxList]
- `useActiveOption({open, query, value, enabledItems})`：解析当前高亮项 — [use-active-option.ts:useActiveOption]
- 桶导出位于上层 `motion/combobox.tsx` — [../combobox.tsx:Combobox]

## Invariants
- value、open、query 各自用 `!== undefined` 判断是否受控；受控时只回调，不写内部状态 — [context.tsx:Combobox]
- 关闭时总是清空 query；可按 `restoreFocus` 在下一帧把焦点交还输入框或触发器 — [context.tsx:updateOpen]
- 选中禁用项是 no-op；选中后更新值、回调并关闭 — [context.tsx:select]
- 默认过滤为大小写不敏感的子序列匹配，范围包含 value、label 与 keywords — [context.tsx:defaultFilter]
- 退出动画期间继续使用打开时的 query 过滤，避免列表突然重排 — [context.tsx:openQuery]
- 高亮项优先选中项（若可用），否则首个可用可见项；查询或结果集变化时丢弃已移动的游标 — [use-active-option.ts:resolveActive]
- 关闭时 ArrowDown/ArrowUp 只打开面板；打开时 Home/End/Enter/Escape 按 listbox 语义处理 — [trigger.tsx:handleKeyDown]

## Side Effects
- 打开期间在 window 上监听 `pointerdown`、`focusin`、`keydown`，点击外部或 Escape 关闭 — [context.tsx:useEffect]
- `ComboboxContent` 通过 `createPortal` 挂到 `document.body`，关闭时 `inert`/`aria-hidden` — [content.tsx:createPortal]
- 用 `requestAnimationFrame` 聚焦输入框、标记形变就绪，并滚动列表使高亮项可见 — [context.tsx:useEffect]
- 无网络调用。

## Verification
- Run: `pnpm build`（在 `web/` 下执行）
