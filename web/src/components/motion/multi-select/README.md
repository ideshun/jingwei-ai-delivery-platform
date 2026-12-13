# Motion MultiSelect

## Overview
多选复合组件，结构与 Combobox 对齐，但值为数组。触发器渲染可移除的 chip 与搜索输入框，列表是 `aria-multiselectable` 的 listbox；勾选/取消不关闭面板，焦点始终留在输入框。

## Interface
- `MultiSelect` / `MultiSelectProps`：`value`/`defaultValue`（数组）、`open`/`defaultOpen`、`query`/`defaultQuery` 及回调、`filter`、`disabled` — [context.tsx:MultiSelect]
- 上下文暴露 `values`、`toggle`、`remove`、高亮游标、`labelFor`、`isVisible`、`visibleCount` 等 — [context.tsx:MultiSelectContextValue]
- `MultiSelectTrigger`、`MultiSelectValue`、`MultiSelectInput`：触发器、chip 列表、`role="combobox"` 输入框 — [trigger.tsx:MultiSelectTrigger], [trigger.tsx:MultiSelectValue], [trigger.tsx:MultiSelectInput]
- `MultiSelectContent`：`side`/`align`/`sideOffset`/`avoidCollisions` 与 Combobox 相同 — [content.tsx:MultiSelectContent]
- `MultiSelectList`（`aria-multiselectable="true"`）、`Group`、`Label`、`Item`、`Empty`、`Separator` — [list.tsx:MultiSelectList]
- 桶导出：`MultiSelect` 及全部子部件与 Props 类型 — [index.tsx:export]

## Invariants
- value/open/query 分别受控；`disabled` 阻止打开与选择 — [context.tsx:MultiSelect]
- `toggle` 对禁用项 no-op；已存在则移除，否则追加到末尾；随后清空 query 并把焦点交还输入框，不关闭面板 — [context.tsx:toggle]
- `remove` 在值不存在时 no-op，否则提交过滤后的数组 — [context.tsx:remove]
- 关闭时清空 query，`restoreFocus` 把焦点交还输入框（而非触发器） — [context.tsx:updateOpen]
- chip 的移除按钮在 `pointerdown` 阻止冒泡，避免误触发打开 — [trigger.tsx:MultiSelectValue]
- 输入框 Backspace 且 query 为空时移除最后一个已选项；Enter 打开或切换高亮项 — [trigger.tsx:handleKeyDown]
- 高亮解析忽略禁用项，并以 `values[0]` 作为回退种子 — [context.tsx:useActiveOption]

## Side Effects
- 打开期间 window 监听 `pointerdown`/`focusin`/`keydown`，外部交互或 Escape 关闭 — [context.tsx:useEffect]
- 弹层 `createPortal` 到 `document.body`，关闭时 `inert`/`aria-hidden`、禁用指针事件 — [content.tsx:createPortal]
- `requestAnimationFrame` 聚焦输入框与形变就绪；列表滚动使高亮项可见 — [context.tsx:useEffect]
- 无网络调用。

## Verification
- Run: `pnpm build`（在 `web/` 下执行）
