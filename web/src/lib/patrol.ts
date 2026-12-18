// Kiểu dữ liệu và logic thuần của tab Robot: không import gì lúc chạy, để node test được (web/test_patrol.mjs).
import type { LiveReading } from './overview';

export type Patrol = { device_id: string; run_id: string; map_id: string; started_at: string; ended_at: string; points: number; active: boolean };
export type PatrolPoint = { time: string; x: number; y: number; yaw: number; reading: LiveReading | null };
export type PatrolRun = { device_id: string; run_id: string; map_id: string; points: PatrolPoint[] };
export type MapInfo = { map_id: string; resolution: number; origin: [number, number]; width: number; height: number };

export type HeatCell = { ix: number; iy: number; n: number; mean: number; max: number; frames: number; seconds: number; enough: boolean };
export type HeatData = {
    map_id: string; cell: number; min_obs: number; total_obs: number; window_s: { min: number; max: number } | null; cells: HeatCell[];
};
export type HeatRun = { run_id: string; started_at: string; ended_at: string; obs: number; positive: number; max_count: number; models: string[] };

export const levelOf = (p: PatrolPoint) => p.reading?.worst_level ?? null;

/** Tọa độ mét trong hệ "map" của ROS -> pixel của ảnh (gốc ảnh ở trên-trái nên trục y lật lại). */
export function toPixel(map: MapInfo, x: number, y: number): [number, number] {
    return [(x - map.origin[0]) / map.resolution, map.height - (y - map.origin[1]) / map.resolution];
}

/** Đoạn thứ i nối điểm i-1 với i. Hai điểm cách nhau quá lâu thì không nối, tránh vẽ đường xuyên tường. */
export function segments(points: PatrolPoint[], map: MapInfo) {
    const steps = points.slice(1).map((p, i) => Date.parse(p.time) - Date.parse(points[i].time));
    const typical = [...steps].sort((a, b) => a - b)[steps.length >> 1] ?? 0;
    const longest = Math.max(10_000, 3 * typical);
    return steps.flatMap((ms, k) => {
        if (ms > longest) return [];
        const [x1, y1] = toPixel(map, points[k].x, points[k].y);
        const [x2, y2] = toPixel(map, points[k + 1].x, points[k + 1].y);
        return [{ i: k + 1, x1, y1, x2, y2, level: levelOf(points[k + 1]) }];
    });
}

/** Số bậc ghi trên bản đồ (để không chỉ dựa vào màu): giữa mỗi đoạn cùng bậc, bậc cao được giữ chỗ trước. */
export function levelMarks(points: PatrolPoint[], map: MapInfo, minDist: number) {
    const groups: { i: number; level: number }[] = [];
    for (let start = 0, end = 1; start < points.length; start = end++) {
        const level = levelOf(points[start]);
        while (end < points.length && levelOf(points[end]) === level) end++;
        if (level !== null) groups.push({ i: (start + end - 1) >> 1, level });
    }
    const marks: { i: number; level: number; x: number; y: number }[] = [];
    for (const g of groups.sort((a, b) => b.level - a.level || a.i - b.i)) {
        const [x, y] = toPixel(map, points[g.i].x, points[g.i].y);
        if (marks.every((m) => Math.hypot(m.x - x, m.y - y) >= minDist)) marks.push({ ...g, x, y });
    }
    return marks;
}

/** Điểm gần vị trí bấm nhất (đơn vị pixel ảnh); null nếu bấm xa đường đi. */
export function nearestIndex(points: PatrolPoint[], map: MapInfo, px: number, py: number, maxDist: number): number | null {
    let best: number | null = null;
    let bestDist = maxDist;
    points.forEach((p, i) => {
        const [x, y] = toPixel(map, p.x, p.y);
        const d = Math.hypot(x - px, y - py);
        if (d <= bestDist) [best, bestDist] = [i, d];
    });
    return best;
}

/** Số điểm ở mỗi bậc 1..5; phần tử 0 là số điểm không có số đo hợp lệ. */
export function levelCounts(points: PatrolPoint[]): number[] {
    const counts = [0, 0, 0, 0, 0, 0];
    for (const p of points) counts[levelOf(p) ?? 0]++;
    return counts;
}

/** Mỗi nhịp tua đi bao nhiêu điểm, để lượt dài nhất cũng xem hết trong khoảng 30 giây. */
export const playStep = (n: number) => Math.max(1, Math.ceil(n / 300));

/** Ô lưới của heatmap -> hình vuông trên ảnh. Dùng đúng toPixel của đường đi nên hai lớp luôn trùng nhau. */
export function cellRect(map: MapInfo, cell: number, c: { ix: number; iy: number }) {
    const [x, y] = toPixel(map, map.origin[0] + c.ix * cell, map.origin[1] + (c.iy + 1) * cell); // cạnh trên của ô
    return { x, y, size: cell / map.resolution };
}

/** Độ đậm 0..1 trên thang cố định 0..vmax (không co theo dữ liệu, để hai lượt khác nhau so sánh được). */
export const heatShade = (mean: number, vmax: number) => Math.min(Math.max(mean / vmax, 0), 1);

/** Độ dài một lần quan sát (cửa sổ đếm) để ghi vào chú giải; mixed = các lượt dùng độ dài khác nhau nên "muỗi / lần" khó so sánh. */
export function windowText(w: { min: number; max: number } | null | undefined): { text: string; mixed: boolean } {
    if (!w) return { text: 'độ dài do robot đặt', mixed: false };
    const f = (v: number) => String(Math.round(v * 10) / 10);
    const [a, b] = [f(w.min), f(w.max)];
    return a === b ? { text: `${a} s`, mixed: false } : { text: `${a}–${b} s`, mixed: true };
}
