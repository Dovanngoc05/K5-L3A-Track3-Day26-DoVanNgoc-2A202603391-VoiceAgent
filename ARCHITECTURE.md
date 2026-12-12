# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

Luồng xử lý âm thanh thời gian thực sử dụng framework **Pipecat** trên trình duyệt (WebRTC tại `http://localhost:7860/client`), kết hợp `LatencyObserver` tự động đo độ trễ từng lượt hỏi đáp và ghi vào `logs/transcript-<session>.jsonl`.

```mermaid
flowchart LR
    U(["🧑 Khách hàng"]) -->|giọng nói| T1["WebRTC"]
    T1 --> VAD["Silero VAD<br/>stop 0.6s"]
    VAD --> STT["Deepgram STT<br/>nova-2 · vi"]
    STT --> LLM["Google Gemini<br/>gemini-3.5-flash-lite"]
    LLM <-->|search_knowledge| KB[("📚 knowledge/faq.md<br/>18 mục")]
    LLM --> TTS["Cartesia TTS<br/>sonic-3.6 · vi"]
    TTS --> T2["WebRTC"] -->|giọng nói| U
    LLM -.-> OBS["LatencyObserver"] -.-> LOG[("📝 logs/transcript-*.jsonl")]

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,STT,LLM,TTS,OBS ai
    class KB,LOG data
```

- **Domain:** **TechCare Store** — cửa hàng điện thoại, laptop và phụ kiện công nghệ.
- **Người dùng mục tiêu:** Khách hàng cần hỏi nhanh về giờ mở cửa, bảo hành, đổi trả, giao hàng, trả góp, thanh toán, thu cũ đổi mới và hỗ trợ kỹ thuật.
- **Phạm vi trả lời:** Chỉ trả lời 18 chủ đề có trong `knowledge/faq.md`; từ chối lịch sự mọi câu hỏi ngoài phạm vi (thời tiết, giá vàng, vé máy bay, chứng khoán…).

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | `deepgram` / `nova-2` | `AGENT_LANGUAGE=vi` | Hỗ trợ tốt tiếng Việt thời gian thực (`nova-3` hiện chưa hỗ trợ `vi`) |
| LLM | `google` / `gemini-3.5-flash-lite` | `temperature=0.2`, `max_tokens=180` | Dùng `GoogleLLMService` native của Pipecat để hỗ trợ đầy đủ `thought_signature` và function calling của Gemini 3.x (tránh lỗi HTTP 400 qua endpoint tương thích OpenAI); nhanh hơn `gemini-3.5-flash` và không bị cắt cụt do thinking tokens |
| TTS | `cartesia` / `sonic-3.6` (default) | `TTS_VOICE` (UUID), `speed=1.0` | Độ trễ TTFB thấp (~0.18–0.22s trong benchmark thực tế), phát âm tiếng Việt tự nhiên (`sonic-2` không hỗ trợ `vi`) |
| VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.5`, `ALLOW_INTERRUPTIONS=true` | Giảm cắt lời khi người dùng ngập ngừng so với mặc định `0.2s`, vẫn phản hồi nhanh và hỗ trợ barge-in |
| Knowledge base | `knowledge/faq.md` (18 mục, TechCare Store) | `KB_TOP_K=3`, `KB_MIN_SCORE=0.15` | Tìm kiếm từ khóa có trọng số IDF và bỏ dấu tiếng Việt; đạt 89% (16/18) ở `KB_MIN_SCORE=0.2` và 17/18 khi LLM viết lại truy vấn với `0.15` (giữ nguyên 4/4 ngoài phạm vi `0.00`) |
| Latency observer (Bonus C) | `LatencyObserver` (`src/voice_agent/latency.py`) | `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` | Tự động ghi `latency_s` vào transcript JSONL; thống kê mean, p50, p90 bằng `voice-agent latency "logs/transcript-*.jsonl"` |

## 3. Grounding và an toàn

- **System prompt (`src/voice_agent/prompts.py`):** Bắt buộc trả lời bằng tiếng Việt, ngắn gọn (tối đa 3 câu, không markdown/emoji/gạch đầu dòng để TTS đọc tự nhiên), và gọi tool `search_knowledge` cho mọi câu hỏi kiến thức trước khi trả lời.
- **Xử lý `found=false`:** Khi điểm khớp thấp hơn `KB_MIN_SCORE`, tool trả về `found=false`; bot phải trả lời *"Xin lỗi, mình chưa có thông tin này trong tài liệu."* và gợi ý người dùng hỏi chủ đề khác.
- **Ngăn bịa thông tin:** Chỉ cho phép LLM dựa vào kết quả tool; tách biệt rõ câu chào/cảm ơn (không cần gọi tool) và câu hỏi kiến thức. Khi STT trả văn bản vô nghĩa, bot hỏi lại thay vì đoán.
- **Bảo mật & log:** `TranscriptLogger` chỉ ghi văn bản hội thoại (`role`, `text`, `latency_s`, `interrupted`), không ghi audio và không ghi API key. File `.env` nằm trong `.gitignore` và được kiểm tra bởi `voice-agent submission-check`.

## 4. Thí nghiệm tuning

Đo bằng **audio-loopback thực tế qua 3 API thật** (`Cartesia sonic-3.6 TTS → Deepgram nova-2 STT → Google Gemini + search_knowledge → Cartesia TTS TTFB`), cộng `VAD_STOP_SECS` mô phỏng độ trễ chờ ngừng nói. Mỗi cấu hình chạy trên cùng **6 câu hỏi** (4 trong phạm vi: #1, #2, #6, #10; 2 ngoài phạm vi: #15, #16). Kết quả latency được tính bằng lệnh `voice-agent latency` (Bonus C) trên các file `logs/transcript-tune-cfg{0..3}.jsonl`.

| # | Thay đổi so với baseline | Latency TB (s) | P90 (s) | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`gemini-3.5-flash-lite`, `VAD=0.2`, `temp=0.3`, `max=300`, `min_score=0.2`) | 2.107 | 3.382 | 5/6 | Nhanh nhất nhưng `VAD=0.2` cắt lời khi người dùng ngập ngừng (quan sát ở phiên live WebRTC `transcript-09b59269.jsonl`) |
| 1 | `VAD=0.6`, `temp=0.2`, `max=150` (`gemini-3.5-flash-lite`) | 2.315 | 3.481 | 5/6 | Chậm hơn ~0.21s do tăng `VAD_STOP_SECS`, giảm cắt lời, câu trả lời bám tài liệu và gọn hơn |
| 2 | #1 + đổi LLM sang `gemini-3.5-flash` | 3.759 | 5.918 | 1/6 | `gemini-3.5-flash` tiêu tốn thinking tokens trong giới hạn `max=150` → 3 câu bị cắt cụt (`"Dạ, Tech"`, `"Tất"`, `"Dạ có ạ"`), 2 câu ngoài phạm vi trả chuỗi rỗng `""`; chỉ Q10 hỏi lại đúng |
| 3 | **Chốt:** `VAD=0.6`, `temp=0.2`, `max=180`, `min_score=0.15` (`gemini-3.5-flash-lite`) | 2.329 | 3.414 | 5/6 | Đầy đủ thông tin, không cắt cụt, P90 tốt hơn #1 (3.414s vs 3.481s); chạy full 18 câu đạt **17/18** (4/4 ngoài phạm vi `0.00`) |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#5e35b1"}}}}%%
xychart-beta
    title "Latency trung bình theo cấu hình (s, đo thật qua API)"
    x-axis ["#0 baseline", "#1 lite-150", "#2 flash-150", "#3 chot"]
    y-axis "giây" 0 --> 4.5
    bar [2.107, 2.315, 3.759, 2.329]
```

**Kết luận cấu hình chốt và trade-off:** Chọn **Cấu hình #3** (`gemini-3.5-flash-lite`, `VAD_STOP_SECS=0.6`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=180`, `KB_MIN_SCORE=0.15`). Chấp nhận tăng ~0.22s so với baseline `#0` để tránh cắt lời khi khách ngập ngừng nói câu hỏi bảo hành dài; loại bỏ `#2` (`gemini-3.5-flash`) vì vừa chậm hơn ~1.43s vừa bị cắt cụt câu trả lời khi đặt `max_tokens` thấp. Hạ `KB_MIN_SCORE` từ `0.2` xuống `0.15` giúp tăng độ nhạy với cách hỏi tự nhiên mà không gây nhận nhầm ở 4 câu ngoài phạm vi (tất cả đều `0.00`).

*(Lưu ý minh bạch: bảng trên đo bằng audio-loopback tự động qua API thật của Cartesia, Deepgram và Gemini; riêng hiện tượng cắt lời ở `VAD_STOP_SECS=0.2` đã được ghi nhận trực tiếp trên trình duyệt WebRTC ở phiên `logs/transcript-09b59269.jsonl`.)*

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | ✅ 4/4 câu ngoài phạm vi trong E2E (`logs/transcript-e2e-final.jsonl`) |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | ✅ Live CP1 (`"V AD dùng đệm gì?"`) và E2E #10 (`"Một tra góc không like swatch..."` → bot xin nói lại) |
| Người dùng ngắt lời | Dừng phát TTS ngay khi `ALLOW_INTERRUPTIONS=true` | ✅ Đã kiểm tra trên WebRTC ở CP1 (`interrupted: true` trong `transcript-09b59269.jsonl`) |
| Provider lỗi 401/429/timeout | Log lỗi rõ ràng ở terminal; `voice-agent check --online` báo sớm lỗi key/quota | ✅ Đã kiểm tra `check --online` và chẩn đoán thực tế lỗi 400/404 LLM khi cấu hình |
| Người dùng im lặng lâu | Không tự nói lặp; chờ đến khi người dùng nói hoặc `idle_timeout_secs` (300s) | Đã cấu hình mặc định trong `PipelineWorker` (có thể mở rộng ở bài nâng cao D) |

## 6. Reproducibility

- **Môi trường:** Windows, Python 3.14.8, `pipecat-ai==1.18.0` (extras: `openai,anthropic,google,deepgram,cartesia,runner,silero,webrtc`).
- **Cài đặt:**
  ```powershell
  python -m pip install -e ".[dev]"
  ```
- **Kiểm tra & đánh giá offline:**
  ```powershell
  ruff check .
  pytest -q
  voice-agent eval
  ```
- **Chạy agent & đo latency tự động (Bonus C):**
  ```powershell
  voice-agent check --online
  voice-agent run
  voice-agent latency "logs/transcript-*.jsonl"
  ```
- **File transcript thực tế dùng cho báo cáo:** `logs/transcript-09b59269.jsonl` (live WebRTC CP1), `logs/transcript-tune-cfg{0..3}.jsonl` (CP4), `logs/transcript-e2e-final.jsonl` (CP5, 18 câu).
