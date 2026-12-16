"""Генератор итогового отчёта в формате DOCX (`output/Отчёт_Маринер_9.docx`).

Оформлен в строгом академическом стиле МАИ (Институт № 8, Кафедра 806)
с чётким распределением разделов между четырьмя участниками команды:
  - Егор — тимлид, инженер-математик, инженер KSP
  - Андрей Б. — инженер-программист
  - Тимофей — инженер-программист
  - Андрей П. — аналитик
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
PLOTS_DIR = ROOT / "output" / "plots"
TABLES_DIR = ROOT / "output" / "tables"
TELEMETRY_DIR = ROOT / "telemetry"
SCREENSHOTS_PRINT_DIR = ROOT / "output" / "screenshots_print"
SCREENSHOTS_RAW_DIR = ROOT / "screenshots"
REPORT_PATH = ROOT / "output" / "Отчёт_Маринер_9.docx"

INK = RGBColor(0x11, 0x18, 0x27)
ACCENT = RGBColor(0x1B, 0x49, 0x65)
MUTED = RGBColor(0x4B, 0x55, 0x63)


def _set_cell_bg(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=65, bottom=65, left=90, right=90) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_page_number_footer(section) -> None:
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    run.font.name = "Times New Roman"
    run.font.size = Pt(11)


def _configure_styles(doc: Document) -> None:
    for section in doc.sections:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(1.5)
        section.different_first_page_header_footer = True
        _add_page_number_footer(section)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)
    normal.font.color.rgb = INK
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.first_line_indent = Cm(1.25)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def _h1(doc: Document, text: str, author: str | None = None, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4 if author else 10)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(15)
    run.font.bold = True
    run.font.color.rgb = INK

    if author:
        pa = doc.add_paragraph()
        pa.paragraph_format.first_line_indent = Cm(0)
        pa.paragraph_format.space_before = Pt(0)
        pa.paragraph_format.space_after = Pt(10)
        pa.alignment = WD_ALIGN_PARAGRAPH.LEFT
        ra = pa.add_run(f"Ответственный за раздел: {author}")
        ra.font.name = "Times New Roman"
        ra.font.size = Pt(11)
        ra.font.italic = True
        ra.font.color.rgb = MUTED


def _h2(doc: Document, text: str, author: str | None = None) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3 if author else 6)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(13.5)
    run.font.bold = True
    run.font.color.rgb = INK

    if author:
        pa = doc.add_paragraph()
        pa.paragraph_format.first_line_indent = Cm(0)
        pa.paragraph_format.space_before = Pt(0)
        pa.paragraph_format.space_after = Pt(6)
        ra = pa.add_run(f"Исполнитель: {author}")
        ra.font.name = "Times New Roman"
        ra.font.size = Pt(10.5)
        ra.font.italic = True
        ra.font.color.rgb = MUTED


def _p(doc: Document, text: str, indent: bool = True) -> None:
    p = doc.add_paragraph()
    if not indent:
        p.paragraph_format.first_line_indent = Cm(0)
    p.add_run(text)


def _formula(doc: Document, text: str, number: str) -> None:
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    c0, c1 = table.rows[0].cells
    c0.width = Cm(14.5)
    c1.width = Cm(2.0)

    p0 = c0.paragraphs[0]
    p0.paragraph_format.first_line_indent = Cm(0)
    p0.paragraph_format.space_before = Pt(3)
    p0.paragraph_format.space_after = Pt(3)
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r0 = p0.add_run(text)
    r0.font.name = "Cambria Math"
    r0.font.size = Pt(12.0)

    p1 = c1.paragraphs[0]
    p1.paragraph_format.first_line_indent = Cm(0)
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r1 = p1.add_run(f"({number})")
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(12)


def _add_table(doc: Document, headers: list[str], rows: list[list[str]], caption: str, font_pt: float = 9.5) -> None:
    cap = doc.add_paragraph()
    cap.paragraph_format.first_line_indent = Cm(0)
    cap.paragraph_format.space_before = Pt(8)
    cap.paragraph_format.space_after = Pt(3)
    cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = cap.add_run(caption)
    r.font.size = Pt(11.5)
    r.font.color.rgb = INK

    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Строгая светло-серая шапка в стиле ГОСТ
    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        _set_cell_bg(cell, "E9EEF4")
        _set_cell_margins(cell, top=60, bottom=60, left=65, right=65)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(str(h))
        run.font.name = "Times New Roman"
        run.font.size = Pt(font_pt)
        run.font.bold = True
        run.font.color.rgb = INK

    for i, row in enumerate(rows):
        is_summary = (i == len(rows) - 1) and any(k in str(row[0]).lower() for k in ("итого", "всего"))
        bg = "F3F6FA" if is_summary else "FFFFFF"
        for j, val in enumerate(row):
            cell = table.rows[i + 1].cells[j]
            _set_cell_bg(cell, bg)
            _set_cell_margins(cell, top=48, bottom=48, left=65, right=65)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j > 0 else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(str(val))
            run.font.name = "Times New Roman"
            run.font.size = Pt(font_pt)
            if is_summary:
                run.font.bold = True


def _add_figure(doc: Document, img_path: Path, caption: str, width_cm: float = 15.6) -> None:
    if not img_path.exists():
        return
    p_img = doc.add_paragraph()
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.paragraph_format.first_line_indent = Cm(0)
    p_cap.paragraph_format.space_after = Pt(8)
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_cap.add_run(caption)
    r.font.size = Pt(11.0)
    r.font.color.rgb = MUTED


def _build_title_page(doc: Document) -> None:
    lines = [
        ("МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РФ", 11, True),
        ("ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ ОБРАЗОВАТЕЛЬНОЕ УЧРЕЖДЕНИЕ ВЫСШЕГО ОБРАЗОВАНИЯ", 10, True),
        ("Московский авиационный институт\n(национальный исследовательский университет)", 12, True),
        ("Институт № 8 «Компьютерные науки и прикладная математика»", 11.5, False),
        ("Кафедра 806 «Вычислительная математика и программирование»", 11.5, False),
    ]
    for text, size, bold in lines:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(4)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.font.bold = bold

    for _ in range(3):
        doc.add_paragraph()

    p_title = doc.add_paragraph()
    p_title.paragraph_format.first_line_indent = Cm(0)
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rt = p_title.add_run("ОТЧЁТ")
    rt.font.size = Pt(20)
    rt.font.bold = True

    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.first_line_indent = Cm(0)
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.add_run("по дисциплине «Введение в авиационную и ракетно-космическую технику»").font.size = Pt(13)

    p_topic = doc.add_paragraph()
    p_topic.paragraph_format.first_line_indent = Cm(0)
    p_topic.paragraph_format.space_before = Pt(8)
    p_topic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_top = p_topic.add_run(
        "Тема: «Проектирование траектории полёта и моделирование миссии "
        "автоматической межпланетной станции NASA «Маринер-9»»"
    )
    r_top.font.size = Pt(14)
    r_top.font.bold = True

    for _ in range(3):
        doc.add_paragraph()

    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    c_left, c_right = tbl.rows[0].cells
    c_left.width = Cm(7.5)
    c_right.width = Cm(9.0)

    pl = c_left.paragraphs[0]
    pl.paragraph_format.first_line_indent = Cm(0)
    pl.add_run("Оценка: _______________\n\nПодпись преподавателя:\n_______________________").font.size = Pt(11.5)

    pr = c_right.paragraphs[0]
    pr.paragraph_format.first_line_indent = Cm(0)
    pr.add_run(
        "Выполнили студенты группы [укажите группу]:\n"
        "Егор — тимлид, инженер-математик, инженер KSP\n"
        "Андрей Б. — инженер-программист\n"
        "Тимофей — инженер-программист\n"
        "Андрей П. — аналитик"
    ).font.size = Pt(11.5)

    for _ in range(3):
        doc.add_paragraph()

    p_city = doc.add_paragraph()
    p_city.paragraph_format.first_line_indent = Cm(0)
    p_city.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_city.add_run("Москва, 2026").font.size = Pt(12)


def build_report() -> Path:
    doc = Document()
    _configure_styles(doc)
    _build_title_page(doc)

    nasa_df = pd.read_csv(TABLES_DIR / "nasa_vs_model.csv") if (TABLES_DIR / "nasa_vs_model.csv").exists() else None
    sim_df = pd.read_csv(TABLES_DIR / "similarity_table.csv") if (TABLES_DIR / "similarity_table.csv").exists() else None
    ksp_sum_df = pd.read_csv(TABLES_DIR / "ksp_vs_model.csv") if (TABLES_DIR / "ksp_vs_model.csv").exists() else None
    ksp_err_df = pd.read_csv(TABLES_DIR / "ksp_error_metrics.csv") if (TABLES_DIR / "ksp_error_metrics.csv").exists() else None
    ksp_meta = json.loads((TELEMETRY_DIR / "ksp_mission_meta.json").read_text(encoding="utf-8")) if (TELEMETRY_DIR / "ksp_mission_meta.json").exists() else None
    has_ksp = ksp_sum_df is not None and ksp_meta is not None

    # === Содержание ===
    _h1(doc, "Содержание", page_break=True)
    toc_items = [
        "Введение и распределение ролей в команде (Егор)",
        "Глава 1. Конструкция, задачи и полёт АМС NASA «Маринер-9» (Андрей П.)",
        "Глава 2. Физическая и математическая модели полёта (Егор)",
        "Глава 3. Численный алгоритм на Python и расчёт миссий (Андрей Б.)",
        "Глава 4. Модель станции и симуляция в Kerbal Space Program (Егор, Тимофей)",
        "Глава 5. Сравнение расчётов, симуляции KSP и запуска NASA (Андрей П.)",
        "Заключение (вся команда)",
        "Список источников",
        "Приложение А. Состав программных и видеоматериалов (Тимофей, Андрей Б.)",
    ]
    for item in toc_items:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(4)
        p.add_run(item).font.size = Pt(12)

    # === Введение ===
    _h1(doc, "Введение", author="Егор (тимлид, инженер-математик, инженер KSP)", page_break=True)
    _p(
        doc,
        "В работе спроектирована траектория межпланетного полёта американской автоматической станции "
        "NASA «Маринер-9» (1971) от старта до выхода на орбиту планеты назначения. Станция стала первым "
        "искусственным спутником Марса, проработав на его орбите почти год и передав более семи тысяч "
        "снимков поверхности.",
    )
    _p(
        doc,
        "Цель проекта — воспроизвести баллистику и логику полёта «Маринер-9» двумя независимыми "
        "способами: численным расчётом на языке Python и автоматической симуляцией в Kerbal Space "
        "Program 1.12.5 через интерфейс kRPC, после чего количественно сопоставить расчёт, игровой "
        "эксперимент и исторические данные NASA.",
    )
    _p(doc, "В рамках проекта решены следующие задачи:", indent=False)
    for t in (
        "1. Изучены конструкция станции «Маринер-9», состав носителя Atlas-Centaur и хронология миссии 1971 года.",
        "2. Составлены физическая и математическая модели выведения, перелёта и тормозного захвата.",
        "3. Реализован численный алгоритм на Python (решатель Ламберта и интегрирование ОДУ методом RK4).",
        "4. Собрана модель ракеты-носителя с АМС в KSP и проведён полностью автоматический полёт Кербин → Дюна с записью телеметрии и видео.",
        "5. Выполнено сравнение расчёта, телеметрии KSP и реальных данных NASA; рассчитаны погрешности и критерии подобия.",
        "6. Подготовлены отчёт, презентация и видеоматериалы.",
    ):
        _p(doc, t, indent=False)

    _add_table(
        doc,
        ["Участник", "Роль в команде", "Выполненные задачи и разделы отчёта"],
        [
            [
                "Егор",
                "Тимлид, инженер-математик, инженер KSP",
                "Постановка задачи, координация, физико-математическая модель (Глава 2), сборка и настройка Mariner-9.craft (раздел 4.1).",
            ],
            [
                "Андрей П.",
                "Аналитик",
                "Изучение исторической миссии и данных NASA 1971 (Глава 1), расчёт погрешностей, проверка критериев подобия и итоговый анализ (Глава 5).",
            ],
            [
                "Андрей Б.",
                "Инженер-программист",
                "Расчётное ядро на Python (constants.py, physics.py, model.py, compare.py), 14 модульных тестов pytest, построение графиков и 2D-анимации (Глава 3).",
            ],
            [
                "Тимофей",
                "Инженер-программист",
                "Автопилот KSP на базе kRPC (flight.py, telemetry.py, run_ksp_mission.py), поиск встречи с Дюной, коррекция TCM-1, запись телеметрии и HD-видео (разделы 4.2–4.3).",
            ],
        ],
        caption="Таблица 0.1 — Распределение ролей и вклада участников команды",
        font_pt=9.2,
    )

    # === Глава 1 (Андрей П.) ===
    _h1(doc, "Глава 1. Конструкция, задачи и полёт АМС NASA «Маринер-9»", author="Андрей П. (аналитик)")
    _h2(doc, "1.1. Устройство станции и состав научной аппаратуры")
    _p(
        doc,
        "АМС «Маринер-9» создавалась в Лаборатории реактивного движения (JPL) по программе Mariner Mars "
        "1971. Изначально планировался парный запуск, но после аварии дублёра «Маринер-8» 8 мая 1971 года "
        "(отказ системы управления разгонного блока Centaur) на «Маринер-9» объединили обе научные "
        "программы: съёмку не менее 70% поверхности планеты и наблюдение за динамикой её атмосферы.",
    )
    _p(
        doc,
        "Корпус станции представлял собой восьмиугольную магниевую раму диаметром 1,384 м и высотой "
        "0,457 м с восемью электронными отсеками. Четыре солнечные панели общим размахом 6,89 м и "
        "площадью 7,7 м² вырабатывали около 800 Вт у Земли и порядка 500 Вт на орбите Марса; в тени "
        "планеты питание поддерживал никель-кадмиевый аккумулятор ёмкостью 600 Вт·ч. Для связи с Землёй "
        "использовались параболическая антенна диаметром 1,0 м и всенаправленная антенна S-диапазона.",
    )
    _p(
        doc,
        "Полная масса аппарата после отделения от ступени Centaur составляла 997,9 кг: сухая конструкция "
        "и приборы — 558,8 кг, запас двухкомпонентного топлива (N₂O₄ + MMH) — 439,1 кг (44,0% начальной "
        "массы). Маршевый двигатель тягой 1334,5 Н (300 lbf, удельный импульс около 286 с) допускал до "
        "пяти включений и обеспечивал как коррекции курса, так и торможение у Марса. На двухосной "
        "сканирующей платформе массой 63,1 кг размещались широко- и узкоугольная телекамеры, инфракрасный "
        "интерферометр-спектрометр IRIS, инфракрасный радиометр IRR и ультрафиолетовый спектрометр UVS.",
    )
    _add_table(
        doc,
        ["Параметр", "Данные NASA / JPL (1971)"],
        [
            ["Ракета-носитель", "Atlas SLV-3C / Centaur D (AC-23), мыс Канаверал, LC-36B"],
            ["Дата запуска", "30 мая 1971 г., 22:23:00 UTC"],
            ["Масса АМС (полная / сухая / топливо)", "997,9 / 558,8 / 439,1 кг"],
            ["Габариты корпуса и панелей СБ", "Восьмиугольник Ø 1,384 м; 4 панели, размах 6,89 м"],
            ["Маршевая ДУ", "1334,5 Н (N₂O₄ + MMH), I_уд ≈ 286 с"],
            ["Коррекция траектории TCM-1", "5 июня 1971 г., Δv = 6,73 м/с"],
            ["Время перелёта и пройденный путь", "167,08 сут (167 сут 1 ч 55 мин), 398 млн км"],
            ["Торможение у Марса (MOI, 14.11.1971)", "Δv = 1600,5 м/с, длительность 915,6 с, расход 417 кг"],
            ["Начальная орбита захвата", "1398 × 17 916 км, e = 0,6334, T = 12,57 ч, i = 64,4°"],
            ["Рабочая орбита картографирования", "1650 × 16 860 км, e = 0,6012, T = 11 ч 59 мин 28 с"],
            ["Итоги работы (до 27.10.1972)", "698 витков, 7329 снимков, покрытие 85% поверхности Марса"],
        ],
        caption="Таблица 1.1 — Основные характеристики и этапы реального полёта АМС «Маринер-9»",
        font_pt=9.3,
    )

    _h2(doc, "1.2. Ход миссии и научные результаты")
    _p(
        doc,
        "Перелёт занял 167 суток. Выведение прошло достаточно точно, поэтому из двух запланированных "
        "коррекций потребовалась только одна — 5 июня 1971 года (6,73 м/с). 14 ноября 1971 года "
        "двигатель отработал 915,6 с и перевёл станцию на эллиптическую орбиту 1398 × 17 916 км. "
        "«Маринер-9» вышел на орбиту Марса на 13 дней раньше советской станции «Марс-2».",
    )
    _p(
        doc,
        "К моменту прибытия планету закрыла глобальная пылевая буря. Бортовой компьютер перепрограммировали "
        "с Земли: съёмку поверхности отложили, переключив камеры на спутники Фобос и Деймос. После "
        "оседания пыли в январе 1972 года станция отсняла 85% Марса, обнаружив вулкан Олимп, систему "
        "каньонов Долины Маринер и высохшие речные русла. Работа завершилась 27 октября 1972 года после "
        "исчерпания азота в системе ориентации.",
    )
    _add_figure(
        doc,
        PLOTS_DIR / "diagram_mariner9_spacecraft.png",
        "Рисунок 1.1 — Компоновочный эскиз АМС NASA «Маринер-9» (слева) и трёхступенчатой модели Mariner-9.craft в KSP (справа)",
    )

    # === Глава 2 (Егор) ===
    _h1(doc, "Глава 2. Физическая и математическая модели полёта", author="Егор (тимлид, инженер-математик, инженер KSP)")
    _h2(doc, "2.1. Допущения и схема сопряжённых конических сечений")
    _p(
        doc,
        "Межпланетный перелёт разбивается на три последовательных участка в рамках метода сопряжённых "
        "конических сечений (Patched Conics): старт и гиперболический уход в сфере влияния Земли или "
        "Кербина, гелиоцентрический перелёт в поле Солнца или Кербола, гиперболический подлёт и тормозной "
        "захват в сфере влияния Марса или Дюны (рисунок 2.1). Внутри каждой сферы учитывается притяжение "
        "одного центрального тела, что напрямую соответствует физической модели гравитации KSP и даёт "
        "хорошее приближение для реального перелёта Земля → Марс.",
    )
    _add_figure(
        doc,
        PLOTS_DIR / "diagram_mission_profile.png",
        "Рисунок 2.1 — Расчётная схема метода сопряжённых конических сечений: гелиоцентрический перелёт, уход из SOI и захват",
    )
    _add_table(
        doc,
        ["Небесное тело", "μ, м³/с²", "R, км", "Атмосфера, км", "Большая полуось a, млн км", "e", "Радиус SOI, млн км"],
        [
            ["Солнце", "1,3271 × 10²⁰", "696 340", "—", "—", "—", "∞"],
            ["Земля", "3,9860 × 10¹⁴", "6 378,1", "100", "149,60 (1,000 а.е.)", "0,0167", "0,925"],
            ["Марс", "4,2828 × 10¹³", "3 396,2", "120", "227,94 (1,524 а.е.)", "0,0934", "0,577"],
            ["Кербол", "1,1723 × 10¹⁸", "261 600", "—", "—", "—", "∞"],
            ["Кербин", "3,5316 × 10¹²", "600,0", "70", "13,600", "0,0000", "0,0842"],
            ["Дюна", "3,0136 × 10¹¹", "320,0", "50", "20,726", "0,0510", "0,0479"],
        ],
        caption="Таблица 2.1 — Исходные константы Солнечной системы (JPL) и системы Кербол (KSP 1.12.5)",
        font_pt=8.9,
    )

    _h2(doc, "2.2. Уравнения выведения на опорную орбиту")
    _p(
        doc,
        "На участке старта рассматривается плоское движение ракеты переменной массы m(t) в инерциальной "
        "экваториальной системе координат. Учитываются центральное гравитационное поле, вращение планеты "
        "на старте, экспоненциальная атмосфера ρ(h) = ρ₀·exp(−h/H), аэродинамическое сопротивление и "
        "зависимость тяги F(h) и удельного импульса I_уд(h) от наружного давления:",
    )
    _formula(doc, "dr/dt = v;   dv/dt = −(μ/|r|³)·r + (F(h,u)/m)·e_T(θ) − (½·ρ(h)·C_D·A / m)·|v_rel|·v_rel", "2.1")
    _formula(doc, "dm/dt = −F(h,u) / (I_уд(h) · g₀);   v_rel = v − ω_пл × r", "2.2")
    _p(
        doc,
        "После достижения расчётного апоцентра (100 км на Кербине) тяга выключается, ракета выходит за "
        "пределы атмосферы (70 км), сбрасывает обтекатель и в апоцентре добирает скорость до круговой:",
    )
    _formula(doc, "Δv_circ = √(μ / r_a) − √(μ · (2/r_a − 1/a))", "2.3")

    _h2(doc, "2.3. Перелёт: приближение Гомана и задача Ламберта")
    _p(
        doc,
        "Оценку времени перелёта T_H и угла опережения внешней планеты φ_H для круговых компланарных "
        "орбит даёт полуэллипс Гомана с полуосью a_tr = (r₁ + r₂)/2:",
    )
    _formula(doc, "T_H = π · √(a_tr³ / μ_⊙);   φ_H = π − √(μ_⊙ / r₂³) · T_H", "2.4")
    _p(
        doc,
        "Поскольку орбиты Марса (e = 0,0934) и Дюны (e = 0,0510) заметно вытянуты, а «Маринер-9» летел "
        "по ускоренной траектории 1-го типа (167,1 сут вместо гомановских 259 сут), точные векторы "
        "скоростей v₁ и v₂ находятся из задачи Ламберта по положениям планет r₁(t₁) и r₂(t₂). Из них "
        "вычисляются гиперболические избытки скорости, энергия C₃, импульс ухода с опорной орбиты и "
        "угол эжекции β:",
    )
    _formula(doc, "v_∞1 = |v₁ − v_пл1(t₁)|;   C₃ = v_∞1²;   v_∞2 = |v₂ − v_пл2(t₂)|", "2.5")
    _formula(doc, "Δv_отл = √(v_∞1² + 2μ₁/r_park) − √(μ₁/r_park);   β = arccos(1 / (1 + r_park·v_∞1²/μ₁))", "2.6")

    _h2(doc, "2.4. Конечный тормозной манёвр и критерии подобия")
    _p(
        doc,
        "При входе в сферу влияния Марса или Дюны ретроградный импульс в перицентре переводит аппарат "
        "с подлётной гиперболы на эллиптическую орбиту с большой полуосью a_цел = (r_p + r_a)/2:",
    )
    _formula(doc, "Δv_cap,имп = √(v_∞2² + 2μ₂/r_p) − √(μ₂·(2/r_p − 1/a_цел))", "2.7")
    _formula(doc, "t_burn = (m₀ · I_уд · g₀ / F) · (1 − exp(−Δv / (I_уд · g₀)))", "2.8")
    _p(
        doc,
        "Для учёта гравитационных потерь при длительном торможении (у реального «Маринер-9» двигатель "
        "работал 15 минут) тормозная дуга дополнительно интегрируется численно методом Рунге–Кутты "
        "4-го порядка с убылью массы. Для сопоставления разных по масштабу систем (Солнечная и Кербол) "
        "используются безразмерные параметры: отношение орбит планет a₂/a₁, отношение длительности "
        "перелёта к гомановскому времени T_пер/T_H, массовая доля топлива зонда m_топл/m₀, безразмерные "
        "радиусы орбиты захвата r_p/R_пл и r_a/R_пл и эксцентриситет e.",
    )

    # === Глава 3 (Андрей Б.) ===
    _h1(doc, "Глава 3. Численный алгоритм на Python и расчёт миссий", author="Андрей Б. (инженер-программист)")
    _h2(doc, "3.1. Структура расчётного кода и тестирование")
    _p(
        doc,
        "Расчётная часть оформлена в виде Python-пакета mariner9. Эфемериды Земли и Марса на 1971 год "
        "вычисляются по элементам JPL Standish с вековыми поправками через решение уравнения Кеплера "
        "M = E − e·sin(E) методом Ньютона (точность 10⁻¹²). Задача Ламберта решена методом универсальных "
        "переменных с функциями Штумпфа C(z) и S(z). Дифференциальные уравнения выведения, перелёта и "
        "конечного торможения интегрируются классическим методом Рунге–Кутты 4-го порядка (RK4).",
    )
    _add_table(
        doc,
        ["Файл", "Назначение", "Исполнитель"],
        [
            ["mariner9/constants.py", "Константы Солнечной системы, Кербола, NASA 1971 и ступеней Mariner-9.craft", "Андрей Б., Егор"],
            ["mariner9/physics.py", "Вис-вива, Гоман, Циолковский, угол эжекции, решатели Кеплера и Ламберта", "Андрей Б."],
            ["mariner9/model.py", "RK4-симуляция выведения с Кербина, перелётов Земля→Марс и Кербин→Дюна, захват", "Андрей Б."],
            ["mariner9/flight.py", "kRPC-автопилот: выведение, 3D-поиск встречи с Дюной, TCM-1, торможение DOI", "Тимофей"],
            ["mariner9/telemetry.py", "Запись расширенной телеметрии KSP в CSV (включая гелиоц. координаты)", "Тимофей"],
            ["mariner9/compare.py", "Сопоставление Python, KSP и NASA 1971; расчёт MAE, MaxAE, RMSE и подобия", "Андрей Б., Андрей П."],
            ["mariner9/plots.py, animate.py", "Построение 7 графиков/схем и 2D-анимации перелёта (GIF)", "Андрей Б."],
            ["scripts/run_ksp_mission.py", "Автоматический сквозной прогон в KSP со скриншотами и записью видео", "Тимофей"],
            ["tests/*.py", "14 модульных тестов pytest (Кеплер, Ламберт, RK4, NASA 1971, kRPC API)", "Андрей Б., Тимофей"],
        ],
        caption="Таблица 3.1 — Состав программного комплекса mariner9",
        font_pt=8.9,
    )

    _h2(doc, "3.2. Результаты численного расчёта перелётов")
    _p(
        doc,
        "На 1600 шагах интегрирования RK4 относительная ошибка сохранения удельной механической энергии "
        "составила 4,9·10⁻¹⁴ для перелёта Земля → Марс и 2,4·10⁻¹³ для перелёта Кербин → Дюна; промах "
        "в конечной точке встречи с планетой не превышает 0,01 км. Расчёт выведения Mariner-9.craft "
        "с Кербина показал суммарные затраты Δv = 3363,7 м/с (гравитационные потери 808 м/с, "
        "аэродинамические — 42 м/с) и остаток запаса Δv на второй ступени свыше 2500 м/с, чего с "
        "большим запасом хватает на импульс ухода к Дюне (~1043–1113 м/с).",
    )
    _add_figure(
        doc,
        PLOTS_DIR / "model_earth_mars_1971.png",
        "Рисунок 3.1 — Численный расчёт исторической миссии NASA «Маринер-9» (Земля → Марс, 30.05–14.11.1971)",
    )
    _add_figure(
        doc,
        PLOTS_DIR / "model_kerbin_duna_trajectory.png",
        "Рисунок 3.2 — Перелёт Кербин → Дюна и торможение DOI: расчётная модель Python (RK4) и точки телеметрии KSP",
    )

    # === Глава 4 (Егор + Тимофей) ===
    _h1(doc, "Глава 4. Модель станции и симуляция в Kerbal Space Program", author="Егор (модель KSP) и Тимофей (kRPC-автопилот)")
    _h2(doc, "4.1. Конструкция модели Mariner-9.craft", author="Егор (инженер KSP)")
    _p(
        doc,
        "Виртуальная ракета Mariner-9.craft собрана в KSP 1.12.5 из 21 стандартной детали (stock) по "
        "трёхступенчатой схеме, повторяющей логику Atlas SLV-3C / Centaur D + АМС «Маринер-9». Сам зонд "
        "(10 деталей) состоит из восьмиугольного командного модуля Probodobodyne OKTO, четырёх раскладных "
        "солнечных панелей OX-4L 1×6, параболической антенны RA-15 (дальность связи покрывает всю орбиту "
        "Дюны), двух аккумуляторов Z-200, бака FL-T100 (500 кг топлива) и двигателя 48-7S Spark (20 кН, "
        "I_уд = 320 с). Полная масса зонда 1182,5 кг (доля топлива 42,3%, собственный запас Δv = 1725 м/с) "
        "близка к реальной АМС 1971 года (997,9 кг, доля топлива 44,0%).",
    )
    _add_table(
        doc,
        ["Ступень", "Состав деталей KSP (stock)", "Аналог 1971 г.", "Сухая / топливо, кг", "Двигатель (F_vac, I_уд)", "Δv, м/с"],
        [
            ["Ступень 1", "Jumbo-64, S3 KS-25 Vector, TS-25, 4×TT18-A", "Atlas SLV-3C", "8 250 / 32 000", "Vector (1000 кН, 315 с)", "2 130"],
            ["Ступень 2", "X200-32, RE-I5 Skipper, AE-FF2, TS-25", "Centaur D", "5 600* / 16 000", "Skipper (650 кН, 320 с)", "3 810"],
            ["АМС «Маринер-9»", "OKTO, 2×Z-200, RA-15, 4×OX-4L, FL-T100, Spark", "АМС Mariner 9", "682,5 / 500", "Spark (20 кН, 320 с)", "1 725"],
            ["Итого", "21 деталь stock, высота 21,9 м, TWR = 1,51", "Atlas-Centaur + АМС", "14 882,5 / 48 500", "m₀ = 63 229,7 кг (факт KSP)", "7 665"],
        ],
        caption="Таблица 4.1 — Массовая и энергетическая сводка Mariner-9.craft (*без учёта сбрасываемых створок обтекателя)",
        font_pt=8.7,
    )

    _h2(doc, "4.2. Разработка kRPC-автопилота и инженерные задачи отладки", author="Тимофей (инженер-программист)")
    _p(
        doc,
        "Полёт от стартового стола до установившейся орбиты Дюны выполняется автоматически скриптом "
        "scripts/run_ksp_mission.py через сервер kRPC 0.5.4. При отладке на реальной физике KSP "
        "выявились две практические особенности, которые потребовали доработки алгоритма. Во-первых, "
        "двигатель первой ступени Vector имеет максимальный угол отклонения вектора тяги 10,5° — в "
        "сочетании с высоким корпусом (21,9 м) и большим обтекателем это вызывало раскачку по тангажу "
        "при прохождении плотных слоёв атмосферы. Проблему полностью устранили ограничением хода сопла "
        "(gimbal_limit = 15%) и переходом на гравитационный разворот со слежением за фактическим вектором "
        "поверхностной скорости (угол атаки не превышает 2–3°).",
    )
    _p(
        doc,
        "Во-вторых, на низкой опорной орбите Кербина (100 км) KSP ограничивает ускорение времени до 50×, "
        "поэтому ожидание стартового окна на орбите занимало бы десятки минут реального времени. По "
        "аналогии с реальным запуском 30 мая 1971 года ожидание окна перенесли на стартовый стол (где "
        "доступно ускорение 100 000×): ракета стартует за 4 часа до расчётного окна Ламберта и уходит "
        "к Дюне уже на первом витке. После разгонного импульса TDI (1097,0 м/с) второй ступенью Skipper "
        "происходит отделение зонда (масса падает с 8910,3 до 1182,5 кг), раскрываются 4 солнечные "
        "панели, в межпланетном пространстве выполняется коррекция TCM-1 (29,1 м/с), а у перицентра "
        "Дюны двигатель Spark выдаёт тормозной импульс DOI (805,5 м/с, 49,5 с, расход 265,2 кг топлива).",
    )

    _h2(doc, "4.3. Кадры автоматической симуляции в KSP", author="Тимофей (инженер-программист)")
    shot_dir = SCREENSHOTS_PRINT_DIR if SCREENSHOTS_PRINT_DIR.exists() else SCREENSHOTS_RAW_DIR
    shot_captions = {
        "01_launch_pad": "Ракета-носитель Mariner-9 на стартовом столе перед запуском",
        "02_ascent_kerbin": "Выведение с Кербина на полной тяге с нулевым углом атаки (высота 12 км)",
        "03_mariner9_deployed": "Отделение зонда «Маринер-9» (1182,5 кг, Δv = 1725 м/с) от разгонного блока",
        "04_duna_capture_burn": "Тормозной импульс выхода на орбиту Дюны DOI (Δv = 805,5 м/с)",
        "05_duna_orbit": "Установившаяся орбита АМС «Маринер-9» вокруг Дюны (229,9 × 1687,2 км)",
    }
    if shot_dir.exists():
        imgs = sorted(p for p in shot_dir.iterdir() if p.suffix.lower() in (".jpg", ".png"))
        for idx, img in enumerate(imgs[:5], 1):
            desc = shot_captions.get(img.stem, f"Этап полёта в KSP ({img.stem})")
            _add_figure(doc, img, f"Рисунок 4.{idx} — {desc}", width_cm=14.4)

    # === Глава 5 (Андрей П.) ===
    _h1(doc, "Глава 5. Сравнение расчётов, симуляции KSP и запуска NASA", author="Андрей П. (аналитик)")
    _h2(doc, "5.1. Верификация модели Python против данных NASA (1971)")
    _p(
        doc,
        "Сначала проверена точность самой расчётной модели на исторических датах миссии NASA "
        "(30 мая — 14 ноября 1971 года). Результаты сопоставления сведены в таблице 5.1.",
    )
    if nasa_df is not None:
        _add_table(
            doc,
            ["Параметр", "Ед.", "NASA 1971", "Модель Python (RK4)", "Отклонение, %"],
            [
                [
                    str(r["Параметр"]),
                    str(r["Ед."]),
                    f"{r['NASA_1971']:g}",
                    f"{r['Модель_Python']:g}",
                    f"{r['Отклонение_%']:+.2f}%",
                ]
                for _, r in nasa_df.iterrows()
            ],
            caption="Таблица 5.1 — Сравнение расчётной модели Python с реальным запуском NASA «Маринер-9» (1971)",
            font_pt=9.1,
        )
    _p(
        doc,
        "Расчётные значения C₃ (−0,40%), импульса отлёта Δv_TMI (−0,06%), гелиоцентрического пути "
        "(+0,38%), расхода топлива при захвате (+0,19%) и периода начальной орбиты (−0,33%) практически "
        "совпадают с телеметрией NASA. Отклонение по Δv_MOI (−5,40%) объясняется тем, что плоская "
        "модель захвата не учитывает угол склонения подлётной асимптоты и поворот плоскости орбиты "
        "при формировании полярного наклонения 64,4°.",
    )

    _h2(doc, "5.2. Сопоставление модели (Кербин → Дюна) и эксперимента KSP")
    if has_ksp and ksp_sum_df is not None:
        _add_table(
            doc,
            ["Параметр", "Ед.", "Модель Python", "Телеметрия KSP", "Δ абс.", "Δ отн., %"],
            [
                [
                    str(r["Параметр"]),
                    str(r["Ед."]),
                    f"{r['Модель_Python']:g}",
                    f"{r['Эксперимент_KSP']:g}",
                    f"{r['Δ_абс']:+g}",
                    f"{r['Δ_отн_%']:+.2f}%",
                ]
                for _, r in ksp_sum_df.iterrows()
            ],
            caption="Таблица 5.2 — Сводное сравнение расчёта на Python и эксперимента в KSP",
            font_pt=8.9,
        )
        if ksp_err_df is not None and len(ksp_err_df) > 0:
            _add_table(
                doc,
                ["Канал телеметрии", "Ед.", "MAE", "MaxAE", "RMSE", "Отн. ошибка, %"],
                [
                    [
                        str(r["Канал_сравнения"]),
                        str(r["Ед."]),
                        f"{r['MAE']:.3f}",
                        f"{r['MaxAE']:.3f}",
                        f"{r['RMSE']:.3f}",
                        f"{r['Отн_ошибка_%']:.3f}%",
                    ]
                    for _, r in ksp_err_df.iterrows()
                ],
                caption="Таблица 5.3 — Поточечные погрешности модели относительно телеметрии KSP",
                font_pt=9.1,
            )

    _add_figure(
        doc,
        PLOTS_DIR / "compare_kerbin_ascent.png",
        "Рисунок 5.1 — Выведение ракеты Mariner-9 с Кербина: расчёт RK4 и телеметрия KSP",
    )
    _add_figure(
        doc,
        PLOTS_DIR / "compare_duna_orbit.png",
        "Рисунок 5.2 — Установившаяся орбита Дюны (RK4 vs KSP) и безразмерное сравнение с орбитой вокруг Марса",
    )

    _h2(doc, "5.3. Безразмерное подобие и причины расхождений")
    if sim_df is not None:
        _add_table(
            doc,
            list(sim_df.columns),
            [[str(val) for val in row] for _, row in sim_df.iterrows()],
            caption="Таблица 5.4 — Безразмерные критерии подобия (NASA 1971, Python и KSP)",
            font_pt=9.0,
        )
    _add_figure(
        doc,
        PLOTS_DIR / "compare_nasa_vs_ksp_similarity.png",
        "Рисунок 5.3 — Отклонения модели от данных NASA 1971 (слева) и безразмерные критерии подобия (справа)",
    )
    _p(
        doc,
        "На орбитальных участках в вакууме модель RK4 и симуляция KSP совпадают с высокой точностью: "
        "средняя абсолютная ошибка по гелиоцентрическому расстоянию составляет 0,025 млн км (0,141%), "
        "по скорости в перелёте — 11,5 м/с (0,138%), по конечной массе на орбите Дюны — 1,5 кг (0,17%), "
        "а скорость вдоль витка вокруг Дюны совпадает с интегралом живых сил (вис-вива) до 0,000 м/с. "
        "Более заметное отличие на атмосферном участке выведения (высота MAE = 1,16 км, масса на "
        "опорной орбите −13,8%) объясняется тем, что в KSP автопилот шёл по более крутой траектории с "
        "нулевым углом атаки (ради устойчивости высокого обтекателя) и расходовал больше топлива на "
        "импульс циркуляризации (1361 м/с против расчётных 858 м/с), а также трансзвуковым пиком "
        "сопротивления в аэродинамической модели игры.",
    )
    _p(
        doc,
        "Безразмерное сравнение доказывает физическое подобие виртуальной и реальной миссий: отношение "
        "орбит планет a₂/a₁ совпадает до 0,02% (1,5237 и 1,5240), гомановский фазовый угол — до 0,05% "
        "(44,34° и 44,36°), обе миссии прошли по ускоренной траектории 1-го типа с почти одинаковым "
        "отношением T_пер/T_H (0,645 у NASA и 0,637 в KSP), безразмерный апоцентр орбиты захвата "
        "r_a/R_пл совпал до 0,03% (6,275 и 6,273), а орбита у Дюны получила высокое картографическое "
        "наклонение 72,8° (у «Маринер-9» — 64,4°).",
    )

    # === Заключение ===
    _h1(doc, "Заключение", author="вся команда (Егор, Андрей П., Андрей Б., Тимофей)")
    _p(
        doc,
        "Поставленные задачи выполнены в полном объёме. Изучено устройство и хронология полёта АМС "
        "NASA «Маринер-9» (1971), составлены физико-математические модели всех этапов перелёта и "
        "реализован численный алгоритм на языке Python (решатель Ламберта и интегратор RK4, проверено "
        "14 модульными тестами pytest).",
    )
    _p(
        doc,
        "Расчёт реального перелёта Земля → Марс 1971 года воспроизвёл ключевые показатели NASA "
        "(энергию C₃, Δv_TMI, длину пути, расход топлива MOI и период орбиты) с погрешностью 0,06–0,40%. "
        "В Kerbal Space Program с помощью модели Mariner-9.craft и разработанного kRPC-автопилота "
        "проведён полный автоматический полёт Кербин → Дюна с отделением АМС, раскрытием солнечных "
        "панелей, коррекцией TCM-1 и захватом на орбиту 229,9 × 1687,2 км. На межпланетной дуге и на "
        "орбите Дюны расхождения между численной моделью и телеметрией KSP не превысили 0,14–0,17%, "
        "а совпадение безразмерных критериев подтвердило корректность виртуального воссоздания миссии.",
    )

    # === Список источников ===
    _h1(doc, "Список источников")
    refs = [
        "1. NASA NSSDCA. Mariner 9 (1971-051A). URL: https://nssdc.gsfc.nasa.gov/nmc/spacecraft/display.action?id=1971-051A",
        "2. Jet Propulsion Laboratory. Mariner Mars 1971 Project Final Report (Vol. I–V), NASA TR 32-1550. — Pasadena: JPL, 1973.",
        "3. Curtis H. D. Orbital Mechanics for Engineering Students. 4th ed. — Butterworth-Heinemann, 2020.",
        "4. Bate R. R., Mueller D. D., White J. E. Fundamentals of Astrodynamics. 2nd ed. — Dover Publications, 2020.",
        "5. Балк М. Б., Дёмин В. Г., Куницын А. Л. Сборник задач по небесной механике и космодинамике. — М.: Наука, 1972.",
        "6. Kerbal Space Program Wiki. Kerbin & Duna. URL: https://wiki.kerbalspaceprogram.com/",
        "7. Документация kRPC (Remote Procedure Call Server for KSP). URL: https://krpc.github.io/krpc/",
    ]
    for r in refs:
        _p(doc, r, indent=False)

    # === Приложение А ===
    _h1(doc, "Приложение А. Состав программных и видеоматериалов", author="Тимофей, Андрей Б.")
    _p(
        doc,
        "Исходный код, модель Mariner-9.craft, файлы телеметрии CSV, 7 графиков, 5 скриншотов, "
        "2D-анимация перелёта (output/video/mariner9_trajectory.gif) и видеозапись прогона в KSP "
        "(output/video/ksp_mariner9_flight.mp4, HD 720p) воспроизводятся следующими командами:",
        indent=False,
    )
    cmds = (
        "pip install -r requirements.txt\n"
        "python -m pytest -v                        # 14 модульных тестов\n"
        "python -m mariner9 simulate                # численный расчёт моделей\n"
        "python scripts/run_ksp_mission.py          # автополёт в KSP + телеметрия и видео\n"
        "python scripts/prepare_screenshots.py      # подготовка скриншотов для печати\n"
        "python -m mariner9 compare                 # таблицы погрешностей и 7 графиков\n"
        "python -m mariner9 animate                 # 2D-анимация перелёта (GIF)\n"
        "python scripts/build_report.py             # сборка отчёта DOCX\n"
        "python scripts/build_presentation.py       # сборка презентации PPTX"
    )
    p_code = doc.add_paragraph()
    p_code.paragraph_format.first_line_indent = Cm(0)
    rc = p_code.add_run(cmds)
    rc.font.name = "Courier New"
    rc.font.size = Pt(9.8)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(REPORT_PATH))
    print(f"Отчёт сохранён: {REPORT_PATH}")
    return REPORT_PATH


if __name__ == "__main__":
    build_report()
