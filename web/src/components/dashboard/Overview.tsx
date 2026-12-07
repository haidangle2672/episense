// Danh sách tạm để kiểm tra dữ liệu và bảng màu; bước 3.5d thay bằng bốn ô "specimen".
import { formatAgo, formatDateTime } from '../../lib/format';
import { useNow } from '../../lib/hooks';
import { badgeOf, isOffline, type AlertType, type OverviewDevice } from '../../lib/overview';

const ALERT_LABEL: Record<AlertType, string> = { warn: 'Chú ý', critical: 'Nguy hại', offline: 'Mất kết nối', sensor: 'Lỗi cảm biến' };

export default function Overview({ devices, names }: { devices: OverviewDevice[]; names: Record<string, string> }) {
    const now = useNow(5000);
    if (devices.length === 0) return <p>Chưa có thiết bị nào.</p>;

    return (
        <ul className="device-list">
            {devices.map((d) => {
                const offline = isOffline(d);
                const { level, note } = badgeOf(d);
                return (
                    <li key={d.device_id} data-offline={offline || undefined}>
                        <strong>{d.display_name}</strong>
                        <span>
                            {offline ? 'Ngoại tuyến' : d.state === 'online' ? 'Trực tuyến' : 'Chưa rõ'}
                            {d.maintenance_until && ' · Bảo trì'}
                        </span>
                        <span className="level-badge" data-level={level ?? undefined}>
                            {level ? `${level} ${names[level] ?? ''}` : `– ${note}`}
                        </span>
                        <span className="muted">
                            {d.reading && offline && `Số đo lúc ${formatDateTime(Date.parse(d.reading.time))}`}
                            {d.last_seen && !offline && `Cập nhật ${formatAgo(Math.max(0, Math.round((now - Date.parse(d.last_seen)) / 1000)))}`}
                            {d.open_alerts.length > 0 && ` · Cảnh báo: ${d.open_alerts.map((a) => ALERT_LABEL[a.type]).join(', ')}`}
                        </span>
                    </li>
                );
            })}
        </ul>
    );
}
