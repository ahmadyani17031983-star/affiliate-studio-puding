import streamlit as st
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, ImageOps
import io
import os
import asyncio
import edge_tts
from moviepy import ImageClip, AudioFileClip, CompositeVideoClip
from riset_produk import cari_produk_terlaris_web
import gspread
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Studio Affiliate Puding & Dapur", page_icon="🍮", layout="centered")
os.makedirs("output", exist_ok=True)
DB_FILE = "database_produk.csv"
SHEET_NAME = "Database_Affiliate_Puding"

# --- FUNGSI DATABASE (GOOGLE SHEETS + FALLBACK CSV) ---
def get_gsheet():
    if "gcp_service_account" not in st.secrets:
        return None
    domain = ".".join(["www", "googleapis", "com"])
    scopes = [
        f"https://{domain}/auth/spreadsheets",
        f"https://{domain}/auth/drive"
    ]
    creds = Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]), scopes=scopes
    )
    client = gspread.authorize(creds)
    return client.open(SHEET_NAME).sheet1

def load_data():
    sheet = get_gsheet()
    if sheet is not None:
        records = sheet.get_all_records()
        if not records:
            return pd.DataFrame(columns=["kode", "kategori", "nama_produk", "harga", "komisi", "link_affiliate"])
        return pd.DataFrame(records)
    if not os.path.exists(DB_FILE) or os.stat(DB_FILE).st_size == 0:
        df = pd.DataFrame(columns=["kode", "kategori", "nama_produk", "harga", "komisi", "link_affiliate"])
        df.to_csv(DB_FILE, index=False)
        return df
    return pd.read_csv(DB_FILE)

def save_data(df):
    sheet = get_gsheet()
    if sheet is not None:
        sheet.clear()
        data_to_write = [df.columns.values.tolist()] + df.fillna("").values.tolist()
        sheet.update(data_to_write)
    else:
        df.to_csv(DB_FILE, index=False)


# --- FUNGSI PEMBUAT POSTER (PILLOW) ---
def buat_poster_tiktok(uploaded_file, kode_produk, nama_produk, teks_hook, nama_toko):
    W, H = 1080, 1920
    canvas = Image.new("RGB", (W, H), color="#FFFDF9")
    draw = ImageDraw.Draw(canvas)

    try:
        font_kode = ImageFont.truetype("arialbd.ttf", 44)
        font_judul = ImageFont.truetype("arialbd.ttf", 48)
        font_sub = ImageFont.truetype("arial.ttf", 36)
        font_toko = ImageFont.truetype("arialbd.ttf", 32)
    except IOError:
        font_kode = font_judul = font_sub = font_toko = ImageFont.load_default()

    draw.rectangle([(0, 0), (W, 160)], fill="#F5EFE6")
    draw.text((60, 60), f"✨ {nama_toko}", fill="#5C4033", font=font_toko)
    draw.rounded_rectangle([(W - 340, 35), (W - 50, 125)], radius=20, fill="#D97757")
    draw.text((W - 310, 58), f"KODE: {kode_produk}", fill="white", font=font_kode)

    img_produk = Image.open(uploaded_file).convert("RGB")
    img_fit = ImageOps.fit(img_produk, (960, 1050), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    draw.rounded_rectangle([(52, 202), (1028, 1268)], radius=30, fill="#E6D5C3")
    canvas.paste(img_fit, (60, 210))

    draw.rounded_rectangle([(60, 1310), (1020, 1780)], radius=30, fill="#F5EFE6", outline="#D97757", width=4)
    words = teks_hook.split()
    lines, current_line = [], ""
    for w in words:
        if len(current_line + w) < 34:
            current_line += w + " "
        else:
            lines.append(current_line.strip())
            current_line = w + " "
    lines.append(current_line.strip())

    y_text = 1355
    for line in lines[:3]:
        draw.text((100, y_text), line, fill="#2C2C2C", font=font_judul)
        y_text += 62

    nama_pendek = (nama_produk[:38] + "...") if len(nama_produk) > 38 else nama_produk
    draw.text((100, 1575), f"🛒 Cek: {nama_pendek}", fill="#D97757", font=font_sub)
    draw.text((100, 1650), f"👇 Klik Keranjang Kuning / Cari Kode {kode_produk} di Bio", fill="#5C4033", font=font_sub)
    return canvas

# --- FUNGSI PEMBUAT VIDEO CEPAT (30 FPS RINGAN) ---
async def _buat_suara(teks, file_audio):
    communicate = edge_tts.Communicate(teks, voice="id-ID-GadisNeural", rate="+5%")
    await communicate.save(file_audio)

def buat_video_cepat(poster_pil, teks_narasi, kode_produk):
    bg_path = "output/temp_vid_bg.jpg"
    audio_path = "output/temp_vid_audio.mp3"
    out_video = f"output/Video_{kode_produk}.mp4"
    
    poster_pil.save(bg_path, quality=92)
    asyncio.run(_buat_suara(teks_narasi, audio_path))
    
    audio_clip = AudioFileClip(audio_path)
    durasi = audio_clip.duration + 0.5
    
    clip = (
        ImageClip(bg_path)
        .with_duration(durasi)
        .resized(lambda t: 1 + 0.012 * t)
        .with_position("center")
    )
    video = CompositeVideoClip([clip], size=(1080, 1920)).with_audio(audio_clip)
    video.write_videofile(
        out_video, fps=30, codec="libx264", audio_codec="aac",
        bitrate="6000k", preset="ultrafast", threads=4, logger=None
    )
    audio_clip.close()
    video.close()
    
    # Hapus otomatis file sementara setelah MP4 selesai dibuat
    for file_temp in [bg_path, audio_path]:
        if os.path.exists(file_temp):
            os.remove(file_temp)
            
    return out_video


def buat_caption(nama_produk, kategori, kode_produk, catatan_puding):
    hook = catatan_puding if catatan_puding.strip() else "Hasil puding & buah hias hari ini makin cantik dan rapi!"
    return (
        f"{hook} 🍮🍓\n\n"
        f"Banyak yang tanya pakai cetakan & bahan apa biar hasilnya kokoh, mengkilap, dan cantik saat disajikan. "
        f"Aku pakai *{nama_produk}* ({kategori}) yang sudah terbukti andalan.\n\n"
        f"👉 Yang mau kembaran alat & bahannya, langsung cek **Keranjang Kuning** atau klik **Link di Bio** lalu cari kode **{kode_produk}** ya!\n\n"
        f"#pudinghias #buahhias #reseppuding #cetakanpuding #bahankue #racuntiktok #alatdapur"
    )
df_produk = load_data()

# --- CEK APAKAH DIBUKA SEBAGAI HALAMAN PEMBELI (LINK DI BIO) ---
query_params = st.query_params
mode_publik = query_params.get("mode", "") == "katalog"

def tampilkan_katalog_pembeli():
    st.subheader("🛍️ Katalog Rekomendasi Alat & Bahan Dapur")
    st.write("Ketik kode produk (contoh: **PD-001**) atau nama barang yang dilihat di video.")
    cari = st.text_input("🔍 Cari Kode atau Nama Produk...", "")
    
    df_tampil = df_produk.copy()
    if cari:
        df_tampil = df_tampil[
            df_tampil["kode"].str.contains(cari, case=False, na=False) |
            df_tampil["nama_produk"].str.contains(cari, case=False, na=False) |
            df_tampil["kategori"].str.contains(cari, case=False, na=False)
        ]
    if df_tampil.empty:
        st.warning("Produk tidak ditemukan. Coba kata kunci lain.")
    else:
        for _, row in df_tampil.iterrows():
            with st.container(border=True):
                c_info, c_btn = st.columns([3, 1])
                with c_info:
                    st.markdown(f"**[{row['kode']}] {row['nama_produk']}**")
                    st.caption(f"Kategori: {row['kategori']} • Kisaran Rp {int(row['harga']):,}")
                with c_btn:
                    st.link_button("Beli ↗️", row["link_affiliate"], use_container_width=True)

if mode_publik:
    tampilkan_katalog_pembeli()
    st.stop()

# --- TAMPILAN DASHBOARD UTAMA (UNTUK ISTRI) ---
st.title("🍮 Studio Konten & Affiliate")
st.caption("Asisten otomatis foto puding & buah hias, riset barang laris, dan katalog link.")

tab1, tab2, tab3, tab4 = st.tabs(["🎨 Studio Konten", "📦 Database Produk", "🔥 Riset Terlaris", "🛍️ Preview Bio"])

with tab1:
    st.subheader("Buat Poster & Video dari Foto Produk")
    if df_produk.empty:
        st.warning("Database produk masih kosong. Tambahkan produk dulu di tab 'Database Produk'.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            nama_toko = st.text_input("Nama Toko / Watermark", value="Dapur Puding & Buah")
        with col2:
            pilihan = st.selectbox("Pilih Produk Affiliate", df_produk["kode"] + " - " + df_produk["nama_produk"])
        
        kode_terpilih = pilihan.split(" - ")[0]
        detail = df_produk[df_produk["kode"] == kode_terpilih].iloc[0]

        teks_hook = st.text_input("Judul / Hook di Poster", value=f"Rahasia hasil cantik & rapi pakai {detail['kategori'].lower()} andalan!")
        catatan = st.text_input("Cerita Singkat Postingan (Opsional)", placeholder="Contoh: Pesanan puding buah segar pagi ini...")
        foto_mentah = st.file_uploader("Unggah Foto Mentah Puding / Buah Hias", type=["jpg", "jpeg", "png"])

        if foto_mentah is not None:
            poster_jadi = buat_poster_tiktok(foto_mentah, detail["kode"], detail["nama_produk"], teks_hook, nama_toko)
            
            c_img, c_act = st.columns([1, 1])
            with c_img:
                st.image(poster_jadi, caption="Preview Poster (1080x1920)", use_container_width=True)
            with c_act:
                buf = io.BytesIO()
                poster_jadi.save(buf, format="JPEG", quality=92)
                st.download_button("⬇️ Download Poster (JPG)", buf.getvalue(), f"Poster_{detail['kode']}.jpg", "image/jpeg", use_container_width=True)
                
                st.divider()
                narasi_default = f"Banyak yang tanya pakai {detail['kategori'].lower()} apa biar hasilnya cantik seperti ini. Aku pakai {detail['nama_produk']}. Langsung cek keranjang kuning atau cari kode {detail['kode']} di bio ya!"
                teks_narasi = st.text_area("Teks Suara Video (Voice-Over)", value=narasi_default, height=120)
                if st.button("🎬 Buat Video Otomatis (MP4)", use_container_width=True):
                    with st.spinner("Merakit video cepat..."):
                        path_vid = buat_video_cepat(poster_jadi, teks_narasi, detail["kode"])
                        with open(path_vid, "rb") as f_vid:
                            st.download_button("⬇️ Download Video Siap Posting (MP4)", f_vid.read(), f"Video_{detail['kode']}.mp4", "video/mp4", use_container_width=True)

            st.markdown("#### 📝 Caption Siap Copy-Paste")
            st.code(buat_caption(detail["nama_produk"], detail["kategori"], detail["kode"], catatan), language=None)

with tab2:
    st.subheader("Kelola Daftar Produk Affiliate")
    with st.expander("➕ Tambah Produk Affiliate Baru", expanded=False):
        with st.form("form_tambah_produk", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                kode_baru = st.text_input("Kode Produk", value=f"PD-{len(df_produk)+1:03d}")
                kategori_baru = st.selectbox("Kategori", ["Cetakan & Loyang", "Bahan Puding & Kue", "Kemasan & Parcel", "Alat Ukir & Dapur", "Perlengkapan Ibu & Anak"])
            with c2:
                harga_baru = st.number_input("Perkiraan Harga (Rp)", min_value=0, step=1000, value=25000)
                komisi_baru = st.text_input("Komisi (%)", value="8%")
            nama_baru = st.text_input("Nama Produk (Sesuai Toko)")
            link_baru = st.text_input("Link Affiliate (Shopee / TikTok)")
            if st.form_submit_button("Simpan ke Database", use_container_width=True):
                if nama_baru and link_baru:
                    baris = pd.DataFrame([{"kode": kode_baru, "kategori": kategori_baru, "nama_produk": nama_baru, "harga": harga_baru, "komisi": komisi_baru, "link_affiliate": link_baru}])
                    df_produk = pd.concat([df_produk, baris], ignore_index=True)
                    save_data(df_produk)
                    st.success(f"Produk {kode_baru} tersimpan!")
                    st.rerun()
                else:
                    st.error("Nama produk dan link affiliate wajib diisi.")
    st.dataframe(df_produk, use_container_width=True, hide_index=True)

with tab3:
    st.subheader("🔥 Mesin Pencari Produk Terlaris")
    mode_riset = st.radio("Metode Riset:", ["🔍 Cari Otomatis via Kata Kunci", "📂 Upload Laporan CSV Resmi"], horizontal=True)
    if mode_riset == "🔍 Cari Otomatis via Kata Kunci":
        c1, c2 = st.columns([3, 1])
        with c1:
            kw = st.text_input("Kata Kunci Produk", placeholder="Contoh: cetakan puding kaca, agar-agar, mika parcel")
        with c2:
            plat = st.selectbox("Platform", ["Shopee", "Tokopedia", "TikTok"])
        if st.button("🚀 Cari Produk Terlaris", use_container_width=True) and kw.strip():
            with st.spinner("Mencari produk terlaris..."):
                df_hasil = cari_produk_terlaris_web(kw, plat)
                st.dataframe(df_hasil, column_config={"Link Produk": st.column_config.LinkColumn("Buka Toko")}, use_container_width=True, hide_index=True)
    else:
        file_csv = st.file_uploader("Unggah File CSV Laporan Affiliate", type=["csv"])
        kata_kunci = st.text_input("Filter Kata Kunci", placeholder="Contoh: cetakan, puding, agar")
        if file_csv is not None:
            df_riset = pd.read_csv(file_csv)
            if kata_kunci:
                df_riset = df_riset[df_riset.apply(lambda r: r.astype(str).str.contains(kata_kunci, case=False).any(), axis=1)]
            st.dataframe(df_riset, use_container_width=True)

with tab4:
    st.info("💡 Untuk link di bio TikTok/Instagram pembeli, tambahkan **`/?mode=katalog`** di akhir URL aplikasi Anda.")
    tampilkan_katalog_pembeli()
