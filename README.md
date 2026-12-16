# АМС NASA «Маринер-9»: проектирование траектории, модель Python и симуляция в KSP (kRPC)

Учебный проект (МАИ, Институт № 8, Кафедра 806) по проектированию траектории и моделированию исторической миссии **NASA Mariner 9 (1971)**.

## Команда и распределение ролей

| Участник | Роль | Зона ответственности |
|---|---|---|
| **Егор** | Тимлид, инженер-математик, инженер KSP | Постановка задачи, физико-математическая модель, сборка `Mariner-9.craft`, координация и итоги |
| **Андрей П.** | Аналитик | Историческая миссия и данные NASA 1971, верификация, расчёт погрешностей и критериев подобия |
| **Андрей Б.** | Инженер-программист | Расчётное ядро Python (`physics.py`, `model.py`, `compare.py`), 14 тестов `pytest`, графики и 2D-анимация |
| **Тимофей** | Инженер-программист | kRPC-автопилот (`flight.py`, `telemetry.py`, `run_ksp_mission.py`), прогон в KSP, телеметрия и видео |

## Архитектура проекта

```
├── craft/Mariner-9.craft                # Модель 3-ступенчатой РН + АМС «Маринер-9» (21 деталь stock)
├── mariner9/
│   ├── constants.py                     # Константы Солнечной системы, Кербола, NASA 1971 и ступеней ракеты
│   ├── physics.py                       # Вис-вива, Гоман, Циолковский, Кеплер, решатель задачи Ламберта
│   ├── model.py                         # Численные ОДУ-модели (RK4): старт с Кербина, Земля→Марс, Кербин→Дюна
│   ├── flight.py                        # kRPC-автопилот: запуск, автопоиск встречи с Дюной, TCM-1, захват DOI
│   ├── telemetry.py                     # Потоковая запись расширенной телеметрии KSP в CSV
│   ├── compare.py                       # Сравнение Python ↔ KSP ↔ NASA 1971 (MAE, MaxAE, RMSE, подобие)
│   ├── plots.py                         # Инженерные схемы и 7 графиков высокого разрешения (240 dpi)
│   ├── animate.py                       # Синхронная 2D-анимация перелёта (GIF)
│   └── __main__.py                      # CLI: simulate | compare | animate | launch | plan-transfer | ...
├── scripts/
│   ├── run_ksp_mission.py               # Сквозной автоматический прогон миссии в KSP + скриншоты и видео
│   ├── build_report.py                  # Автоматическая сборка отчёта DOCX (`output/Отчёт_Маринер_9.docx`)
│   └── build_presentation.py            # Автоматическая сборка презентации PPTX (`output/Презентация_Маринер_9.pptx`)
├── tests/                               # 14 модульных тестов (pytest)
├── telemetry/                           # Расчётные и экспериментальные CSV/JSON телеметрии
├── screenshots/                         # Скриншоты ключевых этапов симуляции в KSP
└── output/                              # Итоговые таблицы, графики, видео, отчёт DOCX и презентация PPTX
```

## Быстрый старт

```bash
# 1. Установка зависимостей и проверка 14 автотестов
pip install -r requirements.txt
python -m pytest -v

# 2. Численный расчёт моделей (Земля → Марс 1971 и Кербин → Дюна)
python -m mariner9 simulate

# 3. Автоматический сквозной прогон Mariner-9.craft в KSP (требуется запущенный KSP + kRPC)
python scripts/run_ksp_mission.py

# 4. Верификация, построение всех графиков, анимации, отчёта DOCX и презентации PPTX
python -m mariner9 compare
python -m mariner9 animate
python scripts/build_report.py
python scripts/build_presentation.py
```

## Ручное пошаговое управление через CLI (KSP + kRPC)

```bash
python -m mariner9 launch --altitude-km 100 --max-auto-stages 2
python -m mariner9 plan-transfer --search-days 1000
python -m mariner9 burn-transfer
python -m mariner9 separate-probe
python -m mariner9 coast-to-duna
python -m mariner9 plan-capture --apoapsis-km 1680
python -m mariner9 burn-node
```
