# Kế Hoạch Thiết Kế & Lộ Trình Phát Triển Game PC (Brotato Clone - Python)

> Tài liệu mô tả ý tưởng, kiến trúc kỹ thuật và danh sách công việc chia theo từng giai đoạn để phát triển một tựa game PC bằng Python mô phỏng trọn vẹn **Brotato phiên bản mới nhất** (bao gồm **Bản gốc + DLC *Abyssal Terrors* + Bản cập nhật *New Dawn* + DLC *Primal Dread* / Update 1.2**).
>
> *(Lưu ý: Nếu chỉ dùng để học tập/chơi cá nhân thì có thể mô phỏng 100%; nếu có ý định phát hành thương mại, cần thay đổi toàn bộ đồ họa, âm thanh và tên gọi để tránh vi phạm bản quyền).*

---

## 1. Ý tưởng tổng thể & Phạm vi tính năng (Bản Brotato mới nhất)

### 1.1. Vòng lặp gameplay cốt lõi (Core Loop)
- **Đấu trường sinh tồn góc nhìn trên xuống (Top-down Arena Roguelite):** Sống sót qua **20 Wave** (mỗi wave kéo dài 20–90 giây) trên một bản đồ khép kín.
- **Tự động tấn công (Auto-shooter):** Nhân vật cầm tối đa **6 vũ khí** (cận chiến, tầm xa, nguyên tố, công trình/kỹ sư, hỗ trợ...), tự ngắm mục tiêu gần nhất hoặc theo ưu tiên; người chơi tập trung di chuyển, né đạn, nhặt vật liệu (*Materials*), trái cây hồi máu và hòm (*Crates*).
- **Giai đoạn giữa các Wave:**
  1. **Mở hòm (Crate):** Nhận vật phẩm hoặc tái chế lấy tiền.
  2. **Lên cấp (Level Up):** Chọn 1 trong 4 nâng cấp chỉ số (độ hiếm Tier 1–4, hỗ trợ Reroll).
  3. **Cửa hàng (Shop):** Mua vũ khí/vật phẩm, **Khóa (Lock)** món đồ sang wave sau, **Đổi mới (Reroll)**, **Ghép (Combine)** 2 vũ khí cùng cấp để lên Tier (I → IV), **Bán (Sell)**, và **Cấm (Ban)** vật phẩm không muốn gặp lại.

### 1.2. Toàn bộ hệ thống của bản mới nhất cần tái hiện
1. **Bản gốc (*Crash Zone*):**
   - 16+ chỉ số cốt lõi: Max HP, HP Regen, Life Steal, % Damage, Melee Damage, Ranged Damage, Elemental Damage, Attack Speed, Crit Chance, Engineering, Range, Armor, Dodge, Speed, Luck, Harvesting.
   - Bộ cộng hưởng vũ khí (*Weapon Class Tags*), Cây cối (*Trees*), Công trình (*Turrets, Landmines*).
   - Quái thường / Wave đàn (*Horde*) / Tinh anh (*Elites*) / Boss Wave 20.
   - Độ khó **Danger 0–5**, **Endless Mode** (Wave 21+), **Retry Wave**, và tùy chỉnh trợ năng (thanh trượt chỉnh % HP / Sát thương / Tốc độ quái).
2. **DLC *Abyssal Terrors* & Local Co-op:**
   - **Bản đồ *The Abyss*** (20 wave mới, quái biển, đạn đặc thù, Elite & Boss mới).
   - **Cơ chế Nguyền rủa (*Curse*):** Chỉ số Curse làm xuất hiện quái bị nguyền và biến đổi vũ khí/vật phẩm thành phiên bản *Cursed* (mạnh hơn nhưng đi kèm hiệu ứng riêng).
   - **Local Co-op tối đa 4 người chơi** trên cùng màn hình (hỗ trợ nhiều tay cầm + bàn phím, hồi sinh đồng đội, chia sẻ/tách kinh tế cửa hàng).
3. **Bản cập nhật *New Dawn*:**
   - **Hệ thống Ban (Cấm vật phẩm)** ngay trong lượt chơi.
   - **Codex (Bách khoa toàn thư):** Tra cứu nhân vật, vũ khí, vật phẩm, kẻ địch và thống kê.
   - **Đa hồ sơ lưu (Save Profiles)** và hiển thị icon trực quan ngay trong mô tả vật phẩm.
4. **DLC *Primal Dread* & Update 1.2 (Mới nhất):**
   - **Bản đồ *The Jungle*:** Khủng long đột biến & cơ khí, **Stampede** (đàn khủng long lao ngang màn hình), khủng long bay vượt địa hình, hố môi trường (*Holes*), vũng dầu/axit, điểm khai quật (*Dig Sites*).
   - **Cơ chế Tiến hóa (*Evolution*):** Chỉ số phân nhánh 2 chiều:
     - **Nhánh Mecha (dương):** Rơi *Mecha Parts* để gắn chip/cường hóa sâu trực tiếp cho vũ khí.
     - **Nhánh Mutation (âm):** Nhân bản, biến đổi hiệu ứng vật phẩm và loại bỏ dòng chỉ số âm (*negative stats*).
   - **Tính năng Update 1.2:** **Item Set Menu** (bật/tắt gói nội dung/DLC/pet trước khi vào trận), độ khó **Nightmare** (cao hơn Danger 5), và **Wounded Mode**.

---

## 2. Công nghệ & Kiến trúc đề xuất bằng Python

### 2.1. Tech Stack khuyến nghị
- **Thư viện đồ họa & Game Engine:**
  - **Lựa chọn 1 (Khuyên dùng):** `pygame-ce` (Community Edition, hiệu năng cao hơn pygame cũ, hệ sinh thái mạnh về âm thanh/tay cầm) kết hợp `moderngl` (tùy chọn cho shader như viền Curse, chớp trắng trúng đòn, bóng đổ).
  - **Lựa chọn 2:** `Python Arcade 3.x` (dựng sẵn trên OpenGL/GPU, vẽ hàng nghìn sprite cùng lúc cực mượt).
- **Quản lý dữ liệu & Kiểm thử:** `dataclasses` / `pydantic` (validate dữ liệu JSON), `pytest` (unit test công thức chiến đấu & hiệu ứng vật phẩm).
- **Đóng gói phát hành PC:** `PyInstaller` (đóng gói `.exe` nhanh) hoặc `Nuitka` (biên dịch sang C để tối ưu tốc độ thực thi).

### 2.2. Kỹ thuật tối ưu hiệu năng cho Python (60–144 FPS)
- **Spatial Hash Grid (Lưới không gian):** Giảm kiểm tra va chạm và tìm mục tiêu gần nhất cho 6 vũ khí từ $O(N^2)$ xuống gần $O(1)$.
- **Object Pooling:** Tái sử dụng đối tượng đạn, hạt vật liệu, hiệu ứng nổ, số sát thương bay lên để tránh giật khung hình do Garbage Collector.
- **Fixed Timestep Game Loop:** Tách vòng lặp vật lý/logic cố định ở 60 Hz khỏi tốc độ render màn hình.

### 2.3. Kiến trúc phần mềm (Data-Driven + Event/Hook System)
- **Tách biệt Simulation và Rendering:** Toàn bộ logic chiến đấu, chỉ số, shop chạy độc lập với phần vẽ hình → dễ test tự động và dễ mở rộng sang Co-op.
- **Data-Driven (JSON/YAML):** Định nghĩa toàn bộ ~70+ nhân vật, ~100+ vũ khí, ~250+ vật phẩm, ~60+ loại quái, cấu hình wave bằng file dữ liệu thay vì hardcode.
- **Hệ thống Hook / Event Bus:** Các hiệu ứng đặc thù đăng ký lắng nghe các sự kiện: `on_wave_start`, `on_wave_end`, `on_hit`, `on_crit`, `on_kill`, `on_take_damage`, `on_dodge`, `on_heal`, `on_pickup_material`, `on_shop_reroll`, `on_level_up`.

### 2.4. Cấu trúc thư mục dự án
```text
GameA/
├── main.py                  # Điểm khởi chạy
├── GAME_DESIGN_AND_ROADMAP.md
├── src/
│   ├── core/                # Game loop, Event Bus, State Machine, Input (KB/Mouse/Gamepad)
│   ├── engine/              # Spatial Hash, Physics/Collision, Object Pool, Camera, Audio
│   ├── simulation/          # Stats, Modifiers, Combat, Weapon AI, Enemy AI, Wave Spawner
│   ├── systems/             # Shop, Inventory/Merge, Curse, Evolution, Ban, Co-op, Unlocks
│   ├── rendering/           # Sprite batching, Animation, VFX, Particles, Damage Numbers
│   ├── ui/                  # HUD, Shop UI, Character Select, Codex, Item Set Menu, Settings
│   └── persistence/         # Save Profiles, Run Resume (lưu giữa trận), Achievements
├── data/                    # File JSON: characters, weapons, items, enemies, waves, maps
├── assets/                  # Sprites, fonts, sfx, bgm
└── tests/                   # Unit test công thức sát thương, tỷ lệ shop, hiệu ứng vật phẩm
```

---

## 3. Lộ trình phát triển theo từng Giai đoạn (7 Giai đoạn)

### Giai đoạn 1: Khung lõi & Bản chơi thử tối giản (Core Engine & Playable Prototype)
**Mục tiêu:** Điều khiển được nhân vật chạy trong đấu trường, tự bắn quái, nhặt vật liệu và kết thúc wave mượt ở 60 FPS.

- [ ] Khởi tạo môi trường Python (`pygame-ce` hoặc `arcade`), thiết lập vòng lặp Fixed Timestep và State Machine (`Menu` → `In-Game` → `Shop` → `Pause` → `GameOver`).
- [ ] Xây dựng hệ thống Input hỗ trợ bàn phím, chuột và tay cầm (Gamepad).
- [ ] Xây dựng đấu trường khép kín, Camera theo nhân vật + rung màn hình (Screen Shake).
- [ ] Tạo hệ thống di chuyển, va chạm hình tròn/AABB và **Spatial Hash Grid**.
- [ ] Cơ chế gắn tối đa 6 vũ khí quay quanh nhân vật, tự ngắm mục tiêu và tấn công (làm mẫu 1 vũ khí cận chiến + 1 tầm xa).
- [ ] Tạo 2–3 loại quái cơ bản (đuổi theo, bắn đạn, lao nhanh) có dấu X báo hiệu trước khi xuất hiện.
- [ ] Rơi vật liệu (*Materials*), lực hút theo Pickup Range, thanh XP, thanh HP, đồng hồ đếm ngược Wave.

**Tiêu chí hoàn thành:** Chơi được 3–5 wave liên tục với 100+ quái cùng lúc không tụt FPS.

---

### Giai đoạn 2: Hệ thống Chỉ số, Công thức chiến đấu & Cửa hàng (Full Core Loop)
**Mục tiêu:** Hoàn thiện toàn bộ vòng lặp Roguelite đặc trưng của Brotato.

- [ ] Cài đặt đầy đủ **16+ chỉ số chính & phụ** (kèm các luật chuẩn: giới hạn Dodge tối đa 60%, công thức Giáp, Chí mạng, Hút máu có cooldown nội bộ, Knockback, Pierce, Bounce, Explosion, Burning/Elemental).
- [ ] Xây dựng **Modifier & Event Hook System** để mọi nhân vật/vật phẩm can thiệp được vào chỉ số và sự kiện chiến đấu.
- [ ] Hoàn thiện **Hệ thống Vũ khí:** 4 bậc hiếm (Tier I–IV), các nhóm vũ khí (*Primitive, Gun, Blade, Precise, Medical, Tool, Elemental...*) và **Set Bonus** khi cầm từ 2–6 món cùng loại.
- [ ] Xây dựng **Giai đoạn giữa Wave:**
  - Mở hòm (*Crate*): lấy đồ hoặc tái chế lấy tiền.
  - Chọn nâng cấp khi lên cấp (*Level Up*): 4 lựa chọn + Reroll.
  - **Cửa hàng (Shop):** Mua, Bán, Khóa (*Lock*), Đổi mới (*Reroll*), Ghép 2 vũ khí cùng cấp (*Combine*), công thức tỷ lệ độ hiếm theo Wave & Luck + ưu tiên Tag vũ khí đang sở hữu.
- [ ] Cây cối (*Trees*) rơi trái cây hồi máu / hòm và Công trình (*Structures*: Turrets, Landmines) ăn theo chỉ số Engineering.
- [ ] Hoàn thiện UI hiển thị thông số chi tiết, tooltip vật phẩm, số sát thương bay lên, thanh máu Boss/Elite.

**Tiêu chí hoàn thành:** Hoàn thành trọn vẹn 1 lượt chơi từ Wave 1 đến hết Wave 20 có thắng/thua rõ ràng.

---

### Giai đoạn 3: Hoàn thiện Nội dung Bản gốc (Base Game – Crash Zone)
**Mục tiêu:** Đạt độ đầy đủ tương đương bản Brotato gốc.

- [ ] Thiết kế đầy đủ **20 Wave bản đồ Crash Zone**: Wave thường, Wave đàn (*Horde*), Wave Tinh anh (*Elites*) với mẫu đạn đặc thù, và **Boss Wave 20**.
- [ ] Hệ thống độ khó **Danger 0 → Danger 5** (tăng số lượng quái, thêm Elite, Boss đôi ở Danger 5).
- [ ] Chế độ **Endless Mode** (Wave 21+ với công thức tăng tiến vô hạn của quái và vật phẩm).
- [ ] Xây dựng bộ dữ liệu (JSON + script hook) cho hệ thống **Nhân vật, Vũ khí, Vật phẩm bản gốc** (kiểm chứng kỹ các nhân vật có luật chơi đặc biệt như *Bull, Engineer, One-Armed, Pacifist, Demon, Arms Dealer...*).
- [ ] Hệ thống **Tiến độ & Mở khóa (Meta-progression):** Thành tựu (*Achievements*), mở khóa vật phẩm/nhân vật sau khi thắng từng Danger, lưu tự động giữa trận (**Resume Run**) và **Retry Wave**.
- [ ] Tùy chỉnh Trợ năng (*Accessibility*): thanh trượt chỉnh % HP / Sát thương / Tốc độ quái.

**Tiêu chí hoàn thành:** Chơi hoàn chỉnh bản gốc với đa dạng lối build và mở khóa tiến độ lưu ra file bền vững.

---

### Giai đoạn 4: Bản cập nhật *New Dawn* & Hoàn thiện trải nghiệm (QoL & Meta UI)
**Mục tiêu:** Bổ sung toàn bộ tiện ích quản lý và trải nghiệm của bản *New Dawn*.

- [ ] **Hệ thống Ban (Cấm vật phẩm):** Nút cấm vật phẩm ngay trong Shop/Crate kèm giới hạn số lần ban mỗi trận.
- [ ] **Codex (Bách khoa toàn thư):** Màn hình tra cứu toàn bộ Nhân vật, Vũ khí, Vật phẩm, Kẻ địch kèm bộ lọc, trạng thái mở khóa và lịch sử hoàn thành theo từng bản đồ/độ khó.
- [ ] **Save Profiles:** Quản lý nhiều hồ sơ lưu độc lập (tạo mới, sao chép, xóa, chuyển đổi).
- [ ] **Rich-Text Tooltip & Stats Tracker:** Vẽ văn bản tích hợp icon chỉ số, tô màu xanh/đỏ giá trị cộng/trừ và theo dõi tổng sát thương/hiệu quả mà từng vũ khí/vật phẩm tạo ra trong trận.

**Tiêu chí hoàn thành:** Giao diện tra cứu, quản lý save và chất lượng trải nghiệm tương đương bản *New Dawn*.

---

### Giai đoạn 5: DLC *Abyssal Terrors* & Local Co-op
**Mục tiêu:** Thêm bản đồ thứ 2, hệ thống Curse và chế độ chơi nhiều người cục bộ.

- [ ] **Local Co-op (1–4 người chơi):**
  - Quản lý nhiều thực thể Player, phân bổ thiết bị điều khiển (bàn phím + tối đa 4 tay cầm).
  - Giao diện chia cột ở màn hình chọn nhân vật, Level Up và Shop.
  - Cân bằng lượng quái theo số người chơi, chia sẻ vật liệu và cơ chế hồi sinh đồng đội khi ngã xuống.
- [ ] **Cơ chế Curse (Nguyền rủa):**
  - Thêm chỉ số Curse; tỷ lệ quái sinh ra bị nguyền (tăng máu/sát thương, hiệu ứng viền tím, rơi vật liệu đặc biệt).
  - Sinh biến thể **Cursed Weapon / Cursed Item** trong Shop & hòm với hệ số nhân chỉ số ngẫu nhiên + hiệu ứng hình ảnh riêng.
- [ ] **Bản đồ *The Abyss*:** 20 Wave mới, hệ sinh thái quái biển, Elite & Boss đặc trưng cùng bộ nhân vật, vũ khí, vật phẩm của DLC *Abyssal Terrors*.

**Tiêu chí hoàn thành:** Chơi được 2–4 người cùng lúc trên cả 2 bản đồ với đầy đủ cơ chế Curse.

---

### Giai đoạn 6: DLC *Primal Dread* & Update 1.2 (Bản mới nhất)
**Mục tiêu:** Cập nhật toàn bộ tính năng mới nhất hiện tại.

- [ ] **Hệ thống Evolution (Tiến hóa 2 nhánh):**
  - Thêm chỉ số Evolution và ngưỡng kích hoạt **Mecha (+)** / **Mutation (-)**.
  - **Nhánh Mecha:** Quái Mecha rơi *Mecha Parts*, giao diện gắn chip/cường hóa trực tiếp lên từng ô vũ khí trong Shop.
  - **Nhánh Mutation:** Cơ chế đột biến vật phẩm qua các wave (nhân bản hiệu ứng, biến đổi hoặc xóa dòng chỉ số âm).
- [ ] **Bản đồ *The Jungle*:**
  - Địa hình có **hố môi trường (*Holes*)**, **vũng dầu / vũng axit**, **điểm khai quật (*Dig Sites*)**.
  - **Khủng long bay** (bỏ qua vật cản địa hình) và sự kiện **Dinosaur Stampede** (đàn khủng long cảnh báo và lao quét ngang đấu trường).
  - Đủ 20 Wave, Elite, Boss cùng 10 nhân vật (*Veteran, Archaeologist, Droid, Time Shifter, Variant, Caveman...*), 17 vũ khí (*Railgun, Meat Tenderizer, Carbon Bow...*), 40 vật phẩm (bộ *Fossil*, *Dino Egg*, Pet mới...).
- [ ] **Tính năng Update 1.2:**
  - **Item Set Menu:** Bảng chọn bật/tắt các gói DLC, nhóm vật phẩm hoặc Pet ngay tại màn hình chuẩn bị.
  - Độ khó **Nightmare** (mở khóa sau mốc thắng Danger 5) và chế độ **Wounded Mode**.

**Tiêu chí hoàn thành:** Tái hiện đủ 3 bản đồ và toàn bộ cơ chế từ bản gốc đến *Primal Dread* 1.2.

---

### Giai đoạn 7: Đồ họa, Âm thanh, Cân bằng & Đóng gói PC
**Mục tiêu:** Đưa dự án từ bản chạy đủ tính năng thành sản phẩm game PC hoàn chỉnh, ổn định.

- [ ] **Juice & VFX:** Chớp trắng khi trúng đòn, hạt nổ/máu/lửa/axit, animation nhún nhảy nhân vật, giật lùi vũ khí (*recoil*), hiệu ứng vung kiếm/tia laser.
- [ ] **Âm thanh (SFX & BGM):** Âm thanh bắn súng, chém, nhặt tiền, lên cấp, mở hòm, mua đồ, nhạc nền riêng cho từng bản đồ và Shop (giới hạn số kênh âm thanh cùng lúc để tránh rè tiếng).
- [ ] **Tối ưu & Kiểm thử:** Profile hiệu năng ở Wave 20 & Endless Wave 40+ (đảm bảo không rò rỉ bộ nhớ, không tụt khung hình khi hàng trăm đạn nổ cùng lúc), viết Unit Test cho toàn bộ công thức và tương tác vật phẩm.
- [ ] **Đóng gói phát hành trên Windows/PC:** Đóng gói thành file `.exe` độc lập bằng `PyInstaller` hoặc `Nuitka`, kiểm thử chạy trên máy không cài Python.

**Tiêu chí hoàn thành:** File `.exe` chạy ổn định, đầy đủ tính năng, âm thanh, hình ảnh và dữ liệu lưu trữ sạch sẽ.
