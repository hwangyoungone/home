import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import os

# 대한민국 법정공휴일(설/추석 명절 + 모든 대체공휴일) 로드
try:
    import holidays
    KR_HOLIDAYS = holidays.KR()
    HAS_HOLIDAYS_LIB = True
except ImportError:
    KR_HOLIDAYS = None
    HAS_HOLIDAYS_LIB = False

# 백업용 2025~2030년 설·추석·부처님오신날 및 대체공휴일 목록
BUILTIN_LUNAR_AND_SUB_HOLIDAYS = {
    "2025-01-27", "2025-01-28", "2025-01-29", "2025-01-30",
    "2025-03-03", "2025-05-05", "2025-05-06",
    "2025-10-05", "2025-10-06", "2025-10-07", "2025-10-08",
    "2026-02-16", "2026-02-17", "2026-02-18",
    "2026-03-02", "2026-05-24", "2026-05-25",
    "2026-08-17", "2026-09-24", "2026-09-25", "2026-09-26",
    "2026-10-05",
    "2027-02-06", "2027-02-07", "2027-02-08", "2027-02-09",
    "2027-05-13", "2027-08-16",
    "2027-09-14", "2027-09-15", "2027-09-16",
    "2027-10-04", "2027-10-11",
    "2028-01-26", "2028-01-27", "2028-01-28",
    "2028-05-02",
    "2028-10-02", "2028-10-03", "2028-10-04", "2028-10-05",
    "2029-02-12", "2029-02-13", "2029-02-14",
    "2029-05-07", "2029-05-20", "2029-05-21",
    "2029-09-21", "2029-09-22", "2029-09-23", "2029-09-24",
    "2030-02-02", "2030-02-03", "2030-02-04", "2030-02-05",
    "2030-05-09",
    "2030-09-11", "2030-09-12", "2030-09-13",
}

# ★ 접속 비밀번호 설정 (원하는 숫자로 변경 가능)
APP_PASSWORD = "1234"
DB_PATH = "copier_rental.db"

# ---------------- 페이지 기본 설정 ----------------
st.set_page_config(
    page_title="복사기 임대 토너·정산 관리",
    page_icon="🖨️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ---------------- 비밀번호 잠금 확인 ----------------
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not st.session_state.authenticated:
        st.title("🔒 복사기 임대 관리 시스템 로그인")
        pwd = st.text_input("접속 비밀번호를 입력하세요", type="password")
        if st.button("로그인", type="primary"):
            if pwd == APP_PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("비밀번호가 올바르지 않습니다.")
        st.stop()

check_password()

# ---------------- DB 연결 및 자동 마이그레이션 ----------------
def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='clients'")
    table_exists = cur.fetchone() is not None

    if table_exists:
        cur.execute("PRAGMA table_info(clients)")
        cols = [row[1] for row in cur.fetchall()]
        if "device_label" not in cols:
            cur.execute("ALTER TABLE clients RENAME TO clients_old")
            cur.execute("""
                CREATE TABLE clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    device_label TEXT NOT NULL DEFAULT '기본기기',
                    base_bw INTEGER DEFAULT 0,
                    base_color INTEGER DEFAULT 0,
                    rate_bw REAL DEFAULT 10,
                    rate_color REAL DEFAULT 100,
                    safety_margin INTEGER DEFAULT 10,
                    UNIQUE(name, device_label)
                )
            """)
            cur.execute("""
                INSERT INTO clients (id, name, device_label, base_bw, base_color, rate_bw, rate_color, safety_margin)
                SELECT id, name, '기본기기', base_bw, base_color, rate_bw, rate_color, safety_margin FROM clients_old
            """)
            cur.execute("DROP TABLE clients_old")
    else:
        cur.execute("""
            CREATE TABLE clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                device_label TEXT NOT NULL DEFAULT '기본기기',
                base_bw INTEGER DEFAULT 0,
                base_color INTEGER DEFAULT 0,
                rate_bw REAL DEFAULT 10,
                rate_color REAL DEFAULT 100,
                safety_margin INTEGER DEFAULT 10,
                UNIQUE(name, device_label)
            )
        """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS check_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER,
            check_date TEXT,
            cnt_bw INTEGER,
            cnt_color INTEGER,
            toner_k INTEGER,
            toner_c INTEGER,
            toner_m INTEGER,
            toner_y INTEGER,
            FOREIGN KEY(client_id) REFERENCES clients(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS custom_holidays (
            h_date TEXT PRIMARY KEY,
            description TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ---------------- 영업일(주5일 + 명절/대체공휴일 제외) 로직 ----------------
def get_custom_holidays_map():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT h_date, description FROM custom_holidays")
    res = dict(cur.fetchall())
    conn.close()
    return res

def get_holiday_reason(dt, custom_map):
    if dt.weekday() == 5:
        return "토요일"
    if dt.weekday() == 6:
        return "일요일"

    date_str = dt.strftime("%Y-%m-%d")
    if date_str in custom_map:
        return custom_map[date_str]

    if HAS_HOLIDAYS_LIB and dt.date() in KR_HOLIDAYS:
        return KR_HOLIDAYS.get(dt.date())

    fixed_solar = {
        (1, 1): "신정", (3, 1): "삼일절", (5, 5): "어린이날", (6, 6): "현충일",
        (8, 15): "광복절", (10, 3): "개천절", (10, 9): "한글날", (12, 25): "성탄절",
    }
    if (dt.month, dt.day) in fixed_solar:
        return fixed_solar[(dt.month, dt.day)]

    if date_str in BUILTIN_LUNAR_AND_SUB_HOLIDAYS:
        return "명절 연휴 또는 대체공휴일"

    return None

def is_business_day(dt, custom_map):
    return get_holiday_reason(dt, custom_map) is None

def count_business_days(start_dt, end_dt, custom_map):
    if end_dt <= start_dt:
        return 1
    biz_days = 0
    curr = start_dt
    while curr < end_dt:
        curr += timedelta(days=1)
        if is_business_day(curr, custom_map):
            biz_days += 1
    return max(1, biz_days)

def add_business_days(start_dt, biz_days_to_add, custom_map):
    curr = start_dt
    if biz_days_to_add <= 0:
        while not is_business_day(curr, custom_map):
            curr += timedelta(days=1)
        return curr

    added = 0
    while added < biz_days_to_add:
        curr += timedelta(days=1)
        if is_business_day(curr, custom_map):
            added += 1
    return curr

# ---------------- 사이드바 DB 백업/복원 ----------------
with st.sidebar:
    st.header("⚙️ 데이터 백업 및 복원")
    st.caption("주기적으로 백업 파일을 폰/PC에 저장해 두시면 안전합니다.")
    if os.path.exists(DB_PATH):
        with open(DB_PATH, "rb") as f:
            st.download_button(
                label="📥 DB 백업 다운로드",
                data=f,
                file_name=f"copier_backup_{datetime.now().strftime('%Y%m%d')}.db",
                mime="application/octet-stream",
                use_container_width=True
            )
    uploaded_db = st.file_uploader("📤 백업 DB 복원 (.db)", type=["db"])
    if uploaded_db is not None:
        with open(DB_PATH, "wb") as f:
            f.write(uploaded_db.getbuffer())
        init_db()
        st.success("복원 완료!")
        st.rerun()

# ---------------- 메인 헤더 ----------------
st.title("🖨️ 복사기 임대 토너 예측 · 청구 정산")
st.caption("주 5일(월~금) + 설·추석 명절 및 모든 대체공휴일 제외 | 잔량 10% 도달 알림 | 초과단가 흑백 10원 / 칼라 100원")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 예측·정산 현황",
    "📝 현장 점검 입력",
    "📈 사용량·토너 추이 그래프",
    "🏢 거래처·기기 등록",
    "📅 공휴일·휴무 관리"
])

# ==============================================================================
# 탭 1: 종합 예측 및 정산 현황
# ==============================================================================
with tab1:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, name, device_label, base_bw, base_color, rate_bw, rate_color, safety_margin 
        FROM clients ORDER BY name, device_label
    """)
    clients = cur.fetchall()
    custom_map = get_custom_holidays_map()

    dashboard_rows = []
    urgent_alerts = []

    for c in clients:
        cid, name, dev_label, base_bw, base_col, rate_bw, rate_col, margin = c
        display_title = f"{name} [{dev_label}]"

        cur.execute("""
            SELECT check_date, cnt_bw, cnt_color, toner_k, toner_c, toner_m, toner_y 
            FROM check_logs WHERE client_id = ? ORDER BY check_date DESC, id DESC LIMIT 2
        """, (cid,))
        logs = cur.fetchall()

        if not logs:
            dashboard_rows.append({
                "상태": "점검필요", "거래처명": name, "기기(모델/위치)": dev_label, "최근점검일": "-",
                "흑백사용(매)": 0, "칼라사용(매)": 0, "초과금액(원)": 0,
                "K(검정)": "-", "C(파랑)": "-", "M(빨강)": "-", "Y(노랑)": "-",
                "예상방문일": "-"
            })
            continue

        curr = logs[0]
        curr_date = datetime.strptime(curr[0], "%Y-%m-%d")

        if len(logs) == 1:
            colors = [("K(검정)", curr[3]), ("C(파랑)", curr[4]), ("M(빨강)", curr[5]), ("Y(노랑)", curr[6])]
            low_colors = [f"{cname}({val}%)" for cname, val in colors if val <= margin]
            if low_colors:
                status = "🚨 10%이하"
                urgent_alerts.append(f"**{display_title}**: {', '.join(low_colors)} 잔량 {margin}% 이하 도달!")
            else:
                status = "1회차기준"

            dashboard_rows.append({
                "상태": status, "거래처명": name, "기기(모델/위치)": dev_label, "최근점검일": curr[0],
                "흑백사용(매)": f"누적 {curr[1]:,}", "칼라사용(매)": f"누적 {curr[2]:,}", "초과금액(원)": 0,
                "K(검정)": f"{curr[3]}%", "C(파랑)": f"{curr[4]}%", "M(빨강)": f"{curr[5]}%", "Y(노랑)": f"{curr[6]}%",
                "예상방문일": "추이대기"
            })
            continue

        prev = logs[1]
        prev_date = datetime.strptime(prev[0], "%Y-%m-%d")
        biz_days_diff = count_business_days(prev_date, curr_date, custom_map)

        bw_used = max(0, curr[1] - prev[1])
        col_used = max(0, curr[2] - prev[2])
        extra_bw = max(0, bw_used - base_bw) * rate_bw
        extra_col = max(0, col_used - base_col) * rate_col
        total_extra = int(extra_bw + extra_col)

        rem_biz_days = []
        toner_strs = []
        color_names = ["K(검정)", "C(파랑)", "M(빨강)", "Y(노랑)"]
        low_details = []

        for i, idx in enumerate(range(3, 7)):
            prev_t = prev[idx]
            curr_t = curr[idx]
            cname = color_names[i]

            if curr_t <= margin:
                rem_biz_days.append(0)
                toner_strs.append(f"{curr_t}% [교체]")
                low_details.append(f"{cname} {curr_t}%")
            elif prev_t > curr_t:
                daily_burn = (prev_t - curr_t) / biz_days_diff
                est_biz_days = int((curr_t - margin) / daily_burn)
                rem_biz_days.append(est_biz_days)
                toner_strs.append(f"{curr_t}% ({est_biz_days}일)")
                if est_biz_days <= 3:
                    low_details.append(f"{cname} {curr_t}%(약 {est_biz_days}영업일 후 10%)")
            else:
                rem_biz_days.append(999)
                toner_strs.append(f"{curr_t}% (교체됨)")

        min_biz_days = min(rem_biz_days)
        if min_biz_days == 999:
            visit_str = "여유있음"
            status = "✅ 정상"
        else:
            visit_dt = add_business_days(curr_date, min_biz_days, custom_map)
            wk = ["월", "화", "수", "목", "금", "토", "일"][visit_dt.weekday()]
            visit_str = f"{visit_dt.strftime('%Y-%m-%d')}({wk})"

            if min_biz_days == 0:
                status = "🚨 10%도달"
            elif min_biz_days <= 3:
                status = "🚨 임박(3일내)"
            elif min_biz_days <= 7:
                status = "⚠️ 방문예정"
            else:
                status = "✅ 정상"

        if low_details:
            urgent_alerts.append(f"**{display_title}** (예상방문: `{visit_str}`) → {', '.join(low_details)}")

        dashboard_rows.append({
            "상태": status, "거래처명": name, "기기(모델/위치)": dev_label, "최근점검일": curr[0],
            "흑백사용(매)": f"{bw_used:,}", "칼라사용(매)": f"{col_used:,}", "초과금액(원)": f"{total_extra:,}",
            "K(검정)": toner_strs[0], "C(파랑)": toner_strs[1], "M(빨강)": toner_strs[2], "Y(노랑)": toner_strs[3],
            "예상방문일": visit_str
        })
    conn.close()

    if urgent_alerts:
        st.error("🔔 **토너 잔량 10% 도달 및 임박 기기 알림**\n\n" + "\n\n".join(urgent_alerts))

    if dashboard_rows:
        df_dash = pd.DataFrame(dashboard_rows)

        unique_clients = ["전체 거래처 보기"] + sorted(df_dash["거래처명"].unique().tolist())
        selected_filter = st.selectbox("🔍 거래처 필터", unique_clients)
        if selected_filter != "전체 거래처 보기":
            df_view = df_dash[df_dash["거래처명"] == selected_filter]
        else:
            df_view = df_dash

        st.dataframe(df_view, use_container_width=True, hide_index=True)

        csv_data = df_view.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📊 정산·예측 현황 엑셀(CSV) 다운로드",
            data=csv_data,
            file_name=f"복사기_정산예측_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv"
        )
    else:
        st.info("등록된 거래처 및 기기가 없습니다. **[🏢 거래처·기기 등록]** 탭에서 먼저 등록해 주세요.")

# ==============================================================================
# 탭 2: 현장 점검 데이터 입력 (2단계: 거래처 -> 기기 선택)
# ==============================================================================
with tab2:
    st.subheader("📝 정기 점검 수치 입력")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, name, device_label, safety_margin FROM clients ORDER BY name, device_label")
    client_rows = cur.fetchall()
    conn.close()

    if not client_rows:
        st.warning("먼저 **[🏢 거래처·기기 등록]** 탭에서 거래처와 복사기를 등록해 주세요.")
    else:
        company_names = sorted(list({r[1] for r in client_rows}))
        col_sel1, col_sel2 = st.columns(2)
        with col_sel1:
            sel_company = st.selectbox("1️⃣ 거래처 선택", company_names, key="input_company")

        company_devices = {r[2]: (r[0], r[3]) for r in client_rows if r[1] == sel_company}
        with col_sel2:
            sel_device = st.selectbox("2️⃣ 기기(모델명/설치위치) 선택", list(company_devices.keys()), key="input_device")

        cid, margin = company_devices[sel_device]
        full_label = f"{sel_company} [{sel_device}]"

        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, check_date, cnt_bw, cnt_color, toner_k, toner_c, toner_m, toner_y
            FROM check_logs WHERE client_id = ? ORDER BY check_date DESC, id DESC LIMIT 5
        """, (cid,))
        recent_logs = cur.fetchall()
        conn.close()

        last_log = recent_logs[0] if recent_logs else None
        if last_log:
            st.info(
                f"📌 **[{full_label}] 직전 점검 ({last_log[1]})**: 흑백 `{last_log[2]:,}` / 칼라 `{last_log[3]:,}` | "
                f"토너 K:`{last_log[4]}%` C:`{last_log[5]}%` M:`{last_log[6]}%` Y:`{last_log[7]}%`"
            )

        with st.form("check_input_form", clear_on_submit=True):
            check_dt = st.date_input("점검 일자", value=datetime.now())
            col1, col2 = st.columns(2)
            with col1:
                in_bw = st.number_input("현재 흑백 총 카운터", min_value=0, step=1, value=last_log[2] if last_log else 0)
            with col2:
                in_col = st.number_input("현재 칼라 총 카운터", min_value=0, step=1, value=last_log[3] if last_log else 0)

            st.markdown("**색상별 토너 잔량 (%)**")
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                tk = st.number_input("K (검정) %", min_value=0, max_value=100, step=1, value=last_log[4] if last_log else 100)
            with c2:
                tc = st.number_input("C (파랑) %", min_value=0, max_value=100, step=1, value=last_log[5] if last_log else 100)
            with c3:
                tm = st.number_input("M (빨강) %", min_value=0, max_value=100, step=1, value=last_log[6] if last_log else 100)
            with c4:
                ty = st.number_input("Y (노랑) %", min_value=0, max_value=100, step=1, value=last_log[7] if last_log else 100)

            if st.form_submit_button("💾 점검 데이터 저장하기", use_container_width=True, type="primary"):
                conn = get_conn()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO check_logs (client_id, check_date, cnt_bw, cnt_color, toner_k, toner_c, toner_m, toner_y)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (cid, check_dt.strftime("%Y-%m-%d"), in_bw, in_col, tk, tc, tm, ty))
                conn.commit()
                conn.close()

                low_items = [f"{cn} {v}%" for cn, v in [("K(검정)", tk), ("C(파랑)", tc), ("M(빨강)", tm), ("Y(노랑)", ty)] if v <= margin]
                if low_items:
                    st.error(f"🚨 저장 완료! [{full_label}] 아래 토너가 10% 이하입니다: {', '.join(low_items)}")
                else:
                    st.success(f"✅ [{full_label}] 점검 데이터가 저장되었습니다!")
                st.rerun()

        if recent_logs:
            st.divider()
            st.markdown(f"**[{full_label}] 최근 점검 이력 (오입력 삭제 가능)**")
            for log in recent_logs:
                lid, ldate, lbw, lcol, lk, lc, lm, ly = log
                r_col1, r_col2 = st.columns([4, 1])
                with r_col1:
                    st.text(f"• {ldate} | 흑백:{lbw:,} / 칼라:{lcol:,} | K:{lk}% C:{lc}% M:{lm}% Y:{ly}%")
                with r_col2:
                    if st.button("🗑️ 삭제", key=f"del_log_{lid}"):
                        conn = get_conn()
                        cur = conn.cursor()
                        cur.execute("DELETE FROM check_logs WHERE id = ?", (lid,))
                        conn.commit()
                        conn.close()
                        st.rerun()

# ==============================================================================
# 탭 3: 거래처별 흑백/칼라 사용량 변화 및 토너 잔량 추이 그래프
# ==============================================================================
with tab3:
    st.subheader("📈 거래처별 사용량 변화 및 토너 잔량 추이 그래프")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, name, device_label, base_bw, base_color FROM clients ORDER BY name, device_label")
    chart_clients = cur.fetchall()
    conn.close()

    if not chart_clients:
        st.info("등록된 거래처가 없습니다. **[🏢 거래처·기기 등록]** 탭에서 먼저 등록해 주세요.")
    else:
        g_companies = sorted(list({r[1] for r in chart_clients}))
        g_col1, g_col2 = st.columns(2)
        with g_col1:
            g_sel_comp = st.selectbox("1️⃣ 조회할 거래처 선택", g_companies, key="graph_company")
        g_devices = {r[2]: (r[0], r[3], r[4]) for r in chart_clients if r[1] == g_sel_comp}
        with g_col2:
            g_sel_dev = st.selectbox("2️⃣ 기기(모델명/설치위치) 선택", list(g_devices.keys()), key="graph_device")

        g_cid, g_base_bw, g_base_col = g_devices[g_sel_dev]

        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            SELECT check_date, cnt_bw, cnt_color, toner_k, toner_c, toner_m, toner_y
            FROM check_logs WHERE client_id = ? ORDER BY check_date ASC, id ASC
        """, (g_cid,))
        history_rows = cur.fetchall()
        conn.close()

        if len(history_rows) < 1:
            st.warning(f"**{g_sel_comp} [{g_sel_dev}]** 기기의 점검 기록이 아직 없습니다.")
        else:
            # 날짜별 구간 사용량 및 토너 추이 데이터 가공
            records = []
            for idx, r in enumerate(history_rows):
                c_date, c_bw, c_col, tk, tc, tm, ty = r
                if idx == 0:
                    used_bw = 0
                    used_col = 0
                else:
                    prev_r = history_rows[idx - 1]
                    used_bw = max(0, c_bw - prev_r[1])
                    used_col = max(0, c_col - prev_r[2])

                records.append({
                    "점검일자": c_date,
                    "흑백 누적카운터": c_bw,
                    "칼라 누적카운터": c_col,
                    "흑백 사용량(매)": used_bw,
                    "칼라 사용량(매)": used_col,
                    "K(검정) %": tk,
                    "C(파랑) %": tc,
                    "M(빨강) %": tm,
                    "Y(노랑) %": ty,
                })

            df_hist = pd.DataFrame(records)

            # 동일한 날짜에 2회 이상 입력된 경우를 대비한 고유 라벨 생성
            if df_hist["점검일자"].duplicated().any():
                df_hist["표시라벨"] = [f"{d} (#{i+1})" for i, d in enumerate(df_hist["점검일자"])]
            else:
                df_hist["표시라벨"] = df_hist["점검일자"]

            st.divider()

            # 1) 구간별 흑백 / 칼라 사용량 변화 그래프
            st.markdown(f"#### 1️⃣ [{g_sel_comp} - {g_sel_dev}] 점검 구간별 흑백 · 칼라 사용량(매) 변화")
            if len(history_rows) < 2:
                st.caption("※ 사용량 변화는 점검 기록이 2회 이상 누적되어야 구간별 사용량이 표시됩니다.")
            df_usage_chart = df_hist.set_index("표시라벨")[["흑백 사용량(매)", "칼라 사용량(매)"]]
            st.bar_chart(df_usage_chart, color=["#333333", "#e63946"])

            st.divider()

            # 2) 색상별 토너 잔량(%) 추이 그래프
            st.markdown(f"#### 2️⃣ [{g_sel_comp} - {g_sel_dev}] 색상별 토너 잔량(%) 소진 및 교체 추이")
            df_toner_chart = df_hist.set_index("표시라벨")[["K(검정) %", "C(파랑) %", "M(빨강) %", "Y(노랑) %"]]
            st.line_chart(df_toner_chart, color=["#1d1d1f", "#0096c7", "#e63946", "#ffb703"])

            st.divider()

            # 3) 전체 누적 점검 이력 데이터 테이블
            st.markdown("#### 📋 전체 점검 이력 상세 표")
            st.dataframe(
                df_hist.drop(columns=["표시라벨"]),
                use_container_width=True,
                hide_index=True
            )

# ==============================================================================
# 탭 4: 거래처 및 다중 기기(모델명/설치위치) 관리 + 철수 기기 삭제
# ==============================================================================
with tab4:
    st.subheader("🏢 거래처 및 기기(모델명/설치위치) 등록 · 수정")
    st.caption("한 거래처에 복사기가 여러 대인 경우, 거래처명을 동일하게 적고 '기기 구분'만 다르게 등록하세요.")

    with st.form("client_form"):
        c_col1, c_col2 = st.columns(2)
        with c_col1:
            c_name = st.text_input("거래처명 (예: (주)한국상사)")
        with c_col2:
            d_label = st.text_input("기기 구분 - 모델명/설치위치 (예: 1층 사무실 / 신도리코 D450)", value="기본기기")

        col1, col2 = st.columns(2)
        with col1:
            b_bw = st.number_input("기본 제공 매수 (흑백)", min_value=0, step=100, value=3000)
            r_bw = st.number_input("초과 장당 단가 (흑백/원)", min_value=0.0, step=1.0, value=10.0)
        with col2:
            b_col = st.number_input("기본 제공 매수 (칼라)", min_value=0, step=100, value=500)
            r_col = st.number_input("초과 장당 단가 (칼라/원)", min_value=0.0, step=10.0, value=100.0)
        s_margin = st.number_input("토너 교체 알림 기준 잔량 (%)", min_value=1, max_value=50, value=10)

        if st.form_submit_button("➕ 거래처 · 기기 저장 / 조건 수정", use_container_width=True):
            if not c_name.strip() or not d_label.strip():
                st.warning("거래처명과 기기 구분(모델명/설치위치)을 모두 입력하세요.")
            else:
                conn = get_conn()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO clients (name, device_label, base_bw, base_color, rate_bw, rate_color, safety_margin)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(name, device_label) DO UPDATE SET
                        base_bw=excluded.base_bw,
                        base_color=excluded.base_color,
                        rate_bw=excluded.rate_bw,
                        rate_color=excluded.rate_color,
                        safety_margin=excluded.safety_margin
                """, (c_name.strip(), d_label.strip(), b_bw, b_col, r_bw, r_col, s_margin))
                conn.commit()
                conn.close()
                st.success(f"[{c_name.strip()} - {d_label.strip()}] 정보가 저장되었습니다.")
                st.rerun()

    st.divider()
    st.markdown("**등록된 거래처 및 기기 목록**")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, name, device_label, base_bw, base_color, rate_bw, rate_color, safety_margin
        FROM clients ORDER BY name, device_label
    """)
    all_devices = cur.fetchall()
    conn.close()

    if all_devices:
        df_clients = pd.DataFrame(
            [(r[1], r[2], r[3], r[4], r[5], r[6], r[7]) for r in all_devices],
            columns=["거래처명", "기기_모델위치", "흑백기본매수", "칼라기본매수", "흑백초과단가", "칼라초과단가", "알림잔량기준"]
        )
        st.dataframe(df_clients, use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("🗑️ 계약 종료 · 철수 기기 삭제")
        st.caption("삭제 시 해당 기기의 계약 정보와 누적 점검 이력이 함께 삭제되며 복구할 수 없습니다.")

        del_options = {f"{r[1]} [{r[2]}]": r[0] for r in all_devices}
        target_label = st.selectbox("삭제할 거래처 · 기기 선택", list(del_options.keys()), key="del_device_select")
        confirm_del = st.checkbox(f"⚠️ '{target_label}' 기기 및 모든 점검 이력을 영구 삭제하는 데 동의합니다.")

        if st.button("🗑️ 선택한 거래처 · 기기 영구 삭제", type="primary"):
            if not confirm_del:
                st.warning("먼저 위 삭제 동의 체크박스를 선택해 주세요.")
            else:
                target_id = del_options[target_label]
                conn = get_conn()
                cur = conn.cursor()
                cur.execute("DELETE FROM check_logs WHERE client_id = ?", (target_id,))
                cur.execute("DELETE FROM clients WHERE id = ?", (target_id,))
                conn.commit()
                conn.close()
                st.success(f"'{target_label}' 기기가 목록에서 삭제되었습니다.")
                st.rerun()
    else:
        st.info("등록된 거래처 및 기기가 없습니다.")

# ==============================================================================
# 탭 5: 공휴일·대체공휴일 확인 및 임시휴무일 추가
# ==============================================================================
with tab5:
    st.subheader("📅 임시공휴일·휴무일 추가 및 휴일 적용 확인")
    with st.form("holiday_form"):
        h_col1, h_col2 = st.columns([1, 2])
        with h_col1:
            h_dt = st.date_input("추가 휴무일 선택")
        with h_col2:
            h_desc = st.text_input("휴무 사유 (예: 임시공휴일, 여름휴가, 창립기념일)")
        if st.form_submit_button("➕ 영업일 제외 날짜 추가"):
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("INSERT OR REPLACE INTO custom_holidays (h_date, description) VALUES (?, ?)",
                        (h_dt.strftime("%Y-%m-%d"), h_desc.strip() or "사용자 등록 휴무일"))
            conn.commit()
            conn.close()
            st.success(f"{h_dt.strftime('%Y-%m-%d')} 휴무일이 등록되었습니다.")
            st.rerun()

    curr_year = datetime.now().year
    custom_map = get_custom_holidays_map()
    hol_list = []
    d_iter = datetime(curr_year, 1, 1)
    d_end = datetime(curr_year + 1, 12, 31)
    while d_iter <= d_end:
        if d_iter.weekday() < 5:
            reason = get_holiday_reason(d_iter, custom_map)
            if reason:
                wk = ["월", "화", "수", "목", "금"][d_iter.weekday()]
                hol_list.append({"날짜": d_iter.strftime("%Y-%m-%d"), "요일": wk, "제외 사유": reason})
        d_iter += timedelta(days=1)

    st.markdown(f"**{curr_year}~{curr_year+1}년 평일 중 영업일에서 자동 제외되는 휴무일 목록**")
    st.dataframe(pd.DataFrame(hol_list), use_container_width=True, hide_index=True)
