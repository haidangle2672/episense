---
title: "Bẫy thông minh và AI: giám sát muỗi tự động đang đến đâu?"
description: "Camera, mạng nơ-ron và IoT đang giúp nhận diện và đếm muỗi gần như tự động. Kết quả thử nghiệm đầy hứa hẹn, nhưng từ phòng thí nghiệm ra hiện trường vẫn còn một khoảng cách."
date: 2026-12-12T11:00:00+07:00
---

Nhận diện muỗi ngoài đời vốn là việc của chuyên gia côn trùng học: phải bắt mẫu, soi dưới kính, phân loại và đếm. Việc này chính xác nhưng chậm và khó mở rộng. Vài năm gần đây, nhiều nhóm nghiên cứu thử một hướng khác: gắn camera vào bẫy, để một mô hình học máy nhận ra loài muỗi ngay tại chỗ, rồi chỉ gửi kết quả về máy chủ.

![Bẫy thông minh: ảnh được AI nhận diện ngay tại thiết bị, chỉ kết quả được gửi về máy chủ](/news/ai-iot-bay-muoi.svg)

*Hình: quy trình điển hình của một bẫy muỗi thông minh.*

## Hai nghiên cứu tiêu biểu

- **Bẫy IoT dùng mạng nơ-ron.** Nhóm của Liu và cộng sự (2023, *Frontiers in Bioengineering and Biotechnology*) chế tạo một bẫy có camera và mạng nơ-ron xử lý ảnh theo thời gian thực. Mô hình đạt khoảng 91,6% độ chính xác trên ảnh kiểm tra. Khi thử với muỗi sống, bẫy nhận ra muỗi vằn *Aedes aegypti* đúng 92% nhưng chỉ bắt được khoảng 44% số muỗi; trong căn phòng khách mô phỏng, hai con số là 90% và 49%.
- **Bẫy dùng mô hình phát hiện đối tượng.** Oliveira và Mafra (2024, *Sensors*) xây dựng bẫy thông minh dùng mô hình phát hiện đối tượng; trong phòng thí nghiệm, bẫy phát hiện muỗi vằn với độ chính xác 97%, đồng thời phân biệt được ong (100%) và bướm (90,1%). Các thử nghiệm ngoài thực địa xác nhận cách làm khả thi và chỉ ra những chỗ cần cải thiện.

## Điều gì còn thiếu

Hai kết quả trên cho thấy một mẫu hình chung: **nhận diện thì giỏi, nhưng bắt được muỗi mới là chỗ khó.** Một bẫy nhận ra muỗi đúng 90% nhưng chỉ bắt được chưa đến một nửa số muỗi bay qua thì vẫn bỏ sót nhiều. Ngoài ra, phần lớn kết quả công bố đến từ phòng thí nghiệm hoặc môi trường mô phỏng với quy mô nhỏ; ngoài hiện trường có ánh sáng, bụi, nhiều loại côn trùng khác và thời tiết thay đổi.

Một tổng quan so sánh gần đây về các công nghệ nhận diện muỗi kết luận rằng không có phương pháp nào tối ưu cho toàn bộ vòng đời của muỗi, và khuyến nghị quy trình nhiều tầng: thu thập rẻ tiền cùng sàng lọc tự động, kết hợp xác nhận bằng phân tích trong phòng thí nghiệm.

## Vị trí của EpiSense

EpiSense đi từ phía môi trường: trạm cảm biến cố định và robot tuần tra mang cảm biến, gửi số đo và vị trí về cùng một nơi để xem theo thời gian và không gian. Nhận diện muỗi bằng AI chạy tại chỗ là hướng nghiên cứu tiếp theo, chưa hoạt động trong hệ thống hiện tại. Các kết quả ở trên là lý do chúng tôi coi đó là hướng đáng thử, nhưng cũng là lời nhắc phải đánh giá ngoài hiện trường chứ không chỉ trên ảnh.

## Nguồn tham khảo

- Liu và cộng sự (2023), [An IoT-based smart mosquito trap system embedded with real-time mosquito image processing by neural networks for mosquito surveillance](https://pmc.ncbi.nlm.nih.gov/articles/PMC9895108/), Frontiers in Bioengineering and Biotechnology.
- Oliveira và Mafra (2024), [Implementation of an Intelligent Trap for Effective Monitoring and Control of the Aedes aegypti Mosquito](https://pmc.ncbi.nlm.nih.gov/articles/PMC11548326/), Sensors.
- Raza, Pora và Iba, [Applied Surveillance Technologies for Mosquito Identification Across the Life Cycle: A Comparative Review](https://ph02.tci-thaijo.org/index.php/ijast/article/view/264942).

Bài viết là tổng hợp và diễn đạt lại từ các nguồn trên.
