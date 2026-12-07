// Logic thuần của tab Lịch sử và Cảnh báo: chỉ import type, để node test được (web/test_history.mjs).
import type { AlertType } from './overview';

const KEYS = ['temp_c', 'hum_pct', 'aqi', 'tvoc_ppb', 'tvoc_max', 'eco2_ppm', 'eco2_max'] as const;
export type SeriesKey = (typeof KEYS)[number];
export type SeriesRow = { t: string } & Record<SeriesKey, number | null>;
export type Point = { t: number } & Record<SeriesKey, number | null>;
export type AirAlert = {
    id: number;
    device_id: string;
    type: AlertType;
    opened_at: string;
    closed_at: string | null;
    detail: { metrics?: Record<string, number>; silent_s?: number; problems?: string[] };
};

/** Đổi dòng API thành điểm vẽ; mất dữ liệu quá 3 khoảng thì chèn điểm rỗng để đường bị ngắt. */
export function toPoints(rows: SeriesRow[], bucketMs: number): Point[] {
    const empty = Object.fromEntries(KEYS.map((k) => [k, null])) as Record<SeriesKey, null>;
    const out: Point[] = [];
    for (const row of rows) {
        const p = { ...row, t: Date.parse(row.t) };
        const prev = out[out.length - 1];
        if (prev && p.t - prev.t > bucketMs * 3) out.push({ ...empty, t: prev.t + bucketMs });
        out.push(p);
    }
    return out;
}

/** Các đợt không khí (Chú ý, Nguy hại) cắt theo khoảng đang xem, để tô nền biểu đồ. */
export function alertAreas(alerts: AirAlert[], from: number, to: number) {
    return alerts
        .filter((a) => a.type === 'warn' || a.type === 'critical')
        .map((a) => ({
            id: a.id,
            type: a.type,
            x1: Math.max(Date.parse(a.opened_at), from),
            x2: Math.min(a.closed_at ? Date.parse(a.closed_at) : to, to),
        }))
        .filter((a) => a.x2 > a.x1);
}

const METRIC_TEXT: Record<string, [string, string]> = { aqi: ['AQI', ''], tvoc_ppb: ['TVOC', ' ppb'], eco2_ppm: ['eCO2', ' ppm'] };

/** Một dòng mô tả từ `detail` do alerter2 ghi lúc mở cảnh báo. */
export function describeAlert(detail: AirAlert['detail']): string {
    if (detail.metrics) {
        return Object.entries(detail.metrics)
            .map(([m, v]) => `${METRIC_TEXT[m]?.[0] ?? m} ${v}${METRIC_TEXT[m]?.[1] ?? ''}`)
            .join(', ');
    }
    if (detail.problems) return detail.problems.join('; ');
    const s = detail.silent_s;
    if (s != null) return `Im lặng ${s < 120 ? `${s} giây` : `${Math.round(s / 60)} phút`}`;
    return '–';
}
