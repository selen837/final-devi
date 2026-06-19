import asyncio
import sqlite3
from bs4 import BeautifulSoup
import httpx
import logging

# Loglama ayarları (Süreci terminalde takip etmek için)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class DistributedScraper:
    def __init__(self, db_name="veri_madenciligi.db"):
        self.db_name = db_name
        self.init_database()

    def init_database(self):
        """Veritabanını ve gerekli tabloyu oluşturur."""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS temiz_veriler (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT,
                    baslik TEXT,
                    temiz_icerik TEXT,
                    kayit_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
        logging.info("SQLite Veritabanı ve tablolar hazırlandı.")

    def veri_temizle(self, ham_metin):
        """Veri Madenciliği Adımı: Metindeki gereksiz boşlukları ve satır başlarını temizler."""
        if not ham_metin:
            return ""
        # Satır aralarındaki fazladan boşlukları ve gizli karakterleri temizleme
        temiz_metin = " ".join(ham_metin.split())
        return temiz_metin

    async def sayfa_kazı(self, client, url):
        """Asenkron olarak hedef web sitesinden veri toplar."""
        try:
            logging.info(f"İstek gönderiliyor: {url}")
            response = await client.get(url, timeout=10.0, follow_redirects=True)

            if response.status_code == 200:
                html_icerik = response.text

                # HTML Ayrıştırma (Parsing)
                soup = BeautifulSoup(html_icerik, 'html.parser')

                # Örnek olarak sayfa başlığını ve body içindeki metni alıyoruz
                baslik = soup.title.string if soup.title else "Başlık Bulunamadı"
                ham_metin = soup.get_text()

                # Veri Temizleme fonksiyonunu çağırma
                temiz_metin = self.veri_temizle(ham_metin)

                # Veritabanına kaydetme
                self.veritabanina_kaydet(url, baslik, temiz_metin[:500])  # İlk 500 karakteri örnek olarak kaydediyoruz
                logging.info(f"Başarıyla tamamlandı ve kaydedildi: {url}")
            else:
                logging.warning(f"Hata kodu {response.status_code}: {url}")

        except Exception as e:
            logging.error(f"Sistem hatası ({url}): {str(e)}")

    def veritabanina_kaydet(self, url, baslik, temiz_metin):
        """Temizlenen verileri SQLite veritabanına yazar."""
        try:
            with sqlite3.connect(self.db_name) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO temiz_veriler (url, baslik, temiz_icerik)
                    VALUES (?, ?, ?)
                """, (url, baslik, temiz_metin))
                conn.commit()
        except sqlite3.Error as e:
            logging.error(f"Veritabanına kaydedilirken hata oluştu: {e}")

    async def calis(self, hedef_urller):
        """Tüm web sitelerini asenkron (eşzamanlı) olarak taratır."""
        # Dağıtık/Asenkron mimari için HTTPX AsyncClient kullanıyoruz
        limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
        async with httpx.AsyncClient(limits=limits) as client:
            tasks = [self.sayfa_kazı(client, url) for url in hedef_urller]
            # Tüm görevleri aynı anda/asenkron başlatır
            await asyncio.gather(*tasks)


# --- PROGRAMIN ÇALIŞTIRILMA ALANI ---
if __name__ == "__main__":
    # Test amaçlı belirlenen örnek hedef web siteleri (Buraları değiştirebilirsiniz)
    siteler =[
        # Koddaki TARGET_URLS listesini bul ve sadece bu 4 linkle değiştir:
        "https://www.python.org",
        "https://example.com",
        "https://www.iana.org",  # İnternet protokol numaraları resmi sitesi (Asla çökmez, çok hızlıdır)
        "https://www.rfc-editor.org"  # İnternet standartları döküman havuzu (Botlara açıktır ve salisede döner)
]
    print("=== Asenkron Dağıtık Web Örümceği Başlatılıyor ===")
    scraper = DistributedScraper()

    # Asenkron ana döngüyü çalıştırma
    asyncio.run(scraper.calis(siteler))
    print("=== Tarama ve Veri Madenciliği İşlemi Bitti ===")