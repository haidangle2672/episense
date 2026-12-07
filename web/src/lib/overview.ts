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

/** Nhãn bậc của thiết bị; không có bậc thì nói rõ vì sao. */
export function badgeOf(d: OverviewDevice): { level: number | null; note: string } {
    if (!d.reading) return { level: null, note: 'Chưa có số đo' };
    if (isOffline(d)) return { level: null, note: 'Số đo cũ' };
    if (d.reading.worst_level === null) return { level: null, note: 'Chưa hợp lệ' };
    return { level: d.reading.worst_level, note: '' };
}
