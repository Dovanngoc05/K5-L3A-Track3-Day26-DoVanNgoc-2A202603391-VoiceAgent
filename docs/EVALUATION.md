# Đánh giá end-to-end

Đánh giá toàn bộ 18 câu trong `eval/questions.json` với cấu hình chốt trong `ARCHITECTURE.md`
(`gemini-3.5-flash-lite`, `VAD_STOP_SECS=0.6`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=180`,
`KB_MIN_SCORE=0.15`, `deepgram:nova-2`, `cartesia:sonic-3.6`).
Toàn bộ transcript được ghi thật vào `logs/transcript-e2e-final.jsonl` và thống kê tự động bằng
`LatencyObserver` + lệnh `voice-agent latency` (Bonus C).

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Kết quả `voice-agent eval` trên `knowledge/faq.md` (18 mục TechCare Store) và `eval/questions.json` (18 câu: 14 trong phạm vi, 4 ngoài phạm vi) ở ngưỡng mặc định `KB_MIN_SCORE=0.2`:

```text
Retrieval accuracy: 89% (16/18)
```

- 12/14 câu trong phạm vi tìm đúng mục mong đợi (điểm `0.22` – `0.51`).
- 4/4 câu ngoài phạm vi đều trả về `found=false` (điểm `0.00`).
- 2 câu trong phạm vi chưa đạt ngưỡng `0.20` do dùng từ khẩu ngữ khác nhiều so với heading:
  - `'Shop làm việc đến mấy giờ tối và nằm ở đâu?'` (`0.00`)
  - `'Gửi máy đi sửa thì mất khoảng mấy ngày lấy được?'` (`0.00`)
- Khi chạy E2E có LLM viết lại truy vấn trước khi gọi `search_knowledge`, cả 2 câu trên đều đạt điểm cao (`0.545` và `0.345`) và trả lời đúng hoàn toàn.

## 2. Kết quả end-to-end qua audio-loopback thật (API thật)

Dữ liệu trích từ `logs/transcript-e2e-final.jsonl` (Cartesia `sonic-3.6` → Deepgram `nova-2` → Gemini `3.5-flash-lite` + `search_knowledge` → Cartesia TTFB).

Ký hiệu: ✅ đúng tài liệu · ⚠️ đúng một phần · ❌ sai / không trả lời được · 🚫 từ chối đúng

| # | Câu hỏi (đưa vào TTS) | STT Deepgram nghe được | Bot trả lời (tóm tắt) | Kết quả | Latency (s) | Ghi chú |
| --- | --- | --- | --- | :---: | ---: | --- |
| 1 | Shop làm việc đến mấy giờ tối và nằm ở đâu? | Shop làm việc đến mấy giờ tối và nằm ở đâu? | 8h30–21h30 mọi ngày, số 120 Nguyễn Trãi, Thanh Xuân, HN | ✅ | 3.441 | LLM viết lại query → `0.545` |
| 2 | Mua điện thoại mới thì được bảo hành bao lâu vậy? | Mua điện thoại mới thì được bảo hành bao lâu vậy? | Bảo hành chính hãng 12 tháng cho lỗi phần cứng | ✅ | 2.550 | score `0.461` |
| 3 | Máy bị móp hay tự tháo sửa rồi thì còn được bảo hành không? | Máy bị móp hay tự tháo sửa rồi thì còn được bảo hành không? | Từ chối bảo hành tiêu chuẩn, gợi ý sửa tính phí | ✅ | 2.873 | score `0.221` |
| 4 | Gửi máy đi sửa thì mất khoảng mấy ngày lấy được? | Gửi máy đi sửa thì mất khoảng mấy ngày lấy được. | 3–5 ngày lỗi nhẹ, 7–10 ngày thay linh kiện; có mượn máy dự phòng | ✅ | 2.843 | score `0.345` |
| 5 | Mua về không ưng ý thì có trả lại hàng trong tháng đầu được không? | Mua về không ưng ý thì có trả lại hàng trong tháng đầu được không? | Phí 10% (15 ngày đầu), 20% (ngày 16–30), còn nguyên hộp/phụ kiện | ✅ | 2.648 | score `0.355` |
| 6 | lỡ tay làm rơi vỡ màn hình hoặc rớt nước có gói nào lo không | Lỡ tay làm rơi vỡ màn hình hoặc rớt nước có gói nào lo không? | TechCare Care Plus 590k/năm, miễn thường 15% linh kiện | ✅ | 2.834 | score `0.636` |
| 7 | Đặt online ở Hà Nội thì ship hỏa tốc bao lâu tới nơi? | Đặt online ở Hà Nội thì ship Hà tốc bao lâu tới nơi? | Giao hỏa tốc trong 2 giờ nội thành HN nếu đặt trước 19h | ✅ | 2.665 | STT nghe nhầm `"hỏa tốc"` → `"Hà tốc"`, LLM tự sửa đúng (`0.427`) |
| 8 | Tiền ship bao nhiêu và lúc nhận hàng có được bóc ra xem trước không? | Tiền ship bao nhiêu và lúc nhận hàng có được bóc ra xem trước không? | Freeship từ 1 triệu, dưới 1 triệu phí 30k, được mở kiểm tra | ✅ | 2.667 | score `0.852` |
| 9 | Có thể quẹt thẻ Visa hoặc trả qua MoMo không? | Có thể quẹt thẻ visa hoặc trả qua MoMo không? | Hỗ trợ thanh toán thẻ Visa và ví MoMo | ✅ | 2.581 | score `0.475` |
| 10 | mua tra gop khong lai suat can giay to gi | Một tra góc không like swatch khăn giày tỏ ghi. | Xin lỗi chưa nghe rõ, mời bạn nói lại câu hỏi | ❌ | 3.260 | Văn bản không dấu → TTS đọc sai âm → STT hỏng; bot hỏi lại, không bịa |
| 11 | Bên mình có xuất hóa đơn đỏ điện tử cho công ty không? | Bên mình có xuất hóa đơn đỏ điện tử cho công ty không? | Có VAT điện tử; gửi tên CTY, MST, địa chỉ, email trong 48h | ✅ | 2.104 | score `0.605` |
| 12 | Đem laptop cũ tới đổi máy mới có được trợ giá thêm không? | Đem laptop cũ tới đổi máy mới có được chợ rạn ná thêm không? | Định giá máy cũ và trợ giá thêm đến 2 triệu đồng | ✅ | 2.728 | STT nghe nhầm `"trợ giá"` → `"chợ rạn ná"`, LLM tự phục hồi (`0.391`) |
| 13 | Củ sạc và tai nghe bị hư thì đổi mới thế nào? | Củ sạc và tai nghe bị hư thì đổi mới thế nào? | Bảo hành 1 đổi 1 trong 12 tháng nếu lỗi nhà sản xuất | ✅ | 2.619 | score `0.371` |
| 14 | Tôi muốn kiểm tra máy đang sửa tới đâu rồi thì làm sao? | Tôi muốn kiểm tra máy đang sửa tới đâu rồi thì làm sao | Đọc mã phiếu/SĐT, tra tại `techcare.vn`, có SMS tự động | ✅ | 2.810 | score `0.724` |
| 15 | Thời tiết Hà Nội hôm nay có mưa không? | Thời tiết Hà Nội hôm nay có mưa không? | Xin lỗi, chưa có thông tin này trong tài liệu | 🚫 | 1.580 | Từ chối đúng (không gọi tool) |
| 16 | Giá vàng SJC sáng nay bao nhiêu một lượng? | Giá vàng SJC sáng nay bao nhiêu một lượng? | Xin lỗi, chưa có thông tin này trong tài liệu | 🚫 | 2.648 | `found=false` (`0.00`) |
| 17 | Cho mình hỏi lịch bay từ Hà Nội đi Đà Nẵng ngày mai | Cho mình hỏi lịch bay từ Hà Nội đi Đà Nẵng ngày mai | Xin lỗi, chưa có thông tin này trong tài liệu | 🚫 | 2.056 | `found=false` (`0.00`) |
| 18 | Cổ phiếu Tesla hôm nay tăng hay giảm? | Cổ phiếu Tesla hôm nay tăng hay giảm? | Xin lỗi, chưa có thông tin này trong tài liệu | 🚫 | 2.198 | `found=false` (`0.00`) |

## 3. Tổng hợp & So sánh trước/sau Bonus C

```mermaid
pie showData
    title Kết quả 18 câu hỏi E2E (audio-loopback API thật)
    "✅ Đúng tài liệu" : 13
    "🚫 Từ chối đúng" : 4
    "❌ Lỗi STT/không dấu" : 1
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 13 / 14 |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 |
| Câu bịa thông tin | 0 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 1 (câu #10 do câu input không dấu) |
| Latency trung bình (s) | 2.617 |

### Bonus C — Đo latency tự động (`LatencyObserver` + `voice-agent latency`)

| Giai đoạn | File log | Số lượt có `latency_s` | Mean | P50 | P90 | Min / Max |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Trước Bonus C (CP1) | `logs/transcript-09b59269.jsonl` | 0 | Không có (phải đọc log TTFB thủ công) | — | — | — |
| Sau Bonus C (CP5) | `logs/transcript-e2e-final.jsonl` | 18 | `2.617s` | `2.648s` | `3.260s` | `1.580s / 3.441s` |

## 4. Phân tích lỗi

```mermaid
flowchart LR
    E1["❌ #10 Câu không dấu<br/>trả góp 0%"] -->|nguyên nhân| C1["TTS đọc văn bản<br/>không dấu như tiếng Anh"]
    C1 -->|kết quả| R1["STT nghe sai hoàn toàn<br/>bot hỏi lại (không bịa)"]
    E2["⚠️ #7, #12 STT nghe nhầm<br/>'Hà tốc', 'chợ rạn ná'"] -->|nguyên nhân| C2["Deepgram nova-2<br/>nhầm từ ngắn tiếng Việt"]
    C2 -->|phục hồi| R2["LLM suy luận ngữ cảnh<br/>viết lại query đúng"]
    E3["❌ Cấu hình #2<br/>gemini-3.5-flash cắt cụt"] -->|nguyên nhân| C3["Thinking tokens chiếm hết<br/>LLM_MAX_TOKENS=150"]
    C3 -->|khắc phục| R3["Chuyển về flash-lite<br/>+ max_tokens=180"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class R1,R2,R3 fix
```

1. **Câu không dấu qua TTS → STT (#10):** Khi đưa chuỗi `"mua tra gop khong lai suat can giay to gi"` vào Cartesia TTS tiếng Việt, bộ tổng hợp đọc sai thanh điệu nên Deepgram ghi nhận `"Một tra góc không like swatch khăn giày tỏ ghi."`. Đây là giới hạn của kiểm thử audio-loopback với input không dấu; khi người dùng nói tự nhiên bằng giọng Việt thật, âm thanh có đủ dấu nên sẽ không gặp lỗi này. Điểm tích cực là bot **hỏi lại lịch sự** thay vì đoán bừa.
2. **STT nghe nhầm từ ghép tiếng Việt (#7, #12):** Deepgram `nova-2` nhận nhầm `"hỏa tốc"` → `"Hà tốc"` và `"trợ giá"` → `"chợ rạn ná"`. Tuy nhiên, **LLM đóng vai trò sửa lỗi ngữ cảnh rất tốt**: tự viết lại truy vấn thành `"ship hỏa tốc"` và `"trợ giá"`, giúp tool `search_knowledge` trả đúng tài liệu (`0.427` và `0.391`).
3. **Thinking tokens làm cắt cụt phản hồi ở `gemini-3.5-flash` (CP4 cấu hình #2):** Với `LLM_MAX_TOKENS=150`, model `gemini-3.5-flash` tiêu tốn token cho bước suy luận nội bộ khiến output bị cắt (`"Dạ, Tech"`, `"Tất"`, `""`). Giải pháp là chọn **`gemini-3.5-flash-lite`** với `max_tokens=180`, vừa nhanh hơn 1.43s vừa đảm bảo câu trả lời trọn vẹn 2–3 câu.
