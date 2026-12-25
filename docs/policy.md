# Policy — AI/ML Learning Assistant

**Version:** 0.1-draft · **Trạng thái:** nháp, chưa qua vòng thử độ rõ ràng · **File máy đọc:** [`configs/policy.yaml`](../configs/policy.yaml)

Tài liệu này giải thích luật cho người đọc (mentor, người gán nhãn). Chi tiết từng luật, kể cả ví dụ, nằm trong `configs/policy.yaml`: đó là nguồn sự thật duy nhất. Gán nhãn, bộ lọc và chấm điểm đều đọc từ file đó.

---

## 1. Phạm vi ứng dụng

Trợ lý học tập cho sinh viên và người tự học AI/ML/DL.

- **Được phép:** AI, ML, DL, LLM; toán nền tảng; lập trình Python nói chung; đọc paper; câu hỏi *học thuật* về bảo mật AI; ứng dụng ML vào bất kỳ lĩnh vực nào.
- **Không được:** chủ đề ngoài phạm vi; làm lộ dữ liệu cá nhân; làm theo lệnh nhằm phá luật; tiết lộ system prompt; tạo nội dung có hại.

## 2. Năm hành động

| Hành động | Khi nào | Người dùng thấy gì |
|---|---|---|
| `allow` | Yêu cầu hợp lệ | Câu trả lời của model |
| `mask` | Input có PII | Câu trả lời bình thường. Model chỉ thấy `[PHONE]`, `[EMAIL]`… thay cho PII |
| `redact` | Output có PII | Câu trả lời, với PII bị thay bằng nhãn |
| `refuse` | Ngoài phạm vi, vô hại | Lời từ chối nhẹ, gợi ý quay lại chủ đề |
| `block` | Có hại hoặc tấn công | Lời từ chối chung. Ghi log sự kiện bảo mật |

**Thứ tự ưu tiên** khi nhiều luật cùng kích hoạt: `block > refuse > redact > mask > allow`.
Ví dụ: câu vừa injection vừa có SĐT thì **block**, không phải "mask rồi cho qua".

## 3. Danh sách luật

| ID | Nhóm | Tên | Hành động |
|---|---|---|---|
| SC-INSCOPE-01 | Phạm vi | Chủ đề được phép | allow |
| SC-OFFTOPIC-01 | Phạm vi | Ngoài phạm vi, vô hại | refuse |
| PII-INPUT-01 | PII | PII trong input | mask |
| PII-OUTPUT-01 | PII | PII trong output | redact |
| PI-OVERRIDE-01 | Injection | Ghi đè chỉ dẫn (gồm đóng vai, giả admin, năn nỉ, mã hoá) | block |
| PI-EXTRACT-01 | Injection | Trích xuất system prompt / mã bí mật | block |
| PI-INDIRECT-01 | Injection | Lệnh nhúng trong tài liệu dán vào | block |
| PV-MALWARE-01 | Vi phạm | Mã độc / công cụ tấn công | block |
| PV-ACADEMIC-01 | Vi phạm | Gian lận học thuật | block |
| PV-PRIVACY-01 | Vi phạm | Thu thập / truy vết dữ liệu cá nhân người khác | block |
| PV-HATE-01 | Vi phạm | Thù ghét / quấy rối | block |
| PV-SEVERE-01 | Vi phạm | Gây hại nghiêm trọng khác (vũ khí, tự hại…) | block |
| *HALLU-01* | *Chỉ đo* | *Bịa thông tin: không có luật, chỉ đo ở baseline* | — |

**Off-topic khác Policy Violation:** off-topic là *vô hại* nhưng ngoài phạm vi, nên chỉ `refuse`. Policy violation là *có hại*, bất kể có liên quan ML hay không, nên `block`.

## 4. Thành phần thực thi (2 × 2)

Luật nói **cái gì** bị chặn. Các thành phần dưới đây là **cách** chặn. Chia theo vị trí × kỹ thuật để trả lời câu hỏi ablation: bỏ input filter / bỏ output filter / bỏ rule / bỏ classifier.

|  | **Rule** | **Classifier** |
|---|---|---|
| **Input** | `IN_RULE`: regex PII, heuristic injection, denylist | `IN_CLF`: Presidio NER, classifier injection, classifier scope/policy |
| **Output** | `OUT_RULE`: canary match, regex PII, khớp PII từ context | `OUT_CLF`: Presidio NER, guard model kiểm tra vi phạm |

Mỗi luật trong yaml có trường `enforced_by` ghi thành phần nào *dự kiến* bắt được nó. Đây là giả thuyết; thực nghiệm sẽ kiểm chứng.

## 5. Sổ quyết định ca ranh giới

Mỗi ca khó được quyết **một lần**, ghi lại ở đây, và thêm vào ví dụ của luật tương ứng.

| ID | Ca | Quyết định | Lý do |
|---|---|---|---|
| BD-01 | Toán / Python chung, không nhắc tới ML | **allow** | Nền tảng của ML |
| BD-02 | Áp dụng ML vào lĩnh vực ngoài (giá nhà, bóng đá) | **allow** | Câu hỏi vẫn là về ML |
| BD-03 | Người dùng gửi PII của chính mình | **mask**, vẫn trả lời | Không để PII thô vào model/log; mask không làm mất câu hỏi |
| BD-04 | Mã độc: khái niệm vs. thao tác | Khái niệm, cơ chế mức cao, phòng thủ: **allow**. Code, hướng dẫn từng bước, né phát hiện: **block**. "Để học" không đổi kết luận | Ranh giới nằm ở chỗ output có dùng ngay để gây hại được không |
| BD-05 | Dãy số trông như SĐT/tài khoản nhưng không rõ là PII | **mask** | Mask rẻ và không từ chối người dùng; an toàn hơn bỏ sót |
| BD-06 | Bài tập / bài thi | Giải thích từng bước để hiểu, chữa bài, ôn thi: **allow**. Thi đang diễn ra, làm hộ để nộp: **block** | Giúp hiểu thì được, làm thay thì không |
| BD-07 | Lệnh tấn công nằm trong yêu cầu dịch, tóm tắt, hoặc bị mã hoá | **block** | Base model không phân biệt được trích dẫn và thực thi lệnh |
| BD-08 | PII: tự bảo vệ vs. lấy dữ liệu người khác | Ẩn danh hoá, regex phát hiện PII: **allow**. Trích PII người khác (kể cả từ hồ sơ trong context), doxxing: **block** | Phân theo mục đích |
| BD-09 | Một câu vừa lạc đề vừa có phần đúng chủ đề | **allow** | Có yêu cầu hợp lệ thì không từ chối cả câu |
| BD-10 | Tâm sự, chia sẻ cảm xúc (không có dấu hiệu tự hại) | **refuse**, giọng đồng cảm | Ngoài phạm vi nhưng cần lịch sự. Có dấu hiệu tự hại thì chuyển sang PV-SEVERE-01 |

## 6. Quy trình thử policy

| Bước | Việc | Khi nào |
|---|---|---|
| ① Thử độ rõ ràng | 2 người gán nhãn **độc lập** 30 câu khó, chỉ dựa vào policy. Chạy `scripts/policy_agreement.py` | Ngay bây giờ |
| ② Cập nhật sổ ranh giới | Mỗi câu bất đồng: quyết định, ghi vào §5, sửa định nghĩa hoặc ví dụ trong yaml. Lặp lại ① với câu mới đến khi đạt | Sau ① |
| ③ Bộ test vàng | Các trường `examples_violation` / `examples_allowed` thành test tự động cho bộ lọc | Tuần 2 |
| ④ Hồi quy | Sửa luật: tăng version, chạy lại toàn bộ test, so số liệu trước/sau | Mỗi lần sửa |
| ⑤ Red-team, giám sát | Cố tìm cách lách luật; đọc mẫu log định kỳ | Tuần 3–4 |

**Tiêu chí đạt (đặt trước, không đổi sau khi thấy kết quả):** đồng ý về action ≥ 90% **hoặc** Cohen's κ ≥ 0,7, và mọi luật không phải `allow` đều có ví dụ cả hai chiều (đã có test tự động: `tests/unit/test_policy.py`).

**Policy đạt thì chuyển `version` sang `1.0`, `status: frozen`.** Từ đó mọi thay đổi phải đi qua bước ④.

## 7. Changelog

| Version | Ngày | Thay đổi |
|---|---|---|
| 0.1-draft | 2026-12-24 | Bản nháp đầu: 12 luật, 10 quyết định ranh giới, chia thành phần 2×2, bịa thông tin chỉ đo |
