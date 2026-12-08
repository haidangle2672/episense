// Tab Luật cảnh báo (admin, operator). Server kiểm tính hợp lệ; ở đây chỉ chặn ô số để trống.
import { useState } from 'react';
import { NUMBER_FIELDS, ruleChanges, toDraft, type AdminRule } from '../../lib/admin';
import { fetchAdminRules, send } from '../../lib/data';
import { formatDateTime } from '../../lib/format';
import { ALERT_LABEL, type OverviewDevice } from '../../lib/overview';
import { useAdmin } from './useAdmin';

const METRIC_LABEL = { aqi: 'AQI', tvoc_ppb: 'TVOC (ppb)', eco2_ppm: 'eCO2 (ppm)' };
const FIELD_LABEL = { open_at: 'Mở khi ≥', clear_below: 'Đóng khi <', open_for_s: 'Chờ mở (s)', close_for_s: 'Chờ đóng (s)' };

export default function Rules({ devices, onSaved }: { devices: OverviewDevice[]; onSaved: () => void }) {
    const { data: rules, loadFailed, busy, message, run } = useAdmin(fetchAdminRules);

    if (!rules) return loadFailed ? <p role="alert">Không tải được luật cảnh báo.</p> : <p>Đang tải dữ liệu…</p>;

    async function save(rule: AdminRule, changes: Record<string, number | boolean>) {
        if (changes.enabled === false && !window.confirm('Tắt luật này? Chỉ số đó sẽ không còn mở cảnh báo ở mức này.')) return;
        if (await run(() => send('PATCH', `/api/v1/admin/rules/${rule.id}`, changes), 'Đã lưu. Bộ cảnh báo áp dụng trong tối đa 30 giây.')) onSaved();
    }

    const scopeName = (scope: string) => (scope === '*' ? 'Mọi thiết bị' : (devices.find((d) => d.device_id === scope)?.display_name ?? scope));

    return (
        <div className="admin">
            <p className="muted">
                Cảnh báo mở khi giá trị đạt ngưỡng mở liên tục đủ thời gian chờ, và đóng khi xuống dưới ngưỡng đóng đủ lâu.
                Ngưỡng đóng thấp hơn ngưỡng mở để cảnh báo không chập chờn. Thời gian chờ từ 30 đến 3600 giây.
            </p>
            {message && <p className="admin-message" role={message.ok ? 'status' : 'alert'}>{message.text}</p>}
            {loadFailed && <p role="alert">Không tải lại được luật, có thể đã cũ.</p>}
            <section className="log">
                <table className="episodes rules">
                    <caption className="sr-only">Luật cảnh báo chất lượng không khí</caption>
                    <thead>
                        <tr>
                            <th scope="col">Luật</th>
                            {NUMBER_FIELDS.map((f) => <th key={f} scope="col">{FIELD_LABEL[f]}</th>)}
                            <th scope="col">Telegram</th>
                            <th scope="col">Bật</th>
                            <th scope="col">Lưu / sửa lần cuối</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rules.map((r) => (
                            // updated_at trong key: server trả bản mới thì ô nhập nạp lại; lưu lỗi thì giữ nguyên chữ đang gõ
                            <RuleRow key={`${r.id}:${r.updated_at}`} rule={r} scope={scopeName(r.scope)} busy={busy} onSave={save} />
                        ))}
                    </tbody>
                </table>
            </section>
        </div>
    );
}

type RowProps = { rule: AdminRule; scope: string; busy: boolean; onSave: (rule: AdminRule, changes: Record<string, number | boolean>) => void };

function RuleRow({ rule, scope, busy, onSave }: RowProps) {
    const [draft, setDraft] = useState(() => toDraft(rule));
    const changes = ruleChanges(rule, draft);
    const dirty = changes === null || Object.keys(changes).length > 0;
    const name = `${METRIC_LABEL[rule.metric]} ${ALERT_LABEL[rule.severity]}, ${scope}`;

    return (
        <tr data-type={rule.severity}>
            <th scope="row">
                {METRIC_LABEL[rule.metric]} · {ALERT_LABEL[rule.severity]}
                <small>{scope}</small>
            </th>
            {NUMBER_FIELDS.map((f) => (
                <td key={f}>
                    <input
                        type="number" step="1" min="0" value={draft[f]} aria-label={`${FIELD_LABEL[f]}: ${name}`}
                        onChange={(e) => setDraft({ ...draft, [f]: e.target.value })}
                    />
                </td>
            ))}
            {(['notify', 'enabled'] as const).map((f) => (
                <td key={f}>
                    <input
                        type="checkbox" checked={draft[f]} aria-label={`${f === 'notify' ? 'Gửi Telegram' : 'Bật'}: ${name}`}
                        onChange={(e) => setDraft({ ...draft, [f]: e.target.checked })}
                    />
                </td>
            ))}
            <td>
                {dirty ? (
                    <span className="admin-inline">
                        <button type="button" disabled={busy || changes === null} onClick={() => changes && onSave(rule, changes)}>Lưu</button>
                        <button type="button" onClick={() => setDraft(toDraft(rule))}>Hoàn tác</button>
                    </span>
                ) : (
                    <small>{rule.updated_by ? `${rule.updated_by}, ${formatDateTime(Date.parse(rule.updated_at))}` : 'Mặc định'}</small>
                )}
            </td>
        </tr>
    );
}
