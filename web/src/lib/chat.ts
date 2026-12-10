// Logic thuần của khung chat nổi (ChatWidget): node test được (web/test_chat.mjs).
export type ToolStep = { name: string; input: Record<string, unknown> | null; ok: boolean };
export type Turn = { role: 'user' | 'assistant'; content: string; tools?: ToolStep[] };
export type ChatReply = { answer: string; tools: ToolStep[]; remaining: number };

// Khớp giới hạn của api/app/chat_loop.py: tối đa 8 tin, câu hỏi ≤ 1000 và câu trả lời ≤ 3000 ký tự
export const MAX_QUESTION = 1000;
const MAX_SENT_TURNS = 7; // lẻ để lát cắt luôn bắt đầu và kết thúc bằng user
const MAX_ANSWER_SENT = 3000;

/** Phần lịch sử gửi lên server: chỉ chữ, lát cắt gần nhất, bắt đầu bằng user. */
export function toRequest(turns: Turn[]): { role: Turn['role']; content: string }[] {
    let part = turns.slice(-MAX_SENT_TURNS);
    if (part[0]?.role === 'assistant') part = part.slice(1);
    return part.map((t) => ({ role: t.role, content: t.content.slice(0, t.role === 'user' ? MAX_QUESTION : MAX_ANSWER_SENT) }));
}

const TOOL_LABEL: Record<string, string> = {
    get_overview: 'Tình trạng hiện tại',
    get_history: 'Lịch sử',
    list_alerts: 'Cảnh báo',
    get_thresholds: 'Ngưỡng',
    list_patrols: 'Lượt tuần tra',
};

/** Một bước tra dữ liệu, viết cho người đọc: để họ thấy câu trả lời lấy từ đâu. */
export function describeTool({ name, input, ok }: ToolStep): string {
    const device = typeof input?.device_id === 'string' ? ` ${input.device_id}` : '';
    const hours = typeof input?.hours === 'number' ? `, ${input.hours} giờ` : '';
    return `${TOOL_LABEL[name] ?? name}${device}${hours}${ok ? '' : ' (lỗi)'}`;
}
