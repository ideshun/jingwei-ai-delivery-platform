# Motion Tooltip Internals

## Overview
Tooltip 的定位与交互底座：计算指针从触发器移到浮层的“安全走廊”几何、跟踪键盘/指针输入模态、用 `@floating-ui/dom` 计算 fixed 定位，并提供 portal 容器与箭头。

## Interface
- `graceArea(exit, target)`：返回带 5px 内边距的凸包多边形；`inBox`、`inPolygon` 做命中判断 — [grace.ts:graceArea], [grace.ts:inBox], [grace.ts:inPolygon]
- `watchModality()` / `focusFromKeyboard()`：幂等安装一次 capture 阶段 `keydown`/`pointerdown` 监听，返回当前输入模态 — [grace.ts:watchModality], [grace.ts:focusFromKeyboard]
- `useTooltipPosition({open, anchor, floatingRef, arrowRef, anchorPoint, followCursor, side, align, sideOffset, onDismiss, onPosition, pointer})`：完成定位与样式写入 — [use-position.ts:useTooltipPosition]
- `useTooltipPointer(anchor, followCursor)`：返回光标引用与刷新回调，绑定锚点上的 pointer 生命周期 — [use-position.ts:useTooltipPointer]
- `TooltipPositioner` / `TooltipArrow`：fixed 定位容器与 12px 箭头 — [positioner.tsx:TooltipPositioner], [positioner.tsx:TooltipArrow]

## Invariants
- 位置偏好为 `align === "center" ? side : \`${side}-${align}\`` — [use-position.ts:preferred]
- 光标跟随或给定 `anchorPoint` 时使用零尺寸虚拟 reference，并带 `contextElement: anchor` — [use-position.ts:virtual]
- `computePosition` 使用 fixed 策略；非虚拟锚点才启用 `hide({strategy:"referenceHidden"})` — [use-position.ts:computePosition]
- 光标跟随期间锁定所选 side，直到会话结束 — [use-position.ts:cursorSide]
- 异步结果用 version 丢弃过期值，transform 按 DPR 取整 — [use-position.ts:then]
- 跟随光标时窗口滚动即关闭（静止指针不再指向同一点） — [use-position.ts:onScroll]
- `watchModality` 的监听只安装一次且不清理，进程级生效 — [grace.ts:listening]
- 箭头填充/描边取自浮层计算后的 `backgroundColor`/`borderTopColor` — [use-position.ts:arrowElement]

## Side Effects
- `autoUpdate` 与 window capture 阶段 `scroll` 监听在打开期间存在，关闭时移除 — [use-position.ts:autoUpdate]
- `requestAnimationFrame` 合并定位更新，清理时取消 — [use-position.ts:schedule]
- 直接写浮层 `transform`、`--tooltip-origin`、`visibility`、`dataset.placement`，以及箭头 CSS 变量 — [use-position.ts:floating]
- 锚点上挂 passive `pointerenter`/`pointermove`/`pointerdown` 等监听，清理时移除并把光标置空 — [use-position.ts:addEventListener]

## Verification
- Run: `pnpm build`（在 `web/` 下执行）
