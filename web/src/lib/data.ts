import { errorText, type AdminRule, type AdminUser, type AuditEntry } from './admin';
import { api, refresh } from './auth';
import { toPoints, type AirAlert, type SeriesRow } from './history';
import type { OverviewDevice, RulesConfig } from './overview';
import type { ChatReply } from './chat';
import type { HeatData, HeatRun, MapInfo, Patrol, PatrolRun } from './patrol';

async function getJson<T>(path: string): Promise<T> {
    const r = await api(path);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json() as Promise<T>;
}

export const fetchOverview = () => getJson<OverviewDevice[]>('/api/v1/overview');
export const fetchRules = () => getJson<RulesConfig>('/api/v1/config/rules');

export const fetchSeries = async (id: string, hours: number, bucketS: number) =>
    toPoints(
        await getJson<SeriesRow[]>(`/api/v1/devices/${encodeURIComponent(id)}/telemetry?hours=${hours}&bucket_s=${bucketS}`),
        bucketS * 1000,
    );

export const fetchAirAlerts = (hours: number, deviceId?: string) =>
    getJson<AirAlert[]>(`/api/v1/air-alerts?hours=${hours}&limit=200${deviceId ? `&device_id=${encodeURIComponent(deviceId)}` : ''}`);

// ---- Robot ----
export const fetchPatrols = () => getJson<Patrol[]>('/api/v1/patrols?limit=50');
export const fetchPatrol = (deviceId: string, runId: string) =>
    getJson<PatrolRun>(`/api/v1/patrols/${encodeURIComponent(deviceId)}/${encodeURIComponent(runId)}`);
export const fetchHeatRuns = (mapId: string) => getJson<HeatRun[]>(`/api/v1/robot/runs?map_id=${encodeURIComponent(mapId)}`);
export function fetchHeatmap(mapId: string, o: { spanMs: number; runId: string; model: string; cell: number }) {
    const q = new URLSearchParams({ map_id: mapId, from: new Date(Date.now() - o.spanMs).toISOString(), cell: String(o.cell) });
    if (o.runId) q.set('run_id', o.runId);
    if (o.model) q.set('model', o.model);
    return getJson<HeatData>(`/api/v1/robot/heatmap?${q}`);
}
export const mapImageUrl = (mapId: string) => `/api/v1/maps/${encodeURIComponent(mapId)}/image`;
/** null = server chưa có bản đồ này. */
export async function fetchMap(mapId: string): Promise<MapInfo | null> {
    const r = await api(`/api/v1/maps/${encodeURIComponent(mapId)}`);
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json() as Promise<MapInfo>;
}

// ---- Quản trị ----
export const fetchUsers = () => getJson<AdminUser[]>('/api/v1/admin/users');
export const fetchAdminRules = () => getJson<AdminRule[]>('/api/v1/admin/rules');
export const fetchAudit = () => getJson<AuditEntry[]>('/api/v1/admin/audit?limit=100');

/** Gọi API thay đổi dữ liệu, trả JSON của phản hồi; lỗi thì ném Error mang câu đọc được. */
async function request(method: 'POST' | 'PATCH' | 'DELETE', path: string, body: object | undefined, lostText: string): Promise<unknown> {
    let r: Response;
    try {
        r = await api(path, { method, headers: { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body) });
    } catch {
        // không biết server đã nhận hay chưa: bảo người dùng xem lại thay vì bấm tiếp
        throw new Error(lostText);
    }
    if (r.ok) return r.json().catch(() => undefined);
    const detail = (await r.json().catch(() => null))?.detail;
    if (detail === 'csrf') void refresh(); // đăng nhập lại ở tab khác: lấy token mới, không tự gửi lại
    throw new Error(errorText(r.status, detail));
}

export async function send(method: 'POST' | 'PATCH' | 'DELETE', path: string, body?: object): Promise<void> {
    await request(method, path, body, 'Mất kết nối khi gửi. Tải lại danh sách để xem thay đổi đã được lưu chưa.');
}

// ---- Hỏi đáp ----
export const askChat = async (messages: { role: string; content: string }[]) =>
    (await request('POST', '/api/v1/chat', { messages }, 'Mất kết nối khi gửi câu hỏi. Hãy thử lại.')) as ChatReply;
