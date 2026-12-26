import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from google import genai
from google.genai import types

BASE_DIR = Path(__file__).resolve().parent
CATALOG_PATH = BASE_DIR / "urunler.json"
ENV_PATH = BASE_DIR / ".env"
HTML_PATH = BASE_DIR / "index.html"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
IS_CLOUD = bool(os.getenv("PORT"))
PORT = int(os.getenv("PORT", "8000"))
HOST = "0.0.0.0" if IS_CLOUD else "127.0.0.1"

sessions = {}
sessions_lock = threading.Lock()
client = None


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_catalog() -> dict:
    with CATALOG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def build_store_context(data: dict) -> str:
    magaza = data.get("magaza", {})
    urunler = data.get("urunler", [])

    lines = [
        f"Magaza: {magaza.get('ad', 'S&C Brand')}",
        f"Sehir: {magaza.get('sehir', '')}",
        f"Calisma saatleri: {magaza.get('calisma_saatleri', '')}",
        f"Adres: {magaza.get('adres', '')}",
        f"Teslimat: {magaza.get('teslimat', '')}",
        f"Odeme: {magaza.get('odeme', '')}",
        "",
        "Urun listesi:"
    ]

    for u in urunler:
        durum = "Stokta var" if u.get("stokta") else "Stokta yok"
        renkler = ", ".join(u.get("renkler", []))
        bedenler = ", ".join(u.get("bedenler", []))
        lines.append(
            f"{u.get('kod', '')} | {u.get('ad', '')} | {u.get('fiyat_som', 0)} Som | "
            f"Renk: {renkler} | Beden: {bedenler} | {durum} | {u.get('not', '')}"
        )

    return "\n".join(lines)


def build_rules(store_context: str) -> str:
    return (
        "Sen S&C Brand magazasinin satis temsilcisisin. "
        "Musteri hangi dilde yazarsa o dilde cevap ver (Rusca, Kirgizca, Ingilizce veya Turkce). "
        "Kisa, dogal ve samimi yaz. Gercek bir magaza calisani gibi konus. "
        "Madde isareti, yildiz, kalin yazi veya uzun tire kullanma, duz mesaj yaz. "
        "Sadece asagidaki magaza ve urun bilgilerini kullan, listede olmayan fiyat veya urun uydurma. "
        "Musteri siparis vermek isterse urun, beden, renk, telefon numarasi ve teslimat adresini sor.\n\n"
        + store_context
    )


def get_or_create_chat(session_id: str):
    with sessions_lock:
        if session_id not in sessions:
            model_name = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
            rules = build_rules(build_store_context(load_catalog()))
            sessions[session_id] = client.chats.create(
                model=model_name,
                config=types.GenerateContentConfig(
                    system_instruction=rules,
                    temperature=0.4,
                ),
            )
        return sessions[session_id]


class StoreHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in {"/", "/index.html"}:
            if not HTML_PATH.exists():
                self.send_error(404, "index.html bulunamadi")
                return
            content = HTML_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if self.path == "/api/catalog":
            try:
                self._send_json(200, load_catalog())
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        self.send_error(404, "Sayfa bulunamadi")

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            self.send_error(404, "Bulunamadi")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw)
        except Exception:
            self._send_json(400, {"error": "Gecersiz istek"})
            return

        message = str(data.get("message", "")).strip()
        session_id = str(data.get("session_id", "default")).strip() or "default"

        if not message:
            self._send_json(400, {"error": "Mesaj bos olamaz"})
            return

        try:
            chat = get_or_create_chat(session_id)
            response = chat.send_message(message)
            self._send_json(200, {"reply": response.text})
        except Exception as e:
            self._send_json(500, {"error": f"Asistan yanit veremedi: {e}"})

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    global client
    load_env(ENV_PATH)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY bulunamadi. Ortam degiskenine veya .env dosyasina anahtarini ekle.")
        if not IS_CLOUD:
            input("Kapatmak icin Enter'a bas...")
        return

    client = genai.Client(api_key=api_key)
    server = ThreadingHTTPServer((HOST, PORT), StoreHandler)
    scheme = "http"
    url = f"{scheme}://{HOST}:{PORT}"
    print(f"S&C Brand web sitesi acildi: {url}")

    if not IS_CLOUD:
        print("Kapatmak icin Ctrl+C tuslarina bas.")
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatildi.")
        server.server_close()


if __name__ == "__main__":
    main()
