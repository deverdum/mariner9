"""Генератор итогового отчёта в формате DOCX (`output/Отчёт_Маринер_9.docx`).

Оформлен в строгом академическом стиле МАИ (Институт № 8, Кафедра 806)
с распределением разделов между четырьмя участниками команды:
  - Егор — тимлид, инженер-математик, инженер KSP
  - Андрей Б. — инженер-программист
  - Тимофей — инженер-программист
  - Андрей П. — аналитик

Расчётная база отчёта: формула Циолковского, уравнение вис-вива, выход на опорную
орбиту по параболе и активный сход с орбиты по формуле схода с учётом физических
ограничений KSP. Историческая миссия NASA «Маринер-9» (1971) используется как
ориентир архитектуры полёта, а численная верификация проводится строго между
расчётной моделью Python и телеметрией KSP в системе Кербин — Дюна.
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


def _shot(stem: str) -> Path:
    p_jpg = SCREENSHOTS_PRINT_DIR / f"{stem}.jpg"
    if p_jpg.exists():
        return p_jpg
    return SCREENSHOTS_RAW_DIR / f"{stem}.png"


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

    meta_tbl = doc.add_table(rows=1, cols=2)
    meta_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    c_l, c_r = meta_tbl.rows[0].cells
    c_l.width = Cm(7.0)
    c_r.width = Cm(9.5)
    p_r = c_r.paragraphs[0]
    p_r.paragraph_format.first_line_indent = Cm(0)
    p_r.paragraph_format.line_spacing = 1.25
    p_r.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_r.add_run(
        "Выполнила команда студентов группы [укажите группу]:\n"
        "  • Егор — тимлид, инженер-математик, инженер KSP\n"
        "  • Андрей Б. — инженер-программист\n"
        "  • Тимофей — инженер-программист\n"
        "  • Андрей П. — аналитик\n\n"
        "Проверил:\n"
        "преподаватель кафедры 806 ____________________"
    ).font.size = Pt(11.5)

    for _ in range(3):
        doc.add_paragraph()

    p_city = doc.add_paragraph()
    p_city.paragraph_format.first_line_indent = Cm(0)
    p_city.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_city.add_run("Москва, 2026").font.size = Pt(12)


def _build_toc_and_roles(doc: Document) -> None:
    _h1(doc, "СОДЕРЖАНИЕ", page_break=True)
    toc_rows = [
        ("Введение и распределение обязанностей в команде", "Егор (тимлид)"),
        ("1. Исторический ориентир: миссия NASA «Маринер-9» (1971)", "Андрей П. (аналитик)"),
        ("2. Физическая модель KSP и расчётные формулы полёта", "Егор (инженер-математик)"),
        ("3. Программная реализация расчёта и моделирования на Python", "Андрей Б. (инженер-программист)"),
        ("4. Конструкция Mariner-9.craft и автоматизация полёта в KSP", "Егор (4.1), Тимофей (4.2–4.3)"),
        ("5. Верификация модели Python по телеметрии KSP и анализ погрешностей", "Андрей П. (аналитик)"),
        ("Заключение", "Вся команда"),
        ("Список использованных источников", "Андрей П."),
        ("Приложение А. Структура репозитория и команды воспроизведения", "Тимофей, Андрей Б."),
    ]
    for title, owner in toc_rows:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(3)
        r1 = p.add_run(title)
        r1.font.size = Pt(12)
        r2 = p.add_run(f"   —   {owner}")
        r2.font.size = Pt(10.5)
        r2.font.italic = True
        r2.font.color.rgb = MUTED

    _add_table(
        doc,
        ["Участник", "Роль в проекте", "Разделы отчёта и презентации", "Выполненные инженерные задачи"],
        [
            [
                "Егор",
                "Тимлид, инженер-математик, инженер KSP",
                "Введение, Глава 2, подразд. 4.1; слайды 1–2, 4–5, 12",
                "Постановка задачи, учёт ограничений физики KSP, вывод формул (Циолковского, вис-вива, парабола выведения, сход), сборка Mariner-9.craft",
            ],
            [
                "Андрей Б.",
                "Инженер-программист",
                "Глава 3, Приложение А; слайды 6–7",
                "Расчётный пакет mariner9 (physics.py, model.py, plots.py, animate.py), 17 модульных тестов pytest, расчётные графики и GIF-анимация",
            ],
            [
                "Тимофей",
                "Инженер-программист",
                "Подразд. 4.2–4.3, Приложение А; слайды 8–9",
                "Автопилот kRPC (flight.py): параболический тангаж, подавление раскачки вектора тяги, перелёт, TCM-1, захват DOI, расчёт схода, запись HD-видео",
            ],
            [
                "Андрей П.",
                "Аналитик",
                "Глава 1, Глава 5, Литература; слайды 3, 10–11",
                "Анализ ориентира NASA «Маринер-9» (1971), обработка телеметрии KSP, проверка формул Циолковского и вис-вива (MAE, MaxAE, RMSE)",
            ],
        ],
        "Таблица 0.1 — Распределение ответственности и вклада участников команды",
        font_pt=9.0,
    )


def _fmt_df_rows(df: pd.DataFrame) -> tuple[list[str], list[list[str]]]:
    headers = [str(c).replace("_", " ") for c in df.columns]
    rows: list[list[str]] = []
    for _, row in df.iterrows():
        cells = []
        for val in row:
            if pd.isna(val):
                cells.append("—")
            elif isinstance(val, float):
                cells.append(f"{val:.3f}".rstrip("0").rstrip("."))
            else:
                cells.append(str(val))
        rows.append(cells)
    return headers, rows


def build_report() -> Path:
    doc = Document()
    _configure_styles(doc)

    meta_path = TELEMETRY_DIR / "ksp_mission_meta.json"
    ksp_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    nasa_orient_df = pd.read_csv(TABLES_DIR / "nasa_orientation.csv")
    budget_df = pd.read_csv(TABLES_DIR / "tsiolkovsky_budget.csv")
    burns_df = pd.read_csv(TABLES_DIR / "tsiolkovsky_burns_check.csv")
    ksp_vs_df = pd.read_csv(TABLES_DIR / "ksp_vs_model.csv")
    err_df = pd.read_csv(TABLES_DIR / "ksp_error_metrics.csv")
    deorb_df = pd.read_csv(TABLES_DIR / "duna_deorbit_table.csv")

    _build_title_page(doc)
    _build_toc_and_roles(doc)

    # ==================== ВВЕДЕНИЕ ====================
    _h1(doc, "ВВЕДЕНИЕ", author="Егор (тимлид, инженер-математик, инженер KSP)", page_break=True)
    _p(
        doc,
        "Автоматическая межпланетная станция NASA «Маринер-9» (1971 г.) стала первым в истории "
        "искусственным спутником другой планеты. Архитектура этой миссии — выведение на опорную "
        "орбиту, разгон на межпланетную траекторию, коррекция подлёта и торможение собственной "
        "двигательной установкой для выхода на вытянутую научную орбиту — до сих пор служит "
        "базовым ориентиром при проектировании орбитальных миссий к планетам земной группы.",
    )
    _p(
        doc,
        "Цель настоящей работы — спроектировать полёт виртуального аналога станции «Маринер-9» "
        "в среде Kerbal Space Program (система Кербин — Дюна), описать все его этапы строгими "
        "аналитическими и численными формулами небесной механики, выполнить автоматизированный "
        "полёт под управлением автопилота kRPC и проверить совпадение расчётной модели Python "
        "с фактической телеметрией симуляции.",
    )
    _p(
        doc,
        "Принципиальной особенностью работы является физическая корректность сопоставлений. "
        "Планетная система KSP имеет масштаб приблизительно 1:10 относительно Солнечной системы "
        "и ряд встроенных упрощений (отсутствие деградации орбит за пределами атмосферы, "
        "сферическая гравитация без гармоники J₂, метод склеенных конических сечений). Поэтому "
        "исторический полёт 1971 года используется строго как архитектурный ориентир миссии, "
        "а не для формального вычисления «процента ошибки» между Землёй и Кербином. Количественная "
        "верификация (MAE, MaxAE, RMSE, относительные отклонения) выполняется исключительно между "
        "математической моделью на Python и реальным экспериментом в KSP, построенными в одной "
        "и той же физической среде.",
    )
    _p(
        doc,
        "Для достижения цели решены шесть задач: (1) изучена конструкция и баллистическая схема "
        "«Маринер-9» как ориентир для проектирования; (2) сформулирована физико-математическая "
        "модель на базе формулы Циолковского, уравнения вис-вива, параболического выведения на "
        "орбиту и формулы активного схода с орбиты; (3) реализован расчётный пакет Python с "
        "покрытием модульными тестами; (4) создана ракета Mariner-9.craft и выполнен полностью "
        "автоматический полёт в KSP 1.12.5 с записью телеметрии и видео; (5) проведена прямая "
        "проверка формул по телеметрии симуляции; (6) подготовлены отчёт, презентация и "
        "графические материалы.",
    )

    # ==================== ГЛАВА 1 ====================
    _h1(
        doc,
        "1. ИСТОРИЧЕСКИЙ ОРИЕНТИР: МИССИЯ NASA «МАРИНЕР-9» (1971)",
        author="Андрей П. (аналитик)",
        page_break=True,
    )
    _h2(doc, "1.1. Конструкция станции и баллистическая схема полёта")
    _p(
        doc,
        "Станция «Маринер-9» (Mariner Mars 71, JPL/NASA) была запущена 30 мая 1971 года с "
        "космодрома на мысе Канаверал ракетой-носителем Atlas SLV-3C с разгонным блоком "
        "Centaur D. Основу корпуса составляла восьмиугольная магниевая рама с четырьмя "
        "раскрываемыми панелями солнечных батарей, параболической антенной высокого усиления "
        "и маршевым ЖРД тягой 1334 Н (удельный импульс около 284 с), предназначенным для "
        "коррекций курса и тормозного импульса при выходе на орбиту Марса.",
    )
    _p(
        doc,
        "Стартовая масса станции после отделения от блока Centaur составляла 997,9 кг, из которых "
        "439,1 кг (44,0 %) приходилось на топливо для орбитального маневрирования. Через 167 суток "
        "гелиоцентрического перелёта, 14 ноября 1971 года, маршевый двигатель отработал 915,6 с "
        "и сообщил тормозной импульс Δv = 1600,5 м/с, переведя аппарат на вытянутую орбиту "
        "искусственного спутника Марса (1397 × 17 916 км, эксцентриситет e = 0,633, наклонение "
        "64,4°, период 12,56 ч). После завершения программы в октябре 1972 года станция была "
        "переведена в неактивное состояние; в реальных условиях её орбита постепенно деградирует "
        "под действием разрежённой верхней атмосферы Марса и несферичности гравитационного поля.",
    )

    _add_table(
        doc,
        ["Характеристика", "Значение (NASA, 1971)", "Роль в проектировании аналога в KSP"],
        [
            ["Ракета-носитель", "Atlas SLV-3C / Centaur D", "Две разгонные ступени: Vector (ст. 1) + Skipper (ст. 2)"],
            ["Стартовая масса АМС", "997,9 кг (44,0 % топлива)", "АМС Mariner-9.craft: 1182,5 кг (42,3 % топлива)"],
            ["Энергопитание и связь", "4 панели СБ, антенна ВУ", "4 панели OX-4L, антенна RA-15, корпус OKTO"],
            ["Тип перелёта", "Гелиоцентрическая дуга типа I", "Гелиоцентрический перелёт Кербин → Дюна типа I"],
            ["Коррекция курса", "TCM-1 (5 июня 1971, 6,73 м/с)", "Коррекция TCM-1 в SOI Солнца (29,1 м/с)"],
            ["Рабочая орбита", "Вытянутый эллипс (e = 0,633, i = 64,4°)", "Вытянутый эллипс у Дюны (e = 0,570, i = 72,8°)"],
            ["Завершение миссии", "Естественная деградация орбиты", "В KSP деградации нет → активный сход по формуле схода"],
        ],
        "Таблица 1.1 — Исторические параметры «Маринер-9» как ориентир архитектуры проекта",
        font_pt=9.2,
    )

    _add_figure(
        doc,
        PLOTS_DIR / "diagram_mariner9_spacecraft.png",
        "Рисунок 1.1 — Компоновочная схема исторического прототипа «Маринер-9» (ориентир) "
        "и спроектированной ракеты-носителя с АМС Mariner-9.craft в KSP",
        width_cm=15.6,
    )

    _h2(doc, "1.2. Границы применимости сопоставления с реальным запуском")
    _p(
        doc,
        "При переносе миссии в Kerbal Space Program изменяются фундаментальные астрономические "
        "константы: радиус Кербина (600 км) в 10,6 раза меньше радиуса Земли (6371 км), радиус "
        "Дюны (320 км) в 10,6 раза меньше радиуса Марса (3389,5 км), а гравитационный параметр "
        "Солнца (Кербола) в 113 000 раз меньше реального. В результате орбитальные скорости в KSP "
        "примерно в 3,3–3,5 раза ниже земных, а длительность перелёта составляет около 48–60 "
        "земных суток вместо 167 суток.",
    )
    _p(
        doc,
        "Следовательно, прямое численное вычитание параметров KSP из телеметрии NASA 1971 года "
        "физически некорректно и не доказывает точность алгоритмов. Историческая миссия задаёт "
        "последовательность этапов, компоновочные пропорции и класс целевой орбиты (таблица 1.2), "
        "тогда как строгая проверка формул выполняется путём сопоставления модели Python и "
        "симуляции KSP в единой системе Кербин — Дюна.",
    )
    h_or, r_or = _fmt_df_rows(nasa_orient_df)
    _add_table(
        doc,
        h_or,
        r_or,
        "Таблица 1.2 — Соответствие этапов исторического ориентира NASA и реализации в KSP",
        font_pt=9.0,
    )

    # ==================== ГЛАВА 2 ====================
    _h1(
        doc,
        "2. ФИЗИЧЕСКАЯ МОДЕЛЬ KSP И РАСЧЁТНЫЕ ФОРМУЛЫ ПОЛЁТА",
        author="Егор (тимлид, инженер-математик, инженер KSP)",
        page_break=True,
    )

    _h2(doc, "2.1. Особенности и ограничения физической модели KSP")
    _p(
        doc,
        "Чтобы расчётная модель точно соответствовала поведению космического аппарата в симуляторе "
        "Kerbal Space Program 1.12.5, необходимо явно зафиксировать физические допущения, "
        "заложенные в движок игры, и их отличия от реального космоса:",
    )
    _p(
        doc,
        "1) Отсутствие деградации орбит за пределами атмосферы. Атмосфера планет в KSP имеет "
        "строгую верхнюю границу (70 км у Кербина и 50 км у Дюны), выше которой плотность газа "
        "тождественно равна нулю (ρ ≡ 0). Вследствие этого спутник на любой орбите с перицентром "
        "выше 50 км над Дюной не испытывает аэродинамического торможения и сохраняет элементы "
        "орбиты бесконечно долго. Для прекращения существования станции на орбите требуется "
        "активный тормозной импульс схода, переводящий перицентр ниже границы атмосферы.",
        indent=False,
    )
    _p(
        doc,
        "2) Сферическая гравитация (отсутствие гармоники J₂ и масконов). Гравитационное поле "
        "каждого небесного тела описывается потенциалом материальной точки U = −μ/r. Отсутствуют "
        "вековая прецессия линии узлов и линии апсид, а также локальные гравитационные аномалии.",
        indent=False,
    )
    _p(
        doc,
        "3) Метод склеенных конических сечений (Patched Conics). В каждый момент времени аппарат "
        "притягивается только одним центральным телом, в сфере действия (SOI) которого он находится "
        "(R_SOI Кербина = 84 159 км, Дюны = 47 922 км). Отсутствуют возмущения N тел, влияние "
        "спутника Айк вне его SOI, точки Лагранжа и давление солнечного излучения.",
        indent=False,
    )
    _p(
        doc,
        "4) Жёсткое тело и идеальное топливо. В базовом KSP отсутствует выкипание криогенных "
        "компонентов и перетекание топлива в баках, но учитываются конечная продолжительность "
        "работы двигателей, поворот вектора тяги (гимбал) и падение удельного импульса в плотных "
        "слоях атмосферы.",
        indent=False,
    )

    _add_table(
        doc,
        ["Тело KSP", "μ, м³/с²", "Радиус R, км", "Граница атм., км", "R_SOI, км", "Орбита (a, млн км; e)"],
        [
            ["Кербол (Солнце)", "1,17233×10¹⁸", "261 600", "600", "∞", "Центральное тело"],
            ["Кербин", "3,53160×10¹²", "600,0", "70,0 (ρ=0 выше)", "84 159", "a = 13,5998; e = 0,0000"],
            ["Дюна", "3,01363×10¹¹", "320,0", "50,0 (ρ=0 выше)", "47 922", "a = 20,7262; e = 0,0510"],
        ],
        "Таблица 2.1 — Астрономические константы системы Кербин — Дюна (KSP 1.12.5)",
        font_pt=9.2,
    )

    _h2(doc, "2.2. Формула Циолковского и массовый бюджет ступеней")
    _p(
        doc,
        "Основным уравнением реактивного движения для расчёта запаса характеристической скорости "
        "каждой ступени ракеты и расхода топлива на активные манёвры служит формула Циолковского:",
    )
    _formula(doc, "Δv = I_уд · g₀ · ln(m₀ / m_k)", "2.1")
    _p(
        doc,
        "где I_уд — удельный импульс двигателя (с), g₀ = 9,80665 м/с² — стандартное ускорение "
        "свободного падения, m₀ и m_k — начальная и конечная масса аппарата до и после импульса. "
        "Из (2.1) непосредственно следуют расчётная масса затраченного топлива и длительность "
        "работы двигателя с постоянной тягой F:",
    )
    _formula(doc, "m_т = m₀ · [1 − exp(−Δv / (I_уд · g₀))],     t_имп = m_т · I_уд · g₀ / F", "2.2")
    _p(
        doc,
        "В вакууме для малотягового двигателя Spark (20 кН, I_уд = 320 с) формула (2.2) даёт "
        "фактический расход топлива с погрешностью менее 0,05 %, поскольку время манёвра невелико "
        "по сравнению с периодом орбиты, а тяга ориентирована строго вдоль вектора манёвра.",
    )

    _h2(doc, "2.3. Уравнение вис-вива и орбитальные манёвры")
    _p(
        doc,
        "В рамках модели Patched Conics движение аппарата на каждом пассивном участке описывается "
        "невозмущённой задачей двух тел, ключевым энергетическим соотношением которой является "
        "уравнение вис-вива (интеграл энергии):",
    )
    _formula(doc, "v(r) = √[ μ · (2/r − 1/a) ]", "2.3")
    _p(
        doc,
        "где r — текущее расстояние до центра притягивающего тела, a — большая полуось орбиты "
        "(a > 0 для эллипса, a → ∞ для параболы, a < 0 для гиперболы). Из уравнения (2.3) "
        "непосредственно определяются первая и вторая космические скорости на радиусе r:",
    )
    _formula(doc, "v_I(r) = √(μ / r),       v_II(r) = √(2μ / r)", "2.4")
    _p(
        doc,
        "На опорной орбите Кербина высотой h = 100 км (r = 700 км) первая космическая скорость "
        "составляет v_I = 2246,1 м/с, вторая — v_II = 3176,5 м/с. У Дюны на высоте перицентра "
        "h_p = 230 км (r_p = 550 км) v_I = 740,2 м/с, v_II = 1046,8 м/с.",
    )
    _p(
        doc,
        "Уравнение вис-вива связывает все основные манёвры перелёта. При переходе с круговой "
        "орбиты Кербина радиуса r₁ на гелиоцентрический эллипс с полуосью a_пер = (r₁ + r₂)/2 "
        "гиперболический избыток скорости на границе SOI равен v_∞,1 = v_пер(r₁) − v_Керб. "
        "С учётом эффекта Оберта скорость в перицентре гиперболы ухода на опорной орбите радиуса "
        "r_оп и импульс отлёта TDI вычисляются по (2.3) как:",
    )
    _formula(doc, "v_p,TDI = √(v_∞,1² + 2μ_К / r_оп),     Δv_TDI = v_p,TDI − √(μ_К / r_оп)", "2.5")
    _p(
        doc,
        "Аналогично при входе в сферу действия Дюны с избытком v_∞,2 тормозной импульс захвата "
        "DOI в перицентре r_p целевой эллиптической орбиты с полуосью a_ц = (r_p + r_a)/2 равен:",
    )
    _formula(doc, "Δv_DOI = √(v_∞,2² + 2μ_Д / r_p) − √[ μ_Д · (2/r_p − 1/a_ц) ]", "2.6")
    _p(
        doc,
        "Поскольку орбита Дюны имеет заметный эксцентриситет e = 0,051, в численном расчёте "
        "гелиоцентрический участок дополнительно уточняется решением задачи Ламберта и методом "
        "Рунге — Кутты 4-го порядка (RK4), но энергетическая проверка на каждом витке опирается "
        "именно на уравнение вис-вива (2.3).",
    )

    _h2(doc, "2.4. Выход на опорную орбиту по параболической траектории")
    _p(
        doc,
        "Для плавного и воспроизводимого выведения ракеты сквозь плотную атмосферу Кербина "
        "(высота 70 км) до опорной орбиты h_a = 100 км принята геометрическая траектория в виде "
        "ветви параболы, вершина которой (dh/dx = 0, угол тангажа θ = 0°) расположена на целевой "
        "высоте h_a при горизонтальной дальности x_a:",
    )
    _formula(doc, "h(x) = h_a · [ 1 − (1 − x / x_a)² ],     0 ≤ x ≤ x_a", "2.7")
    _p(
        doc,
        "Дифференцируя уравнение параболы (2.7) по горизонтальной дальности x и выражая "
        "(1 − x/x_a) = √(1 − h/h_a), получаем аналитический закон управления углом тангажа θ(h) "
        "как функцию текущей высоты полёта:",
    )
    _formula(doc, "tan θ(h) = dh/dx = (2 h_a / x_a) · √(1 − h / h_a)", "2.8")
    _p(
        doc,
        "При старте (h = 0) угол наклона максимален и с ростом высоты монотонно убывает до нуля "
        "в вершине параболы (h = h_a), обеспечивая горизонтальный разгон в разрежённых слоях. "
        "В реальной атмосфере Кербина закон (2.8) применяется после короткого вертикального участка "
        "до скорости ~75 м/с (для безопасного отрыва от стартового стола и устойчивости на малых "
        "скоростях). По достижении апоцентра h_a = 100 км аппарат движется по эллиптической "
        "траектории с перицентром внутри планеты; завершающий импульс циркуляризации Δv_circ "
        "вычисляется по уравнению вис-вива (2.3):",
    )
    _formula(doc, "Δv_circ = √(μ_К / r_a) − v_a", "2.9")
    _p(
        doc,
        "где r_a = R_К + h_a, а v_a — скорость аппарата в вершине параболы перед включением "
        "второй ступени на доразгон.",
    )

    _h2(doc, "2.5. Сход с орбиты Дюны по формуле схода")
    _p(
        doc,
        "В отличие от реального Марса, где остаточная экзосфера вызывает постепенное торможение "
        "спутника, в KSP орбита 229,9 × 1687,2 км вокруг Дюны абсолютно стабильна. Поэтому для "
        "утилизации или входа станции в атмосферу Дюны (h_атм = 50 км) необходимо выполнить "
        "активный тормозной манёвр в апоцентре r_a (где скорость минимальна, а затраты Δv "
        "наименьшие). Формула схода получается из уравнения вис-вива (2.3) как разность "
        "скоростей исходной орбиты (полуось a_исх = (r_p + r_a)/2) и переходного эллипса схода "
        "(полуось a_сх = (r_вх + r_a)/2, где r_вх = R_Д + h_вх < R_Д + 50 км):",
    )
    _formula(doc, "Δv_сход = √[ μ_Д · (2/r_a − 1/a_исх) ] − √[ μ_Д · (2/r_a − 2/(r_a + r_вх)) ]", "2.10")
    _p(
        doc,
        "Время пассивного снижения от апоцентра до точки входа в атмосферу приближённо равно "
        "половине периода эллипса схода T_сх / 2 = π · √(a_сх³ / μ_Д), а требуемая масса топлива "
        "определяется подстановкой Δv_сход в формулу Циолковского (2.2). Расчётная схема всех "
        "четырёх участков миссии представлена на рисунке 2.1.",
    )

    _add_figure(
        doc,
        PLOTS_DIR / "diagram_mission_profile.png",
        "Рисунок 2.1 — Расчётная схема четырёх этапов полёта: а) выход по параболе h(x); "
        "б) гелиоцентрический перелёт; в) гиперболический уход из SOI; г) захват DOI и сход по формуле схода",
        width_cm=15.6,
    )

    # ==================== ГЛАВА 3 ====================
    _h1(
        doc,
        "3. ПРОГРАММНАЯ РЕАЛИЗАЦИЯ РАСЧЁТА И МОДЕЛИРОВАНИЯ НА PYTHON",
        author="Андрей Б. (инженер-программист)",
        page_break=True,
    )

    _h2(doc, "3.1. Архитектура пакета mariner9 и модульное тестирование")
    _p(
        doc,
        "Математическая модель, алгоритмы построения графиков и автопилот kRPC объединены в "
        "модульный Python-пакет mariner9 (Python 3.9+, NumPy, SciPy, Pandas, Matplotlib, Pillow, "
        "kRPC). Все физические расчёты отделены от кода симулятора, что позволяет выполнять их "
        "автономно и проверять автоматическими тестами:",
    )
    _add_table(
        doc,
        ["Модуль пакета", "Назначение и реализованные формулы"],
        [
            ["mariner9/constants.py", "Параметры тел Кербин/Дюна/Кербол, характеристики ступеней Mariner-9.craft и справка по прототипу NASA 1971"],
            ["mariner9/physics.py", "Формула Циолковского, уравнение вис-вива, космические скорости, парабола выведения h(x) и θ(h), формула схода Δv_сход, задача Ламберта, RK4"],
            ["mariner9/model.py", "Расчёт массового бюджета ступеней, 2D-симуляция параболического выведения, гелиоцентрический перелёт, модель активного схода с орбиты Дюны"],
            ["mariner9/flight.py", "Автопилот kRPC: параболический тангаж, ограничение гимбала, перелёт, TCM-1, захват DOI, планировщик схода plan_deorbit"],
            ["mariner9/compare.py", "Верификация Python ↔ KSP: расчёт MAE, MaxAE, RMSE, проверка формулы Циолковского на манёврах, экспорт CSV-таблиц"],
            ["mariner9/plots.py, animate.py", "Генерация 6 академических графиков (240 dpi) и светлой 2-панельной GIF-анимации перелёта и схода"],
        ],
        "Таблица 3.1 — Состав программного пакета mariner9",
        font_pt=9.2,
    )
    _p(
        doc,
        "Корректность вычислительного ядра проверена набором из 17 автоматических модульных "
        "тестов в файле tests/test_model.py (pytest): проверяются обратимость формулы Циолковского, "
        "равенство v_II = √2 · v_I, точность решения уравнения Кеплера и задачи Ламберта, "
        "сохранение энергии в интеграторе RK4, граничные условия параболы выведения h(0) = 0, "
        "h(x_a) = h_a, θ(h_a) = 0°, а также монотонность и топливный запас формулы схода с орбиты "
        "Дюны. Все 17 тестов пройдены успешно без ошибок и предупреждений.",
    )

    _h2(doc, "3.2. Расчёт запаса Δv по формуле Циолковского")
    _p(
        doc,
        "По фактическим массам компонентов ракеты Mariner-9.craft выполнен расчёт "
        "характеристической скорости каждой ступени по формуле Циолковского (2.1). Суммарный "
        "запас скорости составляет 7629,6 м/с, что с достаточным резервом покрывает выведение "
        "на опорную орбиту Кербина (~3450 м/с с учётом гравитационных и аэродинамических потерь), "
        "отлёт к Дюне (~1100 м/с), коррекцию TCM-1 (~30 м/с), захват DOI (~805 м/с) и последующий "
        "активный сход с орбиты (~46 м/с).",
    )
    h_b, r_b = _fmt_df_rows(budget_df)
    _add_table(
        doc,
        h_b,
        r_b,
        "Таблица 3.2 — Бюджет характеристической скорости Mariner-9.craft по формуле Циолковского",
        font_pt=9.0,
    )

    _h2(doc, "3.3. Моделирование параболического выведения и схода с орбиты Дюны")
    _p(
        doc,
        "Численная модель выведения simulate_kerbin_ascent интегрирует уравнения движения "
        "переменной массы в атмосфере Кербина (масштаб высот H = 5600 м, аэродинамическое "
        "сопротивление пропорционально ρv²/2) с управлением углом тангажа по параболическому "
        "закону (2.8) при параметрах h_a = 100 км, x_a = 135 км. Модель выводит аппарат на "
        "орбиту 100,1 × 100,1 км со скоростью 2245,9 м/с, требуя импульс циркуляризации "
        "Δv_circ = 1246,3 м/с (рисунок 3.1).",
    )

    _add_figure(
        doc,
        PLOTS_DIR / "ascent_parabola_and_ksp.png",
        "Рисунок 3.1 — Выведение Mariner-9.craft на опорную орбиту Кербина: "
        "а) парабола h(x); б) скорость v(t); в) масса m(t); г) программа тангажа θ(h)",
        width_cm=15.6,
    )

    _p(
        doc,
        "Для заключительного этапа миссии выполнен параметрический расчёт схода станции с "
        "фактической рабочей орбиты Дюны (229,9 × 1687,2 км, масса АМС 906,6 кг, остаток "
        "топлива 224,1 кг) по формуле схода (2.10) для целевых высот перицентра входа "
        "h_вх от 40 до 0 км (внутри 50-километровой атмосферы). Результаты сведены в таблицу 3.3.",
    )
    h_d, r_d = _fmt_df_rows(deorb_df)
    _add_table(
        doc,
        h_d,
        r_d,
        "Таблица 3.3 — Параметрический расчёт активного схода с орбиты Дюны по формуле схода",
        font_pt=8.9,
    )
    _p(
        doc,
        "Для расчётной точки h_вх = 20 км требуемый тормозной импульс в апоцентре составляет "
        "всего Δv_сход = 45,56 м/с (работа двигателя Spark 2,05 с, расход топлива по Циолковскому "
        "13,07 кг из имеющихся 224,1 кг). Через 121,3 мин станция достигает верхней границы "
        "атмосферы Дюны (50 км) со скоростью 1173,7 м/с и затормаживается в атмосфере.",
    )

    # ==================== ГЛАВА 4 ====================
    _h1(
        doc,
        "4. КОНСТРУКЦИЯ MARINER-9.CRAFT И АВТОМАТИЗАЦИЯ ПОЛЁТА В KSP",
        author="Егор (подразд. 4.1), Тимофей (подразд. 4.2–4.3)",
        page_break=True,
    )

    _h2(doc, "4.1. Компоновка и параметры ракеты Mariner-9.craft", author="Егор (инженер KSP)")
    _p(
        doc,
        "Ракета-носитель с межпланетной станцией Mariner-9.craft собрана из стандартных "
        "деталей KSP 1.12.5 без сторонних модов (25 деталей, стартовая масса 63 229,7 кг). "
        "Первая ступень оснащена ЖРД S3 KS-25 Vector (1000 кН, I_уд = 295–315 с) и баком "
        "Jumbo-64 (32 т топлива), что обеспечивает начальную тяговооружённость TWR ≈ 1,61. "
        "Вторая разгонная ступень построена на двигателе RE-I5 Skipper (650 кН, I_уд = 320 с) "
        "с баком X200-32 (16 т топлива) и выполняет циркуляризацию у Кербина, а также отлётный "
        "импульс TDI.",
    )
    _p(
        doc,
        "Третья ступень воспроизводит компоновку станции «Маринер-9»: восьмиугольный корпус "
        "Probodobodyne OKTO, четыре раскрываемые панели солнечных батарей OX-4L, параболическая "
        "антенна дальней связи RA-15, два аккумулятора Z-200, бак FL-T100 (500 кг топлива) и "
        "маршевый двигатель 48-7S Spark (20 кН, I_уд = 320 с). После отделения от второй ступени "
        "масса зонда равна 1182,5 кг, а запас Δv составляет 1725 м/с — почти ровно как у "
        "исторического прототипа (около 1700 м/с).",
    )

    _h2(
        doc,
        "4.2. Алгоритм автопилота kRPC и устранение динамических возмущений",
        author="Тимофей (инженер-программист)",
    )
    _p(
        doc,
        "Полный полёт от стартового стола до устойчивой орбиты вокруг Дюны выполняется одним "
        "сценарием python -m mariner9 fly через сервер kRPC 0.5.4 без ручного вмешательства. "
        "В ходе отладки были выявлены и программно устранены две характерные особенности симулятора:",
    )
    _p(
        doc,
        "1) Раскачка по тангажу из-за избыточного угла отклонения сопла Vector (±10,5°). При "
        "управлении через встроенный автопилот kRPC полная амплитуда гимбала вызывала "
        "автоколебания корпуса в плотной атмосфере. Ограничение гимбала первой ступени до 15 % "
        "от максимума и ввод ограничения угла атаки при скоростном напоре q > 5 кПа полностью "
        "стабилизировали выведение по параболическому закону тангажа (2.8).",
        indent=False,
    )
    _p(
        doc,
        "2) Ограничение ускорения времени на низкой орбите (не более 50× ниже 120 км). Ожидание "
        "стартового окна к Дюне на орбите заняло бы десятки минут реального времени, поэтому "
        "промотка до оптимального фазового угла выполняется на стартовом столе (до 100 000×) "
        "непосредственно перед запуском.",
        indent=False,
    )
    _p(
        doc,
        "После выхода на опорную орбиту автопилот рассчитывает трёхмерный узел отлёта TDI "
        "(оптимизация проградной, нормальной компонент и времени старта по реальному сближению "
        "с SOI Дюны), выполняет импульс, отделяет АМС и раскрывает солнечные батареи. На "
        "гелиоцентрической дуге выполняется коррекция TCM-1 для выставления перицентра у Дюны, "
        "а в перицентре подлётной гиперболы — торможение DOI. Кроме того, в автопилот добавлен "
        "режим plan-deorbit, создающий в апоцентре орбиты Дюны манёвренный узел схода по "
        "формуле (2.10).",
    )

    _h2(doc, "4.3. Хронология автоматического полёта в KSP", author="Тимофей (инженер-программист)")
    asc = ksp_meta.get("ascent", {})
    tdi = ksp_meta.get("tdi_burn", {})
    tcm = ksp_meta.get("tcm1", {})
    cap = ksp_meta.get("capture_burn", {})
    dorb = ksp_meta.get("duna_orbit", {})
    _p(
        doc,
        f"В ходе штатного автоматического запуска ракета стартовала массой "
        f"{asc.get('liftoff_mass_kg', 63229.7):.1f} кг, отделила первую ступень на высоте "
        f"{asc.get('stage1_sep_altitude_m', 32236)/1000:.1f} км (t = {asc.get('stage1_sep_time_s', 100.4):.1f} с), "
        f"сбросила обтекатель на t = {asc.get('fairing_sep_time_s', 150.1):.1f} с и вышла на "
        f"опорную орбиту {asc.get('parking_periapsis_m', 93700)/1000:.1f} × "
        f"{asc.get('parking_apoapsis_m', 103468)/1000:.1f} км со скоростью "
        f"{asc.get('parking_speed_m_s', 2247.0):.1f} м/с. Отлётный импульс TDI составил "
        f"{tdi.get('planned_dv_m_s', 1097.0):.1f} м/с (фазовый угол 35,5°), после чего была "
        f"отделена станция массой 1182,5 кг и раскрыты 4 панели солнечных батарей.",
    )
    _p(
        doc,
        f"Коррекция курса TCM-1 ({tcm.get('planned_dv_m_s', 29.1):.1f} м/с, расход топлива "
        f"{tcm.get('fuel_used_kg', 10.75):.2f} кг) направила станцию на расчётный подлёт к Дюне. "
        f"Через {ksp_meta.get('transfer_duration_days', 48.10):.2f} земных суток станция вошла в "
        f"SOI Дюны и выполнила торможение DOI ({cap.get('planned_dv_m_s', 805.5):.1f} м/с за "
        f"{cap.get('burn_duration_s', 49.5):.1f} с, расход {cap.get('fuel_used_kg', 265.18):.2f} кг). "
        f"Итоговая орбита составила {dorb.get('duna_periapsis_m', 229937)/1000:.1f} × "
        f"{dorb.get('duna_apoapsis_m', 1687220)/1000:.1f} км (e = {dorb.get('duna_eccentricity', 0.570):.3f}, "
        f"T = {dorb.get('duna_period_hours', 4.60):.2f} ч, i = {dorb.get('duna_inclination_deg', 72.8):.1f}°), "
        f"конечная масса АМС — {dorb.get('duna_final_mass_kg', 906.56):.2f} кг (остаток топлива 224,1 кг). "
        f"Полёт записан в качестве 720p HD и зафиксирован на рисунках 4.1–4.5.",
    )

    shot_items = [
        ("01_launch_pad", "Рисунок 4.1 — Ракета Mariner-9.craft на стартовом столе Кербина перед запуском"),
        ("02_ascent_kerbin", "Рисунок 4.2 — Активный участок выведения по параболическому закону тангажа"),
        ("03_mariner9_deployed", "Рисунок 4.3 — АМС «Маринер-9» после отделения второй ступени и раскрытия 4 панелей СБ"),
        ("04_transfer_map", "Рисунок 4.4 — Гелиоцентрическая траектория перелёта Кербин → Дюна на карте KSP"),
        ("05_duna_orbit", "Рисунок 4.5 — Рабочая вытянутая орбита станции «Маринер-9» вокруг Дюны (229,9 × 1687,2 км)"),
    ]
    for stem, caption in shot_items:
        _add_figure(doc, _shot(stem), caption, width_cm=14.4)

    # ==================== ГЛАВА 5 ====================
    _h1(
        doc,
        "5. ВЕРИФИКАЦИЯ МОДЕЛИ PYTHON ПО ТЕЛЕМЕТРИИ KSP И АНАЛИЗ ПОГРЕШНОСТЕЙ",
        author="Андрей П. (аналитик)",
        page_break=True,
    )

    _h2(doc, "5.1. Сравнение ключевых параметров полёта: модель Python vs KSP")
    _p(
        doc,
        "Для проверки адекватности математической модели проведено прямое сопоставление расчётов "
        "пакета mariner9 и фактической телеметрии KSP (1827 записанных отсчётов на пяти участках "
        "полёта). В таблице 5.1 представлены интегральные характеристики всех этапов миссии.",
    )
    h_kv, r_kv = _fmt_df_rows(ksp_vs_df)
    _add_table(
        doc,
        h_kv,
        r_kv,
        "Таблица 5.1 — Сопоставление расчётной модели Python и эксперимента KSP (Кербин → Дюна)",
        font_pt=8.9,
    )

    _add_figure(
        doc,
        PLOTS_DIR / "kerbin_duna_transfer_and_doi.png",
        "Рисунок 5.1 — Гелиоцентрический перелёт Кербин → Дюна (RK4 vs телеметрия KSP) "
        "и тормозной манёвр захвата DOI у Дюны",
        width_cm=15.6,
    )

    _h2(doc, "5.2. Прямая проверка формулы Циолковского и уравнения вис-вива")
    _p(
        doc,
        "Отдельно выполнена проверка формулы Циолковского (2.2) на четырёх реальных включениях "
        "двигателей, зафиксированных телеметрией KSP (таблица 5.2). Такой тест позволяет "
        "непосредственно отделить идеальную импульсную механику от гравитационных и угловых потерь "
        "конечного манёвра.",
    )
    h_br, r_br = _fmt_df_rows(burns_df)
    _add_table(
        doc,
        h_br,
        r_br,
        "Таблица 5.2 — Проверка расхода топлива по формуле Циолковского на манёврах KSP",
        font_pt=9.0,
    )
    _p(
        doc,
        "На манёврах собственной ДУ станции (Spark, I_уд = 320 с) совпадение формулы Циолковского "
        "с симулятором практически точное: 10,75 против 10,75 кг на TCM-1 (0,00 %) и 265,16 против "
        "265,18 кг на захвате DOI (+0,01 %). На длительных включениях мощной второй ступени "
        "(Skipper) при циркуляризации и уходе TDI фактический расход топлива превышает идеальный "
        "импульсный расчёт на +4,79 % и +10,12 % соответственно. Это физически закономерно: "
        "во время протяжённого 29–45-секундного включения на низкой орбите вектор тяги отслеживает "
        "поворачивающийся маркер узла, возникают косинусные и гравитационные потери конечного "
        "импульса, а часть тяги расходуется на стабилизацию ориентации.",
    )

    _add_figure(
        doc,
        PLOTS_DIR / "duna_orbit_and_deorbit.png",
        "Рисунок 5.2 — Рабочая орбита Дюны, проверка уравнения вис-вива по телеметрии KSP "
        "и расчёт активного схода с орбиты по формуле схода",
        width_cm=15.6,
    )

    _h2(doc, "5.3. Метрики траекторных погрешностей (MAE, MaxAE, RMSE)")
    _p(
        doc,
        "Для непрерывных временных рядов телеметрии (высота, гелиоцентрическое расстояние, "
        "скорость) вычислены стандартные метрики расхождения между моделью Python и KSP: средняя "
        "абсолютная ошибка (MAE), максимальная абсолютная ошибка (MaxAE), среднеквадратическая "
        "ошибка (RMSE) и относительная ошибка (таблица 5.3, рисунок 5.3).",
    )
    h_er, r_er = _fmt_df_rows(err_df)
    _add_table(
        doc,
        h_er,
        r_er,
        "Таблица 5.3 — Количественные метрики точности модели Python относительно телеметрии KSP",
        font_pt=9.0,
    )
    _p(
        doc,
        "Наиболее показательные результаты верификации:",
        indent=False,
    )
    _p(
        doc,
        "• На рабочей орбите Дюны скорость телеметрии KSP совпадает с уравнением вис-вива (2.3) "
        "с точностью MAE = 0,000 м/с (0,000 %), что подтверждает строго кеплеровый характер "
        "движения в SOI Дюны при отсутствии атмосферной деградации.",
        indent=False,
    )
    _p(
        doc,
        "• На 48-суточном гелиоцентрическом перелёте расхождение между численным интегратором RK4 "
        "и телеметрией KSP составляет всего 0,141 % по гелиоцентрическому расстоянию (MAE = 25 тыс. км) "
        "и 0,138 % по скорости (MAE = 11,5 м/с).",
        indent=False,
    )
    _p(
        doc,
        "• На атмосферном участке выведения средняя ошибка высоты h(t) составляет 0,956 км (2,50 %). "
        "Отклонение фактической траектории h(x) от идеальной геометрической параболы (MAE = 4,36 км) "
        "обусловлено начальным вертикальным стартом, ступенчатым изменением тяговооружённости при "
        "разделении ступеней на 32,2 км и защитой по углу атаки в плотных слоях атмосферы.",
        indent=False,
    )
    _p(
        doc,
        "• Конечная масса АМС на орбите Дюны совпадает с точностью −0,17 % (908,1 кг в расчёте "
        "против 906,6 кг в KSP), что оставляет запас топлива 224,1 кг — в 17 раз больше, чем "
        "требуется для активного схода с орбиты (13,07 кг при h_вх = 20 км).",
        indent=False,
    )

    _add_figure(
        doc,
        PLOTS_DIR / "ksp_validation_errors.png",
        "Рисунок 5.3 — Сводная верификация модели Python относительно телеметрии KSP "
        "и проверка формулы Циолковского на четырёх манёврах",
        width_cm=15.6,
    )

    # ==================== ЗАКЛЮЧЕНИЕ ====================
    _h1(doc, "ЗАКЛЮЧЕНИЕ", author="Вся команда (Егор, Андрей Б., Тимофей, Андрей П.)", page_break=True)
    _p(
        doc,
        "В результате выполнения проектной работы спроектирована, рассчитана и в полностью "
        "автоматическом режиме промоделирована межпланетная миссия по мотивам станции NASA "
        "«Маринер-9» в среде Kerbal Space Program 1.12.5.",
    )
    _p(
        doc,
        "1. Исторический полёт «Маринер-9» (1971) использован методически корректно — как "
        "архитектурный ориентир схемы полёта и компоновки аппарата, без физически некорректных "
        "попыток напрямую сравнивать численные скорости систем Земля — Марс и Кербин — Дюна.",
        indent=False,
    )
    _p(
        doc,
        "2. Все этапы полёта сведены к прозрачной системе базовых формул: формуле Циолковского "
        "(бюджет ступеней 7629,6 м/с и расход топлива на манёврах), параболическому закону "
        "выведения на орбиту h(x), уравнению вис-вива (циркуляризация, отлёт, захват, проверка "
        "орбиты) и формуле активного схода с орбиты, необходимой из-за отсутствия естественной "
        "деградации орбит за пределами атмосферы в KSP.",
        indent=False,
    )
    _p(
        doc,
        "3. Реализован модульный пакет mariner9 на Python (17/17 пройденных модульных тестов) "
        "и kRPC-автопилот для ракеты Mariner-9.craft. Автоматический полёт выполнен до устойчивой "
        "орбиты Дюны 229,9 × 1687,2 км с записью 1827 строк телеметрии и видео в качестве 720p HD.",
        indent=False,
    )
    _p(
        doc,
        "4. Прямая верификация расчёта Python по телеметрии KSP подтвердила высокую точность "
        "модели: 0,000 м/с для уравнения вис-вива на орбите Дюны, 0,00–0,01 % для формулы "
        "Циолковского на манёврах двигателя Spark, 0,14 % по траектории 48-суточного перелёта "
        "и −0,17 % по конечной массе станции. Показано, что оставшегося на орбите запаса "
        "топлива (224,1 кг) многократно достаточно для управляемого схода в атмосферу Дюны "
        "(13,07 кг при Δv_сход = 45,56 м/с).",
        indent=False,
    )

    # ==================== ЛИТЕРАТУРА ====================
    _h1(doc, "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", author="Андрей П. (аналитик)", page_break=True)
    refs = [
        "1. NASA Space Science Data Coordinated Archive (NSSDCA). Mariner 9 (1971-051A) — Mission Overview and Orbital Parameters. — URL: https://nssdc.gsfc.nasa.gov/nmc/spacecraft/display.action?id=1971-051A",
        "2. Jet Propulsion Laboratory. Mariner Mars 1971 Project Final Report, Vol. I–V. — Pasadena, CA: NASA/JPL Technical Report 32-1550, 1973.",
        "3. Охоцимский Д. Е., Сихарулидзе Ю. Г. Основы механики космического полёта. — М.: Наука, 1990. — 448 с.",
        "4. Балк М. Б., Дёмин В. Г., Куницын А. Л. Сборник задач по небесной механике и космодинамике. — М.: Наука, 1972.",
        "5. Curtis H. D. Orbital Mechanics for Engineering Students. 4th ed. — Butterworth-Heinemann, 2020. — 774 p.",
        "6. Bate R. R., Mueller D. D., White J. E. Fundamentals of Astrodynamics. 2nd ed. — Dover Publications, 2020.",
        "7. Kerbal Space Program Wiki. Kerbin, Duna, Kerbol Physical Characteristics and Patched Conics Model. — URL: https://wiki.kerbalspaceprogram.com/",
        "8. kRPC Documentation — Kerbal Remote Procedure Call v0.5.4 for Python. — URL: https://krpc.github.io/krpc/",
    ]
    for r in refs:
        _p(doc, r, indent=False)

    # ==================== ПРИЛОЖЕНИЕ А ====================
    _h1(
        doc,
        "ПРИЛОЖЕНИЕ А. СТРУКТУРА РЕПОЗИТОРИЯ И КОМАНДЫ ВОСПРОИЗВЕДЕНИЯ",
        author="Тимофей, Андрей Б. (инженеры-программисты)",
        page_break=True,
    )
    _p(
        doc,
        "Исходный код, чертёж ракеты Mariner-9.craft, записанная телеметрия KSP, расчётные "
        "таблицы, графики, GIF-анимация, отчёт и презентация размещены в репозитории GitHub: "
        "https://github.com/deverdum/mariner9",
    )
    _add_table(
        doc,
        ["Команда в терминале", "Выполняемое действие"],
        [
            ["python -m pytest -v", "Запуск 17 модульных тестов формул Циолковского, вис-вива, параболы, RK4 и схода"],
            ["python -m mariner9 simulate", "Полный расчёт модели Python и экспорт telemetry/model_*.csv"],
            ["python -m mariner9 compare", "Верификация Python vs KSP, экспорт таблиц и генерация 6 графиков"],
            ["python -m mariner9 animate", "Генерация светлой 2-панельной GIF-анимации перелёта и схода"],
            ["python -m mariner9 fly", "Автоматический полёт Mariner-9.craft в KSP через kRPC с записью телеметрии"],
            ["python -m mariner9 plan-deorbit --entry-alt 20000", "Построение узла активного схода с орбиты Дюны в KSP по формуле схода"],
            ["python scripts/build_report.py", "Сборка итогового отчёта output/Отчёт_Маринер_9.docx"],
            ["python scripts/build_presentation.py", "Сборка презентации output/Презентация_Маринер_9.pptx (12 слайдов)"],
        ],
        "Таблица А.1 — Команды полного воспроизведения расчётов, полёта и документации",
        font_pt=9.0,
    )

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(REPORT_PATH))
    return REPORT_PATH


if __name__ == "__main__":
    out = build_report()
    print(f"Report saved to {out}")
