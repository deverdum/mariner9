"""Физические, орбитальные и конструкторские константы проекта «Маринер-9».

Содержит три согласованных набора данных:
  1. Реальная Солнечная система и историческая миссия NASA Mariner 9 (1971).
  2. Планетная система Кербол (KSP 1.12.5): Кербол, Кербин, Дюна.
  3. Массовые и энергетические характеристики модели `craft/Mariner-9.craft` (21 деталь, stock).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

G0: float = 9.80665  # Стандартное ускорение свободного падения (для Isp в СИ и KSP), м/с²
AU_M: float = 149_597_870_700.0  # Астрономическая единица, м
DAY_S: float = 86_400.0  # Земные сутки, с
KERBIN_DAY_S: float = 21_600.0  # Кербинские сутки (6 ч), с


@dataclass(frozen=True)
class BodyConstants:
    name: str
    mu: float  # Гравитационный параметр, м³/с²
    radius_m: float  # Экваториальный радиус, м
    atmosphere_depth_m: float  # Верхняя граница атмосферы, м
    scale_height_m: float  # Шкала высот атмосферы (для барометрической модели), м
    sea_level_density_kg_m3: float  # Плотность атмосферы у поверхности, кг/м³
    rotation_period_s: float  # Период вращения, с
    soi_radius_m: float  # Радиус сферы влияния (SOI), м
    semi_major_axis_m: float  # Большая полуось гелиоцентрической орбиты, м
    eccentricity: float  # Эксцентриситет гелиоцентрической орбиты
    inclination_deg: float  # Наклонение орбиты, град
    lan_deg: float  # Долгота восходящего узла Ω, град
    arg_periapsis_deg: float  # Аргумент перицентра ω, град
    mean_anomaly_epoch_rad: float  # Средняя аномалия в эпоху (UT=0 / J2000), рад

    @property
    def surface_gravity(self) -> float:
        return self.mu / (self.radius_m ** 2)


# =============================================================================
# 1. РЕАЛЬНАЯ СОЛНЕЧНАЯ СИСТЕМА (JPL / NASA)
# =============================================================================
SUN_MU: float = 1.32712440018e20  # м³/с²

EARTH = BodyConstants(
    name="Earth",
    mu=3.986004418e14,
    radius_m=6_378_137.0,
    atmosphere_depth_m=100_000.0,
    scale_height_m=8_500.0,
    sea_level_density_kg_m3=1.225,
    rotation_period_s=86_164.0905,
    soi_radius_m=924_600_000.0,
    semi_major_axis_m=1.00000011 * AU_M,
    eccentricity=0.01671022,
    inclination_deg=0.00005,
    lan_deg=-11.26064,
    arg_periapsis_deg=114.20783,
    mean_anomaly_epoch_rad=math.radians(357.51716),
)

MARS = BodyConstants(
    name="Mars",
    mu=4.282837e13,
    radius_m=3_396_200.0,
    atmosphere_depth_m=120_000.0,
    scale_height_m=11_100.0,
    sea_level_density_kg_m3=0.020,
    rotation_period_s=88_642.684,
    soi_radius_m=577_200_000.0,
    semi_major_axis_m=1.52366231 * AU_M,
    eccentricity=0.09341233,
    inclination_deg=1.85061,
    lan_deg=49.57854,
    arg_periapsis_deg=286.46230,
    mean_anomaly_epoch_rad=math.radians(19.41248),
)


# =============================================================================
# 2. ПЛАНЕТНАЯ СИСТЕМА КЕРБОЛ (KSP 1.12.5)
# =============================================================================
KERBOL_MU: float = 1.1723328e18  # м³/с²

KERBIN = BodyConstants(
    name="Kerbin",
    mu=3.5316000e12,
    radius_m=600_000.0,
    atmosphere_depth_m=70_000.0,
    scale_height_m=5_600.0,
    sea_level_density_kg_m3=1.225,
    rotation_period_s=21_549.425,
    soi_radius_m=84_159_286.0,
    semi_major_axis_m=13_599_840_256.0,
    eccentricity=0.0,
    inclination_deg=0.0,
    lan_deg=0.0,
    arg_periapsis_deg=0.0,
    mean_anomaly_epoch_rad=3.14,
)

DUNA = BodyConstants(
    name="Duna",
    mu=3.0136321e11,
    radius_m=320_000.0,
    atmosphere_depth_m=50_000.0,
    scale_height_m=5_700.0,
    sea_level_density_kg_m3=0.145,
    rotation_period_s=65_517.859,
    soi_radius_m=47_921_949.0,
    semi_major_axis_m=20_726_155_264.0,
    eccentricity=0.051,
    inclination_deg=0.06,
    lan_deg=135.5,
    arg_periapsis_deg=0.0,
    mean_anomaly_epoch_rad=3.14,
)


# =============================================================================
# 3. ИСТОРИЧЕСКИЕ ДАННЫЕ NASA MARINER 9 (1971)
# Источники: NASA NSSDCA (1971-051A), JPL Mariner Mars 1971 Project Final Report
# =============================================================================
@dataclass(frozen=True)
class NasaMariner9Reference:
    launch_date_utc: str = "1971-05-30 22:23:00 UTC"
    tcm1_date_utc: str = "1971-06-05 00:22:00 UTC"
    moi_date_utc: str = "1971-11-14 00:18:00 UTC"
    end_of_mission_utc: str = "1972-10-27 22:32:00 UTC"
    launch_vehicle: str = "Atlas SLV-3C / Centaur D (AC-23)"

    # Массовые характеристики АМС (после отделения от Centaur)
    wet_mass_kg: float = 997.9
    dry_mass_kg: float = 558.8
    propellant_mass_kg: float = 439.1

    # Маршевая ДУ АМС (Aerojet-General / Rocketdyne 300 lbf, N2O4 + MMH)
    engine_thrust_n: float = 1_334.5  # 300 lbf
    engine_isp_s: float = 286.0  # Оценочный удельный импульс в вакууме

    # Ключевые баллистические параметры реального полёта (JPL / NASA NSSDCA)
    parking_orbit_alt_km: float = 185.0
    c3_km2_s2: float = 9.40  # Характеристическая энергия отлёта (v_inf ≈ 3.066 км/с)
    v_inf_launch_m_s: float = 3_066.0
    delta_v_tmi_m_s: float = 3_647.0  # Импульс отлёта с опорной орбиты ~185 км
    tcm1_delta_v_m_s: float = 6.73  # Единственная коррекция курса (5 июня 1971)
    transfer_days: float = 167.08  # 30 мая 22:23 -> 14 ноября 00:18 (167 сут 1 ч 55 мин)
    heliocentric_distance_km: float = 398_000_000.0
    v_inf_arrival_m_s: float = 3_124.0  # Гиперболический избыток подлёта к Марсу (JPL)

    # Выход на орбиту Марса (MOI — Mars Orbit Insertion, 14 ноября 1971)
    moi_delta_v_m_s: float = 1_600.5
    moi_burn_duration_s: float = 915.6  # 15 мин 15.6 с
    moi_fuel_used_kg: float = 417.0  # Из 439.1 кг запаса (остаток ~22 кг на коррекции орбиты)

    # Начальная орбита захвата (14 ноября 1971)
    capture_periapsis_km: float = 1_398.0
    capture_apoapsis_km: float = 17_916.0
    capture_period_hours: float = 12.567  # 12 ч 34 мин
    capture_eccentricity: float = 0.6334
    capture_inclination_deg: float = 64.36

    # Рабочая орбита картографирования (после коррекций 16 ноября и 30 декабря 1971)
    science_periapsis_km: float = 1_650.0
    science_apoapsis_km: float = 16_860.0
    science_period_hours: float = 11.991  # 11 ч 59 мин 28 с
    science_eccentricity: float = 0.6012

    # Научные итоги
    images_returned: int = 7_329
    surface_mapped_pct: float = 85.0
    orbits_completed: int = 698


NASA_REF = NasaMariner9Reference()


# =============================================================================
# 4. ПАРАМЕТРЫ КОСМИЧЕСКОГО КОМПЛЕКСА `craft/Mariner-9.craft` (KSP 1.12.5)
# =============================================================================
@dataclass(frozen=True)
class StageSpec:
    name: str
    role: str
    dry_mass_kg: float  # Сухая масса самой ступени (без полезной нагрузки выше)
    propellant_mass_kg: float  # Масса топлива ступени
    thrust_vac_n: float
    thrust_asl_n: float
    isp_vac_s: float
    isp_asl_s: float
    engine_name: str
    tank_name: str


# Состав ступеней точно соответствует `craft/Mariner-9.craft` (21 деталь stock):
# Зонд «Маринер-9» (10 деталей):
#   probeCoreOcto.v2 (100 кг) + 2×batteryBankMini (20 кг) + RelayAntenna50 (300 кг)
#   + 4×solarPanels4 (70 кг) + fuelTankSmallFlat (62.5 кг сух + 500 кг топл)
#   + liquidEngineMini.v2 «Spark» (130 кг, 20 кН, Isp 320 с)
STAGE_PROBE = StageSpec(
    name="АМС «Маринер-9» (Ступень 3)",
    role="Перелётная коррекция (TCM) и торможение у Дюны (DOI)",
    dry_mass_kg=682.5,
    propellant_mass_kg=500.0,
    thrust_vac_n=20_000.0,
    thrust_asl_n=16_562.5,
    isp_vac_s=320.0,
    isp_asl_s=265.0,
    engine_name="48-7S «Spark»",
    tank_name="FL-T100 (45 LF + 55 Ox)",
)

# Разгонный блок (аналог «Центавр D», 4 детали):
#   Separator.2 (250 кг) + fairingSize2 база (350 кг) + панель обтекателя (~350 кг сбрас.)
#   + Rockomax32.BW (2000 кг сух + 16000 кг топл) + engineLargeSkipper.v2 (3000 кг)
STAGE_2_CENTAUR = StageSpec(
    name="Разгонный блок (аналог Centaur D)",
    role="Довыведение на опорную орбиту Кербина и разгон к Дюне (TDI)",
    dry_mass_kg=5_600.0,  # После сброса створок обтекателя (250 + 350 + 2000 + 3000)
    propellant_mass_kg=16_000.0,
    thrust_vac_n=650_000.0,
    thrust_asl_n=568_750.0,
    isp_vac_s=320.0,
    isp_asl_s=280.0,
    engine_name="RE-I5 «Skipper»",
    tank_name="Rockomax X200-32 (1440 LF + 1760 Ox)",
)

# Первая ступень (аналог «Атлас SLV-3C», 3 детали + 4 стартовых опоры TT18-A):
#   Separator.2 (250 кг) + Rockomax64.BW (4000 кг сух + 32000 кг топл)
#   + SSME «Vector» (4000 кг)
STAGE_1_ATLAS = StageSpec(
    name="Первая ступень (аналог Atlas SLV-3C)",
    role="Атмосферный участок старта и гравитационный разворот",
    dry_mass_kg=8_250.0,  # 250 + 4000 + 4000
    propellant_mass_kg=32_000.0,
    thrust_vac_n=1_000_000.0,
    thrust_asl_n=936_508.0,
    isp_vac_s=315.0,
    isp_asl_s=295.0,
    engine_name="S3 KS-25 «Vector»",
    tank_name="Rockomax Jumbo-64 (2880 LF + 3520 Ox)",
)

FAIRING_SHELL_MASS_KG: float = 350.0  # Оценочная масса створок AE-FF2, сбрасываемых на h > 60 км

# Целевые параметры орбит в KSP (масштабное подобие миссии Mariner 9):
# У реального Mariner-9 начальная орбита захвата: r_p = 4794 км (1.41 R_Mars),
# r_a = 21312 км (6.28 R_Mars), e = 0.633.
# Для Дюны (R_Duna = 320 км, атмосфера 50 км) масштабно-подобная орбита:
# h_p ≈ 130 км (r_p = 450 км = 1.41 R_Duna), h_a ≈ 1680 км (r_a = 2000 км = 6.25 R_Duna), e ≈ 0.633!
KSP_PARKING_ALTITUDE_M: float = 100_000.0  # 100 км круговая опорная орбита Кербина
KSP_DUNA_TARGET_PERIAPSIS_M: float = 130_000.0  # 130 км над поверхностью Дюны (r_p = 1.41 R_Duna)
KSP_DUNA_TARGET_APOAPSIS_M: float = 1_680_000.0  # 1680 км над поверхностью Дюны (r_a = 6.25 R_Duna, e ≈ 0.633)
