# S&C Brand Asistan

Biskek merkezli magazalar icin Rusca, Kirgizca ve Turkce musteri mesajlarini yanitlayan Python botu.

## Kurulum

1. Gerekli paketi yukle:

```bash
pip install -r requirements.txt
```

2. `.env.example` dosyasinin adini `.env` yap ve icine kendi Gemini API anahtarini yaz.

3. Botu calistir:

```bash
python sc_bot.py
```

## Urun ve Fiyat Degistirme

Kodun icine girmeden `urunler.json` dosyasini acip magaza bilgilerini, urun adlarini, bedenleri, fiyatlari ve stok durumunu degistirebilirsin. Kaydedip botu yeniden baslattiginda guncel liste otomatik okunur.
