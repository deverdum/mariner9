"""Генератор презентации проекта в формате PPTX (`output/Презентация_Маринер_9.pptx`).

12 слайдов (16:9), строгий минималистичный инженерный стиль (белый лист, тонкие линии,
чистая типографика без декоративных карточек) с распределением защиты на 4 человек:
  - Егор (тимлид, инженер-математик, инженер KSP): слайды 1, 2, 4, 5, 12
  - Андрей П. (аналитик): слайды 3, 10, 11
  - Андрей Б. (инженер-программист): слайды 6, 7
  - Тимофей (инженер-программист): слайды 8, 9

Расчётная база: формула Циолковского, уравнение вис-вива, параболическое выведение
на орбиту и активный сход по формуле схода с учётом физических ограничений KSP.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
PLOTS_DIR = ROOT / "output" / "plots"
TABLES_DIR = ROOT / "output" / "tables"
TELEMETRY_DIR = ROOT / "telemetry"
SHOTS_DIR = ROOT / "output" / "screenshots_print"
SHOTS_RAW_DIR = ROOT / "screenshots"
PPTX_PATH = ROOT / "output" / "Презентация_Маринер_9.pptx"

TOTAL_SLIDES = 12
FONT_MAIN = "Helvetica Neue"

WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BG_SUBTLE = RGBColor(0xF8, 0xFA, 0xFC)
INK = RGBColor(0x11, 0x18, 0x27)
MUTED = RGBColor(0x52, 0x60, 0x71)
BLUE = RGBColor(0x1B, 0x49, 0x65)
RED = RGBColor(0xA6, 0x1C, 0x1C)
LINE = RGBColor(0xCB, 0xD5, 0xE1)
TBL_HDR = RGBColor(0xE9, 0xEE, 0xF4)
TBL_ALT = RGBColor(0xF8, 0xFA, 0xFC)


def _set_notes(slide, text: str) -> None:
    # Не вызываем slide.notes_slide в python-pptx: он создаёт notesMaster1.xml
    # без регистрации notesMasterIdLst в presentation.xml, что ломает файл в PowerPoint/Keynote.
    _ = (slide, text)


def _add_hline(slide, left: float, top: float, width: float, color=LINE, thickness_in: float = 0.015):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(thickness_in))
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()


def _add_vline(slide, left: float, top: float, height: float, color=LINE, thickness_in: float = 0.012):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(thickness_in), Inches(height))
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()


def _new_slide(prs: Presentation, title: str, subtitle: str, speaker: str, slide_num: int):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE

    _add_hline(slide, 0.0, 0.0, 13.333, color=BLUE, thickness_in=0.06)

    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.28), Inches(12.1), Inches(0.48))
    tf = tb.text_frame
    tf.word_wrap = True
    r = tf.paragraphs[0].add_run()
    r.text = title
    r.font.name = FONT_MAIN
    r.font.size = Pt(22)
    r.font.bold = True
    r.font.color.rgb = INK

    if subtitle:
        tb2 = slide.shapes.add_textbox(Inches(0.6), Inches(0.75), Inches(12.1), Inches(0.32))
        r2 = tb2.text_frame.paragraphs[0].add_run()
        r2.text = subtitle
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(11.5)
        r2.font.color.rgb = MUTED

    _add_hline(slide, 0.6, 1.12, 12.13, color=LINE, thickness_in=0.012)
    _add_hline(slide, 0.6, 6.95, 12.13, color=LINE, thickness_in=0.01)

    ft_l = slide.shapes.add_textbox(Inches(0.6), Inches(7.02), Inches(9.5), Inches(0.32))
    rl = ft_l.text_frame.paragraphs[0].add_run()
    rl.text = f"АМС NASA «Маринер-9»  |  Выступает: {speaker}"
    rl.font.name = FONT_MAIN
    rl.font.size = Pt(9.8)
    rl.font.color.rgb = MUTED

    ft_r = slide.shapes.add_textbox(Inches(11.6), Inches(7.02), Inches(1.13), Inches(0.32))
    pr = ft_r.text_frame.paragraphs[0]
    pr.alignment = PP_ALIGN.RIGHT
    rr = pr.add_run()
    rr.text = f"{slide_num} / {TOTAL_SLIDES}"
    rr.font.name = FONT_MAIN
    rr.font.size = Pt(9.8)
    rr.font.color.rgb = MUTED
    return slide


def _add_section_text(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    heading: str,
    items: list[str],
    font_pt: float = 11.8,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True

    if heading:
        p0 = tf.paragraphs[0]
        p0.space_after = Pt(6)
        r0 = p0.add_run()
        r0.text = heading
        r0.font.name = FONT_MAIN
        r0.font.size = Pt(13.2)
        r0.font.bold = True
        r0.font.color.rgb = BLUE
        start_first = False
    else:
        start_first = True

    for idx, txt in enumerate(items):
        p = tf.paragraphs[0] if (start_first and idx == 0) else tf.add_paragraph()
        p.space_after = Pt(5.5)
        r = p.add_run()
        r.text = f"—  {txt}"
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_pt)
        r.font.color.rgb = INK


def _add_kpi(slide, left: float, top: float, width: float, value: str, label: str, accent=BLUE):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(1.05))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.space_after = Pt(2)
    r0 = p0.add_run()
    r0.text = value
    r0.font.name = FONT_MAIN
    r0.font.size = Pt(24)
    r0.font.bold = True
    r0.font.color.rgb = accent

    p1 = tf.add_paragraph()
    r1 = p1.add_run()
    r1.text = label
    r1.font.name = FONT_MAIN
    r1.font.size = Pt(10.0)
    r1.font.color.rgb = MUTED


def _add_table_clean(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    font_pt: float = 9.5,
    col_widths: list[float] | None = None,
):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = shape.table
    if col_widths:
        for idx, cw in enumerate(col_widths):
            tbl.columns[idx].width = Inches(cw)

    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = TBL_HDR
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if j > 0 else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = str(h)
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_pt)
        r.font.bold = True
        r.font.color.rgb = INK

    for i, row in enumerate(rows):
        is_last_sum = (i == len(rows) - 1) and any(k in str(row[0]).lower() for k in ("итого", "всего"))
        bg = TBL_HDR if is_last_sum else (TBL_ALT if i % 2 == 1 else WHITE)
        for j, val in enumerate(row):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if j > 0 else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_pt)
            if is_last_sum:
                r.font.bold = True
            r.font.color.rgb = INK


def _add_picture_fit(slide, img_path: Path, left: float, top: float, max_w: float, max_h: float):
    if not img_path.exists():
        return
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w, h = iw * ratio, ih * ratio
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def _shot(stem: str) -> Path:
    p_jpg = SHOTS_DIR / f"{stem}.jpg"
    if p_jpg.exists():
        return p_jpg
    return SHOTS_RAW_DIR / f"{stem}.png"


def build_presentation() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    budget_df = pd.read_csv(TABLES_DIR / "tsiolkovsky_budget.csv")
    err_df = pd.read_csv(TABLES_DIR / "ksp_error_metrics.csv")
    deorb_df = pd.read_csv(TABLES_DIR / "duna_deorbit_table.csv")
    orient_df = pd.read_csv(TABLES_DIR / "nasa_orientation.csv")

    meta_path = TELEMETRY_DIR / "ksp_mission_meta.json"
    ksp_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    # === Слайд 1: Титульный (Егор) ===
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    s1.background.fill.solid()
    s1.background.fill.fore_color.rgb = WHITE
    _add_hline(s1, 0.0, 0.0, 13.333, color=BLUE, thickness_in=0.12)

    tb_u = s1.shapes.add_textbox(Inches(0.85), Inches(0.82), Inches(11.6), Inches(0.45))
    ru = tb_u.text_frame.paragraphs[0].add_run()
    ru.text = "МОСКОВСКИЙ АВИАЦИОННЫЙ ИНСТИТУТ  ·  ИНСТИТУТ № 8  ·  КАФЕДРА 806"
    ru.font.name = FONT_MAIN
    ru.font.size = Pt(11.5)
    ru.font.bold = True
    ru.font.color.rgb = BLUE

    tb_t = s1.shapes.add_textbox(Inches(0.85), Inches(1.55), Inches(11.6), Inches(1.75))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    rt = tf_t.paragraphs[0].add_run()
    rt.text = "Проектирование полёта и моделирование миссии АМС NASA «Маринер-9»"
    rt.font.name = FONT_MAIN
    rt.font.size = Pt(34)
    rt.font.bold = True
    rt.font.color.rgb = INK

    tb_s = s1.shapes.add_textbox(Inches(0.85), Inches(3.45), Inches(11.4), Inches(0.65))
    tf_s = tb_s.text_frame
    tf_s.word_wrap = True
    rs = tf_s.paragraphs[0].add_run()
    rs.text = (
        "Формула Циолковского, уравнение вис-вива, выход на орбиту по параболе, "
        "активный сход с орбиты и автоматический полёт в Kerbal Space Program (kRPC)"
    )
    rs.font.name = FONT_MAIN
    rs.font.size = Pt(14.0)
    rs.font.color.rgb = MUTED

    _add_hline(s1, 0.85, 4.22, 11.6, color=LINE, thickness_in=0.015)

    _add_table_clean(
        s1,
        0.85,
        4.45,
        11.6,
        1.80,
        ["Участник", "Роль в проекте", "Блок защиты"],
        [
            ["Егор", "Тимлид, инженер-математик, инженер KSP", "Постановка, физика KSP, формулы, Mariner-9.craft, итоги (сл. 1–2, 4–5, 12)"],
            ["Андрей П.", "Аналитик", "Ориентир NASA 1971, орбита и сход у Дюны, верификация KSP (сл. 3, 10–11)"],
            ["Андрей Б.", "Инженер-программист", "Пакет Python mariner9, 17 тестов pytest, парабола выведения (сл. 6–7)"],
            ["Тимофей", "Инженер-программист", "Автопилот kRPC, старт, перелёт Кербин → Дюна, TCM-1, DOI (сл. 8–9)"],
        ],
        font_pt=9.6,
        col_widths=[1.7, 3.8, 6.1],
    )

    tb_f = s1.shapes.add_textbox(Inches(0.85), Inches(6.92), Inches(11.6), Inches(0.35))
    rf = tb_f.text_frame.paragraphs[0].add_run()
    rf.text = "Дисциплина «Введение в авиационную и ракетно-космическую технику»  ·  Группа [укажите группу]  ·  Москва, 2026"
    rf.font.name = FONT_MAIN
    rf.font.size = Pt(10.0)
    rf.font.color.rgb = MUTED

    # === Слайд 2: Постановка и физические ограничения KSP (Егор) ===
    s2 = _new_slide(
        prs,
        "Постановка задачи и физическая модель KSP",
        "Что учитывается в расчётах и почему сравнение с NASA 1971 носит архитектурный характер",
        "Егор (тимлид, инженер-математик)",
        2,
    )
    _add_section_text(
        s2,
        0.6,
        1.35,
        5.8,
        5.3,
        "Цель и расчётная основа проекта",
        [
            "Спроектировать полёт виртуального аналога АМС «Маринер-9» от старта на Кербине до орбиты Дюны и последующего схода.",
            "Описать все этапы прозрачной системой базовых формул: Циолковского, вис-вива, параболы выведения h(x) и формулы схода.",
            "Реализовать численный пакет Python (17 тестов pytest) и выполнить автоматический полёт в KSP 1.12.5 через kRPC.",
            "Проверить расчётную модель строго по телеметрии KSP в единой системе Кербин — Дюна.",
        ],
        font_pt=12.0,
    )
    _add_vline(s2, 6.65, 1.35, 5.25)
    _add_section_text(
        s2,
        6.95,
        1.35,
        5.8,
        5.3,
        "Физические ограничения среды KSP",
        [
            "Нет деградации орбит вне атмосферы: выше 70 км (Кербин) и 50 км (Дюна) плотность ρ ≡ 0 → для завершения миссии нужен активный импульс схода.",
            "Сферическое поле тяготения без гармоники J₂ и масконов: элементы замкнутой орбиты не прецессируют.",
            "Метод Patched Conics: в каждый момент действует гравитация только одного тела (нет задачи N тел и точек Лагранжа).",
            "Масштаб ~1:10 к Солнечной системе (скорости в ~3,4 раза ниже) → NASA 1971 служит ориентиром этапов, а не эталоном для % ошибки.",
        ],
        font_pt=11.6,
    )

    # === Слайд 3: Исторический ориентир NASA 1971 (Андрей П.) ===
    s3 = _new_slide(
        prs,
        "Исторический ориентир: миссия NASA «Маринер-9» (1971)",
        "Архитектура полёта прототипа, перенесённая в модель Кербин — Дюна",
        "Андрей П. (аналитик)",
        3,
    )
    _add_kpi(s3, 0.6, 1.30, 2.7, "30.05.1971", "запуск Atlas SLV-3C / Centaur D", BLUE)
    _add_kpi(s3, 3.65, 1.30, 2.7, "997,9 кг", "масса АМС (44 % топлива)", BLUE)
    _add_kpi(s3, 6.75, 1.30, 2.7, "e = 0,633", "вытянутая орбита Марса (i = 64,4°)", RED)
    _add_kpi(s3, 9.85, 1.30, 2.9, "Первый", "искусственный спутник другой планеты", BLUE)
    _add_hline(s3, 0.6, 2.45, 12.13)

    rows_or = [[str(r["Этап миссии"]), str(r["Исторический ориентир (NASA 1971)"]), str(r["Реализация в модели и KSP (Кербин → Дюна)"])] for _, r in orient_df.iterrows()]
    _add_table_clean(
        s3,
        0.6,
        2.68,
        12.13,
        4.0,
        ["Этап миссии", "Исторический ориентир (NASA 1971)", "Реализация в модели Python и KSP"],
        rows_or,
        font_pt=9.6,
        col_widths=[2.33, 4.7, 5.1],
    )

    # === Слайд 4: Конструкция Mariner-9.craft (Егор) ===
    s4 = _new_slide(
        prs,
        "Компоновка ракеты и АМС Mariner-9.craft",
        "Трёхступенчатая ракета из стандартных деталей KSP 1.12.5 (25 деталей, m₀ = 63,2 т)",
        "Егор (инженер KSP)",
        4,
    )
    _add_picture_fit(s4, PLOTS_DIR / "diagram_mariner9_spacecraft.png", 0.55, 1.25, 8.35, 5.55)
    _add_vline(s4, 9.05, 1.35, 5.3)
    _add_section_text(
        s4,
        9.28,
        1.35,
        3.45,
        5.35,
        "Ступени и резерв Δv",
        [
            "Ст. 1: Vector (1000 кН) + Jumbo-64 (32 т), TWR = 1,61, Δv = 2103 м/с.",
            "Ст. 2: Skipper (650 кН) + X200-32 (16 т), доразгон и TDI, Δv = 3802 м/с.",
            "Ст. 3 (АМС): OKTO, 4×OX-4L, RA-15, FL-T100 (500 кг), Spark (20 кН), m = 1182,5 кг, Δv = 1725 м/с.",
            "Суммарный запас по Циолковскому: 7630 м/с — достаточно для выведения, перелёта, DOI и схода.",
        ],
        font_pt=11.0,
    )

    # === Слайд 5: Базовые формулы и расчётная схема (Егор) ===
    s5 = _new_slide(
        prs,
        "Математическая модель: четыре ключевые формулы",
        "Циолковский, вис-вива, парабола выведения h(x) и формула активного схода с орбиты",
        "Егор (инженер-математик)",
        5,
    )
    _add_picture_fit(s5, PLOTS_DIR / "diagram_mission_profile.png", 0.55, 1.25, 7.65, 5.55)
    _add_vline(s5, 8.35, 1.35, 5.3)
    _add_section_text(
        s5,
        8.58,
        1.35,
        4.15,
        5.4,
        "Расчётные уравнения",
        [
            "Формула Циолковского:\nΔv = I_уд · g₀ · ln(m₀ / m_k),\nm_т = m₀ · [1 − exp(−Δv / (I_уд · g₀))]",
            "Уравнение вис-вива:\nv(r) = √[ μ · (2/r − 1/a) ],\nv_I = √(μ/r),  v_II = √(2μ/r)",
            "Выведение по параболе (вершина x_a, h_a):\nh(x) = h_a · [1 − (1 − x/x_a)²],\ntan θ(h) = (2 h_a / x_a) · √(1 − h/h_a)",
            "Формула схода в апоцентре r_a:\nΔv_сх = √[μ(2/r_a − 1/a_исх)] − √[μ(2/r_a − 2/(r_a + r_вх))]",
        ],
        font_pt=10.4,
    )

    # === Слайд 6: Пакет Python и бюджет Циолковского (Андрей Б.) ===
    s6 = _new_slide(
        prs,
        "Реализация на Python и бюджет Δv по Циолковскому",
        "Модульный пакет mariner9, покрытие тестами pytest (17/17) и массовый расчёт ступеней",
        "Андрей Б. (инженер-программист)",
        6,
    )
    _add_section_text(
        s6,
        0.6,
        1.32,
        12.13,
        1.95,
        "Архитектура расчётного кода (Python 3.9+, NumPy, SciPy, Pandas, Matplotlib, kRPC)",
        [
            "physics.py — формула Циолковского, вис-вива, парабола h(x) и θ(h), формула схода Δv_сход, задача Ламберта, интегратор RK4.",
            "model.py, compare.py, plots.py, animate.py — моделирование всех этапов, верификация Python ↔ KSP, 6 графиков и светлая GIF-анимация.",
            "tests/test_model.py — 17 модульных тестов (обратимость Циолковского, v_II = √2·v_I, граничные условия параболы, энергия RK4, формула схода): 17/17 PASSED.",
        ],
        font_pt=11.0,
    )
    _add_hline(s6, 0.6, 3.35, 12.13)

    rows_b = [
        [
            str(r["Ступень"]),
            f"{r['m0_кг']:.1f}",
            f"{r['mk_кг']:.1f}",
            f"{r['Топливо_кг']:.0f}",
            f"{r['m0_к_mk']:.3f}",
            str(r["Isp_с"]),
            f"{r['Δv_Циолковского_м_с']:.1f}",
        ]
        for _, r in budget_df.iterrows()
    ]
    _add_table_clean(
        s6,
        0.6,
        3.58,
        12.13,
        3.15,
        ["Ступень ракеты Mariner-9.craft", "m₀, кг", "m_k, кг", "Топливо, кг", "m₀/m_k", "I_уд, с", "Δv, м/с"],
        rows_b,
        font_pt=9.6,
        col_widths=[4.33, 1.3, 1.3, 1.4, 1.2, 1.3, 1.3],
    )

    # === Слайд 7: Параболическое выведение (Андрей Б.) ===
    s7 = _new_slide(
        prs,
        "Выход на опорную орбиту Кербина по параболе",
        "Сопоставление параболического закона h(x), численной модели RK4 и телеметрии KSP",
        "Андрей Б. (инженер-программист)",
        7,
    )
    _add_picture_fit(s7, PLOTS_DIR / "ascent_parabola_and_ksp.png", 0.55, 1.22, 8.65, 5.62)
    _add_vline(s7, 9.35, 1.35, 5.3)
    _add_section_text(
        s7,
        9.58,
        1.35,
        3.15,
        5.35,
        "Результаты выведения",
        [
            "Параметры параболы: вершина h_a = 100 км, дальность x_a = 135 км, в вершине θ = 0°.",
            "Модель RK4: орбита 100,1 × 100,1 км, скорость 2245,9 м/с, Δv_circ = 1246,3 м/с.",
            "Факт KSP: орбита 93,7 × 103,5 км, скорость 2247,0 м/с (+0,05 % к вис-вива).",
            "Средняя ошибка высоты h(t): MAE = 0,96 км (2,50 %); отклонение h(x) от идеальной параболы вызвано вертикальным стартом и разделением ступеней на 32,2 км.",
        ],
        font_pt=10.8,
    )

    # === Слайд 8: Автопилот kRPC и старт (Тимофей) ===
    s8 = _new_slide(
        prs,
        "Автоматизация полёта в KSP: автопилот kRPC и старт",
        "Полностью автономный скрипт python -m mariner9 fly и стабилизация выведения",
        "Тимофей (инженер-программист)",
        8,
    )
    _add_picture_fit(s8, _shot("01_launch_pad"), 0.6, 1.30, 5.85, 3.35)
    _add_picture_fit(s8, _shot("02_ascent_kerbin"), 6.85, 1.30, 5.85, 3.35)

    _add_hline(s8, 0.6, 4.82, 12.13)
    _add_section_text(
        s8,
        0.6,
        4.95,
        12.13,
        1.9,
        "Инженерные решения автопилота (mariner9/flight.py)",
        [
            "Ограничение отклонения сопла Vector (gimbal_limit = 15 %) и защита по углу атаки при q > 5 кПа устранили раскачку по тангажу.",
            "Промотка стартового окна на стартовом столе (до 100 000×) обошла лимит ускорения времени 50× на низкой орбите; старт выполнен с массой 63 229,7 кг.",
            "Отделение ступени 1 — 32,2 км (100,4 с), сброс обтекателя — 150,1 с; добавлена команда plan-deorbit для создания узла схода у Дюны.",
        ],
        font_pt=10.6,
    )

    # === Слайд 9: Перелёт, TCM-1 и захват DOI (Тимофей) ===
    s9 = _new_slide(
        prs,
        "Перелёт Кербин → Дюна, коррекция TCM-1 и захват DOI",
        "Совпадение гелиоцентрической дуги (48,1 сут) и торможения двигателем Spark",
        "Тимофей (инженер-программист)",
        9,
    )
    _add_picture_fit(s9, PLOTS_DIR / "kerbin_duna_transfer_and_doi.png", 0.55, 1.28, 8.25, 3.45)
    _add_picture_fit(s9, _shot("03_mariner9_deployed"), 8.95, 1.28, 3.80, 3.45)
    _add_hline(s9, 0.6, 4.86, 12.13)

    tdi_dv = ksp_meta.get("tdi_burn", {}).get("planned_dv_m_s", 1097.0)
    tcm_dv = ksp_meta.get("tcm1", {}).get("planned_dv_m_s", 29.1)
    cap_dv = ksp_meta.get("capture_burn", {}).get("planned_dv_m_s", 805.5)
    cap_fuel = ksp_meta.get("capture_burn", {}).get("fuel_used_kg", 265.18)
    tr_days = ksp_meta.get("transfer_duration_days", 48.10)
    _add_section_text(
        s9,
        0.6,
        4.98,
        12.13,
        1.85,
        "Ключевые события межпланетного участка (телеметрия KSP)",
        [
            f"Отлёт TDI: фазовый угол 35,5°, Δv = {tdi_dv:.1f} м/с (28,9 с), затем отделение зонда (1182,5 кг) и раскрытие 4 панелей OX-4L.",
            f"Коррекция TCM-1: Δv = {tcm_dv:.1f} м/с (топливо 10,75 кг); перелёт в SOI Солнца длился {tr_days:.2f} земных суток (ошибка модели RK4 всего 0,14 %).",
            f"Захват DOI у Дюны: Δv = {cap_dv:.1f} м/с за 49,5 с (топливо {cap_fuel:.2f} кг) → устойчивая орбита 229,9 × 1687,2 км, i = 72,8°.",
        ],
        font_pt=10.6,
    )

    # === Слайд 10: Орбита Дюны и сход по формуле схода (Андрей П.) ===
    s10 = _new_slide(
        prs,
        "Орбита Дюны (вис-вива) и сход по формуле схода",
        "В KSP нет деградации орбит выше 50 км → завершение миссии выполняется импульсом в апоцентре",
        "Андрей П. (аналитик)",
        10,
    )
    _add_picture_fit(s10, PLOTS_DIR / "duna_orbit_and_deorbit.png", 0.55, 1.22, 12.23, 3.65)

    rows_d = [
        [
            f"{r['h_входа_км']:.0f} км",
            f"{r['Δv_схода_м_с']:.2f}",
            f"{r['Длит_импульса_с']:.2f}",
            f"{r['Топливо_Циолк_кг']:.2f}",
            f"{r['Остаток_топлива_кг']:.1f}",
            f"{r['Время_до_входа_мин']:.1f}",
            f"{r['Скорость_на_50км_м_с']:.1f}",
        ]
        for _, r in deorb_df.iterrows()
    ]
    _add_table_clean(
        s10,
        0.6,
        4.95,
        12.13,
        1.88,
        ["Целевая h_вх", "Δv_сход, м/с", "t_имп, с", "Топливо (Циолк.), кг", "Остаток, кг", "Время до 50 км, мин", "v на 50 км, м/с"],
        rows_d,
        font_pt=9.0,
    )

    # === Слайд 11: Верификация Python vs KSP (Андрей П.) ===
    s11 = _new_slide(
        prs,
        "Верификация модели Python по телеметрии KSP",
        "Прямая проверка формулы Циолковского, уравнения вис-вива и траекторных метрик (без натянутых сравнений)",
        "Андрей П. (аналитик)",
        11,
    )
    _add_picture_fit(s11, PLOTS_DIR / "ksp_validation_errors.png", 0.55, 1.20, 12.23, 3.68)

    rows_e = [
        [
            str(r["Канал_сравнения"]),
            str(r["Ед."]),
            f"{r['MAE']:.3f}",
            f"{r['MaxAE']:.3f}",
            f"{r['RMSE']:.3f}",
            f"{r['Отн_ошибка_%']:.3f} %",
        ]
        for _, r in err_df.iterrows()
    ]
    _add_table_clean(
        s11,
        0.6,
        4.92,
        12.13,
        1.94,
        ["Канал сравнения (Python vs KSP)", "Ед.", "MAE", "MaxAE", "RMSE", "Отн. ошибка"],
        rows_e,
        font_pt=8.9,
        col_widths=[4.53, 1.2, 1.5, 1.6, 1.6, 1.7],
    )

    # === Слайд 12: Итоги и результаты (Егор / вся команда) ===
    s12 = _new_slide(
        prs,
        "Итоги проекта и подтверждение расчётов",
        "Все шесть проектных задач выполнены на единой физико-математической базе",
        "Егор (тимлид, от лица команды)",
        12,
    )
    _add_kpi(s12, 0.6, 1.38, 2.8, "0,000 м/с", "ошибка уравнения вис-вива на орбите Дюны", BLUE)
    _add_kpi(s12, 3.65, 1.38, 2.8, "0,01 %", "точность Циолковского на манёврах Spark", BLUE)
    _add_kpi(s12, 6.75, 1.38, 2.8, "0,14 %", "ошибка RK4 на 48-суточном перелёте", BLUE)
    _add_kpi(s12, 9.85, 1.38, 2.9, "45,6 м/с", "импульс схода с орбиты (13,1 из 224 кг)", RED)
    _add_hline(s12, 0.6, 2.60, 12.13)

    _add_section_text(
        s12,
        0.6,
        2.82,
        6.1,
        3.95,
        "Основные инженерные выводы",
        [
            "Историческая миссия NASA «Маринер-9» (1971) корректно использована как ориентир этапов без некорректных прямых сравнений между разными планетными системами.",
            "Формулы Циолковского, вис-вива, параболы выведения и активного схода полностью описали и подтвердили автоматический полёт в KSP.",
            "Учтены физические особенности KSP (отсутствие деградации орбит выше 50 км, конечная длительность и косинусные потери на ступени Skipper).",
            "Конечная масса АМС совпала с точностью −0,17 % (908,1 против 906,6 кг).",
        ],
        font_pt=11.0,
    )
    _add_vline(s12, 6.95, 2.82, 3.9)
    _add_section_text(
        s12,
        7.2,
        2.82,
        5.5,
        3.95,
        "Итоговые материалы в репозитории",
        [
            "Код и тесты: пакет mariner9 + 17/17 пройденных тестов pytest.",
            "Модель и телеметрия: Mariner-9.craft, 5 CSV-файлов (1827 отсчётов KSP), 6 расчётных таблиц.",
            "Визуализация: 6 академических графиков, светлая 2-панельная GIF-анимация, HD-видео полёта 720p.",
            "Документация: отчёт ГОСТ (DOCX) и презентация (12 слайдов) с распределением вклада 4 участников.",
            "GitHub: github.com/deverdum/mariner9",
        ],
        font_pt=11.0,
    )

    PPTX_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(PPTX_PATH))
    return PPTX_PATH


if __name__ == "__main__":
    out = build_presentation()
    print(f"Presentation saved to {out}")
