import json
import os
from pathlib import Path
from google import genai
from google.genai import types

BASE_DIR = Path(__file__).resolve().parent
CATALOG_PATH = BASE_DIR / "urunler.json"
ENV_PATH = BASE_DIR / ".env"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_catalog(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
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
        "Musteri hangi dilde yazarsa o dilde cevap ver (Rusca, Kirgizca veya Turkce). "
        "Kisa, dogal ve samimi yaz. Gercek bir magaza calisani gibi konus. "
        "Madde isareti, yildiz, kalin yazi veya uzun tire kullanma, duz mesaj yaz. "
        "Sadece asagidaki magaza ve urun bilgilerini kullan, listede olmayan fiyat veya urun uydurma. "
        "Musteri siparis vermek isterse urun, beden, renk, telefon numarasi ve teslimat adresini sor.\n\n"
        + store_context
    )


def main() -> None:
    load_env(ENV_PATH)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY bulunamadi. .env dosyasina anahtarini ekle.")
        input("Kapatmak icin Enter'a bas...")
        return

    model_name = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    catalog = load_catalog(CATALOG_PATH)
    rules = build_rules(build_store_context(catalog))

    client = genai.Client(api_key=api_key)
    chat = client.chats.create(
        model=model_name,
        config=types.GenerateContentConfig(
            system_instruction=rules,
            temperature=0.4,
        ),
    )

    print("S&C Brand AI Asistani Hazir! (Cikmak icin 'cikis' yaz)")

    while True:
        try:
            user_input = input("\nMusteri: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGorusmek uzere.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"cikis", "exit", "quit", "q"}:
            print("Gorusmek uzere.")
            break

        try:
            response = chat.send_message(user_input)
            print(f"Asistan: {response.text}")
        except Exception as e:
            print(f"Hata olustu: {e}")


if __name__ == "__main__":
    main()
