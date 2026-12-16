"""Генератор презентации проекта в формате PPTX (`output/Презентация_Маринер_9.pptx`).

12 слайдов (16:9), строгий минималистичный инженерный стиль (белый лист, тонкие линии,
чистая типографика без декоративных карточек) с чётким распределением защиты на 4 человек:
  - Егор (тимлид, инженер-математик, инженер KSP): слайды 1, 2, 4, 5, 12
  - Андрей П. (аналитик): слайды 3, 10, 11
  - Андрей Б. (инженер-программист): слайды 6, 7
  - Тимофей (инженер-программист): слайды 8, 9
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

# Спокойная типографская палитра (никаких кислотных цветов и карточек)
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
    # Не используем slide.notes_slide в python-pptx, так как он создаёт notesMaster1.xml
    # без регистрации notesMasterIdLst в presentation.xml, из-за чего PowerPoint/Keynote
    # считают файл повреждённым. Тексты докладчиков сохраняются отдельно при необходимости.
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


def _new_slide(prs: Presentation, title: str, subtitle: str, speaker: str, slide_num: int, notes: str = ""):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE

    # Тонкая верхняя акцентная линия
    _add_hline(slide, 0.0, 0.0, 13.333, color=BLUE, thickness_in=0.06)

    # Заголовок
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.28), Inches(12.1), Inches(0.48))
    tf = tb.text_frame
    tf.word_wrap = True
    r = tf.paragraphs[0].add_run()
    r.text = title
    r.font.name = FONT_MAIN
    r.font.size = Pt(22)
    r.font.bold = True
    r.font.color.rgb = INK

    # Короткий подзаголовок
    if subtitle:
        tb2 = slide.shapes.add_textbox(Inches(0.6), Inches(0.75), Inches(12.1), Inches(0.32))
        r2 = tb2.text_frame.paragraphs[0].add_run()
        r2.text = subtitle
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(11.5)
        r2.font.color.rgb = MUTED

    _add_hline(slide, 0.6, 1.12, 12.13, color=LINE, thickness_in=0.012)

    # Нижняя строка: выступающий и номер слайда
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

    if notes:
        _set_notes(slide, notes)
    return slide


def _add_section_text(slide, left: float, top: float, width: float, height: float, heading: str, items: list[str], font_pt: float = 12.2):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True

    if heading:
        p0 = tf.paragraphs[0]
        p0.space_after = Pt(6)
        r0 = p0.add_run()
        r0.text = heading
        r0.font.name = FONT_MAIN
        r0.font.size = Pt(13.5)
        r0.font.bold = True
        r0.font.color.rgb = BLUE
        start_first = False
    else:
        start_first = True

    for idx, txt in enumerate(items):
        p = tf.paragraphs[0] if (start_first and idx == 0) else tf.add_paragraph()
        p.space_after = Pt(6)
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


def _add_table_clean(slide, left: float, top: float, width: float, height: float, headers: list[str], rows: list[list[str]], font_pt: float = 9.8):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = shape.table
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
        bg = TBL_ALT if i % 2 == 1 else WHITE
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

    nasa_df = pd.read_csv(TABLES_DIR / "nasa_vs_model.csv") if (TABLES_DIR / "nasa_vs_model.csv").exists() else None
    sim_df = pd.read_csv(TABLES_DIR / "similarity_table.csv") if (TABLES_DIR / "similarity_table.csv").exists() else None
    ksp_err_df = pd.read_csv(TABLES_DIR / "ksp_error_metrics.csv") if (TABLES_DIR / "ksp_error_metrics.csv").exists() else None

    # === Слайд 1: Титульный (Егор) ===
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    s1.background.fill.solid()
    s1.background.fill.fore_color.rgb = WHITE
    _add_hline(s1, 0.0, 0.0, 13.333, color=BLUE, thickness_in=0.12)

    tb_u = s1.shapes.add_textbox(Inches(0.85), Inches(0.85), Inches(11.6), Inches(0.5))
    ru = tb_u.text_frame.paragraphs[0].add_run()
    ru.text = "МОСКОВСКИЙ АВИАЦИОННЫЙ ИНСТИТУТ  ·  ИНСТИТУТ № 8  ·  КАФЕДРА 806"
    ru.font.name = FONT_MAIN
    ru.font.size = Pt(11.5)
    ru.font.bold = True
    ru.font.color.rgb = BLUE

    tb_t = s1.shapes.add_textbox(Inches(0.85), Inches(1.65), Inches(11.6), Inches(1.75))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    rt = tf_t.paragraphs[0].add_run()
    rt.text = "Проектирование полёта и моделирование миссии АМС NASA «Маринер-9»"
    rt.font.name = FONT_MAIN
    rt.font.size = Pt(34)
    rt.font.bold = True
    rt.font.color.rgb = INK

    tb_s = s1.shapes.add_textbox(Inches(0.85), Inches(3.55), Inches(11.2), Inches(0.65))
    tf_s = tb_s.text_frame
    tf_s.word_wrap = True
    rs = tf_s.paragraphs[0].add_run()
    rs.text = "Численный расчёт траектории на Python (задача Ламберта, RK4), автоматическая симуляция в Kerbal Space Program (kRPC) и сравнение с данными запуска 1971 года"
    rs.font.name = FONT_MAIN
    rs.font.size = Pt(14.5)
    rs.font.color.rgb = MUTED

    _add_hline(s1, 0.85, 4.25, 11.6, color=LINE, thickness_in=0.015)

    # Команда 4 человека
    shape_t1 = s1.shapes.add_table(5, 3, Inches(0.85), Inches(4.45), Inches(11.6), Inches(1.80))
    tbl_t1 = shape_t1.table
    tbl_t1.columns[0].width = Inches(1.7)
    tbl_t1.columns[1].width = Inches(3.8)
    tbl_t1.columns[2].width = Inches(6.1)
    t1_headers = ["Участник", "Роль в проекте", "Блок защиты"]
    t1_rows = [
        ["Егор", "Тимлид, инженер-математик, инженер KSP", "Постановка, физ.-мат. модель, Mariner-9.craft, итоги (сл. 1–2, 4–5, 12)"],
        ["Андрей П.", "Аналитик", "История и данные NASA 1971, погрешности и подобие (сл. 3, 10–11)"],
        ["Андрей Б.", "Инженер-программист", "Расчётное ядро Python (Ламберт, RK4), тесты, графики и GIF (сл. 6–7)"],
        ["Тимофей", "Инженер-программист", "kRPC-автопилот, выведение, перелёт, TCM-1, телеметрия и видео (сл. 8–9)"],
    ]
    for j, h in enumerate(t1_headers):
        cell = tbl_t1.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = TBL_HDR
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = h
        r.font.name = FONT_MAIN
        r.font.size = Pt(9.8)
        r.font.bold = True
        r.font.color.rgb = INK
    for i, row in enumerate(t1_rows):
        bg = TBL_ALT if i % 2 == 1 else WHITE
        for j, val in enumerate(row):
            cell = tbl_t1.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MAIN
            r.font.size = Pt(9.6)
            r.font.color.rgb = INK

    tb_f = s1.shapes.add_textbox(Inches(0.85), Inches(6.95), Inches(11.6), Inches(0.32))
    rf = tb_f.text_frame.paragraphs[0].add_run()
    rf.text = "Дисциплина: «Введение в авиационную и ракетно-космическую технику»  ·  Группа: [укажите группу]  ·  Москва, 2026"
    rf.font.name = FONT_MAIN
    rf.font.size = Pt(10.5)
    rf.font.color.rgb = MUTED
    _set_notes(s1, "Егор: приветствие, представление темы проекта и распределение ролей между четырьмя участниками команды.")

    # === Слайд 2: Цель, задачи и схема работы (Егор) ===
    s2 = _new_slide(
        prs,
        "Цель проекта и постановка задачи",
        "От исторических данных NASA 1971 года — к численной модели и проверке в симуляторе",
        "Егор (тимлид, инженер-математик, инженер KSP)",
        2,
        "Егор: формулировка цели (спроектировать и проверить полёт Mariner 9), шесть задач и объяснение, почему пара Кербин–Дюна выбрана аналогом Земли–Марса.",
    )
    _add_section_text(
        s2, 0.6, 1.35, 6.0, 5.2,
        "Что требовалось сделать",
        [
            "Изучить конструкцию АМС «Маринер-9», РН Atlas-Centaur и траекторию 1971 года.",
            "Составить физическую и математическую модели старта, перелёта и захвата.",
            "Реализовать численный расчёт траектории и манёвров на Python.",
            "Собрать аналог ракеты в KSP и провести автоматический полёт через kRPC.",
            "Сравнить расчёт Python, телеметрию KSP и реальные данные NASA.",
            "Оформить отчёт, презентацию, графики, 2D-анимацию и запись полёта.",
        ],
        font_pt=12.5,
    )
    _add_vline(s2, 6.85, 1.35, 5.2)
    _add_section_text(
        s2, 7.15, 1.35, 5.6, 2.7,
        "Почему Кербин → Дюна моделирует Земля → Марс",
        [
            "Отношение орбит планет a₂ / a₁ совпадает до 0,02% (1,5237 и 1,5240).",
            "Гомановский угол опережения одинаков: 44,34° и 44,36°.",
            "Массовая доля топлива зонда: 44,0% у NASA и 42,3% в нашей модели KSP.",
            "Орбита захвата у Дюны масштабно повторяет эллипс «Маринер-9».",
        ],
        font_pt=12.0,
    )
    _add_kpi(s2, 7.15, 4.45, 2.6, "1,524", "отношение орбит a₂ / a₁\nв обеих системах", BLUE)
    _add_kpi(s2, 9.95, 4.45, 2.7, "14 / 14", "модульных тестов pytest\nпройдено без ошибок", BLUE)
    _add_kpi(s2, 7.15, 5.70, 2.6, "0,14%", "средняя ошибка RK4 vs KSP\nна перелёте к Дюне", RED)
    _add_kpi(s2, 9.95, 5.70, 2.7, "0,06%", "ошибка Δv_TMI модели\nпротив NASA 1971", RED)

    # === Слайд 3: Историческая миссия 1971 (Андрей П.) ===
    s3 = _new_slide(
        prs,
        "Историческая миссия NASA «Маринер-9» (1971–1972)",
        "Первый искусственный спутник другой планеты — исходные данные для верификации",
        "Андрей П. (аналитик)",
        3,
        "Андрей П.: краткий обзор запуска 30 мая 1971, конструкции аппарата, торможения MOI 14 ноября 1971 и научных итогов миссии (пылевая буря, 7329 снимков, Олимп и долины Маринер).",
    )
    _add_table_clean(
        s3, 0.6, 1.38, 7.3, 5.25,
        ["Параметр миссии", "Историческое значение (NASA / JPL)"],
        [
            ["Носитель и старт", "Atlas SLV-3C / Centaur D, 30.05.1971, 22:23 UTC"],
            ["Масса АМС (полн. / сух. / топл.)", "997,9 / 558,8 / 439,1 кг (доля топлива 44,0%)"],
            ["Энергия отлёта C₃ / избыток v∞₁", "9,40 км²/с² / 3,066 км/с"],
            ["Коррекция курса TCM-1 (05.06.1971)", "Δv = 6,73 м/с (единственная за весь полёт)"],
            ["Перелёт Земля → Марс", "167,08 сут · гелиоцентрический путь 398 млн км"],
            ["Торможение MOI (14.11.1971)", "Δv = 1600,5 м/с, 915,6 с, расход 417 кг (ДУ 1334,5 Н)"],
            ["Начальная орбита захвата", "1398 × 17 916 км, e = 0,6334, T = 12,57 ч, i = 64,4°"],
            ["Рабочая орбита (с декабря 1971)", "1650 × 16 860 км, e = 0,6012, T = 11 ч 59 мин"],
        ],
        font_pt=10.2,
    )
    _add_vline(s3, 8.15, 1.38, 5.25)
    _add_section_text(
        s3, 8.4, 1.38, 4.3, 5.25,
        "Конструкция и научные итоги",
        [
            "Восьмиугольный магниевый корпус (Ø 1,38 м), 4 солнечные панели (размах 6,89 м, 500–800 Вт).",
            "Приборы (63,1 кг): 2 ТВ-камеры, ИК-спектрометр IRIS, радиометр IRR, УФ-спектрометр UVS.",
            "Вышел на орбиту Марса на 13 суток раньше «Марса-2».",
            "Переждал глобальную пылевую бурю, передал 7329 снимков (85% поверхности), открыл Олимп и долины Маринер.",
        ],
        font_pt=11.8,
    )

    # === Слайд 4: Компоновка Mariner-9 и KSP модель (Егор) ===
    s4 = _new_slide(
        prs,
        "Компоновка АМС «Маринер-9» и модель Mariner-9.craft",
        "Трёхступенчатая схема в KSP (21 деталь stock, m₀ = 63,2 т, суммарный запас Δv ≈ 7,66 км/с)",
        "Егор (тимлид, инженер-математик, инженер KSP)",
        4,
        "Егор: пояснение соответствия между реальным Atlas-Centaur + Mariner 9 и собранной моделью Mariner-9.craft (Vector, Skipper, обтекатель AE-FF2, зонд OKTO с 4 панелями OX-4L, антенной RA-15 и двигателем Spark).",
    )
    _add_picture_fit(s4, PLOTS_DIR / "diagram_mariner9_spacecraft.png", 0.45, 1.25, 12.4, 5.55)

    # === Слайд 5: Физико-математическая модель (Егор) ===
    s5 = _new_slide(
        prs,
        "Физическая и математическая модели полёта",
        "Метод сопряжённых конических сечений (Patched Conics), ОДУ переменной массы и задача Ламберта",
        "Егор (тимлид, инженер-математик, инженер KSP)",
        5,
        "Егор: разбор трёх участков Patched Conics, уравнения выведения с атмосферой, задача Ламберта для эллиптических орбит Марса/Дюны и конечный импульс захвата.",
    )
    _add_picture_fit(s5, PLOTS_DIR / "diagram_mission_profile.png", 0.45, 1.22, 12.4, 3.85)
    _add_hline(s5, 0.6, 5.18, 12.13, color=LINE, thickness_in=0.01)
    _add_section_text(
        s5, 0.6, 5.28, 3.9, 1.55,
        "1. Выведение (2D ОДУ, RK4)",
        ["dv/dt = −(μ/r³)r + (F/m)e_T − F_D/m", "dm/dt = −F / (I_уд(h)·g₀)"],
        font_pt=10.8,
    )
    _add_section_text(
        s5, 4.7, 5.28, 4.0, 1.55,
        "2. Перелёт (Ламберт + уход)",
        ["v₁, v₂ = Lambert(r₁(t₁), r₂(t₂), Δt)", "Δv_отл = √(v∞₁² + 2μ₁/r_p) − √(μ₁/r_p)"],
        font_pt=10.8,
    )
    _add_section_text(
        s5, 8.9, 5.28, 3.85, 1.55,
        "3. Захват MOI / DOI (RK4)",
        ["Δv_cap = √(v∞₂² + 2μ₂/r_p) − v_ell,p", "Интегрирование конечной тяги F(t)"],
        font_pt=10.8,
    )

    # === Слайд 6: Архитектура Python-ядра (Андрей Б.) ===
    s6 = _new_slide(
        prs,
        "Реализация численного алгоритма на Python",
        "Единый расчётный код для обеих планетных систем (Солнце и Кербол), 14 автотестов pytest",
        "Андрей Б. (инженер-программист)",
        6,
        "Андрей Б.: структура пакета mariner9, реализация решателя уравнения Кеплера, универсального решателя Ламберта (функции Штумпфа), RK4 с проверкой сохранения энергии 4.9e-14 и модульных тестов.",
    )
    _add_table_clean(
        s6, 0.6, 1.38, 7.8, 5.25,
        ["Модуль", "Реализованные алгоритмы"],
        [
            ["constants.py", "Константы Земли, Марса, Кербина, Дюны, NASA 1971 и ступеней ракеты"],
            ["physics.py", "Вис-вива, Гоман, Циолковский, угол эжекции β, Кеплер (10⁻¹²), Ламберт"],
            ["model.py", "Численное интегрирование RK4: старт с Кербина, Земля→Марс, Кербин→Дюна"],
            ["compare.py", "Сравнение Python / KSP / NASA, интерполяция, MAE / MaxAE / RMSE"],
            ["plots.py, animate.py", "7 графиков/схем (240 dpi) и светлая 2D-анимация перелёта (GIF)"],
            ["tests/*.py", "14 автотестов pytest (Кеплер, Ламберт, Циолковский, RK4, kRPC API)"],
        ],
        font_pt=10.2,
    )
    _add_vline(s6, 8.65, 1.38, 5.25)
    _add_kpi(s6, 8.95, 1.45, 3.8, "4,9 × 10⁻¹⁴", "относительная ошибка сохранения\nэнергии RK4 (1600 шагов)", BLUE)
    _add_kpi(s6, 8.95, 2.85, 3.8, "< 0,01 км", "точность попадания RK4 в расчётную\nточку встречи с планетой", BLUE)
    _add_kpi(s6, 8.95, 4.25, 3.8, "3364 м/с", "расчётные затраты Δv выведения\n(остаток ст. 2 > 2550 м/с)", RED)
    _add_kpi(s6, 8.95, 5.60, 3.8, "0,45 с", "время прогона всех 14 тестов\npytest на Python 3", INK)

    # === Слайд 7: Численный расчёт Земля -> Марс 1971 (Андрей Б.) ===
    s7 = _new_slide(
        prs,
        "Численный расчёт миссии NASA «Маринер-9» (1971)",
        "Задача Ламберта + RK4 на исторических датах 30 мая — 14 ноября 1971 г. (167,1 сут)",
        "Андрей Б. (инженер-программист)",
        7,
        "Андрей Б.: демонстрация расчётной траектории Земля–Марс 1971, расстояний, скорости и 15-минутного тормозного манёвра MOI с учётом убыли массы.",
    )
    _add_picture_fit(s7, PLOTS_DIR / "model_earth_mars_1971.png", 0.45, 1.22, 12.4, 5.60)

    # === Слайд 8: kRPC-автопилот и выведение с Кербина (Тимофей) ===
    s8 = _new_slide(
        prs,
        "Симуляция в KSP (kRPC): выведение на орбиту Кербина",
        "Автоматический старт Mariner-9.craft: отделение 1-й ступени на 32,2 км, орбита 93,7 × 103,5 км",
        "Тимофей (инженер-программист)",
        8,
        "Тимофей: работа kRPC-автопилота на выведении, решение проблемы раскачки двигателя Vector (gimbal 15% + нулевой угол атаки) и перенос ожидания окна старта на стартовый стол (100 000x).",
    )
    _add_picture_fit(s8, PLOTS_DIR / "compare_kerbin_ascent.png", 0.45, 1.25, 8.15, 5.55)
    _add_picture_fit(s8, _shot("01_launch_pad"), 8.75, 1.30, 4.0, 2.55)
    _add_section_text(
        s8, 8.75, 4.02, 4.0, 2.75,
        "Решённые задачи автопилота",
        [
            "Ограничение gimbal Vector до 15% + слежение за prograde убрали раскачку.",
            "Перемотка к окну старта перенесена на стол (100 000× вместо 50× на орбите).",
            "Циркуляризация: 1360,7 м/с (остаток 0,32 м/с), скорость 2247 м/с (+0,04% к РК4).",
        ],
        font_pt=10.6,
    )

    # === Слайд 9: Перелёт Кербин -> Дюна и захват DOI (Тимофей) ===
    s9 = _new_slide(
        prs,
        "Перелёт Кербин → Дюна, коррекция TCM-1 и захват DOI",
        "Автопоиск 3D-угла эжекции, отделение АМС с 4 СБ, коррекция 29,1 м/с и торможение Spark 805,5 м/с",
        "Тимофей (инженер-программист)",
        9,
        "Тимофей: разбор этапов после опорной орбиты — импульс TDI 1097 м/с, отделение зонда (1182.5 кг) с раскрытием 4 СБ, коррекция TCM-1 (29.1 м/с) и торможение у Дюны (805.5 м/с).",
    )
    _add_picture_fit(s9, PLOTS_DIR / "model_kerbin_duna_trajectory.png", 0.45, 1.25, 8.15, 5.55)
    _add_picture_fit(s9, _shot("03_mariner9_deployed"), 8.75, 1.30, 4.0, 2.55)
    _add_section_text(
        s9, 8.75, 4.02, 4.0, 2.75,
        "Хронология автополёта в KSP",
        [
            "TDI 2-й ступенью Skipper: 1097,0 м/с (остаток 0,41 м/с), фаза 35,5°.",
            "Отделение АМС: масса 1182,5 кг, раскрыто 4 панели СБ, запас 1725 м/с.",
            "TCM-1: 29,1 м/с (10,7 кг топл.) вывел подлёт к Дюне на безопасный перицентр.",
            "DOI двигателем Spark: 805,5 м/с (49,5 с, 265,2 кг топл.) → орбита Дюны.",
        ],
        font_pt=10.4,
    )

    # === Слайд 10: Орбита Дюны и погрешности KSP vs Python (Андрей П.) ===
    s10 = _new_slide(
        prs,
        "Орбита Дюны и оценка погрешностей (KSP vs Python RK4)",
        "Установившаяся орбита 229,9 × 1687,2 км (e = 0,570, T = 4,60 ч, i = 72,8°), масса 906,6 кг",
        "Андрей П. (аналитик)",
        10,
        "Андрей П.: анализ графиков орбиты Дюны и таблицы поточечных погрешностей MAE/MaxAE/RMSE — на перелёте 0.14%, на орбите Дюны 0.000 м/с по закону вис-вива.",
    )
    _add_picture_fit(s10, PLOTS_DIR / "compare_duna_orbit.png", 0.45, 1.22, 12.4, 3.65)
    if ksp_err_df is not None and len(ksp_err_df) > 0:
        _add_table_clean(
            s10, 0.6, 5.02, 12.13, 1.80,
            ["Канал сравнения телеметрии", "Ед.", "MAE", "MaxAE", "RMSE", "Отн. ошибка"],
            [
                [
                    str(r["Канал_сравнения"]),
                    str(r["Ед."]),
                    f"{r['MAE']:.3f}",
                    f"{r['MaxAE']:.3f}",
                    f"{r['RMSE']:.3f}",
                    f"{r['Отн_ошибка_%']:.3f}%",
                ]
                for _, r in ksp_err_df.iloc[[0, 3, 4, 5]].iterrows()
            ],
            font_pt=9.6,
        )

    # === Слайд 11: Верификация против NASA 1971 и подобие (Андрей П.) ===
    s11 = _new_slide(
        prs,
        "Сравнение с реальным запуском NASA (1971) и подобие миссий",
        "Совпадение модели с данными NASA (0,06–0,40%) и безразмерных критериев KSP с Марсом",
        "Андрей П. (аналитик)",
        11,
        "Андрей П.: сопоставление Python с NASA 1971 (C3, TMI, путь, топливо MOI, период) и доказательство физического подобия через безразмерные параметры a2/a1, T_пер/T_H, r_a/R_пл и m_топл/m0.",
    )
    _add_picture_fit(s11, PLOTS_DIR / "compare_nasa_vs_ksp_similarity.png", 0.45, 1.22, 12.4, 3.85)
    if sim_df is not None:
        _add_table_clean(
            s11, 0.6, 5.18, 12.13, 1.65,
            list(sim_df.columns),
            [[str(v) for v in row] for _, row in sim_df.iloc[[0, 2, 3, 5, 7]].iterrows()],
            font_pt=9.2,
        )

    # === Слайд 12: Итоги и вклад команды (Егор / вся команда) ===
    s12 = _new_slide(
        prs,
        "Итоги работы",
        "Подтверждение расчётов на реальной телеметрии KSP и исторических данных NASA",
        "Егор и вся команда",
        12,
        "Егор: подведение количественных итогов по всем 6 задачам проекта и ответы на вопросы комиссии.",
    )
    _add_section_text(
        s12, 0.6, 1.40, 6.9, 5.2,
        "Основные количественные результаты",
        [
            "Численная модель (Ламберт + RK4) воспроизвела исторический полёт NASA «Маринер-9» с точностью 0,06–0,40% по C₃, Δv_TMI, длине пути (399,5 vs 398 млн км), расходу топлива MOI (417,8 vs 417 кг) и периоду орбиты.",
            "На модели Mariner-9.craft в KSP выполнен полностью автоматический перелёт Кербин → Дюна с отделением АМС (1182,5 кг), раскрытием 4 СБ, коррекцией TCM-1 и захватом на орбиту 229,9 × 1687,2 км (i = 72,8°).",
            "Расхождение RK4 и телеметрии KSP на перелёте: 0,141% по расстоянию до Солнца и 0,138% по скорости; конечная масса зонда совпала до 0,17%; скорость на орбите Дюны совпала с законом вис-вива (MAE = 0,000 м/с).",
            "Доказано безразмерное подобие миссий: a₂/a₁ (1,5237 и 1,5240), траектория 1-го типа T_пер/T_H (0,645 и 0,637), безразмерный апоцентр r_a/R_пл (6,275 и 6,273).",
        ],
        font_pt=11.8,
    )
    _add_vline(s12, 7.75, 1.40, 5.2)
    _add_section_text(
        s12, 8.05, 1.40, 4.7, 5.2,
        "Подготовленные материалы",
        [
            "Репозиторий GitHub (deverdum/mariner9): код Python, 14 тестов pytest, модель Mariner-9.craft.",
            "Телеметрия KSP и модели (13 CSV/JSON файлов) + 5 сводных таблиц погрешностей.",
            "7 инженерных графиков/схем и 5 кадров реального прогона в KSP.",
            "Светлая 2D-анимация перелёта (GIF) и полная запись полёта в KSP (HD 720p MP4).",
            "Отчёт DOCX и презентация PPTX с распределением вклада 4 участников.",
        ],
        font_pt=11.6,
    )

    PPTX_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(PPTX_PATH))
    print(f"Презентация сохранена: {PPTX_PATH}")
    return PPTX_PATH


if __name__ == "__main__":
    build_presentation()
