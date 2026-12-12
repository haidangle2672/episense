---
title: "Dữ liệu đi qua Internet: cách EpiSense giữ cho số đo đáng tin"
description: "Số liệu giám sát chỉ có giá trị khi không bị đọc lén hay làm giả. EpiSense mã hóa đường truyền, cấp mỗi thiết bị một danh tính riêng và yêu cầu xác nhận cho mọi lệnh điều khiển."
date: 2026-11-26T20:30:00+07:00
---

Trong giám sát dịch tễ, một con số sai còn nguy hiểm hơn việc không có con số nào: số đo bị sửa có thể gây báo động giả, hoặc che đi một đợt tăng thật. Khi EpiSense chuyển từ mạng nội bộ lên một máy chủ trên Internet, việc bảo vệ đường đi của dữ liệu trở thành yêu cầu bắt buộc chứ không còn là tùy chọn.

![Số đo đi từ thiết bị qua kênh mã hóa tới máy chủ rồi vào cơ sở dữ liệu](/news/kenh-ma-hoa.svg)

*Hình: đường đi của một số đo, từ thiết bị tới cơ sở dữ liệu.*

## Ba lớp bảo vệ

- **Mã hóa và kiểm tra máy chủ.** Thiết bị gửi dữ liệu qua kênh mã hóa TLS, và chỉ tin chứng chỉ do chính dự án cấp. Nếu máy chủ phía bên kia không đúng như đã định, thiết bị không gửi gì cả.
- **Mỗi thiết bị một tài khoản, một vùng được ghi.** Thiết bị chỉ được ghi vào kênh mang đúng tên của nó. Nếu một thiết bị bị lộ mật khẩu, kẻ xấu cũng không giả được số đo của thiết bị khác.
- **Lệnh điều khiển có xác nhận.** Mỗi lệnh mang mã định danh và thời hạn. Thiết bị phải gửi lại xác nhận; không có xác nhận thì lệnh được thử lại, hết lượt thì ghi nhận thất bại. Giao thức này được giữ nguyên dù các nút cảm biến hiện tại chưa có bộ phận chấp hành.

## Với robot tuần tra

Robot có hai nguồn dữ liệu độc lập: cảm biến không khí trên robot và máy tính điều khiển robot (gửi vị trí). Mỗi nguồn dùng một tài khoản riêng. Tài khoản gửi vị trí chỉ được ghi vị trí, không được ghi số đo cảm biến, nên dù một bên bị xâm phạm thì cũng không thể làm giả toàn bộ lượt tuần tra.

## Vì sao điều này quan trọng

Số liệu môi trường theo thời gian là nền của mọi phân tích phía sau: cảnh báo, biểu đồ, và cả những câu hỏi nghiên cứu. Giữ cho số liệu nguyên vẹn ngay từ lúc rời thiết bị là cách rẻ nhất để những kết luận phía sau đáng tin.
