# Thiết Kế Hệ Thống Pokémon & Chiêu Thức (Hướng B – Full Pokémon Theme)

> **Trạng thái:** Tài liệu lưu trữ ý tưởng (Chưa triển khai – chỉ thực hiện khi có xác nhận).
> **Liên kết tài liệu gốc:** `GAME_DESIGN_AND_ROADMAP.md`

---

## Phần 1: Hệ thống Nhân vật Pokémon & Tiến hóa mỗi 10 Cấp

### 1.1. Nhịp tiến hóa theo trận đấu
Trong một trận 20 Wave tiêu chuẩn của Brotato, người chơi thường kết thúc quanh **Lv 20–26**, nên cơ chế **tiến hóa mỗi 10 cấp** khớp hoàn hảo với các dòng Pokémon **3 cấp tiến hóa** (+ mốc thưởng Lv 30 cho Endless Mode):

| Giai đoạn | Mốc Cấp | Thời điểm thường đạt | Ý nghĩa gameplay |
| :--- | :---: | :--- | :--- |
| **Cấp 1 (Cơ bản)** | Lv 1 – 9 | Wave 1 – 7 | Định hình lối chơi cơ bản, chỉ số khởi đầu vừa phải. |
| **Cấp 2 (Trung gian)** | Lv 10 – 19 | Wave 8 – 14 | **Bước nhảy sức mạnh lần 1:** Cộng gói chỉ số, mở khóa hoặc cường hóa Nội tại (*Ability*), đổi sprite & hiệu ứng. |
| **Cấp 3 (Tối thượng)** | Lv 20 – 29 | Wave 15 – 20 | **Đỉnh cao sức mạnh:** Mở khóa Nội tại cuối cực mạnh (hoặc thay đổi luật chơi như mở rộng ô chiêu thức, bay qua địa hình) để đánh Boss Wave 20. |
| **Cấp 4 (Thưởng Endless / Mega)** | **Lv 30+** | Wave 21+ (Endless) hoặc build full XP | Kích hoạt **Mega Evolution / Gigantamax** cho các Pokémon có dạng Mega, tạo động lực chơi Endless Mode và đầu tư chỉ số XP Gain. |

### 1.2. Nguyên tắc thiết kế & cân bằng khi tiến hóa
- **Giữ công bằng vùng nhận sát thương (Hurtbox):** Khi Pokémon tiến hóa, **Sprite (hình vẽ)** to và ngầu hơn rõ rệt, nhưng **Hurtbox (vòng tròn tính trúng đạn)** chỉ tăng tối đa 5–10% (hoặc giữ nguyên) để người chơi không bị thiệt khi né mưa đạn ở các wave cuối.
- **Kích hoạt tiến hóa giữa các Wave:** Khi chạm mốc Lv 10 / 20 / 30 giữa Wave, xuất hiện vầng sáng thông báo quanh nhân vật (kèm đẩy lùi nhẹ quái); **hoạt cảnh tiến hóa chính thức** diễn ra ngay khi kết thúc Wave trước màn hình Level Up (1.5–2 giây, có nút Skip), hiển thị bảng so sánh chỉ số *Trước → Sau*.
- **Tính chiến lược của chỉ số XP Gain:** Build tăng XP để tiến hóa sớm ở Wave 6 & Wave 13 trở thành chiến thuật lăn cầu tuyết (*snowball*) mới.
- **Đá Bất Biến (*Everstone / Eviolite*):** Cho phép giữ nguyên form cũ nếu muốn nhân vật nhỏ gọn dễ nhìn, đổi lại nhận lượng lớn **Giáp + Né tránh + Tốc đánh** bù vào.
- **Tiến hóa phân nhánh (*Branching Evolution*):** Ví dụ **Ralts → Kirlia → Gardevoir / Gallade** sẽ rẽ nhánh ở Lv 20 dựa theo chỉ số cao hơn (*Elemental/Ranged* → Gardevoir; *Melee/Crit* → Gallade).

### 1.3. Danh sách 18 dòng Pokémon 3 cấp thay thế nhân vật Brotato

#### Nhóm 1: Bộ 3 Khởi đầu (Cơ bản & Toàn diện)
| Dòng Tiến hóa (Lv 1 → 10 → 20 → 30 Mega) | Vai trò Brotato | Tiến triển sức mạnh theo từng cấp tiến hóa |
| :--- | :--- | :--- |
| **Charmander → Charmeleon → Charizard** *(Mega X/Y)* | *Mage / Pyromancer* | **Lv 1:** Đòn đánh gây Bỏng (Burn). **Lv 10:** Lửa tự lan sang quái xung quanh. **Lv 20:** Bay qua hố/vũng axit (lợi ở map *The Jungle*), lửa nổ diện rộng khi quái chết. |
| **Squirtle → Wartortle → Blastoise** *(Mega)* | *Chunky / Ranger Tank* | **Lv 1:** Tăng Giáp & Đẩy lùi (Knockback). **Lv 10:** Đòn tầm xa có tỷ lệ bắn tia nước xuyên. **Lv 20:** Pháo nước trên mai tự khai hỏa định kỳ ăn theo Giáp + Ranged. |
| **Bulbasaur → Ivysaur → Venusaur** *(Mega)* | *Farmer / Doctor* | **Lv 1:** Tăng HP Regen & sinh thêm Cây trái. **Lv 10:** Nhặt trái cây lúc đầy máu cộng vĩnh viễn Harvesting. **Lv 20:** Tỏa phấn độc xung quanh và hút máu (Leech) liên tục từ quái trúng độc. |

#### Nhóm 2: Cận chiến, Đấu sĩ & Đa ô chiêu thức
| Dòng Tiến hóa | Vai trò Brotato | Tiến triển sức mạnh theo từng cấp tiến hóa |
| :--- | :--- | :--- |
| **Machop → Machoke → Machamp** *(G-Max)* | *Multitasker / Brawler* | **Lv 1:** Tăng Melee Damage, mặc định 6 ô chiêu. **Lv 10:** +20% Tốc đánh cận chiến & tăng tầm đánh. **Lv 20 (4 tay):** **Mở rộng lên 8 (hoặc 10) ô chiêu thức**, giảm phạt sát thương khi mang nhiều ô. |
| **Larvitar → Pupitar → Tyranitar** *(Mega)* | *Bull / Golem* | **Lv 1:** Tăng Max HP & Giáp. **Lv 10 (Pupitar):** Chậm lại nhưng giảm sát thương nhận mạnh, bị đánh phát nổ xung quanh. **Lv 20 (Tyranitar):** Lấy lại tốc độ, tạo **Bão cát** gây sát thương liên tục toàn màn hình. |
| **Gible → Gabite → Garchomp** *(Mega)* | *Crazy / Speedy Melee* | **Lv 1:** Tăng Tốc chạy & Hút máu. **Lv 10:** Cộng thêm sát thương theo % Tốc chạy hiện tại. **Lv 20:** Đòn cận chiến gây Chảy máu (Bleed) và lướt xuyên quái khi chí mạng. |
| **Dratini → Dragonair → Dragonite** | *Well-Rounded / Carry* | **Lv 1:** Khởi đầu hơi yếu nhưng nhận +25% XP Gain. **Lv 10:** Tăng đều tất cả chỉ số chính. **Lv 20:** Bùng nổ toàn diện chỉ số + miễn nhiễm làm chậm từ vũng dầu/axit. |

#### Nhóm 3: Tầm xa, Tốc độ & Chí mạng
| Dòng Tiến hóa | Vai trò Brotato | Tiến triển sức mạnh theo từng cấp tiến hóa |
| :--- | :--- | :--- |
| **Pichu → Pikachu → Raichu** *(Alolan/Mega)* | *Speedy / Ranger* | **Lv 1 (Pichu):** Nhỏ gọn, nhanh nhưng máu giấy. **Lv 10 (Pikachu):** Đòn đánh kích hoạt tia sét nảy sang 2 mục tiêu. **Lv 20 (Raichu):** Tốc đánh cực đại, sét nảy 5 mục tiêu và có tỷ lệ làm chậm/choáng. |
| **Froakie → Frogadier → Greninja** *(Ash-Greninja)* | *Hunter / Assassin* | **Lv 1:** Tăng Range & Crit Chance. **Lv 10:** Đạn bắn ra tự có +1 Xuyên (Pierce). **Lv 20:** Giết quái cộng dồn Tốc đánh & Sát thương Chí mạng trong suốt Wave. |
| **Treecko → Grovyle → Sceptile** *(Mega)* | *Blade / Speed Crit* | **Lv 1:** Ưu tiên chiêu nhóm `Slash`. **Lv 10:** Tăng mạnh Dodge & Speed. **Lv 20:** Mỗi khi Né tránh thành công, lập tức tung nhát chém kiếm lá chí mạng 100%. |

#### Nhóm 4: Ma thuật, Nguyền rủa (*Curse*) & Phân nhánh
| Dòng Tiến hóa | Vai trò Brotato | Tiến triển sức mạnh theo từng cấp tiến hóa |
| :--- | :--- | :--- |
| **Gastly → Haunter → Gengar** *(Mega)* | *Ghost / Cursed* | **Lv 1:** Máu rất thấp nhưng giới hạn Dodge lên 75%. **Lv 10:** Tăng **Curse** mỗi Wave, chiêu/đồ Shadow mạnh hơn. **Lv 20:** Đi xuyên vật cản, quái bị dính Curse xung quanh tự mất máu theo thời gian. |
| **Ralts → Kirlia → Gardevoir / Gallade** *(Phân nhánh)* | *Hybrid Elemental / Crit Melee* | **Lv 1–19:** Cân bằng giữa Tâm linh và Cận chiến. **Lv 20 – Gardevoir** *(Elemental/Ranged ≥ Melee)*: Tạo Hố đen hút gom quái và nổ phép. **Lv 20 – Gallade** *(Melee > Elemental/Ranged)*: Chiêu cận chiến x2 sát thương chí mạng và tăng tầm chém. |
| **Abra → Kadabra → Alakazam** *(Mega)* | *One-Armed / Glass Cannon* | **Lv 1:** Chỉ mang ít ô chiêu (2–3 ô) nhưng tăng mạnh sát thương & tốc đánh. **Lv 10:** Tự dịch chuyển an toàn khi sắp trúng đòn chí tử (cooldown 15s). **Lv 20:** Nhân bản đòn đánh thành bóng ảo gây thêm 50% sát thương. |

#### Nhóm 5: Kỹ sư, Cơ khí (*Mecha*) & Đột biến (*Mutation*)
| Dòng Tiến hóa | Vai trò Brotato | Tiến triển sức mạnh theo từng cấp tiến hóa |
| :--- | :--- | :--- |
| **Magnemite → Magneton → Magnezone** | *Engineer / Droid* | **Lv 1:** Tăng Engineering & lực hút vật liệu cực xa. **Lv 10:** 3 lõi từ tính tự sinh thêm ụ điện, khóa nhánh **Mecha (+)**. **Lv 20:** Toàn bộ ụ triệu hồi nhận đạn xuyên và tăng tốc theo số *Held Item / Mecha Parts*. |
| **Beldum → Metang → Metagross** *(Mega)* | *Cyborg / Technomage* | **Lv 1:** Khởi đầu ít ô chiêu nhưng Giáp rất cao. **Lv 10:** Mở đủ 6 ô, chuyển hóa một phần Melee Damage sang Engineering. **Lv 20:** Định kỳ phóng tên lửa tầm nhiệt tự tìm mục tiêu mạnh nhất (Elite/Boss). |
| **Deino → Zweilous → Hydreigon** | *Demon / Variant* | **Lv 1:** Khóa nhánh **Mutation (-)**, sát thương cao nhưng độ chính xác lệch nhẹ. **Lv 10 (2 đầu):** Chiêu bắn thêm 1 đường đạn phụ. **Lv 20 (3 đầu):** Bắn 3 luồng đồng thời, tự động đột biến và xóa bớt dòng chỉ số âm trên vật phẩm mỗi 2 wave. |

#### Nhóm 6: Kinh tế, May mắn & Phòng thủ đặc dị
| Dòng Tiến hóa | Vai trò Brotato | Tiến triển sức mạnh theo từng cấp tiến hóa |
| :--- | :--- | :--- |
| **Porygon → Porygon2 → Porygon-Z** | *Saver / Lucky / Arms Dealer* | **Lv 1:** Tăng Luck & giảm giá Reroll Shop. **Lv 10:** Lãi suất vàng giữ lại cuối wave tăng mạnh. **Lv 20:** Hiệu ứng "Glitch" — mỗi wave nhân ngẫu nhiên 1 chỉ số lên 1.5x và tăng mạnh tỷ lệ ra đồ Tier IV. |
| **Happiny → Chansey → Blissey** | *Pacifist / Tank Healer* | **Lv 1:** Giảm sát thương chiêu nhưng nhận thưởng vật liệu cho mỗi quái còn sống cuối wave. **Lv 10:** Max HP tăng đột biến, rơi Trứng hồi máu. **Lv 20:** Hồi máu vượt mức (Overheal) chuyển thành **Trứng Bom nổ** gây sát thương theo % Max HP. |

---

## Phần 2: Hệ thống Chiêu thức (Moves) & Bộ Cộng Hưởng (Hướng B)

### 2.1. Cơ chế 6 Ô Chiêu thức (Move Orbs / TMs)
- Quanh Pokémon là tối đa **6 Viên Ngọc Chiêu Thức (*Move Orbs*)** xoay quanh và tự động nhắm/phóng chiêu theo cooldown.
- **Ghép chiêu (*Combine*):** Ghép 2 chiêu giống nhau cùng bậc để nâng cấp **Tier I (Trắng) → Tier II (Xanh) → Tier III (Tím) → Tier IV (Đỏ)**. Giữ nguyên 1 tên chiêu gốc + ký hiệu Tier để dễ ghép trong Shop, nhưng **hiệu ứng VFX và kích thước chiêu tiến hóa rõ rệt theo từng Tier**.
- **Tự do học chiêu (TM System) + STAB nhẹ:** Mọi Pokémon đều có thể học mọi chiêu (trừ vài nhân vật có luật riêng). Nếu chiêu trùng Hệ với Pokémon, nhận **STAB Bonus (+10% sát thương)** và ưu tiên xuất hiện nhỉnh hơn trong Shop.

### 2.2. Ánh xạ 4 chỉ số sát thương chính
| Chỉ số Brotato | Trong bản Pokémon | Nhóm chiêu thức tương ứng |
| :--- | :--- | :--- |
| **Melee Damage** | **Physical (Cận chiến)** | Chém, cào, đấm, đập đuôi, đâm (*Dragon Claw, Leaf Blade, Mach Punch...*) |
| **Ranged Damage** | **Projectile (Vật lý tầm xa)** | Bắn hạt, phi tiêu nước, ném đá, ném xương (*Bullet Seed, Water Shuriken, Bonemerang...*) |
| **Elemental Damage** | **Special (Đặc biệt / Nguyên tố)** | Phun lửa, giật sét, cầu ma, tia tâm linh (*Flamethrower, Thunderbolt, Shadow Ball...*) |
| **Engineering** | **Tactical / Trap (Bẫy & Triệu hồi)** | Bẫy đá, gai độc, ụ từ trường, cây hút máu, hình nộm (*Stealth Rock, Leech Seed, Substitute...*) |

### 2.3. 12 Bộ Cộng Hưởng (Move Sets – thay cho Weapon Class Tags)
Mỗi chiêu mang **1–2 Tag**. Khi mang từ **2 đến 6 chiêu cùng Tag**, kích hoạt Set Bonus tăng dần:

| Bộ Tag (Move Set) | Tương đương Brotato | Thưởng Cộng Hưởng (2 → 6 chiêu) |
| :--- | :--- | :--- |
| **Fire (Lửa)** | *Elemental / Burn* | +Elemental Damage, +Sát thương & tốc độ Thiêu đốt (Burn) |
| **Water (Nước)** | *Utility / Knockback* | +Range, +Knockback, +Tốc độ đạn |
| **Grass (Cỏ)** | *Medical / Support* | +HP Regen, +Hồi máu từ Trái cây, +Harvesting |
| **Electric (Điện)** | *Speed / Taser* | +Attack Speed, +Speed |
| **Fighting (Giác Đấu)** | *Unarmed / Brawler* | +Melee Damage, +Dodge |
| **Slash (Trảm / Vuốt)** | *Blade / Precise* | +Crit Chance, +Hệ số sát thương Chí mạng |
| **Rock / Steel (Đá / Thép)** | *Heavy / Blunt* | +Max HP, +Armor |
| **Psychic (Tâm Linh)** | *Ethereal / Mage* | +% Damage, +Range |
| **Ghost / Dark (Ma / Bóng Tối)** | *Lifesteal / Cursed* | +Life Steal, +Dodge, +Curse *(DLC Abyssal Terrors)* |
| **Dragon (Rồng)** | *Legendary / Scaling* | +% Damage + Max HP (tăng mạnh ở mốc 4–6 chiêu) |
| **Trap / Summon (Bẫy / Triệu hồi)** | *Tool / Engineering* | +Engineering, +Tốc độ kích hoạt Bẫy & Ụ triệu hồi |
| **Blast (Nổ / Diện rộng)** | *Explosive* | +Explosion Size, +Explosion Damage |

### 2.4. Danh mục Chiêu thức theo đầy đủ Attack Patterns của Brotato

#### Cận chiến (Melee)
| Chiêu thức | Kiểu đánh (Brotato gốc) | Tag | Cơ chế đặc trưng |
| :--- | :--- | :--- | :--- |
| **Dragon Claw** | Quét vòng cung rộng (*Sword*) | `Dragon`, `Slash` | Cân bằng giữa sát thương và tầm quét. |
| **Leaf Blade** | Chém tốc độ, Crit cao (*Knife*) | `Grass`, `Slash` | Hệ số chí mạng 2.5x, hồi chiêu nhanh. |
| **Mach Punch** | Đấm liên hoàn cự ly ngắn (*Fist*) | `Fighting` | Hồi chiêu cực thấp, đẩy lùi nhẹ. |
| **Iron Tail** | Quật mạnh diện rộng (*Hammer/Rock*) | `Rock/Steel`, `Blast` | Chậm, sát thương lớn + đẩy lùi mạnh. |
| **Shadow Claw** | Chém hút máu/nguyền (*Ghost Axe/Flint*) | `Ghost/Dark`, `Slash` | Gây thêm sát thương lên quái bị Curse hoặc cộng dồn sức mạnh khi diệt quái. |
| **Quick Attack** | Đâm thẳng tầm xa (*Spear*) | `Fighting`, `Electric` | Đâm xa, xuyên cả hàng quái thẳng hàng. |

#### Vật lý Tầm xa (Ranged)
| Chiêu thức | Kiểu đánh (Brotato gốc) | Tag | Cơ chế đặc trưng |
| :--- | :--- | :--- | :--- |
| **Bullet Seed** | Bắn liên thanh (*SMG*) | `Grass` | Xả hạt siêu nhanh, độ tỏa nhẹ. |
| **Rock Blast** | Bắn chùm (*Shotgun*) | `Rock/Steel` | Bắn 5–7 mảnh đá hình nón, xuyên 1–2 quái. |
| **Water Shuriken** | Đạn nảy khi Crit (*Shuriken*) | `Water`, `Slash` | Chí mạng sẽ tự động **nảy sang 2–5 mục tiêu khác**. |
| **Bonemerang** | Bay đi rồi quay lại (*Boomerang*) | `Rock/Steel`, `Fighting` | Xuyên toàn bộ quái trên đường đi và đường về. |
| **Pin Missile** | Bắn loạt (*Revolver/Crossbow*) | `Grass`, `Slash` | Loạt 3–5 mũi gai, độ xuyên tăng theo Tier. |
| **Aura Sphere** | Dẫn đường / Bắn tỉa (*Sniper/Launcher*) | `Fighting`, `Blast` | Tự bám mục tiêu (*homing*) và nổ nhẹ khi chạm. |

#### Đặc biệt / Nguyên tố (Elemental)
| Chiêu thức | Kiểu đánh (Brotato gốc) | Tag | Cơ chế đặc trưng |
| :--- | :--- | :--- | :--- |
| **Flamethrower** | Luồng lửa liên tục (*Flamethrower*) | `Fire` | Xuyên đám quái trước mặt và gây Bỏng (Burn). |
| **Fire Blast** | Đạn nổ cực lớn (*Rocket Launcher*) | `Fire`, `Blast` | Bắn chậm, tạo vụ nổ diện rộng + thiêu đốt. |
| **Thunderbolt** | Sét nảy chuỗi (*Taser/Lightning*) | `Electric` | Giật điện lan 3–6 mục tiêu và làm chậm quái. |
| **Hydro Pump** | Tia nước đẩy lùi (*Laser/Push*) | `Water` | Tia áp suất cao xuyên thẳng hàng, đẩy văng quái. |
| **Shadow Ball** | Cầu năng lượng nổ lan (*Plasma Orb*) | `Ghost/Dark`, `Blast` | Có tỷ lệ gây Curse/Giảm giáp và nổ lan. |
| **Psybeam** | Tia laser tức thì (*Laser Gun*) | `Psychic` | Tia sáng xuyên tức thì tầm bắn rất xa. |
| **Draco Meteor** *(Tier III–IV)* | Huyền thoại (*Nuke/Excalibur*) | `Dragon`, `Blast` | Gọi mưa thiên thạch nổ cực lớn xuống nhóm quái đông nhất. |

#### Bẫy & Triệu hồi (Engineering)
| Chiêu thức | Kiểu đánh (Brotato gốc) | Tag | Cơ chế đặc trưng |
| :--- | :--- | :--- | :--- |
| **Leech Seed** | Ụ hồi máu (*Medical Turret*) | `Grass`, `Trap/Summon` | Trồng búp cây bắn hạt hút máu và nhả quả hồi HP. |
| **Stealth Rock** | Mìn nổ (*Landmine*) | `Rock/Steel`, `Trap/Summon` | Rải cụm đá sắc dưới đất, quái bước vào nổ diện rộng. |
| **Toxic Spikes** | Bẫy duy trì (*Incendiary Turret*) | `Ghost/Dark`, `Trap/Summon` | Rải gai độc làm chậm và rút máu quái đi qua. |
| **Magnet Pod** | Ụ súng tự động (*Turret*) | `Electric`, `Trap/Summon` | Triệu hồi lõi từ trường lơ lửng bắn tia điện theo Engineering. |
| **Will-O-Wisp** | Vật thể bay truy đuổi (*Drone/Saw*) | `Fire`, `Ghost/Dark` | Thả 2–3 ngọn lửa ma bay quanh nhân vật, chạm quái gây Burn. |
| **Substitute Doll** | Công trình phòng thủ (*Decoy*) | `Trap/Summon`, `Blast` | Đặt hình nộm thu hút đạn/quái, phát nổ lớn khi vỡ. |

---

## Phần 3: Vật phẩm Pokémon & Đồng bộ với các DLC mới nhất

### 3.1. Vật phẩm hỗ trợ tiến hóa trong Shop
- **Rare Candy (Kẹo Hiếm):** Lập tức tăng +1 Level (có thể kích hoạt tiến hóa sớm ngay trong Shop).
- **Lucky Egg (Trứng May Mắn):** +35% XP Gain.
- **Eviolite (Đá Tiến Hóa Ngược):** +10 Armor, +15% Dodge nếu nhân vật chưa ở cấp tiến hóa cuối.
- **Everstone (Đá Bất Biến):** Khóa trạng thái tiến hóa hiện tại, cộng bù tốc đánh và né tránh.
- **Exp. Share (Local Co-op):** Chia sẻ thêm XP cho đồng đội thấp cấp nhất.
- **Mega Stone:** Xuất hiện từ Wave 20+ (hoặc Lv 25+), hạ ngưỡng Mega Evolution từ Lv 30 xuống Lv 25.

### 3.2. Đồng bộ với cơ chế DLC *Abyssal Terrors* & *Primal Dread*
1. **Cơ chế *Curse* → *Shadow Moves*:** Shop xuất hiện phiên bản **Shadow** của mọi chiêu (*Shadow Flamethrower*, *Shadow Leaf Blade*...) với hào quang tím đen và chỉ số vượt chuẩn.
2. **Nhánh *Mecha* (*Primal Dread*) → *Held Items gắn trực tiếp lên từng ô Chiêu thức*:** Nhặt mảnh trang bị gắn trực tiếp vào từng ô chiêu trong Shop:
   - *Scope Lens* (+Crit cho chiêu đó)
   - *Choice Specs* (+Elemental Damage cho chiêu đó)
   - *Quick Claw* (+Attack Speed cho chiêu đó)
   - *Wide Lens* (+Range / +Explosion Size)
3. **Nhánh *Mutation* (*Primal Dread*) → *Terastallize / Overdrive*:** Nhân bản hiệu ứng vật phẩm và xóa bỏ các dòng trừ chỉ số âm trên đồ trang bị.

---

## Phần 4: Cấu trúc dữ liệu JSON (Data-Driven)

### 4.1. Schema Nhân vật Pokémon (`data/characters.json`)
```json
{
  "id": "ralts_line",
  "types": ["psychic"],
  "default_move_tags": ["psychic", "slash"],
  "stages": [
    {
      "stage": 1,
      "min_level": 1,
      "name": "Ralts",
      "sprite": "sprites/pokemon/ralts.png",
      "sprite_scale": 1.0,
      "hurtbox_radius": 14,
      "move_slots": 6,
      "stat_modifiers": { "max_hp": -2, "elemental_damage": 3, "melee_damage": 2 },
      "hooks": ["psychic_sense_lv1"]
    },
    {
      "stage": 2,
      "min_level": 10,
      "name": "Kirlia",
      "sprite": "sprites/pokemon/kirlia.png",
      "sprite_scale": 1.2,
      "hurtbox_radius": 14,
      "move_slots": 6,
      "stat_modifiers": { "max_hp": 5, "elemental_damage": 6, "melee_damage": 5, "dodge": 8 },
      "hooks": ["psychic_sense_lv2"]
    },
    {
      "stage": 3,
      "min_level": 20,
      "branch_id": "gardevoir",
      "branch_condition": "stats.elemental_damage >= stats.melee_damage",
      "name": "Gardevoir",
      "sprite": "sprites/pokemon/gardevoir.png",
      "sprite_scale": 1.45,
      "hurtbox_radius": 15,
      "move_slots": 6,
      "stat_modifiers": { "elemental_damage": 15, "range": 60, "attack_speed": 15 },
      "hooks": ["gardevoir_black_hole"]
    },
    {
      "stage": 3,
      "min_level": 20,
      "branch_id": "gallade",
      "branch_condition": "stats.melee_damage > stats.elemental_damage",
      "name": "Gallade",
      "sprite": "sprites/pokemon/gallade.png",
      "sprite_scale": 1.45,
      "hurtbox_radius": 15,
      "move_slots": 6,
      "stat_modifiers": { "melee_damage": 15, "crit_chance": 25, "speed": 12 },
      "hooks": ["gallade_crit_blade"]
    }
  ]
}
```

### 4.2. Schema Chiêu thức (`data/moves.json`)
```json
{
  "id": "water_shuriken",
  "name": "Water Shuriken",
  "tags": ["water", "slash"],
  "attack_pattern": "projectile_bounce",
  "orb_sprite": "sprites/orbs/water_shuriken_orb.png",
  "projectile_sprite": "sprites/projectiles/water_shuriken.png",
  "scaling": {
    "ranged_damage": 0.8,
    "melee_damage": 0.4
  },
  "tiers": {
    "1": { "base_damage": 8,  "cooldown": 0.85, "range": 350, "crit_chance": 0.10, "crit_mult": 1.75, "bounces_on_crit": 1, "price": 18 },
    "2": { "base_damage": 14, "cooldown": 0.80, "range": 370, "crit_chance": 0.15, "crit_mult": 1.85, "bounces_on_crit": 2, "price": 36 },
    "3": { "base_damage": 24, "cooldown": 0.72, "range": 400, "crit_chance": 0.20, "crit_mult": 2.00, "bounces_on_crit": 3, "price": 72 },
    "4": { "base_damage": 42, "cooldown": 0.65, "range": 430, "crit_chance": 0.25, "crit_mult": 2.25, "bounces_on_crit": 5, "price": 144 }
  },
  "vfx": {
    "tier_scale": [1.0, 1.15, 1.3, 1.5],
    "hit_effect": "water_splash",
    "sfx": "sfx/water_shuriken.wav"
  }
}
```

---

## Phần 5: Điểm tích hợp vào Lộ trình gốc (`GAME_DESIGN_AND_ROADMAP.md`)

- **Giai đoạn 1:** Dựng mẫu 1 dòng 3 cấp (*Charmander → Charmeleon → Charizard*) + 2 chiêu mẫu (*Dragon Claw* cận chiến & *Flamethrower* tầm xa) để kiểm thử vòng lặp và chuyển đổi cấp tiến hóa.
- **Giai đoạn 2:** Hoàn thiện `PokemonEvolutionSystem` (đổi `move_slots`, `hooks`, `branch_condition`, hoạt cảnh tiến hóa cuối wave), hệ thống **12 Move Sets + STAB**, và nhóm vật phẩm hỗ trợ tiến hóa (*Rare Candy, Lucky Egg, Eviolite*).
- **Giai đoạn 3:** Hoàn thiện bộ 12–15 dòng Pokémon và toàn bộ kho chiêu thức cơ bản.
- **Giai đoạn 5 & 6:** Tích hợp **Shadow Moves** (*Curse*), **Held Items gắn ô chiêu** (*Mecha*), **Terastallize/Overdrive** (*Mutation*) và dạng **Mega (Lv 30)** cho Endless Mode.
