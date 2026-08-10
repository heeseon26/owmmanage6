from __future__ import annotations

import html
import os
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from database import init_db, make_engine
from services import (
    add_product, add_vendor, backup_json, create_order, dashboard_counts,
    fully_completed_items, list_order_items, list_payment_history,
    list_pending_payment_receipts, list_products, list_receipt_history,
    list_vendors, record_payment, record_receipt, update_product, update_vendor,
)

APP_DIR = Path(__file__).resolve().parent
SEED_PATH = APP_DIR / "seed_data" / "seed.json"
LOCAL_DB = APP_DIR / "data" / "optima_direct.db"

WORK_MENU = [
    ("orders", "주문 현황", "📦"),
    ("receipts", "입고 처리", "🚚"),
    ("payments", "입금 처리", "💳"),
    ("history", "기록 찾기", "🗂️"),
]



def rerun():
    if hasattr(st, "rerun"):
        st.rerun()
    else:  # pragma: no cover
        st.experimental_rerun()



def request_page(page: str, selected_item_id: int | None = None):
    st.session_state["current_page"] = page
    st.session_state.pop("admin_page", None)
    if selected_item_id is not None:
        st.session_state["selected_item_id"] = int(selected_item_id)
    rerun()



def secret_value(name: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(name, default))
    except Exception:
        return default


@st.cache_resource
def get_engine(database_url: str):
    engine = make_engine(database_url or None, sqlite_path=str(LOCAL_DB))
    init_db(engine, str(SEED_PATH))
    return engine



def money(value) -> str:
    return f"{int(value or 0):,}원"



def esc(value) -> str:
    return html.escape(str(value or ""))



def _s(v):
    return str(v or "").strip()



def inject_css():
    st.markdown(
        """
        <style>
        :root{
            --bg:#F4F7F2;
            --panel:#EDF3EE;
            --card:#FFFFFF;
            --line:#D8E2DA;
            --ink:#18241F;
            --muted:#64736B;
            --green:#205B47;
            --green-soft:#E6F0EA;
            --green-deep:#163D31;
            --gold:#B99857;
            --red:#9A4239;
            --orange:#99621D;
        }

        html, body, .stApp, [data-testid="stAppViewContainer"]{
            background:var(--bg)!important;
            color:var(--ink)!important;
            font-family:"Malgun Gothic","Apple SD Gothic Neo","Noto Sans KR",Arial,sans-serif!important;
        }

        header[data-testid="stHeader"]{display:none!important}
        [data-testid="stToolbar"]{display:none!important}
        #MainMenu{visibility:hidden}
        footer{visibility:hidden}

        [data-testid="stAppViewContainer"] *{color:var(--ink)}
        [data-testid="stMainBlockContainer"]{max-width:1220px;padding-top:1.2rem;padding-bottom:3rem}

        section[data-testid="stSidebar"]{
            background:var(--panel)!important;
            border-right:1px solid var(--line)!important;
            min-width:340px!important;
        }
        section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:1rem}
        section[data-testid="stSidebar"] *{color:var(--ink)!important}
        section[data-testid="stSidebar"] [data-testid="stTextInput"] input,
        section[data-testid="stSidebar"] textarea,
        [data-testid="stDateInput"] input,
        [data-testid="stNumberInput"] input,
        [data-testid="stTextInput"] input,
        textarea{
            background:#FFFFFF!important;
            color:var(--ink)!important;
            -webkit-text-fill-color:var(--ink)!important;
            border:1px solid #C7D4CC!important;
            border-radius:12px!important;
        }
        [data-testid="stNumberInput"] button{
            color:var(--ink)!important;
            background:#F9FBF9!important;
        }
        [data-baseweb="select"] > div{
            background:#FFFFFF!important;
            border:1px solid #C7D4CC!important;
            border-radius:12px!important;
        }
        [data-baseweb="select"] span,
        [data-baseweb="select"] input{color:var(--ink)!important}

        .brand-card{
            background:rgba(255,255,255,0.66);
            border:1px solid var(--line);
            border-radius:20px;
            padding:1rem 0.95rem 1rem;
            margin-bottom:0.8rem;
            box-shadow:0 4px 18px rgba(26,58,45,0.06);
        }
        .brand-top{
            display:flex;
            align-items:center;
            gap:0.9rem;
        }
        .logo-wrap{
            width:64px;height:64px;flex:0 0 64px;
            border-radius:18px;
            background:linear-gradient(145deg, #234F3F 0%, #1C3E33 100%);
            display:flex;align-items:center;justify-content:center;
            box-shadow:0 8px 20px rgba(20,52,40,0.14);
            position:relative;
        }
        .logo-wrap:after{
            content:"";
            position:absolute;
            width:44px;height:44px;
            border:1px solid rgba(255,255,255,0.16);
            border-radius:14px;
        }
        .logo-inner{
            color:#FFF!important;
            text-align:center;
            line-height:1.02;
            z-index:1;
        }
        .logo-inner .big{font-size:1.05rem;font-weight:900;letter-spacing:0.08em;color:#FFF!important}
        .logo-inner .small{font-size:0.58rem;font-weight:700;letter-spacing:0.22em;color:#F3E8C4!important;margin-top:0.14rem}
        .brand-copy .mini{
            font-size:0.68rem;
            letter-spacing:0.18em;
            font-weight:900;
            color:#6C7B73!important;
            margin-bottom:0.14rem;
        }
        .brand-copy .museum{
            font-size:0.94rem;
            font-weight:900;
            color:var(--green-deep)!important;
            margin-bottom:0.12rem;
            line-height:1.15;
        }
        .brand-copy .name{
            font-size:1.42rem;
            font-weight:900;
            color:var(--green-deep)!important;
            line-height:1.15;
            letter-spacing:-0.02em;
        }
        .brand-copy .flow{
            margin-top:0.28rem;
            font-size:0.8rem;
            color:var(--muted)!important;
            line-height:1.45;
        }
        .side-label{
            font-size:0.73rem;
            font-weight:900;
            letter-spacing:0.09em;
            color:#718079!important;
            margin:1rem 0 0.4rem;
        }

        section[data-testid="stSidebar"] [data-testid="stButton"] button{
            width:100%;
            min-height:3rem;
            border-radius:14px;
            font-weight:900;
            border:1px solid #CDD8D1!important;
            box-shadow:none!important;
        }
        section[data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"]{
            background:#FFFFFF!important;
            color:#274338!important;
        }
        section[data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] p,
        section[data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] span{
            color:#274338!important;
        }
        section[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]{
            background:linear-gradient(180deg,#26624E 0%, #1F5A46 100%)!important;
            border-color:#1F5A46!important;
            color:#FFFFFF!important;
        }
        section[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] p,
        section[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] span{
            color:#FFFFFF!important;
        }

        .page-title{margin:0.15rem 0 1rem}
        .page-title .eyebrow{
            display:inline-block;
            font-size:0.7rem;
            font-weight:900;
            letter-spacing:0.18em;
            color:#738178!important;
            margin-bottom:0.42rem;
        }
        .page-title h1{
            font-size:1.78rem;
            margin:0;
            color:var(--green-deep)!important;
            letter-spacing:-0.04em;
            line-height:1.2;
        }
        .page-title p{
            color:var(--muted)!important;
            margin:0.34rem 0 0;
            font-size:0.95rem;
            line-height:1.56;
        }

        div[data-testid="stMetric"]{
            background:#FFFFFF!important;
            border:1px solid var(--line);
            border-radius:16px;
            padding:0.9rem 1rem;
            box-shadow:0 4px 18px rgba(20,50,40,0.04);
        }
        div[data-testid="stMetric"] *{color:var(--ink)!important}
        div[data-testid="stMetricValue"]{color:#1C4E3D!important;font-weight:900}

        [data-testid="stVerticalBlockBorderWrapper"]{
            background:var(--card)!important;
            border:1px solid var(--line)!important;
            border-radius:18px!important;
            box-shadow:0 6px 18px rgba(20,50,40,0.035);
        }
        [data-testid="stVerticalBlockBorderWrapper"] *{color:var(--ink)!important}

        .card-top{display:flex;justify-content:space-between;gap:1rem;align-items:flex-start}
        .vendor{font-size:0.8rem;color:var(--muted)!important;font-weight:800}
        .product{font-size:1.08rem;color:var(--ink)!important;font-weight:900;margin-top:0.14rem;line-height:1.42}
        .order-no{font-size:0.72rem;color:#85918B!important;white-space:nowrap}
        .meta-row{margin:0.48rem 0 0.66rem}
        .meta-chip{display:inline-block;background:#EEF4F0;color:#4F6259!important;border-radius:999px;padding:0.24rem 0.56rem;font-size:0.71rem;font-weight:800;margin-right:0.3rem;margin-bottom:0.26rem}
        .source-chip{background:#F4F0E4;color:#715E2E!important}
        .stat-label{font-size:0.73rem;color:#6B7771!important;font-weight:700}
        .stat-value{font-size:1.02rem;color:var(--ink)!important;font-weight:900;margin-top:0.08rem}
        .stat-danger{color:var(--red)!important}
        .stat-money{color:#184D3B!important}
        .pill{display:inline-block;border-radius:999px;padding:0.26rem 0.62rem;font-size:0.72rem;font-weight:900}
        .red{background:#FBEAE7;color:#973F36!important}
        .orange{background:#FFF2DE;color:#8B5A14!important}
        .green{background:#E7F3EB;color:#225B48!important}
        .blue{background:#E8F0F4;color:#315A6B!important}

        .info-note{
            background:#F0F5F2;
            border-left:4px solid #688B7B;
            border-radius:12px;
            padding:0.8rem 0.9rem;
            color:#4E6157!important;
            font-size:0.84rem;
            line-height:1.6;
        }
        .warn-note{
            background:#FFF7EB;
            border:1px solid #EFD7AF;
            border-radius:12px;
            padding:0.8rem 0.9rem;
            color:#7D551A!important;
            font-size:0.84rem;
            line-height:1.55;
        }
        .account{
            background:#EEF6F1;
            border:1px solid #D4E3DB;
            border-left:5px solid var(--green);
            border-radius:14px;
            padding:0.95rem 1rem;
            margin:0.6rem 0 0.85rem;
        }
        .account-title{font-size:0.72rem;font-weight:900;color:#607168!important}
        .account-main{font-size:1.08rem;font-weight:900;color:var(--green-deep)!important;margin-top:0.16rem}
        .account-sub{font-size:0.79rem;color:#66756E!important;margin-top:0.16rem;line-height:1.5}
        .missing-account{background:#FFF4E4;border:1px solid #ECD0A1;border-radius:12px;padding:0.8rem 0.9rem;color:#7B5315!important}
        .evidence{font-size:0.8rem;color:#53655B!important;margin:0.28rem 0}

        .stButton > button{
            border-radius:12px;
            min-height:2.7rem;
            font-weight:900;
        }
        .stButton > button[kind="primary"]{
            background:linear-gradient(180deg,#26624E 0%, #1F5A46 100%)!important;
            border-color:#1F5A46!important;
            color:#FFFFFF!important;
        }
        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] span{color:#FFFFFF!important}
        .stButton > button[kind="secondary"]{
            background:#FFFFFF!important;
            border:1px solid #CDD7D1!important;
            color:#20352C!important;
        }
        .stButton > button[kind="secondary"] p,
        .stButton > button[kind="secondary"] span{color:#20352C!important}

        [data-testid="stDataFrame"]{
            border:1px solid var(--line);
            border-radius:14px;
            overflow:hidden;
            background:#FFFFFF;
        }

        .stTabs [data-baseweb="tab-list"]{
            gap:0.45rem;
            border-bottom:1px solid var(--line);
            background:transparent!important;
            padding-bottom:0.25rem;
        }
        .stTabs [data-baseweb="tab"]{
            height:2.45rem;
            background:#FFFFFF!important;
            border:1px solid var(--line)!important;
            border-radius:12px 12px 0 0!important;
            padding:0 1rem!important;
        }
        .stTabs [aria-selected="true"]{
            background:#EFF5F1!important;
            box-shadow:inset 0 -3px 0 var(--green);
        }
        .stTabs [data-baseweb="tab-highlight"]{background:transparent!important}
        .stTabs button p{color:#30463B!important;font-weight:900}
        .stTabs [role="tabpanel"]{
            padding-top:1rem;
        }

        [data-testid="stAlert"] *{color:inherit!important}
        hr{border-color:var(--line)!important}

        @media(max-width: 800px){
            [data-testid="stMainBlockContainer"]{padding-left:0.8rem;padding-right:0.8rem}
            .page-title h1{font-size:1.46rem}
            .card-top{display:block}
            .order-no{margin-top:0.25rem}
            .product{font-size:1rem}
            .brand-top{align-items:flex-start}
        }
        </style>
        """,
        unsafe_allow_html=True,
    )



def page_title(title: str, subtitle: str):
    st.markdown(
        f'<div class="page-title"><div class="eyebrow">OPTIMA WELLNESS MUSEUM</div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )



def status_badge(status: str) -> str:
    css = {
        "미입고": "red",
        "부분입고": "orange",
        "입고완료": "green",
        "초과입고": "red",
        "입금대기": "orange",
        "입금완료": "green",
    }.get(status, "blue")
    return f'<span class="pill {css}">{esc(status)}</span>'



def render_kpis(engine, search: str):
    c = dashboard_counts(engine, search)
    cols = st.columns(4)
    cols[0].metric("입고 대기", f"{c['open_items']}건")
    cols[1].metric("부분 입고", f"{c['partial_items']}건")
    cols[2].metric("입금 대기", f"{c['payment_count']}건")
    cols[3].metric("입금 예정액", money(c["payment_amount"]))



def render_order_card(row: dict, key_prefix: str, action: bool = True):
    with st.container(border=True):
        st.markdown(
            f'<div class="card-top"><div><div class="vendor">{esc(row["vendor_name"])} · 주문일 {esc(row["order_date"])}</div><div class="product">{esc(row["product_name"])}</div></div><div class="order-no">{esc(row["order_no"])}</div></div>',
            unsafe_allow_html=True,
        )
        meta = []
        if row.get("chat_name"):
            meta.append(f'<span class="meta-chip">카톡방 · {esc(row["chat_name"])}</span>')
        if row.get("source_label"):
            meta.append(f'<span class="meta-chip source-chip">{esc(row["source_label"])}</span>')
        if meta:
            st.markdown('<div class="meta-row">' + ''.join(meta) + '</div>', unsafe_allow_html=True)
        cols = st.columns([1, 1, 1, 1, 1.15])
        remain = int(row["remaining_qty"])
        remain_txt = f"{remain:,}개" if remain >= 0 else f"초과 {abs(remain):,}개"
        vals = [
            ("주문수량", f'{int(row["ordered_qty"]):,}개', ""),
            ("입고수량", f'{int(row["received_qty"]):,}개', ""),
            ("미입고 / 차이", remain_txt, "stat-danger" if remain != 0 else ""),
            ("단가", money(row["unit_price"]) if int(row["unit_price"] or 0) > 0 else "단가 미등록", ""),
            ("주문 총액", money(row["order_total"]) if int(row["unit_price"] or 0) > 0 else "확인 필요", "stat-money"),
        ]
        for col, (label, val, cls) in zip(cols, vals):
            col.markdown(f'<div class="stat-label">{label}</div><div class="stat-value {cls}">{esc(val)}</div>', unsafe_allow_html=True)
        b1, b2 = st.columns([1, 3.4])
        b1.markdown(status_badge(row["receipt_status"]), unsafe_allow_html=True)
        if action and b2.button("입고 처리", key=f"{key_prefix}_{row['item_id']}", type="primary", use_container_width=True):
            request_page("receipts", row["item_id"])
        if row.get("order_memo"):
            with st.expander("카톡 / 원본 메모"):
                st.write(row["order_memo"])



def item_option(r: dict) -> str:
    return f"{r['order_date']} · {r['vendor_name']} · {r['product_name']} · {r['received_qty']}/{r['ordered_qty']}개"



def select_item(rows: list[dict], key: str) -> dict | None:
    if not rows:
        return None
    ids = [int(r["item_id"]) for r in rows]
    preferred = st.session_state.get("selected_item_id")
    index = ids.index(preferred) if preferred in ids else 0
    picked = st.selectbox(
        "처리할 주문",
        ids,
        index=index,
        format_func=lambda x: item_option(next(r for r in rows if int(r["item_id"]) == int(x))),
        key=key,
    )
    st.session_state["selected_item_id"] = int(picked)
    return next(r for r in rows if int(r["item_id"]) == int(picked))



def page_orders(engine, search: str):
    page_title("주문 현황", "직거래 주문이 실제로 얼마나 들어왔는지 한눈에 확인합니다. 오래된 주문부터 표시합니다.")
    render_kpis(engine, search)
    all_rows = list_order_items(engine, search=search)
    tabs = st.tabs(["입고 대기", "미입고", "부분입고", "초과 · 확인필요"])
    filters = [
        [r for r in all_rows if r["receipt_status"] in {"미입고", "부분입고"}],
        [r for r in all_rows if r["receipt_status"] == "미입고"],
        [r for r in all_rows if r["receipt_status"] == "부분입고"],
        [r for r in all_rows if r["receipt_status"] == "초과입고"],
    ]
    for tab, rows in zip(tabs, filters):
        with tab:
            if not rows:
                st.success("해당 주문이 없습니다.")
                continue
            st.caption(f"{len(rows)}건 · 주문일 오래된 순")
            for row in rows[:80]:
                render_order_card(row, f"order_{row['receipt_status']}")



def receipt_evidence(h: dict):
    links = []
    if h.get("delivery_photo_url"):
        links.append(f'[택배사진]({h["delivery_photo_url"]})')
    if h.get("statement_url"):
        links.append(f'[거래명세서]({h["statement_url"]})')
    if links:
        st.markdown(" · ".join(links))



def page_receipts(engine, search: str):
    page_title("입고 처리", "입고관리 시트처럼 실제 입고수량과 증빙을 남깁니다. 분할입고는 기록을 덮어쓰지 않고 계속 누적됩니다.")
    rows = list_order_items(engine, search=search, statuses=["미입고", "부분입고", "초과입고"])
    if not rows:
        st.success("입고 처리할 주문이 없습니다.")
        return
    item = select_item(rows, "receipt_item")
    if not item:
        return
    render_order_card(item, "receipt_current", action=False)
    remaining = int(item["remaining_qty"])
    default_qty = max(remaining, 1) if remaining > 0 else 1
    if int(item["unit_price"] or 0) <= 0:
        st.warning("이 상품은 단가가 0원입니다. 입고 후 입금대기를 만들려면 아래 '명세서 기준 입금액'을 입력하거나 상품 단가를 먼저 등록하세요.")
    st.markdown("#### 이번 입고 내용")
    with st.form("receipt_form", clear_on_submit=False):
        a, b, c = st.columns([1, 1, 1.1])
        received_date = a.date_input("입고날짜", value=date.today())
        received_qty = b.number_input("실제 입고수량", min_value=1, step=1, value=int(default_qty))
        checked_by = c.text_input("확인자", placeholder="예: 희선")
        payment_required = st.checkbox("이 입고분은 거래처에 입금해야 함", value=True)
        auto_due = int(received_qty) * int(item["unit_price"] or 0)
        st.caption(f"자동 계산 입금액: {money(auto_due)}  ·  명세서 금액이 다를 때만 아래 칸에 실제 입금 예정액을 입력하세요.")
        payable_override = st.number_input("명세서 기준 입금액 (선택)", min_value=0, step=100, value=0, help="0원이면 수량×단가로 자동 계산합니다.")
        p1, p2 = st.columns(2)
        delivery_photo_url = p1.text_input("택배사진 링크 (선택)", placeholder="Google Drive 등 사진 링크")
        statement_url = p2.text_input("거래명세서 링크 (선택)", placeholder="명세서/카톡 캡처 링크")
        memo = st.text_area("입고 메모", placeholder="분할입고, 파손, 수량차이, 카톡에서 확인한 내용 등")
        over = remaining >= 0 and int(received_qty) > max(remaining, 0)
        confirm_over = st.checkbox("주문수량보다 많이 들어온 초과입고가 맞습니다.", value=False) if over else True
        if st.form_submit_button("입고 기록 저장", type="primary", use_container_width=True):
            if over and not confirm_over:
                st.error("초과입고 확인 체크 후 저장해 주세요.")
            else:
                try:
                    record_receipt(
                        engine,
                        item["item_id"],
                        received_date,
                        int(received_qty),
                        checked_by=checked_by,
                        memo=memo,
                        payment_required=payment_required,
                        delivery_photo_url=delivery_photo_url,
                        statement_url=statement_url,
                        payable_amount_override=int(payable_override) or None,
                    )
                    st.session_state["_flash"] = f"입고 {int(received_qty)}개를 저장했습니다."
                    st.session_state["selected_item_id"] = item["item_id"]
                    rerun()
                except ValueError as e:
                    st.error(str(e))
    history = list_receipt_history(engine, order_item_id=item["item_id"])
    if history:
        st.markdown("#### 이 주문의 입고 이력")
        for h in history:
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([1, 1, 1.2, 1.2])
                c1.write(f"**{h['received_date']}**")
                c2.write(f"**{h['received_qty']:,}개**")
                c3.write(f"입금기준 {money(h['receipt_amount'])}" if h["payment_required"] else "기존/입금대상 아님")
                c4.write(h.get("checked_by") or "확인자 미기록")
                receipt_evidence(h)
                if h.get("memo"):
                    st.caption(h["memo"])



def account_html(row: dict) -> str:
    bank = _s(row.get("bank_name"))
    account = _s(row.get("account_number"))
    holder = _s(row.get("account_holder"))
    memo = _s(row.get("payment_memo"))
    if bank or account or holder:
        main = " · ".join(x for x in [bank, account] if x)
        sub = f"예금주 {holder}" if holder else "예금주 미등록"
        if memo and memo not in {holder, main}:
            sub += f" · {memo}"
        return f'<div class="account"><div class="account-title">입금 계좌</div><div class="account-main">{esc(main or "계좌번호 미등록")}</div><div class="account-sub">{esc(sub)}</div></div>'
    if memo:
        return f'<div class="account"><div class="account-title">입금 정보</div><div class="account-main">{esc(memo)}</div><div class="account-sub">계좌번호는 거래처 관리에서 추가할 수 있습니다.</div></div>'
    return '<div class="missing-account"><b>계좌정보 미등록</b><br>입금 전에 거래처 · 계좌관리에서 확인해 주세요.</div>'



def page_payments(engine, search: str):
    page_title("입금 처리", "입고된 수량만큼의 입금액과 해당 거래처 계좌번호를 함께 확인합니다.")
    rows = list_pending_payment_receipts(engine, search=search)
    total = sum(int(r["remaining_amount"]) for r in rows)
    c1, c2 = st.columns(2)
    c1.metric("입금대기", f"{len(rows)}건")
    c2.metric("총 남은 입금액", money(total))
    if not rows:
        st.success("현재 입금대기 건이 없습니다.")
        return

    st.markdown("#### 거래처별 입금 현황")
    vendor_names = []
    for r in rows:
        if r["vendor_name"] not in vendor_names:
            vendor_names.append(r["vendor_name"])
    for vendor in vendor_names:
        group = [r for r in rows if r["vendor_name"] == vendor]
        with st.container(border=True):
            head = group[0]
            st.markdown(f"### {esc(vendor)}")
            st.markdown(account_html(head), unsafe_allow_html=True)
            st.markdown(f"**대기 {len(group)}건 · 합계 {money(sum(x['remaining_amount'] for x in group))}**")
            for r in group:
                c1, c2, c3, c4 = st.columns([2.3, 0.8, 1.05, 1.15])
                c1.write(f"{r['received_date']} · **{r['product_name']}**")
                c2.write(f"{r['received_qty']:,}개")
                c3.write(money(r["due_amount"]))
                c4.write(f"**{money(r['remaining_amount'])}**")
                if r.get("payable_amount_override") is not None and int(r["due_amount"]) != int(r["auto_due_amount"]):
                    st.markdown(
                        f'<div class="warn-note">명세서 기준 금액 사용 · 자동계산 {money(r["auto_due_amount"])} → 실제 입금기준 {money(r["due_amount"])}</div>',
                        unsafe_allow_html=True,
                    )
                links = []
                if r.get("statement_url"):
                    links.append(f'[거래명세서]({r["statement_url"]})')
                if r.get("delivery_photo_url"):
                    links.append(f'[택배사진]({r["delivery_photo_url"]})')
                if links:
                    st.markdown(" · ".join(links))
                if st.button("이 건 선택", key=f"pay_pick_{r['receipt_id']}", use_container_width=True):
                    st.session_state["selected_receipt_id"] = int(r["receipt_id"])
                    rerun()

    ids = [int(r["receipt_id"]) for r in rows]
    selected_id = st.session_state.get("selected_receipt_id")
    if selected_id not in ids:
        selected_id = ids[0]
    row = next(r for r in rows if int(r["receipt_id"]) == int(selected_id))
    st.divider()
    st.markdown("#### 선택한 입금 건")
    st.write(f"**{row['vendor_name']} · {row['product_name']} · {row['received_qty']:,}개 입고분**")
    st.markdown(account_html(row), unsafe_allow_html=True)
    if row.get("receipt_memo"):
        st.markdown(f'<div class="info-note">입고 메모 · {esc(row["receipt_memo"])}</div>', unsafe_allow_html=True)
    with st.form("payment_form"):
        p1, p2, p3 = st.columns([1, 1, 1.1])
        payment_date = p1.date_input("입금날짜", value=date.today())
        amount = p2.number_input("이번 입금액", min_value=1, max_value=int(row["remaining_amount"]), value=int(row["remaining_amount"]), step=100)
        paid_by = p3.text_input("입금자", placeholder="예: 국장님")
        memo = st.text_input("입금 메모", placeholder="분할입금 등 필요한 경우")
        if st.form_submit_button("입금 기록 저장", type="primary", use_container_width=True):
            try:
                record_payment(engine, row["receipt_id"], payment_date, int(amount), paid_by=paid_by, memo=memo)
                st.session_state["_flash"] = f"{money(amount)} 입금 기록을 저장했습니다."
                st.session_state.pop("selected_receipt_id", None)
                rerun()
            except ValueError as e:
                st.error(str(e))



def history_df(rows: list[dict], kind: str) -> pd.DataFrame:
    if kind == "orders":
        return pd.DataFrame([
            {
                "주문일": r["order_date"],
                "거래처": r["vendor_name"],
                "상품": r["product_name"],
                "주문": r["ordered_qty"],
                "입고": r["received_qty"],
                "단가": r["unit_price"],
                "주문금액": r["order_total"],
                "입고상태": r["receipt_status"],
                "입금상태": r["payment_status"],
                "출처": r.get("source_label") or "",
            }
            for r in rows
        ])
    if kind == "receipts":
        return pd.DataFrame([
            {
                "입고일": r["received_date"],
                "거래처": r["vendor_name"],
                "상품": r["product_name"],
                "입고수량": r["received_qty"],
                "입금기준액": r["receipt_amount"],
                "확인자": r.get("checked_by") or "",
                "택배사진": r.get("delivery_photo_url") or "",
                "명세서": r.get("statement_url") or "",
                "메모": r.get("memo") or "",
            }
            for r in rows
        ])
    return pd.DataFrame([
        {
            "입금일": r["payment_date"],
            "거래처": r["vendor_name"],
            "상품": r["product_name"],
            "입금액": r["amount"],
            "은행": r.get("bank_name") or "",
            "계좌번호": r.get("account_number") or "",
            "예금주": r.get("account_holder") or "",
            "입금자": r.get("paid_by") or "",
            "메모": r.get("memo") or "",
        }
        for r in rows
    ])



def page_history(engine, search: str):
    page_title("기록 찾기", "주문·입고·입금 기록을 검색해서 과거 이력을 확인합니다.")
    t1, t2, t3, t4 = st.tabs(["완료 주문", "전체 주문", "입고 이력", "입금 이력"])
    with t1:
        rows = fully_completed_items(engine, search=search)
        st.dataframe(history_df(rows, "orders"), use_container_width=True, hide_index=True)
    with t2:
        rows = list_order_items(engine, search=search)
        st.dataframe(history_df(rows, "orders"), use_container_width=True, hide_index=True)
    with t3:
        rows = list_receipt_history(engine, search=search)
        st.dataframe(history_df(rows, "receipts"), use_container_width=True, hide_index=True)
    with t4:
        rows = list_payment_history(engine, search=search)
        st.dataframe(history_df(rows, "payments"), use_container_width=True, hide_index=True)



def ensure_cart():
    st.session_state.setdefault("order_cart", [])



def page_new_order(engine):
    page_title("새 직거래 주문", "카카오톡으로 주문한 내용을 그 자리에서 등록합니다. 한 거래처의 여러 상품을 한 번에 담을 수 있습니다.")
    ensure_cart()
    vendor_rows = list_vendors(engine)
    if not vendor_rows:
        st.warning("먼저 거래처를 등록해 주세요.")
        return
    vendor_ids = [int(v["id"]) for v in vendor_rows]
    vendor_id = st.selectbox("거래처", vendor_ids, format_func=lambda x: next(v["name"] for v in vendor_rows if int(v["id"]) == int(x)), key="new_vendor")
    vendor = next(v for v in vendor_rows if int(v["id"]) == int(vendor_id))
    prev = st.session_state.get("_cart_vendor")
    if prev is not None and int(prev) != int(vendor_id) and st.session_state["order_cart"]:
        st.session_state["order_cart"] = []
        st.info("거래처가 바뀌어서 기존 주문목록을 비웠습니다.")
    st.session_state["_cart_vendor"] = int(vendor_id)
    a, b = st.columns(2)
    order_date = a.date_input("주문날짜", value=date.today())
    created_by = b.text_input("등록자", placeholder="예: 희선")
    chat_name = st.text_input("카카오톡방", value=vendor.get("chat_name") or "")
    order_memo = st.text_area("카톡 주문 메모", placeholder="출고 예정일, 거래명세서 안내, 확인해야 할 금액 등")
    st.markdown("#### 상품 담기")
    product_rows = list_products(engine, vendor_id=vendor_id)
    custom = st.checkbox("등록되지 않은 상품 직접 입력")
    if custom:
        product_id = None
        product_name = st.text_input("상품명")
        default_price = 0
    elif product_rows:
        pids = [int(p["id"]) for p in product_rows]
        product_id = st.selectbox("상품", pids, format_func=lambda x: next(p["name"] for p in product_rows if int(p["id"]) == int(x)))
        p = next(p for p in product_rows if int(p["id"]) == int(product_id))
        product_name = p["name"]
        default_price = int(p.get("default_unit_price") or 0)
    else:
        st.info("등록된 상품이 없습니다. 직접 입력을 선택해 주세요.")
        product_id = None
        product_name = ""
        default_price = 0
    c1, c2, c3 = st.columns(3)
    qty = c1.number_input("주문수량", min_value=1, step=1, value=1)
    price = c2.number_input("단가", min_value=0, step=100, value=default_price, key=f"price_{product_id or 'custom'}")
    c3.metric("상품 금액", money(int(qty) * int(price)))
    if int(price) == 0:
        st.caption("단가를 모르는 주문도 등록은 가능합니다. 다만 입고 처리 시 명세서 기준 입금액을 반드시 입력해야 합니다.")
    if st.button("＋ 주문목록에 담기", use_container_width=True):
        if not product_name.strip():
            st.error("상품명을 입력해 주세요.")
        else:
            st.session_state["order_cart"].append({
                "product_id": product_id,
                "product_name": product_name.strip(),
                "ordered_qty": int(qty),
                "unit_price": int(price),
            })
            rerun()
    cart = st.session_state["order_cart"]
    if not cart:
        st.markdown('<div class="info-note">아직 주문목록에 담긴 상품이 없습니다.</div>', unsafe_allow_html=True)
        return
    st.markdown("#### 이번 카톡 주문")
    for i, x in enumerate(cart):
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([2.4, 0.8, 1, 1.15])
            c1.write(f"**{x['product_name']}**")
            c2.write(f"{x['ordered_qty']}개")
            c3.write(money(x["unit_price"]) if x["unit_price"] else "단가 미등록")
            c4.write(f"**{money(x['ordered_qty'] * x['unit_price'])}**" if x["unit_price"] else "금액 확인 필요")
    total = sum(x["ordered_qty"] * x["unit_price"] for x in cart)
    st.markdown(f"### 확인 가능한 주문금액 · {money(total)}")
    d1, d2 = st.columns([1.2, 1.8])
    idx = d1.selectbox("삭제할 상품", list(range(len(cart))), format_func=lambda i: f"{i + 1}. {cart[i]['product_name']}")
    if d2.button("선택 상품 삭제", use_container_width=True):
        cart.pop(int(idx))
        rerun()
    if st.button("주문 등록 완료", type="primary", use_container_width=True):
        try:
            order_no = create_order(engine, order_date, vendor_id, cart, created_by=created_by, chat_name=chat_name, memo=order_memo)
            st.session_state["order_cart"] = []
            st.session_state["_flash"] = f"주문을 저장했습니다. 주문번호 {order_no}"
            request_page("orders")
        except ValueError as e:
            st.error(str(e))



def page_manage(engine):
    page_title("거래처 · 계좌 · 상품", "직거래 카톡방과 입금 계좌, 상품 기본 단가를 관리합니다.")
    t1, t2, t3 = st.tabs(["거래처 · 계좌", "상품 추가", "상품 단가 수정"])
    with t1:
        rows = list_vendors(engine, active_only=False)
        if rows:
            ids = [int(v["id"]) for v in rows]
            vid = st.selectbox("수정할 거래처", ids, format_func=lambda x: next(v["name"] for v in rows if int(v["id"]) == int(x)))
            v = next(v for v in rows if int(v["id"]) == int(vid))
            with st.form("vendor_edit"):
                st.write(f"**{v['name']}**")
                chat = st.text_input("기본 카카오톡방", value=v.get("chat_name") or "")
                c1, c2 = st.columns(2)
                bank = c1.text_input("은행", value=v.get("bank_name") or "")
                holder = c2.text_input("예금주", value=v.get("account_holder") or "")
                account = st.text_input("계좌번호", value=v.get("account_number") or "")
                memo = st.text_area("거래/입금 메모", value=v.get("payment_memo") or "")
                active = st.checkbox("사용 중", value=bool(v.get("is_active", True)))
                if st.form_submit_button("저장", type="primary", use_container_width=True):
                    update_vendor(engine, vid, chat, memo, bank, account, holder, active)
                    st.session_state["_flash"] = "거래처 정보를 저장했습니다."
                    rerun()
        with st.expander("＋ 새 거래처"):
            with st.form("vendor_add"):
                name = st.text_input("거래처명")
                chat = st.text_input("카톡방")
                c1, c2 = st.columns(2)
                bank = c1.text_input("은행")
                holder = c2.text_input("예금주")
                account = st.text_input("계좌번호")
                memo = st.text_area("메모")
                if st.form_submit_button("거래처 추가", type="primary"):
                    try:
                        add_vendor(engine, name, chat, memo, bank, account, holder)
                        st.session_state["_flash"] = "거래처를 추가했습니다."
                        rerun()
                    except ValueError as e:
                        st.error(str(e))
    with t2:
        vendors_ = list_vendors(engine)
        if vendors_:
            ids = [int(v["id"]) for v in vendors_]
            with st.form("product_add"):
                vid = st.selectbox("거래처", ids, format_func=lambda x: next(v["name"] for v in vendors_ if int(v["id"]) == int(x)))
                name = st.text_input("상품명")
                price = st.number_input("기본 단가", min_value=0, step=100, value=0)
                if st.form_submit_button("상품 추가", type="primary"):
                    try:
                        add_product(engine, vid, name, int(price))
                        st.session_state["_flash"] = "상품을 추가했습니다."
                        rerun()
                    except ValueError as e:
                        st.error(str(e))
    with t3:
        rows = list_products(engine, active_only=False)
        if rows:
            ids = [int(p["id"]) for p in rows]
            pid = st.selectbox("상품", ids, format_func=lambda x: next(f"{p['vendor_name']} · {p['name']}" for p in rows if int(p['id']) == int(x)))
            p = next(p for p in rows if int(p["id"]) == int(pid))
            with st.form("product_edit"):
                price = st.number_input("기본 단가", min_value=0, step=100, value=int(p.get("default_unit_price") or 0))
                active = st.checkbox("사용 중", value=bool(p.get("is_active", True)))
                if st.form_submit_button("저장", type="primary"):
                    update_product(engine, pid, int(price), active)
                    st.session_state["_flash"] = "상품 정보를 저장했습니다."
                    rerun()



def page_backup(engine, persistent: bool):
    page_title("백업 · 저장상태", "주문·입고·입금 기록 전체를 별도 파일로 백업할 수 있습니다.")
    if persistent:
        st.success("외부 PostgreSQL DB에 연결되어 있습니다. Streamlit 재배포와 별개로 기록이 유지됩니다.")
    else:
        st.error("현재 로컬 저장 모드입니다. 실제 운영 전 database_url을 연결해야 재배포 후에도 기록이 유지됩니다.")
    st.download_button(
        "전체 기록 JSON 백업",
        data=backup_json(engine),
        file_name=f"optima_backup_{date.today().isoformat()}.json",
        mime="application/json",
        type="primary",
    )



def sidebar(persistent: bool):
    st.session_state.setdefault("current_page", "orders")
    st.sidebar.markdown(
        '''
        <div class="brand-card">
            <div class="brand-top">
                <div class="logo-wrap">
                    <div class="logo-inner">
                        <div class="big">OWM</div>
                        <div class="small">ESTD</div>
                    </div>
                </div>
                <div class="brand-copy">
                    <div class="mini">OPTIMA WELLNESS</div>
                    <div class="museum">MUSEUM</div>
                    <div class="name">직거래 주문관리</div>
                    <div class="flow">카톡 주문 · 입고 확인 · 입금 관리</div>
                </div>
            </div>
        </div>
        ''',
        unsafe_allow_html=True,
    )
    search = st.sidebar.text_input("통합검색", placeholder="상품 · 거래처 · 주문번호 · 날짜", key="global_search")
    if st.sidebar.button("＋ 새 주문 등록", type="primary", use_container_width=True):
        st.session_state["current_page"] = "new_order"
        st.session_state.pop("admin_page", None)
        rerun()
    st.sidebar.markdown('<div class="side-label">업무</div>', unsafe_allow_html=True)
    current = st.session_state.get("current_page", "orders")
    for key, label, icon in WORK_MENU:
        active = current == key and not st.session_state.get("admin_page")
        if st.sidebar.button(f"{icon}  {label}", key=f"nav_{key}", type="primary" if active else "secondary", use_container_width=True):
            st.session_state["current_page"] = key
            st.session_state.pop("admin_page", None)
            rerun()
    st.sidebar.markdown('<div class="side-label">설정</div>', unsafe_allow_html=True)
    if st.sidebar.button("⚙️ 거래처 · 계좌 · 상품", use_container_width=True):
        st.session_state["admin_page"] = "manage"
        rerun()
    if st.sidebar.button("💾 백업 · 저장상태", use_container_width=True):
        st.session_state["admin_page"] = "backup"
        rerun()
    st.sidebar.divider()
    if persistent:
        st.sidebar.success("● 영구 저장 연결됨")
    else:
        st.sidebar.warning("● 로컬 저장 모드")
    return current, search



def main():
    st.set_page_config(page_title="옵티마 직거래 주문관리", page_icon="🌿", layout="wide", initial_sidebar_state="expanded")
    inject_css()
    database_url = secret_value("database_url") or os.getenv("DATABASE_URL", "")
    engine = get_engine(database_url)
    persistent = bool(database_url)
    choice, search = sidebar(persistent)
    flash = st.session_state.pop("_flash", None)
    if flash:
        st.success(flash)
    admin = st.session_state.get("admin_page")
    if admin == "manage":
        page_manage(engine)
        return
    if admin == "backup":
        page_backup(engine, persistent)
        return
    if choice == "orders":
        page_orders(engine, search)
    elif choice == "receipts":
        page_receipts(engine, search)
    elif choice == "payments":
        page_payments(engine, search)
    elif choice == "history":
        page_history(engine, search)
    elif choice == "new_order":
        page_new_order(engine)


if __name__ == "__main__":
    main()
