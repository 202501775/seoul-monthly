import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.charts import apply_base_layout
from utils.data_loader import load_metadata


def render_methodology():
    meta = load_metadata()

    st.markdown(
        """
        <div class="hero-banner" style="background: linear-gradient(135deg, #334155 0%, #475569 60%, #64748B 100%);">
            <div class="hero-badge">공급(실거래가) · 수요(KOSIS 인구총조사) · 전처리 · 분석의 한계</div>
            <div class="hero-title">📋 데이터 출처 및 분석 방법론</div>
            <div class="hero-subtitle">
                공공데이터 2종(월세 실거래가 + 가구원수·연령별 가구수)의 집계 기준과 해석 시 유의점을 투명하게 공개합니다.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("공급 원본 전체 행 수", f"{meta['raw_total_rows']:,}건", "2021~2025 전월세")
    with c2:
        st.metric("공급 최종 월세 데이터", f"{meta['cleaned_wolse_rows']:,}건", "이상치·결측 정제 완료")
    with c3:
        st.metric("수요 대상 가구수 (2025)", f"{meta.get('demand_total_households', 4193847):,}가구", "서울 25개 자치구 (15세+)")
    with c4:
        st.metric("연령 × 가구 세분화", "7개 연령 × 4개 가구", "28개 수요 세그먼트")

    st.markdown("---")

    col_a, col_b = st.columns([1.1, 1.0])
    with col_a:
        st.markdown("### 1. 데이터 출처 및 전처리 기준")
        st.markdown(
            """
            * **공급 데이터 (가격·거래량)**: 서울 열린데이터광장 · 국토교통부 실거래가 공개시스템 「서울특별시 부동산 전월세가 정보 (2021~2025)」
              - `전월세구분 == "월세"` 추출, 극단 오기입 제외 (`월세` 1~3,000만원, `면적` 10~300㎡, `보증금` 0~50억 원)
              - 웹 배포 성능을 위해 자치구·연월·가구유형·건물용도별로 사전 집계(gzip 압축)
            * **수요 데이터 (가구 수)**: KOSIS 국가통계포털 · 통계청 인구총조사 「가구주의 연령 및 가구원수별 가구(일반가구) - 시군구 (`DT_1JC1511`, 2025년)」
              - 서울특별시 25개 자치구 전체 추출, 통계청 비공개 마스킹(`X`) 셀은 `0` 처리, `15세 미만` 소수 가구 제외
              - `4인 이상`은 `4인 + 5인 + 6인 + 7인 이상` 가구를 합산해 4인가구(4인이상)로 매칭
            """
        )

        st.markdown("### 2. 가구유형 면적 및 연령대 분류 기준")
        hh_table = pd.DataFrame(
            [
                {"가구유형": "1인가구", "공급 전용면적 기준": "33㎡ 이하 (~10평)", "수요 가구원수": "1인 가구", "2025 수요": f"{meta.get('demand_household_totals', {}).get('1인가구', 0):,}가구"},
                {"가구유형": "2인가구", "공급 전용면적 기준": "33~50㎡ (10~15평)", "수요 가구원수": "2인 가구", "2025 수요": f"{meta.get('demand_household_totals', {}).get('2인가구', 0):,}가구"},
                {"가구유형": "3인가구", "공급 전용면적 기준": "50~75㎡ (15~23평)", "수요 가구원수": "3인 가구", "2025 수요": f"{meta.get('demand_household_totals', {}).get('3인가구', 0):,}가구"},
                {"가구유형": "4인가구 (4인이상)", "공급 전용면적 기준": "75㎡ 초과 (23평+)", "수요 가구원수": "4인 이상 합산", "2025 수요": f"{meta.get('demand_household_totals', {}).get('4인가구', 0):,}가구"},
            ]
        )
        st.dataframe(hh_table, use_container_width=True, hide_index=True)

        st.markdown(
            """
            * **7개 연령대 구분 근거**: KOSIS 공식 5세 단위 경계를 유지하면서 대학생과 사회초년생(직장인)을 명확히 구분하기 위해
              `15~19세`, **`20~24세(대학생 중심)`**, **`25~29세(사회초년생)`**, `30~39세`, `40~49세`, `50~59세`, `60세 이상`으로 재집계했습니다.
            """
        )

    with col_b:
        st.markdown("### 3. 주요 지표 정의")
        st.markdown(
            r"""
            * **명목 월세 (만원)**: 계약서상 매월 납부하는 순수 임대료
            * **환산월세 (만원)**: 보증금 규모 차이를 보정하기 위해 연 5% 전월세전환율을 적용한 실질 월 주거비용
              $$\text{환산월세} = \text{월세} + \frac{\text{보증금} \times 0.05}{12}$$
            * **3.3㎡(평)당 월세 (만원/평)**: 면적 차이를 보정한 단위 면적당 임대료
            * **중앙값 vs 평균**: 고가 주택의 영향(오른쪽 꼬리 분포)을 줄이기 위해 **중앙값(Median)**을 기본값으로 제공합니다.
            """
        )

        st.markdown("### 4. 2025년 월세 부분 수집 현황 및 분석의 한계")
        m25 = meta.get("month_2025_counts", {})
        months = list(range(1, 13))
        counts = [m25.get(str(m), 0) for m in months]
        colors = ["#2563EB" if c >= 1000 else "#CBD5E1" for c in counts]
        fig_m25 = go.Figure(
            go.Bar(
                x=[f"{m}월" for m in months],
                y=counts,
                marker_color=colors,
                text=[f"{c:,}" if c > 0 else "미수집" for c in counts],
                textposition="outside",
                textfont=dict(size=10),
            )
        )
        fig_m25.update_yaxes(title_text="거래 건수 (건)", gridcolor="#F1F5F9", range=[0, max(counts) * 1.2])
        fig_m25.update_xaxes(title_text="2025년 계약월")
        st.plotly_chart(apply_base_layout(fig_m25, height=250), use_container_width=True)

        st.warning(
            "**해석 시 유의사항 (데이터의 한계)**\n"
            "1. **2025년 월세 부분 집계**: 제공된 2025년 분할 CSV(`part03, 04, 05, 07, 08`)에는 3월(8건)과 9~12월 데이터가 누락되어 있어, 2025년 거래량은 연간 총량이 아닌 부분 집계치입니다.\n"
            "2. **수요 시점 및 점유형태**: KOSIS 가구 수요는 2025년 단일 시점의 전체 일반가구(자가·전세·월세 포함) 수이므로, 월세 수요의 대리 지표로 해석해야 합니다.\n"
            "3. **전용면적 기반 대리 변수**: 실거래가에는 실제 거주 인원이 기록되지 않아 전용면적 구간으로 가구 규모를 추정했으며, 관리비·역세권 등 세부 요인은 원천 데이터에 미포함되어 있습니다."
        )
