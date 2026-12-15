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

# 기본 단가 (초과 1매당 정수 원)
DEFAULT_BW_RATE = 10
DEFAULT_COLOR_RATE = 100

# =========================================================
# 커스텀 스타일 (삼중 따옴표 미사용 단일 문자열 방식)
# =========================================================
def inject_custom_css():
    css_text = (
        "<style>"
        "@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');"
        "html, body, [class*='css'] { font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, system-ui, Roboto, sans-serif; }"
        ".stApp { background-color: #F4F6F9; color: #1E293B; }"
        ".block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1440px; }"
        ".hero-header { background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%); padding: 1.4rem 1.8rem; border-radius: 16px; color: #FFFFFF; margin-bottom: 1.4rem; box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.15); display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.8rem; }"
        ".hero-title { font-size: 1.45rem; font-weight: 700; letter-spacing: -0.02em; margin: 0; color: #FFFFFF; }"
        ".hero-subtitle { font-size: 0.88rem; color: #CBD5E1; margin-top: 0.25rem; }"
        ".hero-badge { background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.22); padding: 0.4rem 0.85rem; border-radius: 999px; font-size: 0.82rem; font-weight: 600; color: #F8FAFC; }"
        ".kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1.2rem; }"
        "@media (max-width: 900px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }"
        ".kpi-card { background: #FFFFFF; border-radius: 14px; padding: 1.15rem 1.3rem; border: 1px solid #E2E8F0; box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04); transition: transform 0.15s ease, box-shadow 0.15s ease; }"
        ".kpi-card:hover { transform: translateY(-2px); box-shadow: 0 8px 18px rgba(15, 23, 42, 0.08); }"
        ".kpi-label { font-size: 0.82rem; font-weight: 600; color: #64748B; margin-bottom: 0.35rem; }"
        ".kpi-value { font-size: 1.65rem; font-weight: 800; color: #0F172A; line-height: 1.2; }"
        ".kpi-sub { font-size: 0.78rem; color: #94A3AF; margin-top: 0.3rem; }"
        ".kpi-accent-red { border-left: 4px solid #EF4444; }"
        ".kpi-accent-amber { border-left: 4px solid #F59E0B; }"
        ".kpi-accent-blue { border-left: 4px solid #2563EB; }"
        ".kpi-accent-emerald { border-left: 4px solid #10B981; }"
        ".alert-box { border-radius: 12px; padding: 1rem 1.25rem; margin-bottom: 0.9rem; border: 1px solid transparent; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03); font-size: 0.92rem; line-height: 1.6; }"
        ".alert-danger { background-color: #FEF2F2; border-color: #FECACA; border-left: 5px solid #DC2626; color: #7F1D1D; }"
        ".alert-warning { background-color: #FFFBEB; border-color: #FDE68A; border-left: 5px solid #D97706; color: #78350F; }"
        ".alert-info { background-color: #EFF6FF; border-color: #BFDBFE; border-left: 5px solid #2563EB; color: #1E3A8A; }"
        ".alert-title { font-weight: 700; font-size: 0.96rem; margin-bottom: 0.35rem; display: block; }"
        ".stTabs [data-baseweb='tab-list'] { gap: 0.45rem; background-color: #E2E8F0; padding: 0.35rem; border-radius: 12px; margin-bottom: 1rem; }"
        ".stTabs [data-baseweb='tab'] { height: 40px; border-radius: 9px; padding: 0 1.1rem; font-weight: 600; font-size: 0.9rem; color: #475569; background-color: transparent; border: none; }"
        ".stTabs [aria-selected='true'] { background-color: #FFFFFF !important; color: #1E3A8A !important; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08); }"
        "[data-testid='stForm'] { background-color: #FFFFFF; padding: 1.4rem 1.5rem; border-radius: 14px; border: 1px solid #E2E8F0; box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04); }"
        "[data-testid='stMetric'] { background-color: #FFFFFF; padding: 0.95rem 1.1rem; border-radius: 12px; border: 1px solid #E2E8F0; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03); }"
        ".stButton > button[kind='primary'], [data-testid='stFormSubmitButton'] > button { background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%); color: #FFFFFF; border: none; border-radius: 10px; font-weight: 600; padding: 0.5rem 1.2rem; box-shadow: 0 4px 10px rgba(37, 99, 235, 0.25); }"
        ".stButton > button[kind='primary']:hover, [data-testid='stFormSubmitButton'] > button:hover { background: linear-gradient(135deg, #1D4ED8 0%, #1E40AF 100%); }"
        ".login-card { background: #FFFFFF; padding: 2.2rem 2rem; border-radius: 18px; border: 1px solid #E2E8F0; box-shadow: 0 15px 35px -5px rgba(15, 23, 42, 0.1); text-align: center; margin-top: 3rem; margin-bottom: 1rem; }"
        "</style>"
    )
    st.markdown(css_text, unsafe_allow_html=True)

inject_custom_css()

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def korean_sort_key(text: str):
    s = str(text or "").strip()
    cleaned = re.sub(r"^\(주\)\s*|^주식회사\s*|\s*\(주\)$|\s*주식회사$", "", s).strip()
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
        "free_bw INTEGER DEFAULT 3000, "
        "free_color INTEGER DEFAULT 300, "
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
    alter_columns = {
        "free_bw": "INTEGER DEFAULT 3000",
        "free_color": "INTEGER DEFAULT 300",
        "bw_rate": "INTEGER DEFAULT 10",
        "color_rate": "INTEGER DEFAULT 100",
        "spare_k": "INTEGER DEFAULT 0",
        "spare_c": "INTEGER DEFAULT 0",
        "spare_m": "INTEGER DEFAULT 0",
        "spare_y": "INTEGER DEFAULT 0",
        "spare_waste": "INTEGER DEFAULT 0",
        "full_waste": "INTEGER DEFAULT 0",
        "memo": "TEXT DEFAULT ''"
    }
    for col_name, col_def in alter_columns.items():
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
            cur.execute("INSERT OR REPLACE INTO custom_holidays (hol_date, hol_name) VALUES (?, ?)", (hd, hn))

    conn.commit()
    conn.close()

init_db()

# --- 공휴일 및 영업일 계산 함수 ---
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

# --- 인증 처리 ---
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

# --- 사이드바: DB 백업 및 복원 ---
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

# --- 상단 히어로 배너 ---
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
            client_names = ["전체 거래처"] + unique_client_names
            selected_filter = st.selectbox("🔍 거래처 필터 (가나다순)", client_names)

        filtered_clients = clients_df if selected_filter == "전체 거래처" else clients_df[clients_df["client_name"] == selected_filter]

        urgent_alerts = []
        spare_alerts = []
        waste_alerts = []
        summary_rows = []
        dispatch_rows = []

        total_urgent_k = total_urgent_y = total_urgent_m = total_urgent_c = 0
        total_replenish_k = total_replenish_y = total_replenish_m = total_replenish_c = 0
        total_new_waste = 0
        total_collect_waste = 0

        urgent_device_cnt = 0
        spare_device_cnt = 0
        total_over_fee_sum = 0

        today = date.today()

        for _, c in filtered_clients.iterrows():
            cid = int(c["id"])
            cname = c["client_name"]
            dinfo = c["device_info"]
            free_bw = int(round(float(c["free_bw"] or 0)))
            free_color = int(round(float(c["free_color"] or 0)))
            bw_rate = int(round(float(c["bw_rate"] if pd.notna(c["bw_rate"]) else DEFAULT_BW_RATE)))
            color_rate = int(round(float(c["color_rate"] if pd.notna(c["color_rate"]) else DEFAULT_COLOR_RATE)))
            sp_k = int(c["spare_k"] or 0)
            sp_y = int(c["spare_y"] or 0)
            sp_m = int(c["spare_m"] or 0)
            sp_c = int(c["spare_c"] or 0)
            sp_w = int(c["spare_waste"] or 0)
            fl_w = int(c["full_waste"] or 0)

            c_ins = inspections_df[inspections_df["client_id"] == cid].sort_values(["inspect_date", "id"])

            if c_ins.empty:
                summary_rows.append({
                    "상태": "⏳ 점검대기",
                    "거래처명": cname,
                    "기기(모델/위치)": dinfo,
                    "기본제공(흑/칼)": f"{free_bw:,} / {free_color:,}",
                    "초과단가(흑/칼)": f"{bw_rate:,}원 / {color_rate:,}원",
                    "최근점검일": "-",
                    "흑백사용(매)": 0,
                    "칼라사용(매)": 0,
                    "초과금액(원)": 0,
                    "K(검정)": "-",
                    "Y(노랑)": "-",
                    "M(빨강)": "-",
                    "C(파랑)": "-",
                    "비치여분": f"K{sp_k}/Y{sp_y}/M{sp_m}/C{sp_c} · 폐{sp_w}",
                    "만충회수": f"회수 {fl_w}개" if fl_w > 0 else "-",
                    "예상방문일": "초기점검필요"
                })
                if fl_w > 0:
                    waste_alerts.append(f"• <b>{cname} [{dinfo}]</b>: 만충 폐토너통 <code>{fl_w}개</code> 회수 대기 (여분 폐토너통 <code>{sp_w}개</code> 비치)")
                    need_w = 1 if sp_w == 0 else 0
                    total_collect_waste += fl_w
                    total_new_waste += need_w
                    items_txt = [f"만충 폐통 회수 {fl_w}개"]
                    if need_w > 0:
                        items_txt.append(f"새 폐통 지참 {need_w}개")
                    dispatch_rows.append({"거래처명": cname, "기기(모델/위치)": dinfo, "지참·회수 품목": ", ".join(items_txt)})
                continue

            latest = c_ins.iloc[-1]
            latest_date = datetime.strptime(latest["inspect_date"], "%Y-%m-%d").date()

            if len(c_ins) >= 2:
                prev = c_ins.iloc[-2]
                prev_date = datetime.strptime(prev["inspect_date"], "%Y-%m-%d").date()
                biz_days = count_business_days(prev_date, latest_date)

                used_bw = max(int(latest["bw_count"]) - int(prev["bw_count"]), 0)
                used_color = max(int(latest["color_count"]) - int(prev["color_count"]), 0)

                drop_k = max(int(prev["toner_k"]) - int(latest["toner_k"]), 0)
                drop_y = max(int(prev["toner_y"]) - int(latest["toner_y"]), 0)
                drop_m = max(int(prev["toner_m"]) - int(latest["toner_m"]), 0)
                drop_c = max(int(prev["toner_c"]) - int(latest["toner_c"]), 0)
            else:
                biz_days = 20
                used_bw = 0
                used_color = 0
                drop_k = drop_y = drop_m = drop_c = 0

            over_bw = max(used_bw - free_bw, 0)
            over_color = max(used_color - free_color, 0)
            over_fee = int((over_bw * bw_rate) + (over_color * color_rate))
            total_over_fee_sum += over_fee

            toners = {
                "K": (int(latest["toner_k"]), drop_k, sp_k, "K(검정)"),
                "Y": (int(latest["toner_y"]), drop_y, sp_y, "Y(노랑)"),
                "M": (int(latest["toner_m"]), drop_m, sp_m, "M(빨강)"),
                "C": (int(latest["toner_c"]), drop_c, sp_c, "C(파랑)"),
            }

            toner_cells = {}
            urgent_list = []
            spare_list = []
            earliest_visit = None
            item_actions = []

            for code, (curr_pct, drop_pct, sp_cnt, label) in toners.items():
                if curr_pct <= 10:
                    if sp_cnt > 0:
                        toner_cells[code] = f"{curr_pct}% [여분{sp_cnt}]"
                        spare_list.append(f"{label} {curr_pct}%(여분 {sp_cnt}개)")
                        item_actions.append(f"{code} 보충 1개")
                        if code == "K":
                            total_replenish_k += 1
                        elif code == "Y":
                            total_replenish_y += 1
                        elif code == "M":
                            total_replenish_m += 1
                        elif code == "C":
                            total_replenish_c += 1
                    else:
                        toner_cells[code] = f"{curr_pct}% [교체]"
                        urgent_list.append(f"{label} {curr_pct}%(여분 없음)")
                        earliest_visit = today
                        item_actions.append(f"{code} 긴급 1개")
                        if code == "K":
                            total_urgent_k += 1
                        elif code == "Y":
                            total_urgent_y += 1
                        elif code == "M":
                            total_urgent_m += 1
                        elif code == "C":
                            total_urgent_c += 1
                else:
                    if drop_pct > 0:
                        daily_rate = drop_pct / biz_days
                        rem_days = int((curr_pct - 10) / daily_rate)
                        pred_date = add_business_days(latest_date, rem_days)
                        toner_cells[code] = f"{curr_pct}% ({rem_days}일)"
                        if rem_days <= 5 and sp_cnt == 0:
                            urgent_list.append(f"{label} {curr_pct}%(약 {rem_days}일 후 10% 도달)")
                            if earliest_visit is None or pred_date < earliest_visit:
                                earliest_visit = pred_date
                    else:
                        toner_cells[code] = f"{curr_pct}%"

            if fl_w > 0:
                waste_alerts.append(f"• <b>{cname} [{dinfo}]</b>: 만충 폐토너통 <code>{fl_w}개</code> 회수 대기 (여분 폐토너통 <code>{sp_w}개</code> 비치)")
                total_collect_waste += fl_w
                item_actions.insert(0, f"만충 폐통 회수 {fl_w}개")
                if sp_w == 0:
                    total_new_waste += 1
                    item_actions.insert(1, "새 폐통 지참 1개")

            if urgent_list:
                status_badge = "🚨 10%도달"
                urgent_device_cnt += 1
                visit_str = format_korean_date(earliest_visit or today)
                if fl_w > 0:
                    visit_str += "·폐통회수"
                urgent_alerts.append(f"• <b>{cname} [{dinfo}]</b> (예상방문: <code>{visit_str}</code>) → {', '.join(urgent_list)}")
            elif spare_list:
                status_badge = "📦 여분보유"
                spare_device_cnt += 1
                visit_str = "다음정기방문·폐통회수" if fl_w > 0 else "다음정기방문"
                spare_alerts.append(f"• <b>{cname} [{dinfo}]</b> → {', '.join(spare_list)} (고객 교체 안내 / 다음 방문 보충)")
            else:
                status_badge = "✅ 정상"
                visit_str = "폐통회수필요" if fl_w > 0 else "-"

            if item_actions:
                dispatch_rows.append({
                    "거래처명": cname,
                    "기기(모델/위치)": dinfo,
                    "지참·회수 품목": ", ".join(item_actions)
                })

            summary_rows.append({
                "상태": status_badge,
                "거래처명": cname,
                "기기(모델/위치)": dinfo,
                "기본제공(흑/칼)": f"{free_bw:,} / {free_color:,}",
                "초과단가(흑/칼)": f"{bw_rate:,}원 / {color_rate:,}원",
                "최근점검일": latest["inspect_date"],
                "흑백사용(매)": int(used_bw),
                "칼라사용(매)": int(used_color),
                "초과금액(원)": int(over_fee),
                "K(검정)": toner_cells["K"],
                "Y(노랑)": toner_cells["Y"],
                "M(빨강)": toner_cells["M"],
                "C(파랑)": toner_cells["C"],
                "비치여분": f"K{sp_k}/Y{sp_y}/M{sp_m}/C{sp_c} · 폐{sp_w}",
                "만충회수": f"회수 {fl_w}개" if fl_w > 0 else "-",
                "예상방문일": visit_str
            })

        st.markdown(
            f'<div class="kpi-grid">'
            f'<div class="kpi-card kpi-accent-blue">'
            f'<div class="kpi-label">조회 대상 기기</div>'
            f'<div class="kpi-value">{len(filtered_clients)}대</div>'
            f'<div class="kpi-sub">초과 청구 합계: {total_over_fee_sum:,}원</div>'
            f'</div>'
            f'<div class="kpi-card kpi-accent-red">'
            f'<div class="kpi-label">🚨 긴급 방문 (10% 도달·임박)</div>'
            f'<div class="kpi-value" style="color:#DC2626;">{urgent_device_cnt}대</div>'
            f'<div class="kpi-sub">현장 비치 여분 없음</div>'
            f'</div>'
            f'<div class="kpi-card kpi-accent-amber">'
            f'<div class="kpi-label">📦 여분 보유 (보충 대상)</div>'
            f'<div class="kpi-value" style="color:#D97706;">{spare_device_cnt}대</div>'
            f'<div class="kpi-sub">고객 교체 후 다음 방문 보충</div>'
            f'</div>'
            f'<div class="kpi-card kpi-accent-emerald">'
            f'<div class="kpi-label">♻️ 만충 폐토너통 회수 대기</div>'
            f'<div class="kpi-value" style="color:#059669;">{total_collect_waste}개</div>'
            f'<div class="kpi-sub">새 폐토너통 지참 필요: {total_new_waste}개</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        if urgent_alerts:
            st.markdown(
                f'<div class="alert-box alert-danger"><span class="alert-title">🔔 여분 없는 토너 잔량 10% 도달 및 임박 기기 알림</span>{"<br>".join(urgent_alerts)}</div>',
                unsafe_allow_html=True
            )
        if spare_alerts:
            st.markdown(
                f'<div class="alert-box alert-warning"><span class="alert-title">📦 여분 보유 기기 (고객 교체 안내 / 다음 방문 시 여분 보충)</span>{"<br>".join(spare_alerts)}</div>',
                unsafe_allow_html=True
            )
        if waste_alerts:
            st.markdown(
                f'<div class="alert-box alert-info"><span class="alert-title">♻️ 만충 폐토너통 회수 대기 목록</span>{"<br>".join(waste_alerts)}</div>',
                unsafe_allow_html=True
            )

        st.markdown("#### 📋 거래처 · 기기별 예측 및 초과 정산 현황 (가나다순)")
        summary_df = pd.DataFrame(summary_rows)
        st.dataframe(
            summary_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "흑백사용(매)": st.column_config.NumberColumn(format="%d"),
                "칼라사용(매)": st.column_config.NumberColumn(format="%d"),
                "초과금액(원)": st.column_config.NumberColumn(format="%d"),
            }
        )

        st.markdown("---")
        st.markdown("#### 🚚 차량 적재 · 회수 요약 (K · Y · M · C)")
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("K(검정) 지참", f"{total_urgent_k + total_replenish_k}개", f"긴급 {total_urgent_k} / 보충 {total_replenish_k}")
        m2.metric("Y(노랑) 지참", f"{total_urgent_y + total_replenish_y}개", f"긴급 {total_urgent_y} / 보충 {total_replenish_y}")
        m3.metric("M(빨강) 지참", f"{total_urgent_m + total_replenish_m}개", f"긴급 {total_urgent_m} / 보충 {total_replenish_m}")
        m4.metric("C(파랑) 지참", f"{total_urgent_c + total_replenish_c}개", f"긴급 {total_urgent_c} / 보충 {total_replenish_c}")
        m5.metric("새 폐통 지참", f"{total_new_waste}개")
        m6.metric("만충 폐통 회수", f"{total_collect_waste}개")

        if dispatch_rows:
            st.dataframe(pd.DataFrame(dispatch_rows), use_container_width=True, hide_index=True)
        else:
            st.caption("현재 즉시 지참하거나 회수할 토너·폐토너통 품목이 없습니다.")

# =========================================================
# TAB 2: 현장 점검 입력
# =========================================================
with tab2:
    if clients_df.empty:
        st.info("등록된 거래처가 없습니다. 먼저 [🏢 거래처·기기 등록] 탭에서 등록해 주세요.")
    else:
        st.markdown("#### 📝 정기·방문 점검 수치 입력")
        client_options = {
            f"{row['client_name']} - {row['device_info']} (기본 {int(row['free_bw'] or 0):,}/{int(row['free_color'] or 0):,}매 · 단가 {int(row['bw_rate'] if pd.notna(row['bw_rate']) else DEFAULT_BW_RATE)}/{int(row['color_rate'] if pd.notna(row['color_rate']) else DEFAULT_COLOR_RATE)}원)": int(row["id"])
            for _, row in clients_df.iterrows()
        }
        selected_label = st.selectbox("점검할 거래처 · 기기 선택 (가나다순)", list(client_options.keys()))
        target_cid = client_options[selected_label]

        prev_records = inspections_df[inspections_df["client_id"] == target_cid].sort_values(["inspect_date", "id"])
        if not prev_records.empty:
            last_rec = prev_records.iloc[-1]
            st.info(
                f"**직전 점검 ({last_rec['inspect_date']})** — 흑백: `{int(last_rec['bw_count']):,}매` / 칼라: `{int(last_rec['color_count']):,}매` | "
                f"잔량 `K:{int(last_rec['toner_k'])}% · Y:{int(last_rec['toner_y'])}% · M:{int(last_rec['toner_m'])}% · C:{int(last_rec['toner_c'])}%`"
            )
            default_bw = int(last_rec["bw_count"])
            default_color = int(last_rec["color_count"])
        else:
            default_bw = 0
            default_color = 0

        with st.form("inspection_form"):
            col_d, col_bw, col_col = st.columns(3)
            ins_date = col_d.date_input("점검일", value=date.today())
            bw_cnt = col_bw.number_input("현재 흑백 누적 카운터(매)", min_value=0, value=default_bw, step=10, format="%d")
            col_cnt = col_col.number_input("현재 칼라 누적 카운터(매)", min_value=0, value=default_color, step=10, format="%d")

            st.markdown("**토너 잔량 (%) — K · Y · M · C 순서**")
            tk, ty, tm, tc = st.columns(4)
            val_k = tk.number_input("⬛ K(검정) %", min_value=0, max_value=100, value=100, step=5, format="%d")
            val_y = ty.number_input("🟨 Y(노랑) %", min_value=0, max_value=100, value=100, step=5, format="%d")
            val_m = tm.number_input("🟥 M(빨강) %", min_value=0, max_value=100, value=100, step=5, format="%d")
            val_c = tc.number_input("🟦 C(파랑) %", min_value=0, max_value=100, value=100, step=5, format="%d")

            note = st.text_input("점검 메모 (토너 교체, 드럼·정착기 상태 등)")
            submitted = st.form_submit_button("점검 기록 저장", type="primary")

            if submitted:
                conn = get_conn()
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO inspections (client_id, inspect_date, bw_count, color_count, toner_k, toner_c, toner_m, toner_y, note) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (target_cid, ins_date.strftime("%Y-%m-%d"), int(bw_cnt), int(col_cnt), int(val_k), int(val_c), int(val_m), int(val_y), note)
                )
                conn.commit()
                conn.close()
                st.success("점검 기록이 저장되었습니다.")
                st.rerun()

        if not prev_records.empty:
            st.markdown("---")
            st.markdown("#### 📋 해당 기기 최근 점검 이력")
            hist_view = prev_records.sort_values(["inspect_date", "id"], ascending=False)[
                ["id", "inspect_date", "bw_count", "color_count", "toner_k", "toner_y", "toner_m", "toner_c", "note"]
            ].rename(columns={
                "id": "번호",
                "inspect_date": "점검일",
                "bw_count": "흑백카운터",
                "color_count": "칼라카운터",
                "toner_k": "K(%)",
                "toner_y": "Y(%)",
                "toner_m": "M(%)",
                "toner_c": "C(%)",
                "note": "메모"
            })
            st.dataframe(hist_view, use_container_width=True, hide_index=True)

            del_col1, del_col2 = st.columns([1.2, 3])
            del_ins_id = del_col1.number_input("삭제할 점검 번호", min_value=0, value=0, step=1, format="%d")
            with del_col2:
                st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
                if st.button("선택 점검 기록 삭제"):
                    if del_ins_id > 0:
                        conn = get_conn()
                        cur = conn.cursor()
                        cur.execute("DELETE FROM inspections WHERE id = ? AND client_id = ?", (int(del_ins_id), target_cid))
                        conn.commit()
                        conn.close()
                        st.warning("점검 기록이 삭제되었습니다.")
                        st.rerun()

# =========================================================
# TAB 3: 사용량 · 토너 추이 그래프
# =========================================================
with tab3:
    if clients_df.empty:
        st.info("등록된 거래처가 없습니다.")
    else:
        st.markdown("#### 📈 기기별 사용량 및 토너 잔량 추이")
        g_options = {f"{row['client_name']} - {row['device_info']}": int(row["id"]) for _, row in clients_df.iterrows()}
        g_label = st.selectbox("그래프 조회 기기 선택 (가나다순)", list(g_options.keys()), key="graph_sel")
        g_cid = g_options[g_label]
        g_df = inspections_df[inspections_df["client_id"] == g_cid].sort_values(["inspect_date", "id"])

        if len(g_df) < 2:
            st.info("추이 그래프를 표시하려면 최소 2회 이상의 점검 이력이 필요합니다.")
        else:
            chart_df = g_df.copy()
            chart_df["흑백_구간사용"] = chart_df["bw_count"].diff().fillna(0).clip(lower=0)
            chart_df["칼라_구간사용"] = chart_df["color_count"].diff().fillna(0).clip(lower=0)

            ch1, ch2 = st.columns(2)
            with ch1:
                st.markdown("**1. 점검일별 토너 잔량 변화 (%) — K · Y · M · C**")
                toner_chart = chart_df.set_index("inspect_date")[["toner_k", "toner_y", "toner_m", "toner_c"]].rename(
                    columns={"toner_k": "K(검정)", "toner_y": "Y(노랑)", "toner_m": "M(빨강)", "toner_c": "C(파랑)"}
                )
                st.line_chart(toner_chart, color=["#1E293B", "#EAB308", "#EC4899", "#06B6D4"])

            with ch2:
                st.markdown("**2. 점검 구간별 출력 매수 추이 (매)**")
                usage_chart = chart_df.iloc[1:].set_index("inspect_date")[["흑백_구간사용", "칼라_구간사용"]]
                st.bar_chart(usage_chart, color=["#334155", "#2563EB"])

# =========================================================
# TAB 4: 거래처 · 기기 등록 및 수정/삭제
# =========================================================
with tab4:
    st.markdown("#### ➕ 신규 거래처 · 복사기 등록")
    with st.form("add_client_form"):
        c1, c2 = st.columns(2)
        new_cname = c1.text_input("거래처명 (예: (주)한국상사)")
        new_dinfo = c2.text_input("기기 모델 / 설치 위치 (예: 신도리코 D450 / 1층 사무실)")

        st.markdown("**계약 기본 제공매수 및 초과 장당 단가 (정수 원 단위)**")
        f1, f2, f3, f4 = st.columns(4)
        new_free_bw = f1.number_input("흑백 기본 제공매수(매)", min_value=0, value=3000, step=500, format="%d")
        new_free_color = f2.number_input("칼라 기본 제공매수(매)", min_value=0, value=300, step=100, format="%d")
        new_bw_rate = f3.number_input("흑백 초과 장당 단가(원)", min_value=0, value=DEFAULT_BW_RATE, step=1, format="%d")
        new_color_rate = f4.number_input("칼라 초과 장당 단가(원)", min_value=0, value=DEFAULT_COLOR_RATE, step=10, format="%d")

        st.markdown("**현장 비치 여분 토너 (K · Y · M · C) · 폐토너통 수량**")
        s1, s2, s3, s4, s5, s6 = st.columns(6)
        new_sk = s1.number_input("⬛ 여분 K", min_value=0, value=0, step=1, format="%d")
        new_sy = s2.number_input("🟨 여분 Y", min_value=0, value=0, step=1, format="%d")
        new_sm = s3.number_input("🟥 여분 M", min_value=0, value=0, step=1, format="%d")
        new_sc = s4.number_input("🟦 여분 C", min_value=0, value=0, step=1, format="%d")
        new_sw = s5.number_input("📦 여분 폐통", min_value=0, value=0, step=1, format="%d")
        new_fw = s6.number_input("♻️ 만충 폐통(회수)", min_value=0, value=0, step=1, format="%d")

        new_memo = st.text_input("계약 조건 · 담당자 연락처 메모")
        add_btn = st.form_submit_button("거래처 · 기기 등록", type="primary")

        if add_btn:
            if not new_cname.strip() or not new_dinfo.strip():
                st.error("거래처명과 기기 모델/위치를 모두 입력해 주세요.")
            else:
                conn = get_conn()
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO clients ("
                    "client_name, device_info, free_bw, free_color, bw_rate, color_rate, "
                    "spare_k, spare_c, spare_m, spare_y, spare_waste, full_waste, memo, created_at"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        new_cname.strip(),
                        new_dinfo.strip(),
                        int(new_free_bw),
                        int(new_free_color),
                        int(new_bw_rate),
                        int(new_color_rate),
                        int(new_sk),
                        int(new_sc),
                        int(new_sm),
                        int(new_sy),
                        int(new_sw),
                        int(new_fw),
                        new_memo.strip(),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    )
                )
                conn.commit()
                conn.close()
                st.success(f"'{new_cname} - {new_dinfo}' 등록이 완료되었습니다.")
                st.rerun()

    if not clients_df.empty:
        st.markdown("---")
        st.markdown("#### ✏️ 기존 거래처 기본 제공매수 · 초과 단가 · 여분 · 폐토너통 수정 / 해지 삭제")
        edit_options = {f"{row['client_name']} - {row['device_info']}": int(row["id"]) for _, row in clients_df.iterrows()}
        edit_label = st.selectbox("수정 또는 삭제할 기기 선택 (가나다순)", list(edit_options.keys()), key="edit_sel")
        edit_cid = edit_options[edit_label]
        erow = clients_df[clients_df["id"] == edit_cid].iloc[0]

        with st.form("edit_client_form"):
            ec1, ec2 = st.columns(2)
            ed_cname = ec1.text_input("거래처명", value=erow["client_name"])
            ed_dinfo = ec2.text_input("기기 모델 / 설치 위치", value=erow["device_info"])

            ef1, ef2, ef3, ef4 = st.columns(4)
            ed_free_bw = ef1.number_input("흑백 기본 제공매수(매)", min_value=0, value=int(round(float(erow["free_bw"] or 0))), step=500, format="%d")
            ed_free_color = ef2.number_input("칼라 기본 제공매수(매)", min_value=0, value=int(round(float(erow["free_color"] or 0))), step=100, format="%d")
            ed_bw_rate = ef3.number_input(
                "흑백 초과 장당 단가(원)",
                min_value=0,
                value=int(round(float(erow["bw_rate"] if pd.notna(erow["bw_rate"]) else DEFAULT_BW_RATE))),
                step=1,
                format="%d"
            )
            ed_color_rate = ef4.number_input(
                "칼라 초과 장당 단가(원)",
                min_value=0,
                value=int(round(float(erow["color_rate"] if pd.notna(erow["color_rate"]) else DEFAULT_COLOR_RATE))),
                step=10,
                format="%d"
            )

            es1, es2, es3, es4, es5, es6 = st.columns(6)
            ed_sk = es1.number_input("⬛ 여분 K", min_value=0, value=int(erow["spare_k"] or 0), step=1, format="%d")
            ed_sy = es2.number_input("🟨 여분 Y", min_value=0, value=int(erow["spare_y"] or 0), step=1, format="%d")
            ed_sm = es3.number_input("🟥 여분 M", min_value=0, value=int(erow["spare_m"] or 0), step=1, format="%d")
            ed_sc = es4.number_input("🟦 여분 C", min_value=0, value=int(erow["spare_c"] or 0), step=1, format="%d")
            ed_sw = es5.number_input("📦 여분 폐통", min_value=0, value=int(erow["spare_waste"] or 0), step=1, format="%d")
            ed_fw = es6.number_input("♻️ 만충 폐통(회수)", min_value=0, value=int(erow["full_waste"] or 0), step=1, format="%d")

            ed_memo = st.text_input("메모", value=erow["memo"] or "")
            save_edit = st.form_submit_button("변경 내용 저장", type="primary")

            if save_edit:
                conn = get_conn()
                cur = conn.cursor()
                cur.execute(
                    "UPDATE clients SET "
                    "client_name = ?, device_info = ?, free_bw = ?, free_color = ?, "
                    "bw_rate = ?, color_rate = ?, "
                    "spare_k = ?, spare_c = ?, spare_m = ?, spare_y = ?, "
                    "spare_waste = ?, full_waste = ?, memo = ? "
                    "WHERE id = ?",
                    (
                        ed_cname.strip(),
                        ed_dinfo.strip(),
                        int(ed_free_bw),
                        int(ed_free_color),
                        int(ed_bw_rate),
                        int(ed_color_rate),
                        int(ed_sk),
                        int(ed_sc),
                        int(ed_sm),
                        int(ed_sy),
                        int(ed_sw),
                        int(ed_fw),
                        ed_memo.strip(),
                        edit_cid
                    )
                )
                conn.commit()
                conn.close()
                st.success("거래처, 기본 제공매수 및 초과 단가 정보가 수정되었습니다.")
                st.rerun()

        with st.expander("🗑️ 임대 해지 기기 삭제"):
            st.warning("삭제하면 해당 기기의 과거 점검 기록도 함께 삭제됩니다.")
            if st.button("이 기기 영구 삭제", type="secondary"):
                conn = get_conn()
                cur = conn.cursor()
                cur.execute("DELETE FROM inspections WHERE client_id = ?", (edit_cid,))
                cur.execute("DELETE FROM clients WHERE id = ?", (edit_cid,))
                conn.commit()
                conn.close()
                st.error("기기가 삭제되었습니다.")
                st.rerun()

# =========================================================
# TAB 5: 공휴일 · 휴무 관리
# =========================================================
with tab5:
    st.markdown("#### 📅 영업일 계산 제외 공휴일 · 지정 휴무일")
    sel_year = st.number_input("조회 연도", min_value=2024, max_value=2035, value=date.today().year, step=1, format="%d")

    with st.form("add_hol_form"):
        hc1, hc2 = st.columns(2)
        new_hdate = hc1.date_input("추가할 휴무일(창립기념일·대체휴무 등)", value=date.today())
        new_hname = hc2.text_input("휴무일명 (예: 회사 창립기념일)")
        if st.form_submit_button("지정 휴무일 추가", type="primary"):
            conn = get_conn()
            cur = conn.cursor()
            cur.execute(
                "INSERT OR REPLACE INTO custom_holidays (hol_date, hol_name) VALUES (?, ?)",
                (new_hdate.strftime("%Y-%m-%d"), new_hname.strip() or "지정 휴무일")
            )
            conn.commit()
            conn.close()
            st.success("지정 휴무일이 반영되었습니다.")
            st.rerun()

    hol_map = get_korean_holidays(int(sel_year))
    hol_list = [{"날짜": format_korean_date(d), "휴무일명": name} for d, name in sorted(hol_map.items())]
    st.dataframe(pd.DataFrame(hol_list), use_container_width=True, hide_index=True)