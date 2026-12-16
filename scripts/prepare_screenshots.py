"""Подготовка скриншотов KSP для вставки в отчёт DOCX и презентацию PPTX.

Мягко корректирует гамму тёмных орбитальных кадров (ночной старт и теневые участки
у Дюны), чтобы корпус аппарата и солнечные панели были хорошо различимы при печати и на проекторе,
сохраняя оригиналы в `screenshots/` нетронутыми.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "screenshots"
OUT_DIR = ROOT / "output" / "screenshots_print"


def prepare_screenshots() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results: list[Path] = []
    if not SRC_DIR.exists():
        return results

    for img_path in sorted(SRC_DIR.glob("*.png")):
        with Image.open(img_path) as im:
            rgb = im.convert("RGB")
            arr = np.asarray(rgb, dtype=np.float32) / 255.0
            mean_luma = float(arr.mean())
            # Если кадр ночной/теневой (средняя яркость < 0.15), мягко вытягиваем тени (гамма 0.65)
            if mean_luma < 0.15:
                arr = np.clip(arr, 0.0, 1.0) ** 0.65
                rgb = Image.fromarray((arr * 255.0).astype(np.uint8), mode="RGB")
                rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
            # Сжимаем в чистый 1600px JPEG/PNG для быстрого и чёткого открытия DOCX/PPTX
            if rgb.width > 1600:
                new_h = int(rgb.height * 1600 / rgb.width)
                rgb = rgb.resize((1600, new_h), Image.Resampling.LANCZOS)
            out_path = OUT_DIR / f"{img_path.stem}.jpg"
            rgb.save(out_path, format="JPEG", quality=92, optimize=True)
            results.append(out_path)
    print(f"Подготовлено {len(results)} скриншотов для отчёта/презентации в {OUT_DIR}")
    return results


if __name__ == "__main__":
    prepare_screenshots()
