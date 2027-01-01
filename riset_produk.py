import pandas as pd
import urllib.parse

def cari_produk_terlaris_web(kata_kunci, platform="shopee"):
    kw_encoded = urllib.parse.quote(kata_kunci.strip())
    plat = platform.lower()
    
    # Membuat link pencarian yang otomatis diurutkan berdasarkan PENJUALAN TERBANYAK
    if plat == "shopee":
        domain = ".".join(["shopee", "co", "id"])
        url_terlaris = f"https://{domain}/search?keyword={kw_encoded}&sortBy=sales"
        url_komisi = f"https://{domain}/search?keyword={kw_encoded}&order=desc&page=0&sortBy=relevancy"
    elif plat == "tokopedia":
        domain = ".".join(["www", "tokopedia", "com"])
        url_terlaris = f"https://{domain}/search?st=product&q={kw_encoded}&ob=5"
        url_komisi = f"https://{domain}/search?st=product&q={kw_encoded}&ob=8"
    else:
        domain = ".".join(["www", "tiktok", "com"])
        url_terlaris = f"https://{domain}/search?q={kw_encoded}%20keranjang%20kuning"
        url_komisi = f"https://{domain}/search?q=rekomendasi%20{kw_encoded}"

    hasil = [
        {
            "Prioritas": "🔥 Terlaris #1",
            "Filter Pencarian": f"{kata_kunci.title()} (Urut Penjualan Tertinggi)",
            "Platform": platform.upper(),
            "Link Produk": url_terlaris
        },
        {
            "Prioritas": "⭐ Rating & Relevan",
            "Filter Pencarian": f"{kata_kunci.title()} (Ulasan Terbaik / Viral)",
            "Platform": platform.upper(),
            "Link Produk": url_komisi
        }
    ]
    
    return pd.DataFrame(hasil)
