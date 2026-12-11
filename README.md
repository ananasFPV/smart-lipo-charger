# LiPo ID — розумна зарядна станція з QR-ідентифікацією акумуляторів

Станція на 2 канали (1–6S, по 100 Вт; корпус розрахований на 4 канали), яка впізнає LiPo-батарею за QR-наклейкою, сама вибирає профіль і режим (заряд, зберігання), вимірює внутрішній опір кожної банки та веде історію кожної батареї.

![hero](cad/out/renders/01_hero.png)
![exploded](cad/out/renders/05_exploded.png)

Сторінка проєкту: [`site/index.html`](site/index.html) (рендери, анімація збирання, кошторис, план).

## Структура
| Шлях | Що там |
|---|---|
| `cad/lipo_station.py` | Параметрична модель CadQuery (усі розміри на початку файлу) |
| `cad/render.py`, `cad/textures.py` | Рендери, рознесений вигляд з виносками, анімація |
| `cad/out/step/lipo_id_assembly.step` | Повна збірка з кольорами (відкривається у Fusion 360, FreeCAD, Onshape) |
| `cad/out/print/*.stl` | Деталі для друку; `*_left_half` / `*_right_half` для столу до 220 мм |
| `cad/out/renders/` | PNG-рендери, MP4/GIF-анімація збирання |
| `docs/form_answers.md` | Опис проєкту для заявки TechExplorers |
| `docs/BOM.csv` | Кошторис MVP ($246) |
| `docs/implementation_plan.md` | Архітектура, алгоритми, план на 6 тижнів |
| `docs/pitch.md` | Пітч і відповіді на питання журі |
| `site/` | Сторінка проєкту |

Модель показує корпус на 4 канали: у MVP встановлено 2 модулі заряду, ще 2 місця зарезервовані для розширення.

## Збірка моделі
```bash
pip install cadquery pyvista qrcode imageio imageio-ffmpeg
cd cad
python lipo_station.py   # STEP/STL + manifest
python textures.py       # екран і QR-мітки для рендерів
python render.py         # рендери; python render.py anim — анімація
```

## Друк
PETG, 0.2 мм, 3 периметри, 20 % заповнення. Кришку друкувати верхом донизу, основу дном донизу. Світловоди з прозорого PETG. Вставки M3 (латунні, Ø4.6 × 5.7) вплавляються паяльником.

## Ліцензія
Права на інтелектуальну власність — за угодою з TechExplorers (умови конкурсу).
