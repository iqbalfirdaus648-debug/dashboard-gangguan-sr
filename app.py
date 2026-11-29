"""
Patch app.py (dashboard Streamlit) ke model baru:
ARIMA(1,0,0) + eksogen awal bulan, evaluasi walk-forward, tanpa interpolasi.

Cara pakai:
    python patch_app.py app.py        -> menghasilkan app_baru.py
CSS, animasi, dan tata letak TIDAK diubah. Jika ada potongan yang tidak ditemukan,
skrip berhenti dengan pesan jelas dan tidak menulis apa pun.
"""
import re, sys

sumber = sys.argv[1] if len(sys.argv) > 1 else 'app.py'
s = open(sumber, encoding='utf-8').read()


def ganti(lama, baru, n=1):
    global s
    assert s.count(lama) == n, f"Potongan tidak cocok ({s.count(lama)}x, harusnya {n}x): {lama[:70]!r}"
    s = s.replace(lama, baru)


def ganti_blok(pola, baru):
    global s
    hasil, k = re.subn(pola, lambda m: baru, s, count=1, flags=re.S)
    assert k == 1, f"Blok tidak ditemukan: {pola[:60]!r}"
    s = hasil


# ---------------------------------------------------------------- header / import
ganti('import holidays as hol\n', '')
ganti('# Logika model (ARIMA / SARIMAX) TIDAK diubah.',
      '# Model: ARIMA(1,0,0) + eksogen awal bulan (walk-forward, tanpa interpolasi).')

# ---------------------------------------------------------------- data tambahan
ganti('hist, metrik, peramalan, penyebab, sumber = load_data()', r'''hist, metrik, peramalan, penyebab, sumber = load_data()

@st.cache_data
def load_ekstra():
    xl = pd.ExcelFile('ARIMA_PLN_PowerBI.xlsx')
    def _baca(n):
        try: return pd.read_excel(xl, sheet_name=n)
        except Exception: return None
    return _baca('Metrik_H7'), _baca('Diagnostik')

metrik_h7, diagnostik = load_ekstra()''')

ganti("_alias(metrik, ['MASE'], 'MASE')", r'''_alias(metrik, ['MASE'], 'MASE')

# Nama model harus sama dengan kolom 'Model' di sheet Metrik (dibuat oleh sel ekspor Colab)
MODEL_FINAL = 'ARIMA(1,0,0) + awal bulan'
MODEL_AR = 'ARIMA(1,0,0)'
MODEL_NAIVE = 'Naive (baseline)'

def _id(v, d=2):
    return f"{float(v):.{d}f}".replace(".", ",")

def _m(nama, df=metrik):
    b = df[df['Model'] == nama]
    return None if b.empty else b.iloc[0]

def _naive_mase():
    nv = _m(MODEL_NAIVE)
    return float(nv['MASE']) if nv is not None else 1.0

def _ket_naive(mase):
    nv = _m(MODEL_NAIVE)
    if nv is None: return "vs baseline naive"
    awal = "lebih baik dari naive " if mase < float(nv['MASE']) else "belum unggul dari naive "
    return awal + f"({_id(nv['MASE'], 3)})"

def _data_ljung():
    hasil = []
    for lag in (7, 14, 21):
        nilai = "-"
        if diagnostik is not None:
            b = diagnostik[diagnostik['Lag'] == lag]
            if not b.empty: nilai = _id(b.iloc[0]['p_value'], 3)
        hasil.append((f"Ljung-Box Lag {lag}", nilai))
    return hasil''')

ganti("st.session_state.model_terpilih = 'ARIMA Dasar'", "st.session_state.model_terpilih = 'ARIMA + Awal Bulan'")

# ---------------------------------------------------------------- sidebar, header, KPI
ganti('jumlah_hari_hist = f"{len(hist):,}".replace(",", ".")',
      'jumlah_hari_hist = f"{int(hist.iloc[:, 1].notna().sum()):,}".replace(",", ".")')
ganti('<div class="val">ARIMA(1,1,1)</div>', '<div class="val">ARIMA(1,0,0)</div>')
ganti('{jumlah_hari_hist} hari data historis', '{jumlah_hari_hist} hari data tercatat')
ganti('Metode ARIMA &amp; SARIMAX', 'Metode ARIMA &amp; eksogen awal bulan')
ganti("list(pd.to_datetime(hist.iloc[:, 0]).dt.strftime('%b %Y').unique())",
      "list(pd.to_datetime(hist.dropna().iloc[:, 0]).dt.strftime('%b %Y').unique())")
ganti('"belum unggul dari naive"', '_ket_naive(mase)')

# ---------------------------------------------------------------- grafik
ganti("[0, 55]", "[0, float(peramalan['CI_Atas'].max()) * 1.12]")
ganti(".sum().reset_index(); b.columns", ".sum(min_count=1).dropna().reset_index(); b.columns")
ganti('teks = [f"{v:,}".replace(",", ".") for v in b[\'Jumlah\']]',
      'teks = [f"{int(v):,}".replace(",", ".") for v in b[\'Jumlah\']]')
ganti('judul("Distribusi Bulanan", "Volume per bulan")',
      'judul("Distribusi Bulanan", "Volume tercatat per bulan (hari kosong tidak diisi)")', n=2)
ganti('"Evaluasi pada data testing"', '"Walk-forward, horizon 1 hari"', n=2)
ganti("f.add_hline(y=1.0, line_dash='dot', line_color=MERAH, annotation_text='Ambang naive'",
      "f.add_hline(y=_naive_mase(), line_dash='dot', line_color=MERAH, annotation_text='Baseline naive'")

# ---------------------------------------------------------------- halaman Akurasi & kesimpulan & footer
ganti('zip([v1, v2, v3], [("Ljung-Box Lag 7", "0,609"), ("Ljung-Box Lag 14", "0,713"), ("Ljung-Box Lag 21", "0,671")])',
      'zip([v1, v2, v3], _data_ljung())')
ganti('Model final yang digunakan adalah ARIMA(1,1,1). Penambahan eksogen tidak meningkatkan akurasi.',
      'Model final adalah ARIMA(1,0,0) dengan variabel eksogen awal bulan (tanggal 1-3). Dummy hari dan model Negative Binomial tidak memberi perbaikan, sedangkan efek awal bulan perlu diuji lagi pada data yang lebih panjang.')
ganti('ARIMA(1,1,1) &nbsp;·&nbsp; CRISP-DM Framework',
      'ARIMA(1,0,0) + eksogen awal bulan &nbsp;·&nbsp; CRISP-DM Framework')

# ---------------------------------------------------------------- halaman Perbarui & Ramalkan
ganti('melatih ulang model SARIMAX secara otomatis',
      'melatih ulang model ARIMA(1,0,0) dengan variabel eksogen awal bulan secara otomatis')
ganti('''f"SARIMAX{info['order']}", "otomatis ↗"''', '''f"ARIMA{info['order']}", "+ awal bulan ↗"''')
ganti('{len(ts_baru)} hari data.', '{int(ts_baru.notna().sum())} hari data tercatat.')
ganti('np.max(ts_baru.values[-60:])', 'np.nanmax(ts_baru.values[-60:])')

# ---------------------------------------------------------------- blok fungsi yang ditulis ulang
ganti_blok(r"def catatan\(\):.*?(?=# =+\n# 11\. SIMULASI SKENARIO)", r'''def catatan():
    spasi(16)
    fin, nv, ar = _m(MODEL_FINAL), _m(MODEL_NAIVE), _m(MODEL_AR)
    if fin is None or nv is None or ar is None:
        teks = 'Ringkasan hasil belum dapat dibuat karena sheet Metrik tidak memuat model yang dibutuhkan.'
    else:
        teks = (f'Model ARIMA(1,0,0) dengan variabel eksogen awal bulan (tanggal 1-3) menghasilkan MAE {_id(fin["MAE"])} '
                f'dan MASE {_id(fin["MASE"], 3)} pada walk-forward horizon 1 hari, lebih baik dari baseline naive '
                f'(MAE {_id(nv["MAE"])}; MASE {_id(nv["MASE"], 3)}). ')
        if metrik_h7 is not None:
            f7, n7 = _m(MODEL_FINAL, metrik_h7), _m(MODEL_NAIVE, metrik_h7)
            if f7 is not None and n7 is not None:
                teks += f'Pada horizon 7 hari, MAE {_id(f7["MAE"])} berbanding {_id(n7["MAE"])} pada naive. '
        teks += (f'Tanpa eksogen, ARIMA(1,0,0) menghasilkan MAE {_id(ar["MAE"])}; dummy hari, Negative Binomial, '
                 f'dan ARIMA(1,1,1) lama tidak memberi perbaikan berarti. ')
        if diagnostik is not None and float(diagnostik['p_value'].min()) > 0.05:
            teks += 'Residual model lolos uji Ljung-Box (p &gt; 0,05 pada lag 7, 14, dan 21). '
        teks += ('Keterbatasan: pada jendela uji hanya ada dua awal bulan (Agustus dan September), penyebab lonjakan awal bulan '
                 'belum diketahui, dan model belum dapat memprediksi lonjakan acak (rasio varians/rata-rata 4,19) yang '
                 'dipengaruhi faktor di luar dataset seperti cuaca.')
    st.markdown(f'<div class="glass"><div class="glass-title">Interpretasi Hasil</div>'
                f'<div class="glass-text">{teks}</div></div>', unsafe_allow_html=True)

''')

ganti_blok(r"def kartu_model_toggle\(\):.*?(?=# =+\n# 14\. PERAMALAN BERGULIR)", r'''def kartu_model_toggle():
    opsi_model = {
        'ARIMA Dasar': {'nama_metrik': 'ARIMA(1,0,0)', 'deskripsi': 'Model univariat. ADF dan KPSS menunjukkan data stasioner (d = 0) dan PACF hanya signifikan di lag 1. Mengungguli baseline naive, tetapi belum menangkap lonjakan awal bulan.', 'warna': CYAN},
        'ARIMA + Awal Bulan': {'nama_metrik': 'ARIMA(1,0,0) + awal bulan', 'deskripsi': 'Model final. Variabel eksogen awal bulan (tanggal 1-3) menangkap lonjakan gangguan di awal bulan dan memberi akurasi terbaik pada horizon 1 dan 7 hari. Penyebab lonjakan belum diketahui, dan buktinya di data uji baru dua kejadian.', 'warna': VIOLET},
        'ARIMA + Dummy Hari': {'nama_metrik': 'ARIMA(1,0,0) + dummy hari', 'deskripsi': 'Rata-rata gangguan per hari dalam seminggu nyaris datar (sekitar 21 sampai 24), sehingga dummy hari tidak memperbaiki akurasi.', 'warna': ORANGE},
        'Negative Binomial': {'nama_metrik': 'Negative Binomial', 'deskripsi': 'Model data hitungan dengan lag 1 sampai 7 dan dummy hari, dicoba karena data overdispersed. Tidak lebih baik dari ARIMA(1,0,0).', 'warna': HIJAU}
    }
    cols = st.columns(len(opsi_model))
    for i, nama_opsi in enumerate(opsi_model.keys()):
        aktif = st.session_state.model_terpilih == nama_opsi
        with cols[i]:
            if st.button(nama_opsi, key=f"toggle_{nama_opsi}", type="primary" if aktif else "secondary"):
                st.session_state.model_terpilih = nama_opsi; st.rerun()

    spasi(14)
    pilihan = opsi_model[st.session_state.model_terpilih]
    baris = metrik[metrik['Model'] == pilihan['nama_metrik']]
    if baris.empty:
        st.warning(f"Data untuk model '{pilihan['nama_metrik']}' belum ditemukan pada sheet Metrik."); return

    m = baris.iloc[0]
    st.markdown(
        f'<div class="glass" style="border-left:3px solid {pilihan["warna"]};box-shadow:0 0 40px -14px {pilihan["warna"]};">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;flex-wrap:wrap;gap:8px;">'
        f'<span style="color:{TEXT_MAIN};font-family:Orbitron,sans-serif;font-size:15px;font-weight:700;letter-spacing:.6px;">{st.session_state.model_terpilih}</span>'
        f'<span style="background:rgba(255,255,255,0.08);color:{TEXT_MAIN};padding:6px 14px;border-radius:20px;font-size:11px;font-weight:700;border:1px solid rgba(255,255,255,.12);">{pilihan["nama_metrik"]}</span></div>'
        f'<div class="glass-text" style="margin:0;font-size:13px;">{pilihan["deskripsi"]}</div></div>', unsafe_allow_html=True)

    spasi(16)
    k1, k2, k3, k4, k5 = st.columns(5)
    def _nil(series, key, fmt):
        try: return f"{series[key]:{fmt}}".replace(".", ",")
        except Exception: return "-"
    with k1: st.metric("MAE", _nil(m, 'MAE', '.2f'))
    with k2: st.metric("RMSE", _nil(m, 'RMSE', '.2f'))
    with k3: st.metric("sMAPE", _nil(m, 'sMAPE(%)', '.2f') + ("%" if _nil(m, 'sMAPE(%)', '.2f') != "-" else ""))
    with k4: st.metric("R2", _nil(m, 'R2', '.4f'))
    with k5: st.metric("MASE", _nil(m, 'MASE', '.3f'))

''')

ganti_blok(r"def proses_data_upload\(.*?(?=def halaman_perbarui_ramalkan\(\):)", r'''def proses_data_upload(df_baru, kol_tgl_baru, kol_val_baru, jumlah_hari=30, order_model=(1, 0, 0)):
    kerja = df_baru.copy()

    def _baca_tgl(v):
        if hasattr(v, 'year'): return pd.Timestamp(v)
        if isinstance(v, str):
            t = pd.to_datetime(v, format='%d/%m/%Y %H:%M:%S', errors='coerce')
            return t if pd.notna(t) else pd.to_datetime(v, dayfirst=True, errors='coerce')
        return pd.NaT

    kerja[kol_tgl_baru] = pd.to_datetime(kerja[kol_tgl_baru].map(_baca_tgl), errors='coerce')
    kerja = kerja.dropna(subset=[kol_tgl_baru])
    kol_no = [c for c in kerja.columns if str(c).strip().lower() in ('no laporan', 'no_laporan', 'nolaporan')]
    if kol_no: kerja = kerja.drop_duplicates(subset=[kol_no[0]])   # buang laporan duplikat

    if kerja[kol_val_baru].dtype == object:
        ts_baru = kerja.groupby(kerja[kol_tgl_baru].dt.normalize()).size().rename('jumlah')
    else:
        ts_baru = kerja.set_index(kol_tgl_baru)[kol_val_baru]
    ts_baru = ts_baru.astype(float).asfreq('D')      # hari tanpa catatan = NaN, TIDAK diinterpolasi

    def buat_exog(index_tanggal):
        return pd.DataFrame({'awal_bln': (index_tanggal.day <= 3).astype(float)}, index=index_tanggal)

    model_baru = SARIMAX(ts_baru, exog=buat_exog(ts_baru.index), order=order_model, trend='c').fit(disp=False, maxiter=200)
    idx_depan = pd.date_range(ts_baru.index[-1] + pd.Timedelta(days=1), periods=jumlah_hari, freq='D')
    fc_baru = model_baru.get_forecast(steps=jumlah_hari, exog=buat_exog(idx_depan)); ci = fc_baru.conf_int()

    hasil_baru = pd.DataFrame({
        'Tanggal': idx_depan, 'Prediksi': fc_baru.predicted_mean.clip(lower=0).round(2).values,
        'CI_Bawah': ci.iloc[:, 0].clip(lower=0).round(2).values, 'CI_Atas': ci.iloc[:, 1].clip(lower=0).round(2).values,
    })
    return {'ts_baru': ts_baru, 'hasil': hasil_baru, 'order': order_model, 'aic': model_baru.aic}

''')

open('app_baru.py', 'w', encoding='utf-8').write(s)
print('Selesai -> app_baru.py')
