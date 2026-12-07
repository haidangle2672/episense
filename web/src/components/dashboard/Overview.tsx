// Tab Tổng quan (layout A): mỗi thiết bị một ô "specimen".
import { useNow } from '../../lib/hooks';
import type { OverviewDevice, RulesConfig } from '../../lib/overview';
import Specimen from './Specimen';

export default function Overview({ devices, config }: { devices: OverviewDevice[]; config: RulesConfig | null }) {
    const now = useNow(5000);
    if (devices.length === 0) return <p>Chưa có thiết bị nào.</p>;

    return (
        <ul className="specimens">
            {devices.map((d) => (
                <Specimen key={d.device_id} device={d} config={config} now={now} />
            ))}
        </ul>
    );
}
