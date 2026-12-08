// Chạy: docker run --rm -v "${PWD}/web:/app" -w /app node:26.13.1-slim node --test test_admin.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { describeAudit, errorText, ruleChanges, toDraft } from './src/lib/admin.ts';

const rule = { id: 1, open_at: 1000, clear_below: 900, open_for_s: 120, close_for_s: 300, notify: true, enabled: true };

test('chỉ gửi trường đã đổi', () => {
    assert.deepEqual(ruleChanges(rule, toDraft(rule)), {});
    assert.deepEqual(ruleChanges(rule, { ...toDraft(rule), open_at: '1100', notify: false }), { open_at: 1100, notify: false });
    assert.deepEqual(ruleChanges(rule, { ...toDraft(rule), open_at: '1000.0' }), {});
});

test('ô trống hoặc không phải số thì không gửi', () => {
    for (const bad of ['', '  ', 'abc', 'Infinity']) assert.equal(ruleChanges(rule, { ...toDraft(rule), clear_below: bad }), null, bad);
});

test('câu báo lỗi', () => {
    assert.equal(errorText(409, 'tên đăng nhập đã tồn tại'), 'tên đăng nhập đã tồn tại');
    assert.equal(errorText(403, 'forbidden'), 'Bạn không có quyền làm việc này.');
    assert.match(errorText(403, 'csrf'), /thử lại/);
    assert.equal(errorText(422, 'clear_below không được lớn hơn open_at'), 'ngưỡng đóng không được lớn hơn ngưỡng mở');
    assert.equal(errorText(422, [{ loc: ['body', 'password'], msg: 'too short' }]), 'Dữ liệu không hợp lệ: password: too short');
    assert.equal(errorText(500, undefined), 'Lỗi máy chủ (HTTP 500).');
});

test('mô tả dòng nhật ký', () => {
    assert.equal(describeAudit({ action: 'rule.update', detail: { before: { open_at: 1000 }, after: { open_at: 1100 } } }), 'ngưỡng mở: 1000 → 1100');
    assert.equal(describeAudit({ action: 'user.update', detail: { role: 'viewer', password_changed: true } }), 'vai trò viewer, đổi mật khẩu');
    assert.equal(describeAudit({ action: 'user.delete', detail: { role: 'admin' } }), 'vai trò admin');
});
