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
# 커스텀 스타일 (세련된 B2B SaaS 대시보드 테마)
# =========================================================
def inject_custom_css():
    st.markdown("""
    <style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

    html, body, [class*="css"] {
        font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, system-ui, Roboto, sans-serif;
    }

    .stApp {
        background-color: #F4F6F9;
        color: #1E293B;
    }

    .block-container {
        padding-top: 1.6rem;
        padding-bottom: 3rem;
        max-width: 1440px;
    }

    /* 상단 히어로 배너 */
    .hero-header {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%);
        padding: 1.4rem 1.8rem;
        border-radius: 16px;
        color: #FFFFFF;
        margin-bottom: 1.4rem;
        box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.15);
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.8rem;
    }
    .hero-title {
        font-size: 1.45rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        margin: 0;
        color: #FFFFFF;
    }
    .hero-subtitle {
        font-size: 0.88rem;
        color: #CBD5E1;
        margin-top: 0.25rem;
    }
    .hero-badge {
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.22);
        padding: 0.4rem 0.85rem;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
        color: #F8FAFC;
    }

    /* KPI 카드 그리드 */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 1rem;
        margin-bottom: 1.2rem;
    }
    @media (max-width: 900px) {
        .kpi-grid {
            grid-template-columns: repeat(2, 1fr);
        }
    }
    .kpi-card {
        background: #FFFFFF;
        border-radius: 14px;
        padding: 1.15rem 1.3rem;
        border: 1px solid #E2E8F0;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.08);
    }
    .kpi-label {
        font-size: 0.82rem;
        font-weight: 600;
        color: #64748B;
        margin-bottom: 0.35rem;
    }
    .kpi-value {
        font-size: 1.65rem;
        font-weight: 800;
        color: #0F172A;
        line-height: 1.2;
    }
    .kpi-sub {
        font-size: 0.78rem;
        color: #94A3AF;
        margin-top: 0.3rem;
    }
    .kpi-accent-red { border-left: 4px solid #EF4444; }
    .kpi-accent-amber { border-left: 4px solid #F59E0B; }
    .kpi-accent-blue { border-left: 4px solid #2563EB; }
    .kpi-accent-emerald { border-left: 4px solid #10B981; }

    /* 알림 카드 */
    .alert-box {
        border-radius: 12px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.9rem;
        border: 1px solid transparent;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
        font-size: 0.92rem;
        line-height: 1.6;
    }
    .alert-danger {
        background-color: #FEF2F2;
        border-color: #FECACA;
        border-left: 5px solid #DC2626;
        color: #7F1D1D;
    }
    .alert-warning {
        background-color: #FFFBEB;
        border-color: #FDE68A;
        border-left: 5px solid #D97706;
        color: #78350F;
    }
    .alert-info {
        background-color: #EFF6FF;
        border-color: #BFDBFE;
        border-left: 5px solid #2563EB;
        color: #1E3A8A;
    }
    .alert-title {
        font-weight: 700;
        font-size: 0.96rem;
        margin-bottom: 0.35rem;
        display: block;
    }

    /* 탭 디자인 */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.45rem;
        background-color: #E2E8F0;
        padding: 0.35rem;
        border-radius: 12px;
        margin-bottom: 1rem;
    }
    .stTabs [data-baseweb="tab"] {
        height: 40px;
        border-radius: 9px;
        padding: 0 1.1rem;
        font-weight: 600;
        font-size: 0.9rem;
        color: #475569;
        background-color: transparent;
        border: none;
    }
    .stTabs [aria-selected="true"] {
        background-color: #FFFFFF !important;
        color: #1E3A8A !important;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
    }

    /* 폼 및 카드 박스 */
    [data-testid="stForm"] {
        background-color: #FFFFFF;
        padding: 1.4rem 1.5rem;
        border-radius: 14px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }

    /* Metric 카드 */
    [data-testid="stMetric"] {
        background-color: #FFFFFF;
        padding: 0.95rem 1.1rem;
        border-radius: 12px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
    }

    /* 버튼 디자인 */
    .stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button {
        background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%);
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        font-weight: 600;
        padding: 0.5rem 1.2rem;
        box-shadow: 0 4px 10px rgba(37, 99, 235, 0.25);
    }
    .stButton > button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] > button:hover {
        background: linear-gradient(135deg, #1D4ED8 0%, #1E40AF 100%);
    }

    /* 로그인 카드 */
    .login-card {
        background: #FFFFFF;
        padding: 2.2rem 2rem;
        border-radius: 18px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 15px 35px -5px rgba(15, 23, 42, 0.1);
        text-align: center;
        margin-top: 3rem;
        margin-bottom: 1rem;
    }
    </style>
    """, unsafe_allow_html=True)

inject_custom_css()

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def korean_sort_key(text: str):
    """(주), 주식회사 등 법인 표기를 제외한 실제 상호 기준 ㄱㄴㄷ 정렬 키"""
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

    # 1. 거래처/기기 테이블
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            device_info TEXT NOT NULL,
            free_bw INTEGER DEFAULT 3000,
            free_color INTEGER DEFAULT 300,
            bw_rate INTEGER DEFAULT 10,
            color_rate INTEGER DEFAULT 100,
            spare_k INTEGER DEFAULT 0,
            spare_c INTEGER DEFAULT 0,
            spare_m INTEGER DEFAULT 0,
            spare_y INTEGER DEFAULT 0,
            spare_waste INTEGER DEFAULT 0,
            full_waste INTEGER DEFAULT 0,
            memo TEXT DEFAULT '',
            created_at TEXT
        )
    """)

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

    # 2. 점검 이력 테이블
    cur.execute("""
        CREATE TABLE IF NOT EXISTS inspections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            inspect_date TEXT NOT NULL,
            bw_count INTEGER NOT NULL,
            color_count INTEGER NOT NULL,
            toner_k INTEGER NOT NULL,
            toner_c INTEGER NOT NULL,
            toner_m INTEGER NOT NULL,
            toner_y INTEGER NOT NULL,
            note TEXT DEFAULT '',
            FOREIGN
