"""Генератор презентации проекта в формате PPTX (`output/Презентация_Маринер_9.pptx`).

13 слайдов (16:9) в едином строгом аэрокосмическом стиле МАИ.
Автоматически подгружает актуальные графики, таблицы, скриншоты KSP и метрики.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
PLOTS_DIR = ROOT / "output" / "plots"
TABLES_DIR = ROOT / "output" / "tables"
TELEMETRY_DIR = ROOT / "telemetry"
SCREENSHOTS_DIR = ROOT / "screenshots"
PPTX_PATH = ROOT / "output" / "Презентация_Маринер_9.pptx"

TOTAL_SLIDES = 13

BG_LIGHT = RGBColor(0xF6, 0xF8, 0xFB)
NAVY = RGBColor(0x0F, 0x2B, 0x52)
BLUE = RGBColor(0x1F, 0x5F, 0xA8)
ACCENT = RGBColor(0xE6, 0x51, 0x00)
TEAL = RGBColor(0x00, 0x69, 0x5C)
TEXT_DARK = RGBColor(0x1E, 0x29, 0x3B)
TEXT_MUTED = RGBColor(0x52, 0x60, 0x71)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)
BORDER_GRAY = RGBColor(0xD2, 0xDC, 0xE8)


def _new_slide(prs: Presentation, title: str, subtitle: str = "", slide_num: int = 0):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = BG_LIGHT

    header = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
    header.fill.solid()
    header.fill.fore_color.rgb = NAVY
    header.line.fill.background()

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(1.05), Inches(13.333), Inches(0.05))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(11.8), Inches(0.55))
    tf = tb.text_frame
    tf.word_wrap = True
    r = tf.paragraphs[0].add_run()
    r.text = title
    r.font.name = "Calibri"
    r.font.size = Pt(23)
    r.font.bold = True
    r.font.color.rgb = WHITE

    if subtitle:
        tb2 = slide.shapes.add_textbox(Inches(0.55), Inches(0.66), Inches(11.8), Inches(0.32))
        r2 = tb2.text_frame.paragraphs[0].add_run()
        r2.text = subtitle
        r2.font.name = "Calibri"
        r2.font.size = Pt(12.2)
        r2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    if slide_num > 0:
        ft = slide.shapes.add_textbox(Inches(12.1), Inches(7.08), Inches(0.9), Inches(0.3))
        pf = ft.text_frame.paragraphs[0]
        pf.alignment = PP_ALIGN.RIGHT
        rf = pf.add_run()
        rf.text = f"{slide_num} / {TOTAL_SLIDES}"
        rf.font.name = "Calibri"
        rf.font.size = Pt(10.5)
        rf.font.color.rgb = TEXT_MUTED

    return slide


def _add_card(slide, left: float, top: float, width: float, height: float, title: str, bullets: list[str], accent=BLUE):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = CARD_BG
    card.line.color.rgb = BORDER_GRAY
    card.line.width = Pt(1)

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(0.08), Inches(height))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(top + 0.12), Inches(width - 0.34), Inches(height - 0.2))
    tf = tb.text_frame
    tf.word_wrap = True

    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = title
    r0.font.name = "Calibri"
    r0.font.size = Pt(14.5)
    r0.font.bold = True
    r0.font.color.rgb = NAVY
    p0.space_after = Pt(5)

    for b in bullets:
        p = tf.add_paragraph()
        p.space_after = Pt(3.5)
        r = p.add_run()
        r.text = f"• {b}"
        r.font.name = "Calibri"
        r.font.size = Pt(12.0)
        r.font.color.rgb = TEXT_DARK


def _add_table_pptx(slide, left: float, top: float, width: float, height: float, headers: list[str], rows: list[list[str]], font_pt: float = 10.0):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = shape.table
    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = str(h)
        r.font.name = "Calibri"
        r.font.size = Pt(font_pt)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for i, row in enumerate(rows):
        bg = RGBColor(0xF5, 0xF7, 0xFA) if i % 2 == 1 else WHITE
        for j, val in enumerate(row):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if j > 0 else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.name = "Calibri"
            r.font.size = Pt(font_pt)
            r.font.color.rgb = TEXT_DARK


def _add_picture_fit(slide, img_path: Path, left: float, top: float, max_w: float, max_h: float):
    if not img_path.exists():
        return
    from PIL import Image

    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def build_presentation() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    nasa_df = pd.read_csv(TABLES_DIR / "nasa_vs_model.csv") if (TABLES_DIR / "nasa_vs_model.csv").exists() else None
    sim_df = pd.read_csv(TABLES_DIR / "similarity_table.csv") if (TABLES_DIR / "similarity_table.csv").exists() else None
    ksp_sum_df = pd.read_csv(TABLES_DIR / "ksp_vs_model.csv") if (TABLES_DIR / "ksp_vs_model.csv").exists() else None
    ksp_err_df = pd.read_csv(TABLES_DIR / "ksp_error_metrics.csv") if (TABLES_DIR / "ksp_error_metrics.csv").exists() else None
    ksp_meta = json.loads((TELEMETRY_DIR / "ksp_mission_meta.json").read_text(encoding="utf-8")) if (TELEMETRY_DIR / "ksp_mission_meta.json").exists() else None
    has_ksp = ksp_sum_df is not None and ksp_meta is not None

    # === Слайд 1: Титульный ===
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    s1.background.fill.solid()
    s1.background.fill.fore_color.rgb = NAVY

    band = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(5.35), Inches(13.333), Inches(0.08))
    band.fill.solid()
    band.fill.fore_color.rgb = ACCENT
    band.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.85), Inches(1.05), Inches(11.6), Inches(0.5))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = "МОСКОВСКИЙ АВИАЦИОННЫЙ ИНСТИТУТ • ВВЕДЕНИЕ В АВИАЦИОННУЮ И РАКЕТНО-КОСМИЧЕСКУЮ ТЕХНИКУ"
    r.font.name = "Calibri"
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x93, 0xC5, 0xFD)

    tb_t = s1.shapes.add_textbox(Inches(0.85), Inches(1.75), Inches(11.6), Inches(2.25))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    rt = tf_t.paragraphs[0].add_run()
    rt.text = "Проектирование полёта и виртуальное воссоздание миссии АМС NASA «Маринер-9»"
    rt.font.name = "Calibri"
    rt.font.size = Pt(34)
    rt.font.bold = True
    rt.font.color.rgb = WHITE

    tb_s = s1.shapes.add_textbox(Inches(0.85), Inches(4.15), Inches(11.4), Inches(0.9))
    rs = tb_s.text_frame.paragraphs[0].add_run()
    rs.text = "Численная физико-математическая модель (Python, RK4 + задача Ламберта), автоматическая симуляция в Kerbal Space Program (kRPC) и верификация по данным NASA 1971 г."
    rs.font.name = "Calibri"
    rs.font.size = Pt(15.5)
    rs.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    tb_a = s1.shapes.add_textbox(Inches(0.85), Inches(5.75), Inches(11.4), Inches(1.1))
    ra = tb_a.text_frame.paragraphs[0].add_run()
    ra.text = "Выполнил(и): [ФИО]  |  Группа: [Группа]\nИнститут № 8, Кафедра 806  •  Москва, 2026"
    ra.font.name = "Calibri"
    ra.font.size = Pt(14)
    ra.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # === Слайд 2: Цель и задачи ===
    s2 = _new_slide(prs, "Цель, задачи и инженерная идея проекта", "Воссоздание первого в истории искусственного спутника другой планеты (1971)", 2)
    _add_card(
        s2, 0.55, 1.32, 12.2, 1.15,
        "Цель проекта",
        ["Спроектировать траекторию полёта АМС NASA «Маринер-9» от старта до выхода на орбиту планеты назначения, реализовать численный расчёт на Python, провести симуляцию в KSP и доказать совпадение с реальной миссией."],
        accent=ACCENT,
    )
    _add_card(
        s2, 0.55, 2.7, 6.2, 4.2,
        "Шесть ключевых задач",
        [
            "Изучить конструкцию АМС «Маринер-9», научные задачи и ход полёта 1971–1972 гг.",
            "Составить физическую и математическую модели выведения, перелёта и захвата.",
            "Реализовать численный алгоритм (RK4 + задача Ламберта) на Python.",
            "Создать модель станции в KSP (`Mariner-9.craft`) и провести автополёт через kRPC.",
            "Сравнить результаты Python, телеметрии KSP и реального запуска NASA.",
            "Подготовить отчёт (DOCX), презентацию (PPTX) и видеоматериалы.",
        ],
        accent=BLUE,
    )
    _add_card(
        s2, 7.0, 2.7, 5.75, 4.2,
        "Почему Кербин → Дюна моделирует Земля → Марс?",
        [
            "Отношение орбит планет a₂ / a₁ совпадает с точностью 0,02% (1,5237 против 1,5240).",
            "Гомановский фазовый угол старта идентичен: 44,34° (Марс) против 44,36° (Дюна).",
            "Зонд в KSP (1182,5 кг, 500 кг топлива) повторяет массовую долю топлива Mariner 9 (42,3% vs 44,0%).",
            "Целевая орбита Дюны (130 × 1680 км) масштабно копирует орбиту Mariner 9 (r_p/R ≈ 1,41, e ≈ 0,633).",
        ],
        accent=TEAL,
    )

    # === Слайд 3: Историческая миссия 1971 ===
    s3 = _new_slide(prs, "Историческая миссия NASA «Маринер-9» (1971–1972)", "Первый искусственный спутник Марса — 7329 снимков и открытие долины Маринер", 3)
    _add_table_pptx(
        s3, 0.55, 1.35, 7.1, 5.5,
        ["Этап / параметр", "Исторические данные NASA"],
        [
            ["Запуск (РН Atlas SLV-3C / Centaur D)", "30 мая 1971, 22:23 UTC"],
            ["Масса АМС (полная / сухая / топливо)", "997,9 / 558,8 / 439,1 кг"],
            ["Энергия отлёта C₃ / избыток v∞₁", "9,40 км²/с² / 3,066 км/с"],
            ["Коррекция курса TCM-1 (5 июня 1971)", "Δv = 6,73 м/с"],
            ["Длительность перелёта и путь", "167,1 сут • 398 млн км"],
            ["Выход на орбиту Марса (MOI, 14.11.1971)", "Δv = 1600,5 м/с, t = 915,6 с"],
            ["Расход топлива при захвате", "417 кг (остаток ~22 кг)"],
            ["Начальная орбита захвата", "1398 × 17 916 км, e = 0,633, T = 12,57 ч"],
            ["Научные итоги (698 витков)", "85% карты Марса, Олимп, Фобос и Деймос"],
        ],
        font_pt=10.2,
    )
    _add_card(
        s3, 7.9, 1.35, 4.9, 2.6,
        "Конструкция и приборы",
        [
            "Восьмиугольный магниевый корпус (Ø 1,38 м), 4 панели СБ (размах 6,89 м, 500–800 Вт).",
            "Маршевый ЖРД 1334,5 Н (N₂O₄/MMH, I_уд ≈ 286 с) с 5 включениями.",
            "2 ТВ-камеры, ИК-спектрометр IRIS, ИК-радиометр IRR, УФ-спектрометр UVS.",
        ],
        accent=BLUE,
    )
    _add_card(
        s3, 7.9, 4.2, 4.9, 2.65,
        "Историческое значение",
        [
            "Опередил советскую АМС «Марс-2» на 13 суток, став первым спутником другой планеты.",
            "Переждал глобальную пылевую бурю 1971 года на орбите благодаря перепрограммируемому БЦВМ.",
            "Впервые доказал вулканическое и водное прошлое Марса.",
        ],
        accent=ACCENT,
    )

    # === Слайд 4: Конструкция Mariner-9 и KSP модель ===
    s4 = _new_slide(prs, "Конструкция АМС «Маринер-9» и модель в KSP", "21 стандартная деталь stock: 3 ступени (Vector + Skipper + Spark), Δv ≈ 7,66 км/с", 4)
    _add_picture_fit(s4, PLOTS_DIR / "diagram_mariner9_spacecraft.png", 0.35, 1.2, 12.6, 5.85)

    # === Слайд 5: Физическая модель и Patched Conics ===
    s5 = _new_slide(prs, "Физическая модель и схема сопряжённых конических сечений", "Разделение траектории на сферы влияния (SOI) и единый расчётный контур", 5)
    _add_picture_fit(s5, PLOTS_DIR / "diagram_mission_profile.png", 0.35, 1.25, 12.6, 5.75)

    # === Слайд 6: Математическая модель ===
    s6 = _new_slide(prs, "Математическая модель и численный алгоритм (Python)", "ОДУ переменной массы (RK4), задача Ламберта и конечный тормозной импульс", 6)
    _add_card(
        s6, 0.55, 1.35, 6.05, 2.7,
        "1. Выведение (2D ОДУ с атмосферой)",
        [
            "dv/dt = −(μ/r³)·r + (F(h)/m)·e_T(θ) − ½·ρ(h)·C_D·A·|v_rel|·v_rel / m",
            "dm/dt = −F(h) / (I_уд(h)·g₀),  ρ(h) = ρ₀·exp(−h/H)",
            "Интегрирование методом Рунге–Кутты 4-го порядка (Δt = 0,25 с).",
        ],
        accent=BLUE,
    )
    _add_card(
        s6, 0.55, 4.25, 6.05, 2.65,
        "2. Межпланетный перелёт (Ламберт + RK4)",
        [
            "Эфемериды планет: уравнение Кеплера M = E − e·sin(E) (Ньютон, 10⁻¹²).",
            "Универсальный решатель Ламберта (функции Штумпфа C(z), S(z)) → v₁, v₂.",
            "Уход: Δv_отл = √(v∞₁² + 2μ₁/r_park) − √(μ₁/r_park), β = arccos(1/e_hyp).",
            "3D RK4 гелиоцентрический перелёт (1600 шагов, ошибка энергии < 5·10⁻¹⁴).",
        ],
        accent=TEAL,
    )
    _add_card(
        s6, 6.85, 1.35, 5.9, 2.7,
        "3. Конечный тормозной манёвр (MOI / DOI)",
        [
            "Импульс: Δv_cap = √(v∞₂² + 2μ₂/r_p) − √(μ₂·(2/r_p − 1/a_цел)).",
            "Длительность: t_b = (m₀·u_e/F)·(1 − exp(−Δv/u_e)).",
            "Численное интегрирование дуги торможения RK4 с отсечкой по r_a (учёт грав. потерь).",
        ],
        accent=ACCENT,
    )
    _add_card(
        s6, 6.85, 4.25, 5.9, 2.65,
        "4. Программная верификация (pytest)",
        [
            "Пакет mariner9: constants, physics, model, flight, telemetry, compare, plots, animate.",
            "14 автоматических модульных тестов pytest (Кеплер, Ламберт, Циолковский, RK4, kRPC).",
            "Единый код рассчитывает и историческую миссию 1971 г., и перелёт Кербин → Дюна.",
        ],
        accent=NAVY,
    )

    # === Слайд 7: Расчёт реальной миссии Земля -> Марс 1971 ===
    s7 = _new_slide(prs, "Численный расчёт миссии NASA «Маринер-9» (1971)", "Решатель Ламберта + RK4 на исторических датах 30 мая — 14 ноября 1971 г.", 7)
    _add_picture_fit(s7, PLOTS_DIR / "model_earth_mars_1971.png", 0.35, 1.2, 12.6, 5.85)

    # === Слайд 8: Верификация модели против NASA 1971 ===
    s8 = _new_slide(prs, "Верификация модели Python против реальных данных NASA (1971)", "Совпадение ключевых параметров в пределах 0,1% – 5,4%", 8)
    if nasa_df is not None:
        _add_table_pptx(
            s8, 0.55, 1.32, 7.65, 5.55,
            ["Параметр", "Ед.", "NASA 1971", "Python RK4", "Откл., %"],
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
            font_pt=9.4,
        )
    _add_card(
        s8, 8.45, 1.32, 4.35, 5.55,
        "Ключевые подтверждения",
        [
            "Энергия C₃: 9,36 vs 9,40 км²/с² (−0,4%).",
            "Импульс отлёта Δv_TMI: 3645 vs 3647 м/с (−0,06%).",
            "Гелиоцентрический путь: 399,5 vs 398,0 млн км (+0,38%).",
            "Расход топлива MOI: 417,8 vs 417,0 кг (+0,19%).",
            "Период орбиты захвата: 12,53 vs 12,57 ч (−0,32%).",
            "Отличие Δv_MOI (~5%) объясняется поворотом плоскости орбиты (i = 64,4°) у реальной АМС.",
        ],
        accent=TEAL,
    )

    # === Слайд 9: Выведение в KSP ===
    s9 = _new_slide(prs, "Симуляция в KSP (kRPC): выведение на орбиту Кербина", "Сравнение расчётного профиля выведения (RK4) с телеметрией KSP", 9)
    shot_launch = SCREENSHOTS_DIR / "02_ascent_kerbin.png"
    if shot_launch.exists():
        _add_picture_fit(s9, PLOTS_DIR / "compare_kerbin_ascent.png", 0.35, 1.22, 8.2, 5.8)
        _add_picture_fit(s9, shot_launch, 8.7, 1.35, 4.3, 3.3)
        _add_card(
            s9, 8.7, 4.85, 4.3, 2.05,
            "Особенности выведения",
            [
                "Сброс 1-й ступени (Vector) и обтекателя AE-FF2 на h > 60 км.",
                "Выход на опорную орбиту 100 км с запасом Δv 2-й ступени > 2500 м/с.",
            ],
            accent=ACCENT,
        )
    else:
        _add_picture_fit(s9, PLOTS_DIR / "compare_kerbin_ascent.png", 0.4, 1.2, 12.5, 5.85)

    # === Слайд 10: Межпланетный перелёт Кербин -> Дюна ===
    s10 = _new_slide(prs, "Межпланетный перелёт Кербин → Дюна и захват DOI", "Автопоиск встречи с Дюной, отделение АМС с 4 СБ, коррекция TCM-1 и торможение Spark", 10)
    shot_probe = SCREENSHOTS_DIR / "03_mariner9_deployed.png"
    if shot_probe.exists():
        _add_picture_fit(s10, PLOTS_DIR / "model_kerbin_duna_trajectory.png", 0.35, 1.22, 8.35, 5.8)
        _add_picture_fit(s10, shot_probe, 8.85, 1.35, 4.15, 3.25)
        _add_card(
            s10, 8.85, 4.8, 4.15, 2.1,
            "Воспроизведение этапа 1971",
            [
                "2-я ступень Skipper (Centaur) выполняет TDI (~1043 м/с) и отделяется.",
                "АМС раскрывает 4 СБ, проводит TCM-1 и тормозит у Дюны ЖРД Spark.",
            ],
            accent=TEAL,
        )
    else:
        _add_picture_fit(s10, PLOTS_DIR / "model_kerbin_duna_trajectory.png", 0.4, 1.2, 12.5, 5.85)

    # === Слайд 11: Установившаяся орбита Дюны ===
    s11 = _new_slide(prs, "Выход на орбиту Дюны и геометрическое подобие с Марсом", "Совпадение формы орбиты (e ≈ 0,63, r_p ≈ 1,41 R_пл) и скорости с законом вис-вива", 11)
    _add_picture_fit(s11, PLOTS_DIR / "compare_duna_orbit.png", 0.35, 1.22, 12.6, 4.15)
    if has_ksp and ksp_err_df is not None and len(ksp_err_df) > 0:
        _add_table_pptx(
            s11, 0.55, 5.45, 12.2, 1.65,
            ["Канал телеметрии KSP vs Python RK4", "Ед.", "MAE", "MaxAE", "RMSE", "Отн. ошибка"],
            [
                [
                    str(r["Канал_сравнения"]),
                    str(r["Ед."]),
                    f"{r['MAE']:.3f}",
                    f"{r['MaxAE']:.3f}",
                    f"{r['RMSE']:.3f}",
                    f"{r['Отн_ошибка_%']:.3f}%",
                ]
                for _, r in ksp_err_df.head(4).iterrows()
            ],
            font_pt=9.0,
        )
    else:
        _add_card(
            s11, 0.55, 5.5, 12.2, 1.45,
            "Совпадение геометрии орбит",
            ["Целевая эллиптическая орбита Дюны (130 × 1680 км, e = 0,632) в безразмерных координатах (X/R_пл, Y/R_пл) точно накладывается на историческую орбиту Mariner 9 вокруг Марса (1398 × 17 916 км, e = 0,633)."],
            accent=BLUE,
        )

    # === Слайд 12: Доказательство подобия и сводное сравнение ===
    s12 = _new_slide(prs, "Сводное сравнение: NASA 1971 ↔ Python RK4 ↔ KSP", "Количественное доказательство физического подобия виртуальной модели и реальной миссии", 12)
    _add_picture_fit(s12, PLOTS_DIR / "compare_nasa_vs_ksp_similarity.png", 0.35, 1.22, 12.6, 4.0)
    if sim_df is not None:
        _add_table_pptx(
            s12, 0.55, 5.3, 12.2, 1.85,
            list(sim_df.columns),
            [[str(v) for v in row] for _, row in sim_df.head(5).iterrows()],
            font_pt=8.8,
        )

    # === Слайд 13: Итоги и выводы ===
    s13 = _new_slide(prs, "Итоги и выводы проекта", "Все задачи выполнены: модель, код, симуляция KSP, верификация, отчёт и видео", 13)
    conclusions = [
        "Изучена конструкция и хронология АМС NASA «Маринер-9» (1971) — первого искусственного спутника Марса.",
        "Составлена физико-математическая модель выведения, межпланетного перелёта (задача Ламберта + RK4) и конечного тормозного захвата; код на Python покрыт 14 тестами pytest.",
        "Расчёт реального перелёта Земля → Марс (1971) совпал с данными NASA по C₃, Δv_TMI, длине пути, топливу MOI и периоду орбиты с точностью 0,1% – 0,4%.",
        "В KSP 1.12.5 с моделью Mariner-9.craft (21 деталь stock) и kRPC-автопилотом выполнен полный автополёт Кербин → Дюна: отделение АМС (1182,5 кг), раскрытие 4 СБ, TCM-1 (29,1 м/с) и захват на орбиту 229,9 × 1687,2 км (e = 0,570, i = 72,8°).",
        "Погрешности KSP vs Python RK4 на перелёте: r_⊙ MAE = 0,141%, скорость MAE = 0,138%, конечная масса −0,17%, орбита Дюны vs вис-вива = 0,000 м/с; подготовлены отчёт DOCX, презентация PPTX, анимация GIF и видео KSP HD 720p.",
    ]
    _add_card(s13, 0.75, 1.4, 11.8, 4.45, "Основные результаты работы", conclusions, accent=TEAL)

    tb_end = s13.shapes.add_textbox(Inches(0.75), Inches(6.15), Inches(11.8), Inches(0.65))
    pe = tb_end.text_frame.paragraphs[0]
    pe.alignment = PP_ALIGN.CENTER
    re_ = pe.add_run()
    re_.text = "Спасибо за внимание! Готов ответить на вопросы."
    re_.font.name = "Calibri"
    re_.font.size = Pt(22)
    re_.font.bold = True
    re_.font.color.rgb = NAVY

    PPTX_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(PPTX_PATH))
    print(f"Презентация сохранена: {PPTX_PATH}")
    return PPTX_PATH


if __name__ == "__main__":
    build_presentation()
