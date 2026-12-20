# Промпты и гайд по генерации нейро-видео пролёта («Студия сюрпризов»)

Сейчас на сайте уже работает плавный 9-сценный видео-пролёт на базе ключевых кадров мастерской и ваших реальных фотографий корзин.
Если захотите заменить переходы на полноценные нейросетевые видео-пролёты (в **Kling**, **Higgsfield**, **Runway Gen-4** или **Seedance**) — ниже готовы все промпты в едином стиле и автоматический скрипт бесшовного монтажа.

---

## Общий стиль-суффикс (для всех 9 кадров)

```text
shot on 35mm cinema lens, warm golden tungsten workshop lighting with subtle warm bokeh fairy lights in background, rich natural dark walnut wood surfaces, cozy artisanal gift atelier aesthetic, shallow depth of field, cinematic warm amber and burgundy color grading, natural film grain, ultra realistic photography, no text, no letters, no logos, no watermarks, no people
```

---

## 9 ключевых кадров локаций (16:9)

Кадры **1, 2 и 4** уже сгенерированы и лежат в `media/keyframes/`. Для остальных сцен ниже готовы точные промпты (главный объект в центре для мобильного кропа, слева воздух под титры):

1. **Сцена 1 — Вход в мастерскую** (`media/keyframes/scene_01.jpg` — готов)
2. **Сцена 2 — Съедобные корзины** (`media/keyframes/scene_02.jpg` — готов)
3. **Сцена 3 — Индивидуальные цветы и букеты:**
   ```text
   Cinematic medium shot of the floral corner inside a cozy artisanal gift workshop, centered on a dark walnut wooden table is a lush bespoke bouquet of cream garden roses, burgundy ranunculus, fresh eucalyptus sprigs wrapped in matte kraft paper next to a small woven basket, glass vases with blooms and warm twinkling lights softly blurred in the background, darker calm negative space on the left side, [ОБЩИЙ СУФФИКС]
   ```
4. **Сцена 4 — Наборы в коробках и подарочной упаковке** (`media/keyframes/scene_04.jpg` — готов)
5. **Сцена 5 — Личные детали (фотокарточки, коллажи, ленты):**
   ```text
   Cinematic close-medium shot of a personalization table in a cozy gift atelier, centered is a warm handmade jute ribbon garland strung with blank-bordered instant polaroid prints showing soft sunlit landscapes clipped with tiny wooden clothespins draping near a gift basket, next to a burgundy wax seal stamp and plain cream envelopes, calm dark bokeh space on the left, [ОБЩИЙ СУФФИКС], no faces
   ```
6. **Сцена 6 — Срочно и даже ночью:**
   ```text
   Cinematic wide-medium shot inside a cozy gift workshop at night, through a tall arched window in the background glow soft blurred golden night city lights of Moscow, centered on a dark walnut table under the warm pool of light from a vintage brass desk lamp sits a freshly assembled gift basket wrapped in crystal-clear cellophane with a luxurious burgundy satin bow, calm dark moody space on the left, [ОБЩИЙ СУФФИКС]
   ```
7. **Сцена 7 — Как мы собираем (процесс):**
   ```text
   Cinematic elevated medium shot of an artisan gift assembly table, centered is a handcrafted woven basket surrounded by neatly arranged gourmet cheeses, roasted nuts, honey jars with plain kraft paper labels, burgundy silk ribbons, sprigs of greenery and cream tissue paper, calm darker space on the left, [ОБЩИЙ СУФФИКС]
   ```
8. **Сцена 8 — Витрина готовых работ:**
   ```text
   Cinematic medium-wide shot of a warm illuminated wooden showcase shelf and table inside a cozy gift atelier displaying four diverse handmade wicker gift baskets and wooden crates (gourmet cheese, sweet treats, kids treats, floral gift), rich warm amber lighting, calm darker space on the left, [ОБЩИЙ СУФФИКС]
   ```
9. **Сцена 9 — Финал и контакты:**
   ```text
   Cinematic serene medium shot of the finishing counter in a cozy gift workshop, centered on a dark oak table stands a finished signature woven gift basket wrapped in gleaming transparent film with a lush burgundy satin bow and a blank cream greeting card beside it, soft golden bokeh fairy lights behind, calm darker space on the left, [ОБЩИЙ СУФФИКС]
   ```

---

## 8 видео-переходов (режим First Frame → Last Frame, 5 сек, 16:9, без звука)

Камера летит **только вперёд и мягко вбок**, без отъездов назад, без склеек и без людей:

- **Переход 1→2:** `Smooth continuous dolly forward through the open wooden workshop doorway toward the main artisan table, gentle glide revealing the gourmet wicker gift basket in warm golden light, steady cinema camera, no cuts, no people.`
- **Переход 2→3:** `Smooth continuous dolly forward and gentle pan right past the gourmet basket along the walnut workbench into the floral corner, revealing the fresh cream roses and eucalyptus bouquet, steady cinema camera, no cuts, no people.`
- **Переход 3→4:** `Smooth continuous forward tracking shot gliding past the floral bouquet toward the gift wrapping station, revealing the open chocolate-cream gift box with macarons, candle and silk ribbons, steady cinema camera, no cuts, no people.`
- **Переход 4→5:** `Smooth continuous dolly forward and slight glide right over the wrapped boxes toward the personalization table, revealing the hanging polaroid photo ribbon garland and wax seal, steady cinema camera, no cuts, no people.`
- **Переход 5→6:** `Smooth continuous dolly forward moving past the hanging photo garland toward the tall arched window glowing with golden Moscow night lights, settling on the gift basket under the warm brass desk lamp, steady cinema camera, no cuts, no people.`
- **Переход 6→7:** `Smooth continuous dolly forward and gentle pan across the warm night workbench toward the assembly table, revealing neatly arranged gourmet cheeses, nuts, honey jars and ribbons ready for handcrafting, steady cinema camera, no cuts, no people.`
- **Переход 7→8:** `Smooth continuous dolly forward gliding past the assembly table deeper into the glowing atelier, revealing the illuminated wooden showcase with finished gift baskets and crates, steady cinema camera, no cuts, no people.`
- **Переход 8→9:** `Smooth continuous dolly forward past the showcase shelves toward the cozy finishing counter, gently framing the wrapped signature gift basket with burgundy ribbon and cream card in warm bokeh glow, steady cinema camera, no cuts, no people.`

---

## Как подключить готовые ролики к сайту за 1 команду

1. Положите скачанные 8 файлов в папку `raw_transitions/` под именами `01.mp4`, `02.mp4`, ..., `08.mp4`.
2. Выполните:
   ```bash
   python3 scripts/build_master.py
   ```
3. Скрипт автоматически сгладит швы через оптический поток OpenCV DIS (14 кадров с весом t²), выровняет скорость движения камеры, пересчитает `media/track.json` для привязки титров и нарежет клипы для десктопа (1280×720) и телефона (960×540).
