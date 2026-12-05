---
paths:
  - "web/**"
---

# Quy tắc web (Astro + React islands)

- Đọc `web/AGENTS.md` và tài liệu Astro chính thức trước khi làm routing, content collections, framework components.
- Trang công khai là tĩnh; dashboard là React island gọi `/api/*` (cookie-session, deny-by-default) và SSE `/api/v1/stream`.
- Không cài Node trên Windows: chạy dev bằng Docker (`docker run --rm -it -v "${PWD}/web:/app" -w /app -p 4321:4321 node:lts-slim npm run dev -- --host`), build bằng `tools/build-web.sh`.
- Văn bản thân bài trang công khai căn đều (justify). Thời gian bài viết dạng "Thứ hai, 30/11/2026, 09:46 (GMT+7)".
- Phong cách: chủ đề dịch tễ + hiện đại, animation mượt; giữ CSP trong Caddyfile (không thêm script/CDN ngoài khi chưa cập nhật CSP).
- Tab quản lý người dùng chỉ hiện với admin, và API phải kiểm tra role ở server (ẩn UI chưa đủ).
