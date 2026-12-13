# Lib

## Overview
跨组件共享的动效与指针工具：缓动/弹簧 token、AnimatePresence 存在性门控、iOS 手势与选择抑制、类名合并。

## Interface
- `EASE_OUT`、`EASE_IN`、`EASE_IN_OUT`、`EASE_DRAWER`：cubic-bezier 四元组；`EASE_OUT_CSS` 为字符串形式 — [ease.ts:EASE_OUT], [ease.ts:EASE_OUT_CSS]
- `SPRING_PRESS`、`SPRING_SWAP`、`SPRING_PANEL`、`SPRING_LAYOUT`：带 `type:"spring"` 的 transition；`SPRING_MOUSE`、`SPRING_GLIDE` 为 `useSpring` 用的裸配置 — [ease.ts:SPRING_PRESS], [ease.ts:SPRING_MOUSE]
- `PresenceGate`：render-prop，向子节点提供 `{isPresent, gate}` — [presence-gate.tsx:PresenceGate]
- `PresenceGateRenderProps`：`gate.inert` 与 `gate.style.pointerEvents` — [presence-gate.tsx:PresenceGateRenderProps]
- `TOUCH_GESTURE_CLASS`、`TOUCH_GESTURE_CONTENT_CLASS`、`holdSelection`、`capturePointer`、`releasePointer`、`isHoveringPointer` — [touch.ts:TOUCH_GESTURE_CLASS], [touch.ts:holdSelection], [touch.ts:capturePointer], [touch.ts:isHoveringPointer]
- `cn(...inputs)`：`twMerge(clsx(inputs))` — [utils.ts:cn]

## Invariants
- 缓动曲线与 `theme.css` 的 `--ease-out`/`--ease-in-out`/`--ease-drawer` 对齐；`EASE_IN` 不用于 UI 入场 — [ease.ts:1-9]
- `gate.inert` 必须等于 `!isPresent`，退出期间 `pointerEvents` 为 `none` — [presence-gate.tsx:42-51]
- `TOUCH_GESTURE_CONTENT_CLASS` 只在 `pointer: coarse` 下抑制选择，鼠标用户仍可复制 — [touch.ts:7-20]
- `holdSelection` 的 inline 样式在 release 时直接移除，不还原此前已有的 inline 值 — [touch.ts:64-71]
- `isHoveringPointer` 只回答“进入”：触摸或 pen 接触中（buttons>0）按 tap 处理，离开需配合 `useHoverGesture` — [touch.ts:104-117]
- `capturePointer` 失败不致命，触摸指针自带隐式捕获 — [touch.ts:73-86]
- `cn` 中靠后的类名覆盖靠前的 Tailwind 冲突类 — [utils.ts:4-6]

## Side Effects
- `holdSelection` 修改元素 `style.userSelect`/`-webkit-user-select`，返回的 release 会移除这两个属性 — [touch.ts:holdSelection]
- `capturePointer`/`releasePointer` 改变 DOM 指针捕获状态 — [touch.ts:capturePointer]
- `ease.ts`、`utils.ts`、`presence-gate.tsx` 无额外副作用。

## Subdirectories
- hooks: [./hooks/README.md](./hooks/README.md) — 关闭、焦点陷阱、listbox、手势等无渲染 hook。

## Verification
- Run: `pnpm build`（在 `web/` 下执行）