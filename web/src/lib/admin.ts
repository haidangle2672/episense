// Kiểu và logic thuần của hai tab quản trị: chỉ import type, để node test được (web/test_admin.mjs).
import type { Role } from './auth';
import type { Metric } from './overview';

export type AdminUser = { username: string; role: Role; created_at: string };
export type AdminRule = {
    id: number;
    scope: string;
    metric: Metric;
    severity: 'warn' | 'critical';
    open_at: number;
    clear_below: number;
    open_for_s: number;
    close_for_s: number;
    notify: boolean;
    enabled: boolean;
    updated_at: string;
    updated_by: string | null;
};
export type AuditEntry = { id: number; time: string; actor: string; action: string; target: string; detail: Record<string, any> };

export const ROLE_LABEL: Record<Role, string> = { admin: 'Quản trị (admin)', operator: 'Vận hành (operator)', viewer: 'Chỉ xem (viewer)' };

export const NUMBER_FIELDS = ['open_at', 'clear_below', 'open_for_s', 'close_for_s'] as const;
export type RuleDraft = Record<(typeof NUMBER_FIELDS)[number], string> & { notify: boolean; enabled: boolean };

export const toDraft = (r: AdminRule): RuleDraft => ({
    open_at: String(r.open_at),
    clear_below: String(r.clear_below),
    open_for_s: String(r.open_for_s),
    close_for_s: String(r.close_for_s),
    notify: r.notify,
    enabled: r.enabled,
});

/** Chỉ các trường đã đổi; null nếu có ô số để trống hoặc không phải số. */
export function ruleChanges(rule: AdminRule, draft: RuleDraft): Record<string, number | boolean> | null {
    const out: Record<string, number | boolean> = {};
    for (const key of NUMBER_FIELDS) {
        const value = Number(draft[key]);
        if (draft[key].trim() === '' || !Number.isFinite(value)) return null; // Number('') là 0, phải chặn
        if (value !== rule[key]) out[key] = value;
    }
    for (const key of ['notify', 'enabled'] as const) if (draft[key] !== rule[key]) out[key] = draft[key];
    return out;
}

// API và nhật ký dùng tên cột; người dùng cần đọc được theo tên trên bảng
const FIELD_NAME: Record<string, string> = {
    open_at: 'ngưỡng mở',
    clear_below: 'ngưỡng đóng',
    open_for_s: 'thời gian chờ mở',
    close_for_s: 'thời gian chờ đóng',
    notify: 'Telegram',
    enabled: 'bật',
};
const humanize = (text: string) => text.replace(/\b(open_at|clear_below|open_for_s|close_for_s|notify|enabled)\b/g, (k) => FIELD_NAME[k]);

/** Câu báo lỗi từ phản hồi của API (`detail` là chuỗi tiếng Việt, hoặc mảng lỗi của pydantic). */
export function errorText(status: number, detail: unknown): string {
    if (detail === 'csrf') return 'Phiên đăng nhập đã thay đổi. Hãy thử lại.';
    if (status === 403) return 'Bạn không có quyền làm việc này.';
    if (typeof detail === 'string') return humanize(detail);
    if (Array.isArray(detail)) return `Dữ liệu không hợp lệ: ${detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join('; ')}`;
    return `Lỗi máy chủ (HTTP ${status}).`;
}

const ACTION_LABEL: Record<string, string> = {
    'user.create': 'Tạo người dùng',
    'user.update': 'Sửa người dùng',
    'user.delete': 'Xóa người dùng',
    'user.upsert': 'Tạo hoặc sửa bằng dòng lệnh',
    'rule.update': 'Sửa luật cảnh báo',
    'chat.ask': 'Hỏi chatbot',
};
export const actionLabel = (action: string) => ACTION_LABEL[action] ?? action;

export function describeAudit({ action, detail }: Pick<AuditEntry, 'action' | 'detail'>): string {
    if (action === 'chat.ask') {
        return [detail.q && `“${detail.q}”`, detail.status && detail.status !== 'ok' && `lỗi: ${detail.status}`].filter(Boolean).join(' · ');
    }
    if (action === 'rule.update') {
        return Object.keys(detail.after ?? {})
            .map((k) => `${humanize(k)}: ${detail.before?.[k]} → ${detail.after[k]}`)
            .join(', ');
    }
    return [detail.role && `vai trò ${detail.role}`, detail.password_changed && 'đổi mật khẩu'].filter(Boolean).join(', ');
}
