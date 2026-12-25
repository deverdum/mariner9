"""Простая точка входа пакета mariner9.

Команды:
  python -m mariner9 analyze   — расчёт по формулам, таблицы и 3 графика (высота, скорость, ускорение)
  python -m mariner9 fly       — автоматический полёт Mariner-9.craft в KSP (kRPC)
"""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Проект «Маринер-9»: расчёт и полёт в KSP")
    parser.add_argument("command", choices=["analyze", "fly"], help="Действие для запуска")
    args = parser.parse_args()

    if args.command == "analyze":
        from .analysis import run_analysis

        plots = run_analysis(ROOT)
        print("Готово! Построены 3 графика:")
        for key, path in plots.items():
            print(f"  {key}: {path}")
    elif args.command == "fly":
        from scripts.run_ksp_mission import run_mission

        run_mission()


if __name__ == "__main__":
    main()
