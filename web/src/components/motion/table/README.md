# Motion Table

## Overview
通用虚拟滚动数据表格（beUI `motion/table`）。组合列拖拽排序、列宽调整、排序、行选择、内联编辑、行/列上下文菜单与骨架屏；各关注点拆为独立 hook，表格状态默认内部持有，仅通过可选回调上报。

## Interface
- `Table<T>` / `TableProps<T>`：`data`、`columns`、`getRowId`、`selectable`、`sort`/`defaultSort`、`resizable`、`reorderable`、`onCellEdit`、`onInsertRow`/`onDeleteRow`、`rowHeight`（默认 48）、`height`（默认 440）、`onEndReached`、`loading`、`skeletonRows`、`emptyState` — [types.ts:TableProps], [index.tsx:Table]
- `TableColumn<T>`：`key`、`header`、`sortable`、`align`、`width`、`cell`、`editable`、`sortValue` — [types.ts:TableColumn]
- `SortState`、`SortDirection`、`InsertPosition`、`TableRow`、`HeaderCellRefs` — [types.ts:SortState]
- `EditableCell({value,label,onChange})`：透明输入框，`aria-label=label` — [editable-cell.tsx:EditableCell]
- `RowHandle` / `TableHeader` / `TableMenu` / `SkeletonRows` — [row-handle.tsx:RowHandle], [table-header.tsx:TableHeader], [table-menu.tsx:TableMenu], [skeleton-rows.tsx:SkeletonRows]
- hooks：`useColumnReorder`、`useColumnResize`、`useColumnSort`、`useRowSelection` — [use-column-reorder.ts:useColumnReorder], [use-column-resize.ts:useColumnResize], [use-column-sort.ts:useColumnSort], [use-row-selection.ts:useRowSelection]

## Invariants
- 行 id 取 `getRowId(row,index)`，缺省为索引字符串；排序/选择依赖稳定 id — [index.tsx:rows]
- 排序默认内部状态，仅在 `sort !== undefined` 时受控；`toggleSort` 循环 asc → desc → null — [use-column-sort.ts:toggleSort]
- 排序仅在两侧都是数字时按数值比较，否则 `localeCompare`；排序前复制数组 — [use-column-sort.ts:sortedRows]
- 选择仅在 `selectedRowIds !== undefined` 时受控；全选只作用于当前排序后的行 — [use-row-selection.ts:toggleAll]
- 列顺序容忍运行时增删列：未知 key 丢弃，新列插入到 `columns` 中左邻列之后 — [use-column-reorder.ts:orderedColumns]
- 调整列宽开始时冻结所有列为像素宽度，拖拽宽度不小于 `minColumnWidth` — [use-column-resize.ts:startResize]
- 自定义 `cell` 优先于 `editable`；编辑回调参数为 `(rowId, columnKey, value)` — [index.tsx:EditableCell]
- 虚拟滚动按 `rowHeight` 估算行高，用上下占位保持总滚动高度 — [index.tsx:virtualizer]
- `onEndReached` 在接近底部期间每次驻留只触发一次，`loading` 时抑制 — [index.tsx:handleScroll]
- 表格不持久化任何状态；order/widths/sort/selection 只在 React state 中 — [use-column-resize.ts:useState]

## Side Effects
- 行/列菜单与把手 portal 到 `document.body`，用 `getBoundingClientRect()` 定位 — [row-handle.tsx:createPortal], [table-header.tsx:ColumnHandle]
- 把手在 window 捕获阶段监听 `scroll` 并在卸载时移除 — [row-handle.tsx:useEffect]
- 菜单打开时监听 window `scroll`/`resize`/`keydown`（Escape）关闭 — [table-menu.tsx:useEffect]
- 拖拽使用 `setPointerCapture`/`releasePointerCapture` — [use-column-reorder.ts:startReorder], [use-column-resize.ts:startResize]
- 行/列离开用 100ms `setTimeout` 延迟，便于指针移入 portal 菜单 — [index.tsx:deactivateColumn]

## Verification
- Run: `pnpm build`（在 `web/` 下执行）
