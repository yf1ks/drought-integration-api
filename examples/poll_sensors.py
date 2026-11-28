"""Пример опроса API Drought: раз в минуту смотрит датчики и реагирует на сухость.

pip install requests
Запуск:  set DROUGHT_TOKEN=drt_...   и   python poll_sensors.py
"""
import os
import time

import requests

BASE = os.environ.get("DROUGHT_URL", "http://127.0.0.1:8765/api/v1")
HEADERS = {"Authorization": "Bearer " + os.environ.get("DROUGHT_TOKEN", "")}
DRY_PERCENT = 30          # порог «сухо» по умолчанию в программе — 300 из 1000


def check_once():
    sensors = requests.get(f"{BASE}/sensors", headers=HEADERS, timeout=5).json()["sensors"]
    for s in sensors:
        v = s["values"] or {}
        if s["is_test"] or v.get("water_percent") is None:
            continue
        if v["water_percent"] < DRY_PERCENT and not s["raining"]:
            analysis = requests.get(f"{BASE}/sensors/{s['id']}/analysis", headers=HEADERS, timeout=10)
            reliability = analysis.json()["evidence"]["reliability"]["score"] if analysis.ok else 0
            print(f"{s['name']}: сухо ({v['water_percent']} %), достоверность выводов {reliability}/100")
            if reliability >= 45:
                print("  → можно запускать полив / ставить миссию дрону")


if __name__ == "__main__":
    print(requests.get(f"{BASE}/health", timeout=5).json())
    while True:
        try:
            check_once()
        except requests.RequestException as err:
            print("нет связи с программой:", err)
        time.sleep(60)
