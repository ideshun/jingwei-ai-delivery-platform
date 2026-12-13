# Lib Hooks

## Overview
无渲染的交互 hook 集合：外部点击/Escape 关闭、焦点陷阱、hover 能力与手势配对、listbox 键盘导航、打开过渡回调、稳定的行游标、点击手势记录。

## Interface
- `useDismiss(open, onDismiss, ref, {behavior, escape, ignore})`：打开期间监听 window `keydown` 与 capture 阶段 `pointerdown` — [use-dismiss.ts:useDismiss]
- `DismissBehavior`（`"pass-through" | "consume"`）与 `DismissOptions` — [use-dismiss.ts:DismissBehavior]
- `useFocusTrap(open, panel, {onEscape})`：打开时把焦点限制在面板内，关闭时恢复原焦点 — [use-focus-trap.ts:useFocusTrap]
- `focusablesIn(container)`：过滤 `tabIndex >= 0` 且不在 `[inert]` 内的可聚焦元素 — [use-focus-trap.ts:focusablesIn]
- `useHoverCapable()`：返回 `matchMedia("(hover: hover) and (pointer: fine)").matches` — [use-hover-capable.ts:useHoverCapable]
- `useHoverGesture()`：返回 `{enter, leave}`，按 pointerId 区分触摸接触与悬停 — [use-hover-gesture.ts:useHoverGesture]
- `useListbox({open, rows, selected, list})`：返回 `{activeId, onKeyDown}`，处理方向键/Home/End/typeahead — [use-listbox.ts:useListbox]
- `useOnOpen(open, start)`：仅在 `open` 由 false 变 true 的那次渲染调用 `start` — [use-on-open.ts:useOnOpen]
- `useRowCursor(rows, query)`：返回 `{activeIndex, moveTo, moveActive}`，游标以 id+query 为键 — [use-row-cursor.ts:useRowCursor]
- `useTapGesture<S>()`：返回 `{start, take, drop}` 的一次性点击记录 — [use-tap-gesture.ts:useTapGesture]

## Invariants
- `useDismiss` 仅在 `open` 时绑定；capture 阶段监听避免中间层 `stopPropagation` 失效 — [use-dismiss.ts:100-110]
- `behavior: "consume"` 只在该目标未被其他打开作用域认领时吞掉激活 — [use-dismiss.ts:30-41]
- 焦点陷阱按模块级数组 LIFO：只有最内层响应 `focusin`/Tab/Escape — [use-focus-trap.ts:20-25]
- 焦点恢复会跳过已断开或位于 `[inert]` 内的元素 — [use-focus-trap.ts:101-107]
- `useListbox` 的 typeahead 窗口为 500ms；打开时仅在选中项可用时激活它，否则从首个可用行开始 — [use-listbox.ts:19-20]
- 重复单字母从 activeIndex+1 循环搜索，多字符前缀从 activeIndex 开始 — [use-listbox.ts:71-102]
- `useRowCursor` 在目标行消失时于渲染期清空游标，高亮回到第 0 行 — [use-row-cursor.ts:60-64]
- `useTapGesture` 的记录是一次性的：`take`/`drop` 都会清空，必须在 `pointercancel`/`keydown` 上调用 `drop` — [use-tap-gesture.ts:22-45]

## Side Effects
- `useDismiss` 增删 window `keydown`/capture `pointerdown`，并维护模块级 `openScopes` 集合 — [use-dismiss.ts:31-41]
- `useFocusTrap` 增删 document `focusin`/`keydown`，调用 `element.focus({preventScroll:true})` — [use-focus-trap.ts:99-107]
- `useHoverCapable` 订阅 `MediaQueryList` 的 `change` 事件 — [use-hover-capable.ts:14-19]
- `useListbox` 查询 DOM 并对 option 调用 `focus` — [use-listbox.ts:58-69]
- `useRowCursor` 在 `useLayoutEffect` 中写入最新 rows/query 引用 — [use-row-cursor.ts:56-58]

## Verification
- Run: `pnpm build`（在 `web/` 下执行）