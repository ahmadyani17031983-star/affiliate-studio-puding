import streamlit as st
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, ImageOps
import io
import os
import json
import asyncio
import edge_tts
from moviepy import ImageClip, AudioFileClip, CompositeVideoClip
from riset_produk import cari_produk_terlaris_web

try:
    from google import genai
    GENAI_TERSEDIA = True
except ImportError:
    GENAI_TERSEDIA = False

st.set_page_config(page_title="Studio Affiliate Puding & Dapur", page_icon="🍮", layout="centered")
os.makedirs("output", exist_ok=True)
DB_FILE = "database_produk.csv"

# --- FUNGSI DATABASE ---
def load_data():
    if not os.path.exists(DB_FILE) or os.stat(DB_FILE).st_size == 0:
        df = pd.DataFrame(columns=["kode", "kategori", "nama_produk", "harga", "komisi", "link_affiliate"])
        df.to_csv(DB_FILE, index=False)
        return df
    return pd.read_csv(DB_FILE)

def save_data(df):
    df.to_csv(DB_FILE, index=False)

# --- HELPER FONT LINTAS OS (WINDOWS & STREAMLIT CLOUD LINUX) ---
def muat_font(bold=True, ukuran=40):
    kandidat = (
        ["arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"]
        if bold else
        ["arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"]
    )
    for path in kandidat:
        try:
            return ImageFont.truetype(path, ukuran)
        except IOError:
            continue
    return ImageFont.load_default(size=ukuran)

# --- GENERATOR AI (HOOK, NARASI SUARA, & CAPTION) ---
def generate_ai_konten(mode_konten, nama_produk, kategori, kode_produk, cerita_singkat, harga_segar=""):
    if not GENAI_TERSEDIA or "GEMINI_API_KEY" not in st.secrets:
        return None
    try:
        client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
        if mode_konten == "Menu Segar (Buah/Puding/Parcel)":
            konteks = f"Produk jualan sendiri: {nama_produk}. Info/Harga: {harga_segar}. Catatan: {cerita_singkat}. Ajak beli langsung via DM/WA."
        else:
            konteks = f"Produk rekomendasi affiliate: {nama_produk} (Kategori: {kategori}, Kode: {kode_produk}). Catatan: {cerita_singkat}. Arahkan cek keranjang kuning atau cari kode {kode_produk} di link bio."

        prompt = f"""
        Kamu adalah asisten konten media sosial untuk ibu rumah tangga pelaku UMKM & affiliate di Indonesia.
        Buatkan materi promosi yang hangat, natural, tidak kaku, dan menggugah minat beli.
        {konteks}

        Balas HANYA dalam format JSON valid tanpa markdown seperti ini:
        {{
            "hook": "Maksimal 8 kata menarik perhatian untuk judul besar di poster",
            "narasi": "2 kalimat singkat natural untuk voice-over video durasi 8-12 detik",
            "caption": "Caption siap posting 3 kalimat ramah beserta ajakan order + 5 hashtag relevan"
        }}
        """
        resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
        teks_json = resp.text.replace("```json", "").replace("```", "").strip()
        return json.loads(teks_json)
    except Exception as e:
        st.warning(f"AI sementara tidak merespons, memakai template standar. ({e})")
        return None
# --- FUNGSI PEMBUAT POSTER 2 MODE (PILLOW) ---
def buat_poster_tiktok(uploaded_file, mode_konten, kode_produk, nama_produk, teks_hook, nama_toko, info_harga_po=""):
    W, H = 1080, 1920
    is_segar = (mode_konten == "Menu Segar (Buah/Puding/Parcel)")

    bg_utama = "#FFFDF9" if is_segar else "#F5F9FC"
    bg_header = "#F5EFE6" if is_segar else "#E3EEF7"
    warna_aksen = "#D97757" if is_segar else "#1E6091"
    warna_teks_utama = "#5C4033" if is_segar else "#163A59"

    canvas = Image.new("RGB", (W, H), color=bg_utama)
    draw = ImageDraw.Draw(canvas)

    font_kode = muat_font(bold=True, ukuran=40)
    font_judul = muat_font(bold=True, ukuran=48)
    font_sub = muat_font(bold=False, ukuran=35)
    font_toko = muat_font(bold=True, ukuran=32)

    draw.rectangle([(0, 0), (W, 160)], fill=bg_header)
    draw.text((60, 60), f"✨ {nama_toko}", fill=warna_teks_utama, font=font_toko)

    teks_badge = "FRESH TODAY" if is_segar else f"KODE: {kode_produk}"
    draw.rounded_rectangle([(W - 360, 35), (W - 50, 125)], radius=20, fill=warna_aksen)
    draw.text((W - 335, 58), teks_badge, fill="white", font=font_kode)

    img_produk = Image.open(uploaded_file).convert("RGB")
    img_fit = ImageOps.fit(img_produk, (960, 1050), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    draw.rounded_rectangle([(52, 202), (1028, 1268)], radius=30, fill=bg_header)
    canvas.paste(img_fit, (60, 210))

    draw.rounded_rectangle([(60, 1310), (1020, 1780)], radius=30, fill=bg_header, outline=warna_aksen, width=4)
    words = teks_hook.split()
    lines, current_line = [], ""
    for w in words:
        if len(current_line + w) < 32:
            current_line += w + " "
        else:
            lines.append(current_line.strip())
            current_line = w + " "
    lines.append(current_line.strip())

    y_text = 1350
    for line in lines[:3]:
        draw.text((100, y_text), line, fill="#2C2C2C", font=font_judul)
        y_text += 62

    if is_segar:
        label_menu = (nama_produk[:36] + "...") if len(nama_produk) > 36 else nama_produk
        label_cta = info_harga_po.strip() if info_harga_po.strip() else "📩 Open Order / PO Hari Ini • Chat DM / WA"
        draw.text((100, 1575), f"🍮 Menu: {label_menu}", fill=warna_aksen, font=font_sub)
        draw.text((100, 1650), f"👇 {label_cta[:44]}", fill=warna_teks_utama, font=font_sub)
    else:
        nama_pendek = (nama_produk[:38] + "...") if len(nama_produk) > 38 else nama_produk
        draw.text((100, 1575), f"🛒 Cek: {nama_pendek}", fill=warna_aksen, font=font_sub)
        draw.text((100, 1650), f"👇 Klik Keranjang Kuning / Cari Kode {kode_produk} di Bio", fill=warna_teks_utama, font=font_sub)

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

    for file_temp in [bg_path, audio_path]:
        if os.path.exists(file_temp):
            os.remove(file_temp)

    return out_video

def buat_caption_default(mode_konten, nama_produk, kategori, kode_produk, catatan_puding, info_harga_po=""):
    hook = catatan_puding if catatan_puding.strip() else "Tampilan cantik, praktis, dan bikin hari ini makin spesial!"
    if mode_konten == "Menu Segar (Buah/Puding/Parcel)":
        harga_txt = f" ({info_harga_po})" if info_harga_po.strip() else ""
        return (
            f"{hook} 🍮🍓\n\n"
            f"Ready & open order **{nama_produk}**{harga_txt}. Dibuat fresh dari buah dan bahan pilihan, cocok untuk hantaran maupun camilan keluarga.\n\n"
            f"👉 Langsung balas Story ini atau chat DM/WA untuk pemesanan ya!\n\n"
            f"#pudingbuah #parcelbuah #pudinghias #hampersbuah #kulinerrumahan"
        )
    return (
        f"{hook} ✨\n\n"
        f"Banyak yang tanya pakai {kategori.lower()} apa biar makin rapi dan praktis. "
        f"Aku pakai *{nama_produk}* yang sudah terbukti awet dan andalan banget.\n\n"
        f"👉 Yang mau kembaran, langsung cek **Keranjang Kuning** atau klik **Link di Bio** lalu cari kode **{kode_produk}** ya!\n\n"
        f"#racuntiktok #rekomendasiproduk #perlengkapanrumah #perlengkapanbayi #alatdapur"
    )

df_produk = load_data()

# --- CEK APAKAH DIBUKA SEBAGAI HALAMAN PEMBELI (LINK DI BIO) ---
query_params = st.query_params
mode_publik = query_params.get("mode", "") == "katalog"

def tampilkan_katalog_pembeli():
    st.subheader("🛍️ Katalog Rekomendasi Alat, Dapur & Keluarga")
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
st.caption("Asisten otomatis foto puding & buah hias, kurator affiliate, riset barang laris, dan katalog link.")

tab1, tab2, tab3, tab4 = st.tabs(["🎨 Studio Konten", "📦 Database Produk", "🔥 Riset Terlaris", "🛍️ Preview Bio"])

with tab1:
    st.subheader("Buat Poster & Video dari Foto Produk")
    mode_konten = st.radio(
        "Pilih Jenis Konten:",
        ["Kurator Affiliate (Alat, Bayi, Rumah, Pakaian)", "Menu Segar (Buah/Puding/Parcel)"],
        horizontal=True
    )

    is_segar = (mode_konten == "Menu Segar (Buah/Puding/Parcel)")

    if not is_segar and df_produk.empty:
        st.warning("Database produk masih kosong. Tambahkan produk dulu di tab 'Database Produk'.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            nama_toko = st.text_input("Nama Toko / Watermark", value="Dapur Puding & Buah")
        with col2:
            if is_segar:
                nama_menu_segar = st.text_input("Nama Menu Puding / Buah / Parcel", value="Puding Buah Segar Cup / Loyang")
                kode_aktif = "FRESH"
                kategori_aktif = "Menu Segar"
                nama_aktif = nama_menu_segar
            else:
                pilihan = st.selectbox("Pilih Produk Affiliate", df_produk["kode"] + " - " + df_produk["nama_produk"])
                kode_aktif = pilihan.split(" - ")[0]
                detail = df_produk[df_produk["kode"] == kode_aktif].iloc[0]
                kategori_aktif = detail["kategori"]
                nama_aktif = detail["nama_produk"]

        info_harga_po = ""
        if is_segar:
            info_harga_po = st.text_input("Info Harga / Jadwal PO", placeholder="Contoh: Mulai Rp25.000 • Open PO Besok Pagi")

        catatan = st.text_input("Cerita Singkat / Keunggulan Produk (Opsional)", placeholder="Contoh: Pesanan puding buah segar pagi ini / Bahan tebal anti lengket...")

        if "teks_hook_ai" not in st.session_state:
            st.session_state["teks_hook_ai"] = f"Rahasia hasil cantik & rapi pakai {kategori_aktif.lower()} andalan!"
        if "teks_narasi_ai" not in st.session_state:
            st.session_state["teks_narasi_ai"] = ""
        if "teks_caption_ai" not in st.session_state:
            st.session_state["teks_caption_ai"] = ""

        if st.button("✨ Buat Hook, Suara & Caption Otomatis (AI)", use_container_width=True):
            with st.spinner("Menyusun kata-kata promosi terbaik..."):
                hasil_ai = generate_ai_konten(mode_konten, nama_aktif, kategori_aktif, kode_aktif, catatan, info_harga_po)
                if hasil_ai:
                    st.session_state["teks_hook_ai"] = hasil_ai.get("hook", st.session_state["teks_hook_ai"])
                    st.session_state["teks_narasi_ai"] = hasil_ai.get("narasi", "")
                    st.session_state["teks_caption_ai"] = hasil_ai.get("caption", "")
                    st.success("Berhasil! Teks di bawah otomatis terisi dan siap dipakai.")
                else:
                    st.info("Menggunakan template otomatis bawaan (tambahkan GEMINI_API_KEY di Secrets untuk variasi AI tanpa batas).")
                    st.session_state["teks_hook_ai"] = (
                        f"Fresh setiap hari! {nama_aktif} siap meluncur" if is_segar
                        else f"Rekomendasi {kategori_aktif.lower()} wajib punya di rumah!"
                    )
                    st.session_state["teks_caption_ai"] = buat_caption_default(
                        mode_konten, nama_aktif, kategori_aktif, kode_aktif, catatan, info_harga_po
                    )

        teks_hook = st.text_input("Judul / Hook di Poster", key="teks_hook_ai")
        foto_mentah = st.file_uploader("Unggah Foto Produk (Puding / Buah / Barang Affiliate)", type=["jpg", "jpeg", "png"])

        if foto_mentah is not None:
            poster_jadi = buat_poster_tiktok(
                foto_mentah, mode_konten, kode_aktif, nama_aktif, teks_hook, nama_toko, info_harga_po
            )

            c_img, c_act = st.columns([1, 1])
            with c_img:
                st.image(poster_jadi, caption="Preview Poster (1080x1920)", use_container_width=True)
            with c_act:
                buf = io.BytesIO()
                poster_jadi.save(buf, format="JPEG", quality=92)
                st.download_button("⬇️ Download Poster (JPG)", buf.getvalue(), f"Poster_{kode_aktif}.jpg", "image/jpeg", use_container_width=True)

                st.divider()
                if not st.session_state["teks_narasi_ai"]:
                    narasi_default = (
                        f"Yang cari {nama_aktif} segar dan cantik, hari ini ready ya! Langsung chat untuk pemesanan."
                        if is_segar else
                        f"Banyak yang tanya pakai {kategori_aktif.lower()} apa biar praktis seperti ini. Aku pakai {nama_aktif}. Langsung cek keranjang kuning atau cari kode {kode_aktif} di bio ya!"
                    )
                else:
                    narasi_default = st.session_state["teks_narasi_ai"]

                teks_narasi = st.text_area("Teks Suara Video (Voice-Over)", value=narasi_default, height=120)
                if st.button("🎬 Buat Video Otomatis (MP4)", use_container_width=True):
                    with st.spinner("Merakit video cepat..."):
                        path_vid = buat_video_cepat(poster_jadi, teks_narasi, kode_aktif)
                        with open(path_vid, "rb") as f_vid:
                            st.download_button("⬇️ Download Video Siap Posting (MP4)", f_vid.read(), f"Video_{kode_aktif}.mp4", "video/mp4", use_container_width=True)

            st.markdown("#### 📝 Caption Siap Copy-Paste")
            caption_final = (
                st.session_state["teks_caption_ai"]
                if st.session_state["teks_caption_ai"]
                else buat_caption_default(mode_konten, nama_aktif, kategori_aktif, kode_aktif, catatan, info_harga_po)
            )
            st.code(caption_final, language=None)
with tab2:
    st.subheader("Kelola Daftar Produk Affiliate")
    
    # Bersihkan baris kosong jika ada di Google Sheets
    df_produk = df_produk[df_produk["kode"].astype(str).str.strip() != ""].reset_index(drop=True)

    with st.expander("➕ Tambah Produk Affiliate Baru", expanded=False):
        with st.form("form_tambah_produk", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                kode_baru = st.text_input("Kode Produk", value=f"PD-{len(df_produk)+1:03d}")
                kategori_baru = st.selectbox("Kategori", [
                    "Cetakan & Loyang", 
                    "Bahan Puding & Kue", 
                    "Kemasan & Parcel", 
                    "Alat Ukir & Dapur", 
                    "Perlengkapan Ibu & Anak"
                ])
            with c2:
                harga_baru = st.number_input("Perkiraan Harga (Rp)", min_value=0, step=1000, value=25000)
                komisi_baru = st.text_input("Komisi (%)", value="8%")
            nama_baru = st.text_input("Nama Produk (Sesuai Toko)")
            link_baru = st.text_input("Link Affiliate (Shopee / TikTok)")
            
            if st.form_submit_button("Simpan ke Database", use_container_width=True):
                if nama_baru and link_baru:
                    baris = pd.DataFrame([{
                        "kode": kode_baru.strip(),
                        "kategori": kategori_baru,
                        "nama_produk": nama_baru.strip(),
                        "harga": harga_baru,
                        "komisi": komisi_baru.strip(),
                        "link_affiliate": link_baru.strip()
                    }])
                    df_produk = pd.concat([df_produk, baris], ignore_index=True)
                    save_data(df_produk)
                    st.success(f"Produk {kode_baru} tersimpan!")
                    st.rerun()
                else:
                    st.error("Nama produk dan link affiliate wajib diisi.")

    st.dataframe(df_produk, use_container_width=True, hide_index=True)

    # --- FITUR HAPUS PRODUK ---
    if not df_produk.empty:
        with st.expander("🗑️ Hapus Produk dari Database", expanded=False):
            pilihan_hapus = st.selectbox(
                "Pilih produk yang ingin dihapus:",
                df_produk["kode"].astype(str) + " - " + df_produk["nama_produk"].astype(str),
                key="select_hapus_produk"
            )
            if st.button("🗑️ Hapus Produk Terpilih", type="primary", use_container_width=True):
                kode_hapus = pilihan_hapus.split(" - ")[0]
                df_produk = df_produk[df_produk["kode"].astype(str) != kode_hapus].reset_index(drop=True)
                save_data(df_produk)
                st.warning(f"Produk {kode_hapus} telah dihapus!")
                st.rerun()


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
                st.dataframe(
                    df_hasil,
                    column_config={"Link Produk": st.column_config.LinkColumn("Buka Toko")},
                    use_container_width=True,
                    hide_index=True
                )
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
