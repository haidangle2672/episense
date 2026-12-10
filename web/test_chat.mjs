// Chạy: docker run --rm -v "${PWD}/web:/app" -w /app node:26.13.1-slim node --test test_chat.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { describeAudit, actionLabel } from './src/lib/admin.ts';
import { describeTool, suggestionsFor, toRequest } from './src/lib/chat.ts';

const u = (content) => ({ role: 'user', content });
const a = (content) => ({ role: 'assistant', content, tools: [{ name: 'get_overview', input: {}, ok: true }] });

test('gửi lên server chỉ có chữ, không có tools', () => {
    assert.deepEqual(toRequest([u('hi'), a('chào'), u('tiếp')]), [u('hi'), { role: 'assistant', content: 'chào' }, u('tiếp')]);
});

test('lịch sử dài bị cắt từ đầu, luôn bắt đầu và kết thúc bằng user, xen kẽ', () => {
    const turns = [];
    for (let i = 0; i < 6; i++) turns.push(u(`q${i}`), a(`a${i}`));
    turns.push(u('q6'));
    const sent = toRequest(turns);
    assert.equal(sent.length, 7);
    assert.deepEqual(sent.map((t) => t.role), ['user', 'assistant', 'user', 'assistant', 'user', 'assistant', 'user']);
    assert.equal(sent[0].content, 'q3');
    assert.equal(sent.at(-1).content, 'q6');
    assert.equal(toRequest([a('lẻ'), u('x')])[0].role, 'user'); // phòng khi lát cắt mở đầu bằng assistant
});

test('cắt theo giới hạn của server', () => {
    const [q, ans] = toRequest([u('x'.repeat(1500)), { role: 'assistant', content: 'y'.repeat(4000) }, u('z')]);
    assert.equal(q.content.length, 1000);
    assert.equal(ans.content.length, 3000);
});

test('mô tả bước tra dữ liệu', () => {
    assert.equal(describeTool({ name: 'get_overview', input: {}, ok: true }), 'Tình trạng hiện tại');
    assert.equal(describeTool({ name: 'get_history', input: { device_id: 'node-01', hours: 24 }, ok: true }), 'Lịch sử node-01, 24 giờ');
    assert.equal(describeTool({ name: 'list_alerts', input: null, ok: false }), 'Cảnh báo (lỗi)');
    assert.equal(describeTool({ name: 'tool_la', input: {}, ok: true }), 'tool_la');
});

test('nhật ký hiện câu hỏi chatbot', () => {
    assert.equal(actionLabel('chat.ask'), 'Hỏi chatbot');
    assert.equal(describeAudit({ action: 'chat.ask', detail: { q: 'Phòng 1 thế nào?', status: 'ok' } }), '“Phòng 1 thế nào?”');
    assert.equal(describeAudit({ action: 'chat.ask', detail: { q: 'x', status: 'llm_error' } }), '“x” · lỗi: llm_error');
});

test('gợi ý theo tab dashboard, nơi khác dùng bộ chung', () => {
    const general = suggestionsFor('/', '');
    assert.equal(general.length, 3);
    assert.deepEqual(suggestionsFor('/dashboard/', '#tong-quan'), general);
    assert.deepEqual(suggestionsFor('/dashboard/', '#nguoi-dung'), general);
    assert.deepEqual(suggestionsFor('/gioi-thieu/', '#robot'), general); // hash chỉ có nghĩa ở dashboard
    for (const tab of ['lich-su', 'canh-bao', 'robot', 'luat']) {
        const list = suggestionsFor('/dashboard/', `#${tab}`);
        assert.equal(list.length, 3, tab);
        assert.notDeepEqual(list, general, tab);
        for (const s of list) assert.ok(s.q.length > 0 && s.q.length <= 1000 && s.title && s.hint, tab);
    }
});
