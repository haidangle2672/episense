// Một ô "specimen" của layout A: đồng hồ AQI 5 cung, hai thanh bullet, nhiệt độ/độ ẩm, cảnh báo đang mở.
import { formatAgo, formatDateTime } from '../../lib/format';
import { ahtMissing, badgeOf, barPos, ensNote, isOffline, thresholdsFor, type AlertType, type OverviewDevice, type RulesConfig } from '../../lib/overview';

const ALERT_LABEL: Record<AlertType, string> = { warn: 'Chú ý', critical: 'Nguy hại', offline: 'Mất kết nối', sensor: 'Lỗi cảm biến' };
const BARS = [
    { metric: 'tvoc_ppb', label: 'TVOC', unit: 'ppb' },
    { metric: 'eco2_ppm', label: 'eCO2', unit: 'ppm' },
] as const;

// Cung 240° mở đáy: 5 đoạn 48°, hở 3° giữa hai đoạn
const point = (deg: number) => `${60 + 48 * Math.cos((deg * Math.PI) / 180)} ${60 + 48 * Math.sin((deg * Math.PI) / 180)}`;
const SEGMENTS = [0, 1, 2, 3, 4].map((i) => `M${point(151.5 + i * 48)}A48 48 0 0 1 ${point(196.5 + i * 48)}`);

export default function Specimen({ device: d, config, now }: { device: OverviewDevice; config: RulesConfig | null; now: number }) {
    const r = d.reading;
    const offline = isOffline(d);
    const { level, note } = badgeOf(d);
    const names = config?.levels.names ?? {};
    const problem = r ? ensNote(r) : 'Chưa có số đo';
    const ens = problem ? null : r; // null: không hiện số ENS160 nào
    const aqi = ens?.aqi ?? null;
    const age = d.last_seen ? Math.max(0, Math.round((now - Date.parse(d.last_seen)) / 1000)) : null;
    const noAht = r !== null && ahtMissing(r);

    return (
        <li className="specimen" data-offline={offline || undefined}>
            <header>
                <h2>{d.display_name}</h2>
                <span className="level-badge" data-level={level ?? undefined}>
                    {level ? `${level} ${names[level] ?? ''}` : note}
                </span>
                <p className="specimen-state">
                    <span className="state-dot" data-state={offline ? 'offline' : d.state} aria-hidden="true" />
                    <span>
                        {offline ? 'Ngoại tuyến' : d.state === 'online' ? 'Trực tuyến' : 'Chưa rõ'}
                        {offline ? r && ` · số đo lúc ${formatDateTime(Date.parse(r.time))}` : age !== null && ` · ${formatAgo(age)}`}
                        {d.maintenance_until && Date.parse(d.maintenance_until) > now && ' · Bảo trì'}
                    </span>
                </p>
            </header>

            <div className="gauge" data-lv={aqi ?? undefined}>
                <svg viewBox="0 0 120 90" aria-hidden="true">
                    {SEGMENTS.map((path, i) => (
                        <path key={path} d={path} data-on={(aqi !== null && i < aqi) || undefined} />
                    ))}
                </svg>
                <p>
                    <span>AQI</span>
                    <strong>{aqi ?? '–'}</strong>
                    <span>{aqi !== null && names[aqi]}</span>
                </p>
            </div>
            {problem && <p className="specimen-note">{problem}</p>}

            {BARS.map(({ metric, label, unit }) => {
                const value = ens?.[metric] ?? null;
                const lv = ens?.levels[metric] ?? null;
                const edges = config?.levels.edges[metric];
                const at = thresholdsFor(config?.rules ?? [], d.device_id, metric);
                const marks = (['warn', 'critical'] as const).flatMap((s) => (at[s] === undefined ? [] : [{ severity: s, value: at[s] }]));
                return (
                    <div className="bullet" key={metric} data-lv={lv ?? undefined}>
                        <p>
                            <span>{label}</span>
                            <span>
                                {value === null ? '–' : (
                                    <>
                                        <strong>{value}</strong> {unit} · {lv} {lv && names[lv]}
                                    </>
                                )}
                            </span>
                        </p>
                        {edges && (
                            <svg viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">
                                <rect className="track" y="2" width="100" height="6" />
                                <rect className="fill" y="2" width="100" height="6" style={{ transform: `scaleX(${value === null ? 0 : barPos(value, edges)})` }} />
                                {[20, 40, 60, 80].map((x) => (
                                    <line key={x} className="band" x1={x} x2={x} y1="2" y2="8" vectorEffect="non-scaling-stroke" />
                                ))}
                                {marks.map((m) => {
                                    const x = barPos(m.value, edges) * 100;
                                    return <line key={m.severity} className="mark" data-severity={m.severity} x1={x} x2={x} y1="0" y2="10" vectorEffect="non-scaling-stroke" />;
                                })}
                            </svg>
                        )}
                        {marks.length > 0 && <small>{marks.map((m) => `${ALERT_LABEL[m.severity]} từ ${m.value}`).join(' · ')}</small>}
                    </div>
                );
            })}

            <dl className="specimen-env">
                <div>
                    <dt>Nhiệt độ</dt>
                    <dd>{noAht || r?.temp_c == null ? '–' : `${r.temp_c.toFixed(1)} °C`}</dd>
                </div>
                <div>
                    <dt>Độ ẩm</dt>
                    <dd>{noAht || r?.hum_pct == null ? '–' : `${r.hum_pct.toFixed(0)} %`}</dd>
                </div>
            </dl>
            {noAht && <p className="specimen-note">Không thấy AHT21</p>}

            {d.open_alerts.length > 0 && (
                <ul className="specimen-alerts" aria-label="Cảnh báo đang mở">
                    {d.open_alerts.map((a) => (
                        <li key={a.type} data-type={a.type}>
                            {ALERT_LABEL[a.type]} · từ {formatDateTime(Date.parse(a.opened_at))}
                        </li>
                    ))}
                </ul>
            )}
        </li>
    );
}
