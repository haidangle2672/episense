---
title: Thiết bị gửi dữ liệu lên máy chủ qua kênh mã hóa
description: EpiSense chuyển từ chạy trong mạng nội bộ sang máy chủ trên Internet. Mọi số đo được mã hóa, và mỗi thiết bị chỉ có quyền ghi vào chính nó.
date: 2026-11-26T20:30:00+07:00
---

Trước đây toàn bộ hệ thống chạy trong mạng nội bộ. Từ nay thiết bị gửi số đo thẳng lên một máy chủ trên Internet, nên việc bảo vệ đường truyền là bắt buộc.

## Những gì đã làm

- **Mã hóa đường truyền.** Thiết bị kiểm tra danh tính máy chủ bằng chứng chỉ trước khi gửi bất cứ điều gì.
- **Mỗi thiết bị một tài khoản.** Thiết bị chỉ được ghi vào kênh mang đúng tên của nó. Nếu một thiết bị bị lộ mật khẩu, kẻ xấu cũng không giả được số đo của thiết bị khác.
- **Lệnh điều khiển có xác nhận.** Khi hệ thống ra lệnh bật quạt, thiết bị phải gửi lại xác nhận. Không có xác nhận thì lệnh được thử lại, hết lượt thì ghi nhận thất bại.

Các bước kỹ thuật chi tiết sẽ được ghi lại dần trong mục tin tức này.