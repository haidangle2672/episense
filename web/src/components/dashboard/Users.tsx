// Tab Người dùng (chỉ admin): tạo, đổi vai trò, đặt lại mật khẩu, xóa; nhật ký thao tác bên dưới.
import { useEffect, useState, type FormEvent } from 'react';
import { actionLabel, describeAudit, ROLE_LABEL, type AdminUser, type AuditEntry } from '../../lib/admin';
import type { Role } from '../../lib/auth';
import { fetchAudit, fetchUsers, send } from '../../lib/data';
import { formatDateTime } from '../../lib/format';
import { useAdmin } from './useAdmin';

const ROLES = Object.keys(ROLE_LABEL) as Role[];
const userPath = (name: string) => `/api/v1/admin/users/${encodeURIComponent(name)}`;

export default function Users({ me }: { me: string }) {
    const { data: users, loadFailed, seq, busy, message, run } = useAdmin(fetchUsers);
    const [resetting, setResetting] = useState<string | null>(null);

    function changeRole(u: AdminUser, role: Role) {
        if (!window.confirm(`Đổi vai trò của "${u.username}" thành ${ROLE_LABEL[role]}? Người này sẽ phải đăng nhập lại.`)) return;
        void run(() => send('PATCH', userPath(u.username), { role }), `Đã đổi vai trò của ${u.username}.`);
    }

    function remove(u: AdminUser) {
        if (!window.confirm(`Xóa người dùng "${u.username}"? Không hoàn tác được.`)) return;
        void run(() => send('DELETE', userPath(u.username)), `Đã xóa ${u.username}.`);
    }

    async function create(e: FormEvent<HTMLFormElement>) {
        e.preventDefault();
        const form = e.currentTarget;
        const body = Object.fromEntries(new FormData(form)) as { username: string; password: string; role: string };
        if (await run(() => send('POST', '/api/v1/admin/users', body), `Đã tạo ${body.username}.`)) form.reset();
    }

    async function reset(e: FormEvent<HTMLFormElement>, name: string) {
        e.preventDefault();
        const password = new FormData(e.currentTarget).get('password') as string;
        if (await run(() => send('PATCH', userPath(name), { password }), `Đã đặt mật khẩu mới cho ${name}.`)) setResetting(null);
    }

    if (!users) return loadFailed ? <p role="alert">Không tải được danh sách người dùng.</p> : <p>Đang tải dữ liệu…</p>;

    return (
        <div className="admin">
            {message && <p className="admin-message" role={message.ok ? 'status' : 'alert'}>{message.text}</p>}
            {loadFailed && <p role="alert">Không tải lại được danh sách, có thể đã cũ.</p>}

            <section className="log">
                <h2>Người dùng</h2>
                <table className="episodes">
                    <thead>
                        <tr>
                            <th scope="col">Tên đăng nhập</th>
                            <th scope="col">Vai trò</th>
                            <th scope="col">Tạo lúc</th>
                            <th scope="col">Thao tác</th>
                        </tr>
                    </thead>
                    <tbody>
                        {users.map((u) => {
                            const self = u.username === me;
                            return (
                                <tr key={u.username}>
                                    <td>{u.username}{self && ' (bạn)'}</td>
                                    <td>
                                        <select
                                            value={u.role} disabled={busy || self} aria-label={`Vai trò của ${u.username}`}
                                            onChange={(e) => changeRole(u, e.target.value as Role)}
                                        >
                                            {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
                                        </select>
                                    </td>
                                    <td>{formatDateTime(Date.parse(u.created_at))}</td>
                                    <td>
                                        {resetting === u.username ? (
                                            <form className="admin-inline" onSubmit={(e) => void reset(e, u.username)}>
                                                <input
                                                    type="password" name="password" required minLength={12} maxLength={256} autoFocus
                                                    autoComplete="new-password" placeholder="Mật khẩu mới (≥ 12 ký tự)" aria-label={`Mật khẩu mới của ${u.username}`}
                                                />
                                                <button type="submit" disabled={busy}>Lưu</button>
                                                <button type="button" onClick={() => setResetting(null)}>Hủy</button>
                                                {self && <small>Đổi xong bạn phải đăng nhập lại.</small>}
                                            </form>
                                        ) : (
                                            <span className="admin-inline">
                                                <button type="button" disabled={busy} onClick={() => setResetting(u.username)}>Đặt lại mật khẩu</button>
                                                {!self && <button type="button" disabled={busy} onClick={() => remove(u)}>Xóa</button>}
                                            </span>
                                        )}
                                    </td>
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </section>

            <section>
                <h2>Thêm người dùng</h2>
                <form className="admin-form" onSubmit={(e) => void create(e)}>
                    <label>
                        Tên đăng nhập
                        <input name="username" required pattern="[a-z0-9][a-z0-9._\-]{1,31}" autoComplete="off" title="2–32 ký tự: chữ thường, số, dấu . _ -" />
                    </label>
                    <label>
                        Mật khẩu (≥ 12 ký tự)
                        <input type="password" name="password" required minLength={12} maxLength={256} autoComplete="new-password" />
                    </label>
                    <label>
                        Vai trò
                        <select name="role" defaultValue="viewer">
                            {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
                        </select>
                    </label>
                    <button type="submit" disabled={busy}>Tạo</button>
                </form>
            </section>

            <Audit seq={seq} />
        </div>
    );
}

function Audit({ seq }: { seq: number }) {
    const [rows, setRows] = useState<AuditEntry[] | null>(null);
    const [failed, setFailed] = useState(false);

    useEffect(() => {
        fetchAudit()
            .then((r) => {
                setRows(r);
                setFailed(false);
            })
            .catch(() => setFailed(true));
    }, [seq]);

    return (
        <section className="log">
            <h2>Nhật ký thao tác</h2>
            {failed && <p role="alert">Không tải được nhật ký.</p>}
            {rows && rows.length === 0 && <p className="empty">Chưa có thao tác nào.</p>}
            {rows && rows.length > 0 && (
                <table className="episodes">
                    <caption className="sr-only">100 thao tác quản trị gần nhất</caption>
                    <thead>
                        <tr>
                            <th scope="col">Lúc</th>
                            <th scope="col">Ai</th>
                            <th scope="col">Việc</th>
                            <th scope="col">Đối tượng</th>
                            <th scope="col">Chi tiết</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows.map((a) => (
                            <tr key={a.id}>
                                <td>{formatDateTime(Date.parse(a.time))}</td>
                                <td>{a.actor}</td>
                                <td>{actionLabel(a.action)}</td>
                                <td>{a.target}</td>
                                <td>{describeAudit(a)}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}
        </section>
    );
}
