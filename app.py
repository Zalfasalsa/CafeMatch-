"""
CafeMatch Pontianak — versi Streamlit (v2).
Jalankan lokal: streamlit run app.py

Perubahan utama dibanding versi sebelumnya (menyamai versi Flask yang lama):
- Urut berdasarkan jarak (pilih titik acuan atau isi koordinat sendiri)
- Setelah masuk/daftar, pengguna kembali ke halaman semula; "Simpan" dari tamu
  langsung diterapkan setelah masuk
- Pencarian foto mendukung folder cafes/ dan static/cafes/ plus ALIAS, dan di-cache
- Aspek ulasan boleh dilewati (tersimpan kosong, tidak dipaksa 3)
- Tombol memakai callback (tanpa rerun berlebihan), koneksi DB dibuka-tutup rapi
- Kartu kafe, chip fasilitas, bar kecocokan, dan tampilan detail dirapikan
- Tinggi semua kartu kafe diseragamkan (foto, judul, harga, deskripsi, chip)
"""
from __future__ import annotations

import difflib
import html
import inspect
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import recommender as rec
from menu_data import menu_for

BASE_DIR = Path(__file__).resolve().parent
PHOTO_DIRS = [BASE_DIR / "cafes", BASE_DIR / "static" / "cafes"]
PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp")
GENERIC = {"cafe", "coffee", "coffe", "eatery", "eateries", "and",
           "pontianak", "roastery", "bar", "kafe"}
# Isi kalau ada foto yang tidak ketemu otomatis:
# "nama file tanpa ekstensi (huruf kecil)": "nama kafe di database"
ALIAS: dict[str, str] = {
    # "elsana": "ELAIA Coffee & Eatery",
}

PAGE_SIZE = 9
# Titik acuan perkiraan untuk urut jarak.
LANDMARKS = {
    "Tugu Khatulistiwa": (0.0021, 109.3331),
    "Alun-Alun Kapuas": (-0.0227, 109.3326),
    "Ayani Mega Mall": (-0.0412, 109.3365),
    "Universitas Tanjungpura": (-0.0588, 109.3475),
}
CUSTOM_LOC = "Koordinat sendiri"
NO_LOC = "Tidak dipakai"

st.set_page_config(
    page_title="CafeMatch | Temukan Kafe Favoritmu",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)
db.init_db()


# ───────────────────────── Util tampilan ─────────────────────────
def _stretch(fn) -> dict:
    """Argumen 'penuh lebar' yang cocok dengan versi Streamlit yang terpasang."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return {"use_container_width": True}
    return {"width": "stretch"} if "width" in params else {"use_container_width": True}


BTN = _stretch(st.button)
IMG = _stretch(st.image)
LINK = _stretch(st.link_button)

esc = html.escape


def rupiah(value) -> str:
    if value is None:
        return "Harga belum tersedia"
    return "Rp" + f"{int(value):,}".replace(",", ".")


def price_range(cafe) -> str:
    lo, hi = cafe["price_min"], cafe["price_max"]
    if lo is None and hi is None:
        return "Harga belum tersedia"
    if lo == hi or hi is None or lo is None:
        return rupiah(lo if lo is not None else hi)
    return f"{rupiah(lo)} – {rupiah(hi)}"


def distance_of(cafe):
    try:
        d = cafe["distance"]
    except (KeyError, IndexError, TypeError):
        return None
    return d


def km_text(d) -> str:
    return f"{d:.1f} km".replace(".", ",") if d is not None else ""


def facility_labels(cafe) -> list[str]:
    return [rec.FAC_LABEL[f] for f in rec.FAC_LABEL if cafe[f]]


# ───────────────────────── Database ─────────────────────────
@contextmanager
def session_db():
    conn = db.get_db()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def get_user():
    uid = st.session_state.get("uid")
    if not uid:
        return None
    with session_db() as conn:
        return conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def prefs_of(user) -> list[str]:
    return [p for p in (user["prefs"] or "").split(",") if p] if user else []


def saved_ids(user) -> set[int]:
    if not user:
        return set()
    with session_db() as conn:
        return {r["cafe_id"] for r in conn.execute(
            "SELECT cafe_id FROM favorites WHERE user_id=?", (user["id"],))}


def liked_ids(user) -> set[int]:
    """Kafe yang disimpan atau diberi rating 4-5 dianggap disukai."""
    if not user:
        return set()
    with session_db() as conn:
        good = {r["cafe_id"] for r in conn.execute(
            "SELECT cafe_id FROM reviews WHERE user_id=? AND rating>=4", (user["id"],))}
    return saved_ids(user) | good


def ranked(prefs=None, loc=None):
    user = get_user()
    with session_db() as conn:
        cafes = conn.execute("SELECT * FROM cafes").fetchall()
        reviews = conn.execute("SELECT * FROM reviews").fetchall()
    stats = rec.compute_stats(cafes, reviews)
    return rec.rank(cafes, stats,
                    prefs if prefs is not None else prefs_of(user),
                    liked_ids(user), loc)


def load_reviews(cafe_id):
    with session_db() as conn:
        return conn.execute(
            "SELECT r.*, u.name AS user_name FROM reviews r "
            "JOIN users u ON u.id=r.user_id WHERE cafe_id=? "
            "ORDER BY r.created_at DESC, r.id DESC", (cafe_id,)).fetchall()


# ───────────────────────── Foto ─────────────────────────
def _words(value: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", value.lower()) if w]


def _match(stem: str, name: str) -> bool:
    if ALIAS.get(stem, "").lower() == name.lower():
        return True
    key = [w for w in _words(stem) if w not in GENERIC] or _words(stem)
    name_words = _words(name)
    return bool(key) and all(
        any(w == x or difflib.SequenceMatcher(None, w, x).ratio() >= .8 for x in name_words)
        for w in key)


@st.cache_data(ttl=60, show_spinner=False)
def _photo_index() -> dict[str, str]:
    out: dict[str, str] = {}
    for folder in PHOTO_DIRS:
        if folder.is_dir():
            for path in sorted(folder.iterdir()):
                if path.is_file() and path.suffix.lower() in PHOTO_EXT:
                    out.setdefault(path.stem.lower().strip(), str(path))
    return out


@st.cache_data(ttl=60, show_spinner=False)
def _photo_path(cafe_id: int, name: str):
    for stem, path in _photo_index().items():
        if stem == str(cafe_id) or _match(stem, name):
            return path
    return None


def photo_for(cafe):
    return _photo_path(int(cafe["id"]), cafe["name"])


# ───────────────────────── Navigasi & notifikasi ─────────────────────────
def set_notice(kind: str, message: str):
    st.session_state["notice"] = (kind, message)


def show_notice():
    notice = st.session_state.pop("notice", None)
    if notice:
        kind, message = notice
        getattr(st, kind, st.info)(message)


def nav_to(page: str, cafe_id=None):
    """Dipakai sebagai on_click callback (tanpa st.rerun)."""
    st.session_state["page"] = page
    if cafe_id is not None:
        st.session_state["cafe_id"] = int(cafe_id)


def go(page: str, cafe_id=None):
    """Dipakai di tengah alur skrip: pindah halaman lalu muat ulang."""
    nav_to(page, cafe_id)
    st.rerun()


def ask_login(message: str, back=("Beranda", None), save_cafe=None):
    """Callback untuk tamu: arahkan ke halaman masuk dan ingat tujuan semula."""
    st.session_state["back"] = back
    if save_cafe is not None:
        st.session_state["pending_save"] = int(save_cafe)
    set_notice("info", message)
    st.session_state["page"] = "Masuk"


def finish_login(user_id: int, message: str, default=("Beranda", None)):
    st.session_state["uid"] = user_id
    pending = st.session_state.pop("pending_save", None)
    if pending:
        with session_db() as conn:
            conn.execute("INSERT OR IGNORE INTO favorites (user_id,cafe_id) VALUES (?,?)",
                         (user_id, pending))
    back = st.session_state.pop("back", None) or default
    set_notice("success", message)
    go(*back)


def logout():
    for key in ("uid", "back", "pending_save", "cafe_id"):
        st.session_state.pop(key, None)
    st.session_state["page"] = "Beranda"
    set_notice("success", "Kamu berhasil keluar.")


def toggle_save(cafe_id: int, user_id: int):
    with session_db() as conn:
        removed = conn.execute("DELETE FROM favorites WHERE user_id=? AND cafe_id=?",
                               (user_id, cafe_id)).rowcount
        if removed == 0:
            conn.execute("INSERT OR IGNORE INTO favorites (user_id,cafe_id) VALUES (?,?)",
                         (user_id, cafe_id))


def show_more():
    st.session_state["limit"] = st.session_state.get("limit", PAGE_SIZE) + PAGE_SIZE


# ───────────────────────── Gaya ─────────────────────────
def inject_css():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&display=swap');
    :root { --teal:#0f5c63; --deep:#0a4248; --mist:#e1f0ef; --gold:#c4953a;
            --ink:#0d3438; --muted:#60777a; --line:#dbe5e3; }
    html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
    h1,h2,h3 { font-family:'Fraunces',Georgia,serif !important; color:var(--ink); letter-spacing:-.01em; }
    .stApp { background:#f4f8f6; }
    #MainMenu, footer { visibility:hidden; }
    [data-testid="stSidebar"] { background:#e9f1ee; border-right:1px solid var(--line); }
    [data-testid="stSidebar"] h1 { color:var(--deep); font-size:1.7rem; }
    .block-container { padding-top:2rem; max-width:1240px; }

    .hero { padding:2.4rem 2.2rem; border-radius:20px; color:#fff; margin-bottom:1.3rem;
      background:linear-gradient(115deg,#0a4248 0%,#0f6a70 60%,#1a7f84 100%); }
    .hero h1 { color:#fff !important; font-size:2.5rem; line-height:1.15; margin:0 0 .5rem; max-width:20ch; }
    .hero p { color:#d9eeec; font-size:1.05rem; margin:0; max-width:52ch; }

    div[data-testid="stMetric"] { background:#fff; border:1px solid var(--line);
      padding:12px 18px; border-radius:14px; }
    div[data-testid="stVerticalBlockBorderWrapper"] { border-radius:16px; border-color:var(--line); background:#fff; }
    div.stButton > button, div.stLinkButton > a { border-radius:10px; border:1px solid #c5dad6; font-weight:500; }
    div.stButton > button[kind="primary"] { background:var(--teal); border-color:var(--teal); color:#fff; }
    div.stButton > button:focus-visible { outline:3px solid var(--gold); outline-offset:2px; }
    [data-testid="stForm"] { background:#fff; padding:1rem 1.2rem; border-radius:16px; border:1px solid var(--line); }

    /* Foto kartu: tinggi seragam, dipotong rapi */
    div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stImage"] img {
      width:100%; height:180px; object-fit:cover; border-radius:12px; }
    .ph { height:180px; border-radius:12px; display:flex; align-items:center; justify-content:center;
      background:linear-gradient(135deg,#d3e8e5,#eef5f3); color:var(--teal);
      font:600 2.6rem 'Fraunces',serif; margin-bottom:.4rem; }

    /* Teks kartu: tinggi tetap supaya semua kartu sejajar */
    .cname { font:600 1.25rem 'Fraunces',serif; color:var(--ink); margin:.35rem 0 .1rem; line-height:1.25;
      display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; height:2.5em; }
    .meta { color:var(--muted); font-size:.88rem; margin-bottom:.35rem;
      white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .open { color:#1d7a4a; font-weight:600; } .closed { color:#8a6d3b; font-weight:600; }
    .rate { font-weight:600; color:var(--ink); }
    .price { color:var(--teal); font-weight:600; font-size:.95rem; }
    .rp { line-height:1.45; height:2.9rem; overflow:hidden; }
    .desc { color:#3b5457; font-size:.92rem; line-height:1.5; margin:.35rem 0 .5rem;
      display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; height:4.2rem; }
    .chips { display:flex; flex-wrap:wrap; gap:.3rem; margin:.2rem 0 .6rem; }
    .chips.cc { height:3.6rem; overflow:hidden; align-content:flex-start; }
    .chip { background:var(--mist); color:var(--deep); border-radius:999px;
      padding:.12rem .6rem; font-size:.78rem; font-weight:500; }
    .chip.more { background:transparent; border:1px solid var(--line); color:var(--muted); }
    .match-row { display:flex; justify-content:space-between; font-size:.8rem; color:var(--muted); margin-bottom:.2rem; }
    .match { height:7px; border-radius:99px; background:#e4eceb; overflow:hidden; margin-bottom:.7rem; }
    .match > div { height:100%; background:linear-gradient(90deg,var(--teal),var(--gold)); }
    .rv-head { display:flex; justify-content:space-between; gap:1rem; }
    .stars { color:var(--gold); letter-spacing:1px; }
    .muted { color:var(--muted); font-size:.9rem; }
    </style>
    """, unsafe_allow_html=True)


# ───────────────────────── Komponen ─────────────────────────
def cafe_card(cafe, user, ctx: str):
    """ctx = awalan key supaya tombol unik di setiap bagian halaman."""
    d = distance_of(cafe)
    labels = facility_labels(cafe)
    chips = "".join(f'<span class="chip">{esc(l)}</span>' for l in labels[:4])
    if len(labels) > 4:
        chips += f'<span class="chip more">+{len(labels) - 4}</span>'
    status = ('<span class="open">Buka</span>' if cafe["open"]
              else '<span class="closed">Tutup</span>')
    dist = f" · {km_text(d)}" if d is not None else ""
    rating = (f'<span class="rate">★ {cafe["rating"]:.1f}</span> ({cafe["n"]} ulasan)'
              if cafe["n"] else '<span class="muted">Belum ada ulasan</span>')
    desc = cafe["description"] or ""
    desc = desc if len(desc) <= 115 else desc[:112].rsplit(" ", 1)[0] + "…"
    match = max(0, min(100, int(cafe["match"])))

    with st.container(border=True):
        photo = photo_for(cafe)
        if photo:
            st.image(photo, **IMG)
        else:
            st.markdown(f'<div class="ph">{esc(cafe["name"][:1].upper())}</div>',
                        unsafe_allow_html=True)
        st.markdown(
            f'<div class="cname">{esc(cafe["name"])}</div>'
            f'<div class="meta">{esc(cafe["kecamatan"] or "")} · {status}{dist}</div>'
            f'<div class="rp">{rating} · <span class="price">{esc(price_range(cafe))}</span></div>'
            f'<div class="desc">{esc(desc)}</div>'
            f'<div class="chips cc">{chips}</div>'
            f'<div class="match-row"><span>Kecocokan</span><span>{match}%</span></div>'
            f'<div class="match"><div style="width:{match}%"></div></div>',
            unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            st.button("Lihat detail", key=f"{ctx}_detail_{cafe['id']}", **BTN,
                      on_click=nav_to, args=("Detail Kafe", cafe["id"]))
        with c2:
            if user:
                saved = cafe["id"] in saved_ids(user)
                st.button("♥ Tersimpan" if saved else "♡ Simpan",
                          key=f"{ctx}_save_{cafe['id']}", **BTN,
                          on_click=toggle_save, args=(cafe["id"], user["id"]))
            else:
                st.button("♡ Simpan", key=f"{ctx}_guest_{cafe['id']}", **BTN,
                          on_click=ask_login,
                          args=("Masuk untuk menyimpan kafe favorit.",
                                ("Detail Kafe", cafe["id"]), cafe["id"]))


def card_grid(cafes, user, ctx: str):
    for start in range(0, len(cafes), 3):
        cols = st.columns(3)
        for col, cafe in zip(cols, cafes[start:start + 3]):
            with col:
                cafe_card(cafe, user, ctx)


# ───────────────────────── Halaman ─────────────────────────
def page_home(user):
    st.markdown("""
    <div class="hero">
      <h1>Temukan tempat yang cocok untuk ceritamu.</h1>
      <p>Cari kafe di Pontianak berdasarkan suasana, fasilitas, harga, dan kebutuhanmu.</p>
    </div>
    """, unsafe_allow_html=True)

    with st.container(border=True):
        c1, c2 = st.columns([2, 1.5])
        with c1:
            query = st.text_input("Nama atau kata kunci",
                                  placeholder="Contoh: kafe untuk nugas, Pontianak Selatan")
        with c2:
            purpose = st.selectbox(
                "Tujuan kunjungan",
                ["Semua tujuan"] + list(rec.PURPOSE_LABEL.keys()),
                format_func=lambda x: x if x == "Semua tujuan" else rec.PURPOSE_LABEL[x])
        selected_facilities = st.multiselect(
            "Fasilitas yang dibutuhkan", list(rec.FAC_LABEL.keys()),
            format_func=lambda x: rec.FAC_LABEL[x])

        c3, c4 = st.columns([1.5, 2])
        with c3:
            origin = st.selectbox("Hitung jarak dari",
                                  [NO_LOC, *LANDMARKS.keys(), CUSTOM_LOC])
        loc = None
        with c4:
            if origin == CUSTOM_LOC:
                la, ln = st.columns(2)
                lat = la.number_input("Lintang", value=-0.0263, format="%.5f")
                lng = ln.number_input("Bujur", value=109.3425, format="%.5f")
                loc = (float(lat), float(lng))
            elif origin in LANDMARKS:
                loc = LANDMARKS[origin]
                st.caption("Titik acuan perkiraan. Jarak dihitung garis lurus.")
        c5, c6 = st.columns([1.5, 2])
        sort_options = ["Paling cocok", "Rating tertinggi", "Harga termurah"]
        if loc:
            sort_options.insert(1, "Jarak terdekat")
        with c5:
            sort_label = st.selectbox("Urutkan", sort_options)
        with c6:
            open_only = st.checkbox("Hanya yang sedang buka")

    items = ranked([purpose] if purpose in rec.WEIGHTS else None, loc)
    q = query.strip().lower()
    items = [c for c in items
             if (not q or q in f"{c['name']} {c['description']} {c['address'] or ''} {c['kecamatan'] or ''}".lower())
             and all(c[f] for f in selected_facilities)
             and (not open_only or c["open"])]

    if sort_label == "Jarak terdekat":
        items.sort(key=lambda x: (distance_of(x) is None, distance_of(x) or 0))
    elif sort_label == "Rating tertinggi":
        items.sort(key=lambda x: (-x["rating"], -x["n"]))
    elif sort_label == "Harga termurah":
        items.sort(key=lambda x: (x["price_min"] is None, x["price_min"] or 0))
    else:
        items.sort(key=lambda x: -x["match"])

    # Reset "tampilkan lebih banyak" ketika filter berubah.
    signature = (q, purpose, tuple(selected_facilities), origin, sort_label, open_only)
    if st.session_state.get("filter_sig") != signature:
        st.session_state["filter_sig"] = signature
        st.session_state["limit"] = PAGE_SIZE
    limit = st.session_state.get("limit", PAGE_SIZE)

    m1, m2, m3 = st.columns(3)
    m1.metric("Kafe ditemukan", len(items))
    m2.metric("Tujuan pilihan", rec.PURPOSE_LABEL.get(purpose, "Semua"))
    m3.metric("Sedang buka", sum(1 for x in items if x["open"]))

    st.subheader("Rekomendasi kafe" if purpose != "Semua tujuan" else "Jelajahi kafe")
    if not items:
        st.info("Belum ada kafe yang cocok. Hapus beberapa fasilitas atau ganti kata kunci.")
        return
    card_grid(items[:limit], user, "home")
    if len(items) > limit:
        st.button(f"Tampilkan lebih banyak ({len(items) - limit} lagi)",
                  on_click=show_more, **BTN)


def page_detail(user):
    cafe_id = st.session_state.get("cafe_id")
    items = ranked()
    cafe = next((x for x in items if x["id"] == cafe_id), None)
    st.button("← Kembali ke beranda", on_click=nav_to, args=("Beranda",))
    if not cafe:
        st.warning("Data kafe tidak ditemukan.")
        return

    left, right = st.columns([1.1, 1])
    with left:
        photo = photo_for(cafe)
        if photo:
            st.image(photo, **IMG)
        else:
            st.markdown(f'<div class="ph" style="height:300px;font-size:5rem">'
                        f'{esc(cafe["name"][:1].upper())}</div>', unsafe_allow_html=True)
    with right:
        st.title(cafe["name"])
        status = '<span class="open">Sedang buka</span>' if cafe["open"] else '<span class="closed">Sedang tutup</span>'
        st.markdown(f'<div class="meta">{esc(cafe["kecamatan"] or "")} · {status}</div>',
                    unsafe_allow_html=True)
        if cafe["n"]:
            st.markdown(f"★ **{cafe['rating']:.1f}/5** · {cafe['n']} ulasan")
        else:
            st.caption("Belum ada ulasan")
        st.markdown(f"**{price_range(cafe)}**")
        st.write(cafe["description"])
        if cafe["address"]:
            st.write(f"📍 {cafe['address']}")
        if user:
            saved = cafe_id in saved_ids(user)
            st.button("♥ Hapus dari favorit" if saved else "♡ Simpan ke favorit",
                      type="secondary" if saved else "primary", key="detail_save",
                      on_click=toggle_save, args=(cafe_id, user["id"]))
        else:
            st.button("♡ Simpan ke favorit", key="detail_save_guest",
                      on_click=ask_login,
                      args=("Masuk untuk menyimpan kafe favorit.",
                            ("Detail Kafe", cafe_id), cafe_id))
        maps = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(
            cafe["name"] + " Pontianak")
        st.link_button("Buka lokasi di Google Maps", maps)

    st.divider()
    st.subheader("Informasi dan fasilitas")
    labels = facility_labels(cafe)
    if labels:
        st.markdown('<div class="chips">' + "".join(
            f'<span class="chip">{esc(l)}</span>' for l in labels) + "</div>",
            unsafe_allow_html=True)
    else:
        st.caption("Belum ada data fasilitas.")
    st.write(f"WiFi: {cafe['wifi_mbps']} Mbps (data perkiraan)")
    st.caption("Fasilitas, harga, jam buka, dan lokasi pada sebagian kafe merupakan perkiraan. "
               "Pastikan kembali kepada pihak kafe.")

    st.subheader("Menu")
    menu = menu_for(cafe["name"], cafe["price_min"], cafe["price_max"])
    for category, entries in menu.items():
        with st.expander(category, expanded=False):
            for item in entries:
                prices = item.get("prices")
                if prices:
                    price_text = " · ".join(f"{size}: {rupiah(v)}" for size, v in prices.items())
                else:
                    price_text = rupiah(item.get("price"))
                st.markdown(f"**{item['name']}** — {price_text}")
                if item.get("info"):
                    st.caption(item["info"])
    st.caption("Daftar menu dan harga merupakan perkiraan, bukan daftar resmi kafe.")

    st.subheader("Ulasan pengunjung")
    reviews = load_reviews(cafe_id)
    if reviews:
        for review in reviews:
            with st.container(border=True):
                st.markdown(
                    f'<div class="rv-head"><b>{esc(review["user_name"])}</b>'
                    f'<span class="stars">{"★" * review["rating"]}{"☆" * (5 - review["rating"])}</span></div>',
                    unsafe_allow_html=True)
                st.caption(str(review["created_at"]))
                if review["comment"]:
                    st.write(review["comment"])
    else:
        st.info("Belum ada ulasan untuk kafe ini. Jadilah yang pertama.")

    if user:
        with session_db() as conn:
            mine = conn.execute("SELECT * FROM reviews WHERE cafe_id=? AND user_id=?",
                                (cafe_id, user["id"])).fetchone()
        st.subheader("Perbarui ulasanmu" if mine else "Tulis ulasan")
        has_aspects = bool(mine) and any(mine[a] for a in db.ASPECTS)
        with st.form(f"review_form_{cafe_id}"):
            rating = st.slider("Rating keseluruhan", 1, 5, int(mine["rating"]) if mine else 5)
            rate_aspects = st.checkbox(
                "Nilai aspek tertentu (membantu rekomendasi lebih akurat)",
                value=has_aspects or not mine)
            aspects = {}
            for aspect in db.ASPECTS:
                default = int(mine[aspect]) if mine and mine[aspect] else 3
                aspects[aspect] = st.slider(rec.ASPECT_LABEL[aspect], 1, 5, default,
                                            key=f"aspect_{cafe_id}_{aspect}")
            comment = st.text_area("Komentar (maksimal 500 karakter)",
                                   value=(mine["comment"] or "") if mine else "", max_chars=500)
            submitted = st.form_submit_button("Simpan ulasan", type="primary")
        if submitted:
            values = [aspects[a] if rate_aspects else None for a in db.ASPECTS]
            with session_db() as conn:
                conn.execute(
                    "INSERT INTO reviews (cafe_id,user_id,rating,nugas,wifi,colokan,sepi,foto,kopi,harga,comment) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(cafe_id,user_id) DO UPDATE SET "
                    "rating=excluded.rating,nugas=excluded.nugas,wifi=excluded.wifi,"
                    "colokan=excluded.colokan,sepi=excluded.sepi,foto=excluded.foto,"
                    "kopi=excluded.kopi,harga=excluded.harga,comment=excluded.comment",
                    (cafe_id, user["id"], rating, *values, comment.strip()[:500]))
            set_notice("success", "Terima kasih, ulasanmu tersimpan.")
            st.rerun()
    else:
        st.button("Masuk untuk menulis ulasan", key="detail_login",
                  on_click=ask_login,
                  args=("Masuk untuk menulis ulasan.", ("Detail Kafe", cafe_id)))

    similar = rec.similar(cafe, items)
    if similar:
        st.subheader("Kafe yang mirip")
        card_grid(list(similar)[:3], user, "similar")


def page_recommendations(user):
    st.title("Rekomendasi untukmu")
    prefs = prefs_of(user)
    if not prefs and not liked_ids(user):
        st.info("Pilih tujuan kunjunganmu di Profil, atau simpan beberapa kafe yang kamu suka, "
                "supaya rekomendasi lebih personal.")
        st.button("Atur preferensi", on_click=nav_to, args=("Profil",), type="primary")
        return
    if prefs:
        st.markdown('<div class="chips">' + "".join(
            f'<span class="chip">{esc(rec.PURPOSE_LABEL[p])}</span>'
            for p in prefs if p in rec.PURPOSE_LABEL) + "</div>", unsafe_allow_html=True)
    items = sorted(ranked(), key=lambda x: -x["match"])[:12]
    card_grid(items, user, "reco")


def page_register():
    st.title("Buat akun CafeMatch")
    st.write("Daftar untuk menyimpan kafe favorit dan mendapatkan rekomendasi.")
    with st.form("register_form"):
        name = st.text_input("Nama", max_chars=60)
        email = st.text_input("Email")
        password = st.text_input("Kata sandi (minimal 8 karakter)", type="password")
        confirm = st.text_input("Ulangi kata sandi", type="password")
        submitted = st.form_submit_button("Daftar", type="primary")
    if submitted:
        name, email = name.strip()[:60], email.strip().lower()
        if not name or "@" not in email or "." not in email.split("@")[-1]:
            st.error("Isi nama dan email yang valid.")
        elif len(password) < 8:
            st.error("Kata sandi minimal 8 karakter.")
        elif password != confirm:
            st.error("Konfirmasi kata sandi tidak sama.")
        else:
            try:
                with session_db() as conn:
                    if conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                        raise sqlite3.IntegrityError
                    cur = conn.execute(
                        "INSERT INTO users (name,email,password_hash) VALUES (?,?,?)",
                        (name, email, generate_password_hash(password)))
                    uid = cur.lastrowid
            except sqlite3.IntegrityError:
                st.error("Email sudah terdaftar. Silakan masuk.")
            else:
                finish_login(uid, "Akun dibuat. Pilih seleramu supaya rekomendasi lebih tepat.",
                             default=("Profil", None))
    st.caption("Sudah punya akun?")
    st.button("Masuk", on_click=nav_to, args=("Masuk",))


def page_login():
    st.title("Masuk ke CafeMatch")
    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Kata sandi", type="password")
        submitted = st.form_submit_button("Masuk", type="primary")
    if submitted:
        with session_db() as conn:
            user = conn.execute("SELECT * FROM users WHERE email=?",
                                (email.strip().lower(),)).fetchone()
        if not user:
            st.error("Email belum terdaftar. Daftar dulu untuk membuat akun.")
        elif not check_password_hash(user["password_hash"], password):
            st.error("Kata sandi salah.")
        else:
            finish_login(user["id"], f"Selamat datang kembali, {user['name']}!")
    st.caption("Belum punya akun?")
    st.button("Buat akun", on_click=nav_to, args=("Daftar",))


def page_profile(user):
    st.title("Profil")
    with session_db() as conn:
        n_reviews = conn.execute("SELECT COUNT(*) FROM reviews WHERE user_id=?",
                                 (user["id"],)).fetchone()[0]
        my_reviews = conn.execute(
            "SELECT r.*, c.name AS cafe_name FROM reviews r JOIN cafes c ON c.id=r.cafe_id "
            "WHERE r.user_id=? ORDER BY r.created_at DESC", (user["id"],)).fetchall()
    fav = saved_ids(user)

    st.write(f"Halo, **{user['name']}**.")
    m1, m2 = st.columns(2)
    m1.metric("Kafe tersimpan", len(fav))
    m2.metric("Ulasan ditulis", n_reviews)

    st.subheader("Preferensi kunjungan")
    with st.form("profile_form"):
        name = st.text_input("Nama", value=user["name"], max_chars=60)
        prefs = st.multiselect(
            "Apa tujuanmu mengunjungi kafe?", list(rec.PURPOSE_LABEL.keys()),
            default=[p for p in prefs_of(user) if p in rec.PURPOSE_LABEL],
            format_func=lambda x: rec.PURPOSE_LABEL[x])
        submitted = st.form_submit_button("Simpan profil", type="primary")
    if submitted:
        prefs = [p for p in prefs if p in rec.WEIGHTS]
        with session_db() as conn:
            conn.execute("UPDATE users SET name=?, prefs=? WHERE id=?",
                         (name.strip()[:60] or user["name"], ",".join(prefs), user["id"]))
        set_notice("success", "Profil diperbarui.")
        st.rerun()

    st.subheader("Kafe tersimpan")
    saved = [c for c in ranked() if c["id"] in fav]
    if saved:
        card_grid(saved, user, "profile")
    else:
        st.caption("Belum ada kafe tersimpan. Tekan ♡ Simpan pada kafe yang kamu suka.")

    st.subheader("Ulasan saya")
    if my_reviews:
        for review in my_reviews:
            with st.container(border=True):
                st.markdown(
                    f'<div class="rv-head"><b>{esc(review["cafe_name"])}</b>'
                    f'<span class="stars">{"★" * review["rating"]}{"☆" * (5 - review["rating"])}</span></div>',
                    unsafe_allow_html=True)
                st.write(review["comment"] or "Tidak ada komentar.")
    else:
        st.caption("Kamu belum menulis ulasan.")


# ───────────────────────── Main ─────────────────────────
def main():
    inject_css()
    user = get_user()

    page = st.session_state.get("page", "Beranda")
    if user and page in ("Masuk", "Daftar"):
        page = "Beranda"
    if not user and page in ("Rekomendasi", "Profil"):
        ask_login("Masuk dulu untuk memakai fitur ini.", back=(page, None))
        page = "Masuk"
    st.session_state["page"] = page

    menu = ["Beranda", "Rekomendasi", "Profil"] if user else ["Beranda", "Masuk", "Daftar"]
    active = "Beranda" if page == "Detail Kafe" else page
    with st.sidebar:
        st.markdown("# ☕ CafeMatch")
        st.caption("Temukan kafe yang sesuai dengan gayamu.")
        for name in menu:
            st.button(name, key=f"nav_{name}", **BTN,
                      type="primary" if name == active else "secondary",
                      on_click=nav_to, args=(name,))
        st.divider()
        if user:
            st.write(f"Masuk sebagai **{user['name']}**")
            st.button("Keluar", key="nav_logout", on_click=logout, **BTN)
        else:
            st.caption("Masuk untuk menyimpan favorit dan menulis ulasan.")

    show_notice()
    if page == "Detail Kafe":
        page_detail(user)
    elif page == "Rekomendasi":
        page_recommendations(user)
    elif page == "Profil":
        page_profile(user)
    elif page == "Masuk":
        page_login()
    elif page == "Daftar":
        page_register()
    else:
        page_home(user)


if __name__ == "__main__":
    main()
