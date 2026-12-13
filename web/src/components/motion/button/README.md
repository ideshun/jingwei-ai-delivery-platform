# Motion Button

## Overview
动效按钮家族，基于 `motion/react` 包装原生 `button`/`a`。提供基础按钮、链接按钮、磁吸按钮、金属描边按钮和有状态按钮五类，统一处理按压缩放、hover 缩放与 reduced-motion 降级。

## Interface
- `Button` / `ButtonProps`：`forwardRef` 的 `motion.button`，默认 `type="button"`；支持 `variant`（primary/secondary/ghost/outline）、`size`（sm/md/lg/icon）、`pressScale`（默认 0.93）、`ripple` — [base.tsx:Button], [base.tsx:ButtonProps]
- `ButtonLink` / `ButtonLinkProps`：同款外观的 `motion.a`，不支持 ripple — [base.tsx:ButtonLink]
- `MagneticButton` / `MagneticButtonProps`：用 `Magnetic` 包裹 `Button`，`strength` 默认 0.25 — [magnetic.tsx:MagneticButton]
- `MetallicButton` / `MetallicButtonProps`：省略 `ripple`/`variant`，强制 ghost 变体，追加 `paused`，用装饰层绘制金属描边 — [metallic.tsx:MetallicButton]
- `StatefulButton` / `StatefulButtonProps`：`state` 为 idle/loading/success/error，配有 `loadingText`、`successText`、`errorText`、`icon` — [stateful.tsx:StatefulButton]
- 桶导出：`Button`、`ButtonLink`、`MagneticButton`、`MetallicButton`、`StatefulButton` 及 Props/State 类型 — [index.tsx:export]

## Invariants
- reduced motion 开启时禁用 `whileTap`/`whileHover` 缩放；hover 缩放还要求设备具备 hover 能力 — [base.tsx:whileTap], [base.tsx:whileHover]
- ripple 仅在 `ripple` 为真且未开启 reduced motion 时生成，波纹尺寸取按钮宽高较大者的两倍并以指针位置为圆心 — [base.tsx:handlePointerDown]
- `StatefulButton` 在 `disabled` 或 `state === "loading"` 时禁用并设置 `aria-busy`；状态文本放在 `aria-live="polite"` 容器内 — [stateful.tsx:isBusy], [stateful.tsx:aria-live]
- 逐字级联动画只在状态文本为字符串且未开启 reduced motion 时启用，否则退化为淡入滑动 — [stateful.tsx:TextSlot]
- 金属装饰层全部 `aria-hidden` 且不接收指针事件，正文位于 `z-10` 层 — [metallic.tsx:motion.span]

## Side Effects
- `Button` 内部维护 ripple 列表与递增 id，动画完成后移除波纹 — [base.tsx:useState], [base.tsx:AnimatePresence]
- `StatefulButton` 在 `useLayoutEffect` 中测量文本 `offsetWidth` 以驱动宽度动画 — [stateful.tsx:useLayoutEffect]
- 无网络、定时器、portal 或全局监听。

## Verification
- Run: `pnpm build`（在 `web/` 下执行；CI 关卡，无单元测试）
