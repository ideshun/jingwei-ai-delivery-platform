/** 工作台·代码统计纯逻辑：区间计算、日历补齐与接口响应兜底归一化（无 React 依赖）。 */

export interface Row {
  commits: number;
  additions: number;
  deletions: number;
}

export interface Day extends Row {
  date: string;
}

export interface Stats {
  start: string;
  end: string;
  totals: Row & { people: number; systems: number };
  people: (Row & { person_id: number | null; name: string; matched: boolean })[];
  systems: (Row & { system_id: number; path: string })[];
  hot_files: (Row & { system_id: number; system: string; path: string })[];
  daily: Day[];
}

export const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export function range(kind: string): [string, string] {
  const today = new Date();
  const back = (n: number) => {
    const d = new Date(today);
    d.setDate(d.getDate() - n);
    return d;
  };
  if (kind === "yesterday") return [iso(back(1)), iso(back(1))];
  if (kind === "week") return [iso(back(6)), iso(today)];
  if (kind === "month") return [iso(back(29)), iso(today)];
  return [iso(today), iso(today)];
}

/** 区间里没有提交的日子也要画出来，否则趋势图的 x 轴会撒谎。 */
export function fillDays(start: string, end: string, daily: Day[]): Day[] {
  const source = Array.isArray(daily) ? daily : [];
  const byDate = new Map(source.map((d) => [d?.date, d]));
  const out: Day[] = [];
  const d = new Date(`${start}T00:00:00`);
  const last = new Date(`${end}T00:00:00`);
  while (d <= last && out.length < 62) {
    const key = iso(d);
    const hit = byDate.get(key);
    out.push(
      hit
        ? {
            date: key,
            commits: safeNum(hit.commits),
            additions: safeNum(hit.additions),
            deletions: safeNum(hit.deletions),
          }
        : { date: key, commits: 0, additions: 0, deletions: 0 },
    );
    d.setDate(d.getDate() + 1);
  }
  return out;
}

function asRecord(value: unknown): Record<string, any> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, any>)
    : {};
}

function asArray(value: unknown): any[] {
  return Array.isArray(value) ? value.filter((item) => item != null) : [];
}

function asString(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : value == null ? fallback : typeof value === "object" ? fallback : String(value);
}

function safeNum(value: unknown): number {
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : 0;
}

function asNullableNum(value: unknown): number | null {
  if (value == null || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : null;
}

const asRow = (raw: unknown): Row => {
  const value = asRecord(raw);
  return {
    commits: safeNum(value.commits),
    additions: safeNum(value.additions),
    deletions: safeNum(value.deletions),
  };
};

/** 接口响应归一化：缺失/为 null/类型不符的字段回落到空值，保证统计页渲染不抛错。 */
export function normalizeStats(raw: unknown): Stats | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const value = raw as Record<string, any>;
  const totalsRaw = asRecord(value.totals);
  const totals = {
    ...asRow(totalsRaw),
    people: safeNum(totalsRaw.people),
    systems: safeNum(totalsRaw.systems),
  };
  const people = asArray(value.people)
    .filter((item) => item && typeof item === "object" && !Array.isArray(item))
    .map((item) => {
      const p = asRecord(item);
      return {
        person_id: asNullableNum(p.person_id),
        name: asString(p.name),
        matched: p.matched === true,
        ...asRow(p),
      };
    });
  const systems = asArray(value.systems)
    .filter((item) => item && typeof item === "object" && !Array.isArray(item))
    .map((item) => {
      const s = asRecord(item);
      const systemId = safeNum(s.system_id);
      return {
        system_id: systemId,
        path: asString(s.path, String(systemId)),
        ...asRow(s),
      };
    });
  const hotFiles = asArray(value.hot_files)
    .filter((item) => item && typeof item === "object" && !Array.isArray(item))
    .map((item) => {
      const f = asRecord(item);
      const systemId = safeNum(f.system_id);
      return {
        system_id: systemId,
        system: asString(f.system, String(systemId)),
        path: asString(f.path),
        ...asRow(f),
      };
    });
  const daily = asArray(value.daily)
    .filter((item) => item && typeof item === "object" && !Array.isArray(item))
    .map((item) => {
      const d = asRecord(item);
      return { date: asString(d.date), ...asRow(d) };
    })
    .filter((d) => d.date !== "");
  return {
    start: asString(value.start),
    end: asString(value.end),
    totals,
    people,
    systems,
    hot_files: hotFiles,
    daily,
  };
}
