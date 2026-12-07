import { api } from './auth';
import { toPoints, type AirAlert, type SeriesRow } from './history';
import type { OverviewDevice, RulesConfig } from './overview';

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
