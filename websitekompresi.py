import streamlit as st
import subprocess
import tempfile
import time
import os
import re

st.set_page_config(page_title="Web Kompresi Video H.264 / H.265", layout="centered")

st.title("🎬 Web Kompresi Video (H.264 & H.265)")
st.write("Unggah video, pilih codec dan resolusi, lalu kompres secara otomatis.")

# --- 1. Upload Video ---
uploaded_file = st.file_uploader("Pilih file video", type=["mp4", "mov", "mkv", "avi"])

# --- 2. Pengaturan Kompresi ---
col1, col2 = st.columns(2)

with col1:
    codec_choice = st.selectbox(
        "Pilih Codec",
        ["H.264 (AVC - libx264)", "H.265 (HEVC - libx265)"]
    )
    codec_lib = "libx264" if "H.264" in codec_choice else "libx265"

with col2:
    res_choice = st.selectbox(
        "Pilih Resolusi Output",
        ["Asli (Original)", "1080p (Full HD)", "720p (HD)", "480p (SD)", "360p (Rendah)"]
    )

crf_value = st.slider(
    "Tingkat Kompresi (CRF) — Semakin besar, ukuran semakin kecil",
    min_value=18, max_value=36, value=28
)

# Mapping filter skala FFmpeg (-2 menjaga rasio aspek & kelipatan 2 agar valid untuk H.264/H.265)
SCALE_MAP = {
    "Asli (Original)": None,
    "1080p (Full HD)": "scale=-2:1080",
    "720p (HD)": "scale=-2:720",
    "480p (SD)": "scale=-2:480",
    "360p (Rendah)": "scale=-2:360",
}

def calculate_metrics(original_path, compressed_path):
    """Menghitung PSNR dan SSIM (otomatis menyamakan dimensi jika resolusi diubah)"""
    cmd = [
        "ffmpeg", "-i", compressed_path, "-i", original_path,
        "-lavfi", "[0:v][1:v]scale2ref[comp][orig];[comp][orig]ssim;[comp][orig]psnr",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, text=True)
    out = res.stderr

    psnr_match = re.search(r"average:(\d+\.\d+)", out)
    ssim_match = re.search(r"All:(\d+\.\d+)", out)

    psnr = float(psnr_match.group(1)) if psnr_match else 0.0
    ssim = float(ssim_match.group(1)) if ssim_match else 0.0
    return psnr, ssim

# --- 3. Proses Kompresi Otomatis ---
if uploaded_file is not None:
    st.info(f"File siap diproses: **{uploaded_file.name}** ({uploaded_file.size / (1024*1024):.2f} MB)")

    if st.button("🚀 Mulai Kompresi", use_container_width=True):
        with st.spinner("Sedang mengompresi video dan menghitung metrik kualitas..."):
            with tempfile.TemporaryDirectory() as tmpdir:
                input_path = os.path.join(tmpdir, uploaded_file.name)
                output_name = f"compressed_{codec_lib}_crf{crf_value}.mp4"
                output_path = os.path.join(tmpdir, output_name)

                # Simpan file upload ke folder sementara
                with open(input_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())

                orig_size_mb = os.path.getsize(input_path) / (1024 * 1024)

                # Bangun perintah FFmpeg
                cmd = [
                    "ffmpeg", "-y", "-i", input_path,
                    "-c:v", codec_lib,
                    "-crf", str(crf_value),
                    "-preset", "medium",
                    "-c:a", "aac", "-b:a", "128k"  # Audio tetap dipertahankan
                ]

                scale_filter = SCALE_MAP[res_choice]
                if scale_filter:
                    cmd.extend(["-vf", scale_filter])

                cmd.append(output_path)

                # Eksekusi kompresi & hitung waktu
                start_time = time.time()
                process = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                elapsed_time = time.time() - start_time

                if process.returncode != 0 or not os.path.exists(output_path):
                    st.error("Gagal mengompresi video. Pastikan FFmpeg sudah terinstal dengan benar.")
                    st.code(process.stderr)
                else:
                    comp_size_mb = os.path.getsize(output_path) / (1024 * 1024)
                    cr = orig_size_mb / comp_size_mb if comp_size_mb > 0 else 0
                    penghematan = (1 - (comp_size_mb / orig_size_mb)) * 100
                    psnr, ssim = calculate_metrics(input_path, output_path)

                    # Baca hasil video ke memori untuk preview & download
                    with open(output_path, "rb") as f:
                        video_bytes = f.read()

                    st.success("✅ Kompresi selesai!")

                    # --- 4. Tampilkan Metrik Hasil ---
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Ukuran Hasil", f"{comp_size_mb:.2f} MB", f"-{penghematan:.1f}%")
                    m2.metric("Rasio (CR)", f"{cr:.2f}:1")
                    m3.metric("Waktu", f"{elapsed_time:.2f} dtk")
                    m4.metric("PSNR / SSIM", f"{psnr:.2f} dB", f"SSIM {ssim:.4f}")

                    # --- 5. Preview & Tombol Download ---
                    st.video(video_bytes)
                    st.download_button(
                        label="⬇️ Download Video Terkompresi",
                        data=video_bytes,
                        file_name=output_name,
                        mime="video/mp4",
                        use_container_width=True
                    )