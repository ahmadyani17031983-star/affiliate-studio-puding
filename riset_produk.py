import requests
from bs4 import BeautifulSoup
import pandas as pd
import re

def ekstrak_angka_terjual(teks):
    """Mengubah teks seperti '1,2RB Terjual' menjadi angka murni (1200) untuk diurutkan."""
    if not teks or teks == "-":
        return 0
    teks_bersih = teks.lower().replace("terjual", "").replace("+", "").strip()
    angka_match = re.search(r"[\d,\.]+", teks_bersih)
    if not angka_match:
        return 0
    angka = float(angka_match.group(0).replace(",", "."))
    if "rb" in teks_bersih or "k" in teks_bersih:
        angka *= 1000
    return int(angka)

def cari_produk_terlaris_web(kata_kunci, platform="shopee"):
    domain = "shopee.co.id" if platform.lower() == "shopee" else "tokopedia.com"
    if platform.lower() == "tiktok":
        domain = "tiktok.com"
        
    query = f"site:{domain} {kata_kunci} terlaris"
    url = f"https://duckduckgo.com{requests.utils.quote(query)}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    
    hasil = []
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(resp.text, "html.parser")
        
        for item in soup.select(".result__body")[:20]:
            judul_el = item.select_one(".result__a")
            snippet_el = item.select_one(".result__snippet")
            if not judul_el:
                continue
                
            judul = judul_el.get_text(strip=True)
            link = judul_el.get("href", "")
            deskripsi = snippet_el.get_text(strip=True) if snippet_el else ""
            
            harga_match = re.search(r"Rp\s?[\d\.]+", deskripsi)
            harga_str = harga_match.group(0) if harga_match else "Cek di Toko"
            
            terjual_match = re.search(r"([\d,\.]+\s?(?:RB|rb|K|k|\+)?\s?[Tt]erjual|[Tt]erjual\s?[\d,\.]+\+?)", deskripsi)
            terjual_str = terjual_match.group(0) if terjual_match else "-"
            skor_jual = ekstrak_angka_terjual(terjual_str)
            
            hasil.append({
                "Status": "⭐ Rekomendasi" if skor_jual >= 500 else "Potensial",
                "Nama Produk": judul,
                "Harga": harga_str,
                "Terjual": terjual_str,
                "Skor_Sort": skor_jual,
                "Link Produk": link
            })
            
    except Exception as e:
        return pd.DataFrame([{"Error": f"Gagal mengambil data: {e}"}])
        
    df = pd.DataFrame(hasil)
    if not df.empty and "Skor_Sort" in df.columns:
        # Otomatis urutkan dari penjualan tertinggi ke terendah
        df = df.sort_values(by="Skor_Sort", ascending=False).drop(columns=["Skor_Sort"])
        
    return df
