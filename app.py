import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, date, timedelta
import re
import os

try:
    import holidays
    HAS_HOLIDAYS = True
except ImportError:
    HAS_HOLIDAYS = False

st.set_page_config(
    page_title="복사기 임대 · 토너 예측 관리 시스템",
    page_icon="🖨️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = "copier_rental.db"
DEFAULT_BW_RATE = 10
DEFAULT_COLOR_RATE = 100

def inject_custom_css():
    css_parts = [
        "<style>",
        "@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');",
        "html, body, [class*='css'] { font-family: 'Pretendard', sans-serif; }",
        ".stApp { background-color: #F4F6F9; color: #1E293B; }",
        ".block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1440px; }",
        ".hero-header { background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%); padding: 1.4rem 1.8rem; border-radius: 16px; color: #FFFFFF; margin-bottom: 1.4rem; box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.15); display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.8rem; }",
        ".hero-title { font-size: 1.45rem; font-weight: 700; margin: 0; color: #FFFFFF; }",
        ".hero-subtitle { font-size: 0.88rem; color: #CBD5E1; margin-top: 0.25rem; }",
        ".hero-badge { background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.22); padding: 0.4rem 0.85rem; border-radius: 999px; font-size: 0.82rem; font-weight: 600; color: #F8FAFC; }",
        ".kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1.2rem; }",
        "@media (max-width: 900px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }",
        ".kpi-card { background: #FFFFFF; border-radius: 14px; padding: 1.15rem 1.3rem; border: 1px solid #E2E8F0; box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04); }",
        ".kpi-label { font-size: 0.82rem; font-weight: 600; color: #64748B; margin-bottom: 0.35rem; }",
        ".kpi-value { font-size: 1.65rem; font-weight: 800; color: #0F172A; line-height: 1.2; }",
        ".kpi-sub { font-size: 0.78rem; color: #94A3AF; margin-top: 0.3rem; }",
        ".kpi-accent-red { border-left: 4px solid #EF4444; }",
        ".kpi-accent-amber { border-left: 4px solid #F59E0B; }",
        ".kpi-accent-blue { border-left: 4px solid #2563EB; }",
        ".kpi-accent-emerald { border-left: 4px solid #10B981; }",
        ".alert-box { border-radius: 12px; padding: 1rem 1.25rem; margin-bottom: 0.9rem; border: 1px solid transparent; font-size: 0.92rem; line-height: 1.6; }",
        ".alert-danger { background-color: #FEF2F2; border-color: #FECACA; border-left: 5px solid #DC2626; color: #7F1D1D; }",
        ".alert-warning { background-color: #FFFBEB; border-color: #FDE68A; border-left: 5px solid #D97706; color: #78350F; }",
        ".alert-info { background-color: #EFF6FF; border-color: #BFDBFE; border-left: 5px solid #2563EB; color: #1E3A8A; }",
        ".alert-title { font-weight: 700; font-size: 0.96rem; margin-bottom: 0.35rem; display: block; }",
        ".stTabs [data-baseweb='tab-list'] { gap: 0.45rem; background-color: #E2E8F0; padding: 0.35rem; border-radius: 12px; margin-bottom: 1rem; }",
        ".stTabs [data-baseweb='tab'] { height: 40px; border-radius: 9px; padding: 0 1.1rem; font-weight: 600; font-size: 0.9rem; color: #475569; background-color: transparent; border: none; }",
        ".stTabs [aria-selected='true'] { background-color: #FFFFFF !important; color: #1E3A8A !important; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08); }",
        "[data-testid='stForm'] { background-color: #FFFFFF; padding: 1.4rem 1.5rem; border-radius: 14px; border: 1px solid #E2E8F0; box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04); }",
        "[data-testid='stMetric'] { background-color: #FFFFFF; padding: 0.95rem 1.1rem; border-radius: 12px; border: 1px solid #E2E8F0; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03); }",
        ".stButton > button[kind='primary'], [data-testid='stFormSubmitButton'] > button { background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%); color: #FFFFFF; border: none; border-radius: 10px; font-weight: 600; padding: 0.5rem 1.2rem; }",
        ".login-card { background: #FFFFFF; padding: 2.2rem 2rem; border-radius: 18px; border: 1px solid #E2E8F0; box-shadow: 0 15px 35px -5px rgba(15, 23, 42, 0.1); text-align: center; margin-top: 3rem; margin-bottom: 1rem; }",
        "</style>"
    ]
    st.markdown("".join(css_parts), unsafe_allow_html=True)

inject_custom_css()

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def korean_sort_key(text: str):
    s = str(text or "").strip()
    cleaned = re.sub(r"^\(주\)\s*|^주식회사\s*|\s*\(주\)$\vert{}\s*주식회사$", "", s).strip()
    return (cleaned, s)

def sort_clients_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    df["_sort_key"] = df.apply(
        lambda r: (korean_sort_key(r["client_name"]), korean_sort_key(r["device_info"]), int(r["id"])),
        axis=1
    )
    df = df.sort_values("_sort_key").drop(columns=["_sort_key"]).reset_index(drop=True)
    return df

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        "CREATE TABLE IF NOT EXISTS clients ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "client_name TEXT NOT NULL, "
        "device_info TEXT NOT NULL, "
        "free_bw INTEGER DEFAULT 0, "
        "free_color INTEGER DEFAULT 0, "
        "bw_rate INTEGER DEFAULT 10, "
        "color_rate INTEGER DEFAULT 100, "
        "spare_k INTEGER DEFAULT 0, "
        "spare_c INTEGER DEFAULT 0, "
        "spare_m INTEGER DEFAULT 0, "
        "spare_y INTEGER DEFAULT 0, "
        "spare_waste INTEGER DEFAULT 0, "
        "full_waste INTEGER DEFAULT 0, "
        "memo TEXT DEFAULT '', "
        "created_at TEXT)"
    )

    cur.execute("PRAGMA table_info(clients)")
    existing_cols = [row[1] for row in cur.fetchall()]
    alter_cols = [
        ("free_bw", "INTEGER DEFAULT 0"),
        ("free_color", "INTEGER DEFAULT 0"),
        ("bw_rate", "INTEGER DEFAULT 10"),
        ("color_rate", "INTEGER DEFAULT 100"),
        ("spare_k", "INTEGER DEFAULT 0"),
        ("spare_c", "INTEGER DEFAULT 0"),
        ("spare_m", "INTEGER DEFAULT 0"),
        ("spare_y", "INTEGER DEFAULT 0"),
        ("spare_waste", "INTEGER DEFAULT 0"),
        ("full_waste", "INTEGER DEFAULT 0"),
        ("memo", "TEXT DEFAULT ''")
    ]
    for col_name, col_def in alter_cols:
        if col_name not in existing_cols:
            cur.execute(f"ALTER TABLE clients ADD COLUMN {col_name} {col_def}")

    cur.execute(
        "CREATE TABLE IF NOT EXISTS inspections ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "client_id INTEGER NOT NULL, "
        "inspect_date TEXT NOT NULL, "
        "bw_count INTEGER NOT NULL, "
        "color_count INTEGER NOT NULL, "
        "toner_k INTEGER NOT NULL, "
        "toner_c INTEGER NOT NULL, "
        "toner_m INTEGER NOT NULL, "
        "toner_y INTEGER NOT NULL, "
        "note TEXT DEFAULT '', "
        "FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE)"
    )

    cur.execute(
        "CREATE TABLE IF NOT EXISTS custom_holidays ("
        "hol_date TEXT PRIMARY KEY, "
        "hol_name TEXT)"
    )
    cur.execute("PRAGMA table_info(custom_holidays)")
    hol_cols = [row[1] for row in cur.fetchall()]
    if hol_cols and ("hol_date" not in hol_cols or "hol_name" not in hol_cols):
        old_rows = []
        try:
            cur.execute("SELECT * FROM custom_holidays")
            for r in cur.fetchall():
                if len(r) >= 2:
                    old_rows.append((str(r[0]), str(r[1] or "지정 휴무일")))
                elif len(r) == 1:
                    old_rows.append((str(r[0]), "지정 휴무일"))
        except Exception:
            old_rows = []
        cur.execute("DROP TABLE IF EXISTS custom_holidays")
        cur.execute(
            "CREATE TABLE custom_holidays ("
            "hol_date TEXT PRIMARY KEY, "
            "hol_name TEXT)"
        )
        for hd, hn in old_rows:
            cur.execute(
                "INSERT OR REPLACE INTO custom_holidays (hol_date, hol_name) VALUES (?, ?)",
                (hd, hn)
            )

    conn.commit()
    conn.close()

init_db()

def get_korean_holidays(year: int) -> dict:
    hol_dict = {}
    if HAS_HOLIDAYS:
        kr_hols = holidays.KR(years=year)
        for d, name in kr_hols.items():
            hol_dict[d] = name
    else:
        fixed = {
            (year, 1, 1): "신정",
            (year, 3, 1): "삼일절",
            (year, 5, 5): "어린이날",
            (year, 6, 6): "현충일",
            (year, 8, 15): "광복절",
            (year, 10, 3): "개천절",
            (year, 10, 9): "한글날",
            (year, 12, 25): "기독탄신일",
        }
        for (y, m, d), name in fixed.items():
            hol_dict[date(y, m, d)] = name

    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT hol_date, hol_name FROM custom_holidays")
        rows = cur.fetchall()
    except sqlite3.OperationalError:
        cur.execute("SELECT * FROM custom_holidays")
        rows = [(r[0], r[1] if len(r) > 1 else "지정 휴무일") for r in cur.fetchall()]
    for d_str, name in rows:
        try:
            d_obj = datetime.strptime(str(d_str)[:10], "%Y-%m-%d").date()
            if d_obj.year == year:
                hol_dict[d_obj] = name or "지정 휴무일"
        except ValueError:
            pass
    conn.close()
    return hol_dict

def is_business_day(target_date: date) -> bool:
    if target_date.weekday() >= 5:
        return False
    hols = get_korean_holidays(target_date.year)
    return target_date not in hols

def count_business_days(start_date: date, end_date: date) -> int:
    if end_date <= start_date:
        return 1
    days = 0
    curr = start_date + timedelta(days=1)
    while curr <= end_date:
        if is_business_day(curr):
            days += 1
        curr += timedelta(days=1)
    return max(days, 1)

def add_business_days(start_date: date, biz_days: int) -> date:
    curr = start_date
    added = 0
    while added < biz_days:
        curr += timedelta(days=1)
        if is_business_day(curr):
            added += 1
    return curr

def format_korean_date(d: date) -> str:
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]
    return f"{d.strftime('%Y-%m-%d')}({weekdays[d.weekday()]})"

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    _, mid_col, _ = st.columns([1, 1.2, 1])
    with mid_col:
        st.markdown(
            '<div class="login-card">'
            '<div style="font-size: 2.6rem; margin-bottom: 0.4rem;">🖨️</div>'
            '<h2 style="margin: 0; font-size: 1.35rem; font-weight: 800; color: #0F172A;">복사기 임대 관리 시스템</h2>'
            '<p style="margin: 0.4rem 0 0 0; font-size: 0.88rem; color: #64748B;">토너 잔량 예측 · 초과 정산 · 현장 점검 대시보드</p>'
            '</div>',
            unsafe_allow_html=True
        )
        with st.form("login_form"):
            pwd = st.text_input("관리자 비밀번호", type="password", placeholder="비밀번호를 입력하세요")
            if st.form_submit_button("시스템 로그인", type="primary", use_container_width=True):
                if pwd == "1234":
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("비밀번호가 올바르지 않습니다.")
    st.stop()

with st.sidebar:
    st.markdown("### 💾 데이터 백업 · 복원")
    st.caption("클라우드 서버 재시작에 대비해 작업 후 백업 파일을 보관하세요.")
    if os.path.exists(DB_PATH):
        with open(DB_PATH, "rb") as f:
            db_bytes = f.read()
        today_str = datetime.now().strftime("%Y%m%d")
        st.download_button(
            label="📥 현재 DB 백업 다운로드",
            data=db_bytes,
            file_name=f"copier_backup_{today_str}.db",
            mime="application/octet-stream",
            use_container_width=True
        )

    st.markdown("---")
    uploaded_db = st.file_uploader("📤 백업 DB 복원 (.db)", type=["db"])
    if uploaded_db is not None:
        if st.button("선택한 파일로 복원 실행", type="primary", use_container_width=True):
            with open(DB_PATH, "wb") as f:
                f.write(uploaded_db.getbuffer())
            init_db()
            st.success("복원 완료! 화면을 새로고침합니다.")
            st.rerun()

    st.markdown("---")
    st.caption(f"기본 초과단가: 흑백 {DEFAULT_BW_RATE}원 / 칼라 {DEFAULT_COLOR_RATE}원")
    st.caption("토너 표기 순서: K · Y · M · C")
    if st.button("🔒 로그아웃", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()

today_label = format_korean_date(date.today())
st.markdown(
    f'<div class="hero-header">'
    f'<div>'
    f'<div class="hero-title">🖨️ 복사기 임대 · 토너 예측 관리 시스템</div>'
    f'<div class="hero-subtitle">거래처별 기본 제공매수 · 영업일 기준 토너 소진 예측 · 차량 적재 자동 집계</div>'
    f'</div>'
    f'<div class="hero-badge">📅 기준일: {today_label}</div>'
    f'</div>',
    unsafe_allow_html=True
)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 예측·정산 현황",
    "📝 현장 점검 입력",
    "📈 사용량·토너 추이",
    "🏢 거래처·기기 등록",
    "📅 공휴일·휴무 관리"
])

conn = get_conn()
raw_clients_df = pd.read_sql_query("SELECT * FROM clients", conn)
inspections_df = pd.read_sql_query("SELECT * FROM inspections ORDER BY inspect_date ASC, id ASC", conn)
conn.close()

clients_df = sort_clients_df(raw_clients_df)

# =========================================================
# TAB 1: 예측 · 정산 현황
# =========================================================
with tab1:
    if clients_df.empty:
        st.info("등록된 거래처가 없습니다. 먼저 [🏢 거래처·기기 등록] 탭에서 거래처와 기본 제공매수를 등록하세요.")
    else:
        col_f1, col_f2 = st.columns([2, 3])
        with col_f1:
            unique_client_names = sorted(clients_df["client_name"].unique().tolist(), key=korean_sort_key)
