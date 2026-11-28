"""Пример приёмника вебхуков Drought (только стандартная библиотека Python 3.8+).

Запуск:  python webhook_receiver.py --port 8080 --secret ВАШ_СЕКРЕТ
В программе: «Автоматизация» → Вебхуки → адрес http://<IP этого компьютера>:8080/drought
(и тот же адрес можно указать как контроллер агродрона — заявки mission.request придут сюда же).
"""
import argparse
import hashlib
import hmac
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

SECRET = ""


def valid_signature(body: bytes, header: str) -> bool:
    if not SECRET:
        return True                      # секрет не задан — подпись не проверяем
    expected = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header or "")


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if not valid_signature(body, self.headers.get("X-Drought-Signature", "")):
            self.send_response(401)
            self.end_headers()
            return
        data = json.loads(body.decode("utf-8"))
        if data.get("type") == "mission.request":
            t = data["target"]
            print(f"[ДРОН] {data['action']} в точке {t['lat']}, {t['lon']} (r={t['radius_m']} м), "
                  f"приоритет {data['priority']}, тест: {data['is_test']}")
            # здесь — ваша логика: поставить миссию в очередь наземной станции, после выполнения
            # сообщить программе: POST /api/v1/events {"source": "Дрон", "text": "Полив выполнен"}
        else:
            s = data["sensor"]
            print(f"[{data['event']}] {s['name']}: {data['title']} → {data['suggested_action']}; "
                  f"значения {data.get('values')}; тест: {s['is_test']}")
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--secret", default="")
    args = parser.parse_args()
    SECRET = args.secret
    print(f"Жду вебхуки Drought на http://0.0.0.0:{args.port}/ …")
    HTTPServer(("0.0.0.0", args.port), Handler).serve_forever()
