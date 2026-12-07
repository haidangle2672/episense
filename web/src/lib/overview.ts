// Kiểu dữ liệu và logic thuần của dashboard v2: không import gì, để node test được (web/test_overview.mjs).
export type Metric = 'aqi' | 'tvoc_ppb' | 'eco2_ppm';
export type AlertType = 'warn' | 'critical' | 'offline' | 'sensor';

export type LiveReading = Record<Metric, number | null> & {
    time: string;
    temp_c: number | null;
    hum_pct: number | null;
    ens_valid: number | null;
    sens: number | null;
    levels: Record<Metric, number | null>;
    worst_level: number | null;
};

export type OverviewDevice = {
    device_id: string;
    display_name: string;
    kind: 'fixed' | 'mobile';
    site: string;
    state: 'online' | 'offline' | 'unknown';
    last_seen: string | null;
    maintenance_until: string | null;
    reading: LiveReading | null;
    open_alerts: { type: AlertType; opened_at: string }[];
};

export type RulesConfig = {
    levels: { names: Record<string, string>; edges: Record<string, number[]> };
    rules: { scope: string; metric: Metric; severity: 'warn' | 'critical'; open_at: number; clear_below: number; open_for_s: number; close_for_s: number }[];
};

export const ALERT_LABEL: Record<AlertType, string> = { warn: 'Chú ý', critical: 'Nguy hại', offline: 'Mất kết nối', sensor: 'Lỗi cảm biến' };

export const isOffline = (d: OverviewDevice) => d.state === 'offline' || d.open_alerts.some((a) => a.type === 'offline');

/** Ghép sự kiện SSE `telemetry` / `status` vào danh sách của /overview. */
export function applyLive(list: OverviewDevice[], type: string, data: any): OverviewDevice[] {
    return list.map((d) => {
        if (d.device_id !== data.device_id) return d;
        if (type === 'status') return { ...d, state: data.state };
        if (type !== 'telemetry') return d;
        // Lúc mới nối, server phát lại tin cuối nó giữ: không để tin cũ đè số mới hơn
        if (d.reading && Date.parse(data.time) < Date.parse(d.reading.time)) return d;
        const { device_id, site, last_seen, ...reading } = data;
        return { ...d, last_seen, reading };
    });
}

/** Vị trí 0..1 trên thanh 5 đoạn bằng nhau (mỗi đoạn một bậc); đoạn bậc 5 kết thúc ở gấp đôi cạnh cuối. */
export function barPos(value: number, edges: number[]): number {
    const stops = [0, ...edges, edges[edges.length - 1] * 2];
    const bands = stops.length - 1;
    if (value >= stops[bands]) return 1;
    const i = stops.findIndex((s) => value < s) - 1;
    return i < 0 ? 0 : (i + (value - stops[i]) / (stops[i + 1] - stops[i])) / bands;
}

/** Ngưỡng mở đang áp cho một thiết bị: luật riêng ghi đè luật '*' theo từng severity, giống alerter2/rules.py. */
export function thresholdsFor(rules: RulesConfig['rules'], deviceId: string, metric: Metric) {
    const at: Partial<Record<'warn' | 'critical', number>> = {};
    for (const scope of ['*', deviceId]) {
        for (const r of rules) if (r.scope === scope && r.metric === metric) at[r.severity] = r.open_at;
    }
    return at;
}

// Bit của `sens` giống alerter2/health.py: 1 = AHT21, 2 = ENS160
export const ahtMissing = (r: LiveReading) => r.sens !== null && !(r.sens & 1);

const ENS_NOTE: Record<number, string> = { 1: 'Đang làm nóng', 2: 'Chạy lần đầu', 3: 'Số đo không hợp lệ' };

/** Vì sao số đo ENS160 không dùng được; null = dùng được. */
export function ensNote(r: LiveReading): string | null {
    if (r.sens !== null && !(r.sens & 2)) return 'Không thấy ENS160';
    if (r.ens_valid === 0) return null;
    return ENS_NOTE[r.ens_valid ?? -1] ?? 'Không rõ trạng thái ENS160';
}

/** Nhãn bậc của thiết bị; không có bậc thì nói rõ vì sao. */
export function badgeOf(d: OverviewDevice): { level: number | null; note: string } {
    if (!d.reading) return { level: null, note: 'Chưa có số đo' };
    if (isOffline(d)) return { level: null, note: 'Số đo cũ' };
    if (d.reading.worst_level === null) return { level: null, note: 'Chưa hợp lệ' };
    return { level: d.reading.worst_level, note: '' };
}
