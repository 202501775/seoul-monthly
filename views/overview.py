import numpy as np
import pandas as pd
import streamlit as st

from utils.charts import (
    build_age_stacked_bar,
    build_overview_matrix_heatmap,
    build_seoul_map_heatmap,
    build_trend_chart,
)
from utils.data_loader import (
    AGE_ORDER,
    HOUSEHOLD_INFO,
    HOUSEHOLD_ORDER,
    METRIC_OPTIONS,
    aggregate_metrics,
    load_demand_gu_age,
    load_seoul_geojson,
    load_summary_gu_ym,
)


def render_overview(selected_years: list[int], selected_buildings: list[str], metric_label: str, stat_mode: str):
    metric_info = METRIC_OPTIONS[metric_label]
    metric_col = metric_info["prefix"]
    unit = metric_info["unit"]
    short_label = metric_info["short"]

    st.markdown(
        """
        <div class="hero-banner" style="background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 55%, #2563EB 100%);">
            <div class="hero-badge">공급(월세 실거래가 2021~2025) × 수요(KOSIS 연령·가구원수 2025)</div>
            <div class="hero-title">🏠 서울 월세 가격 · 주거 수요 통합 비교 대시보드</div>
            <div class="hero-subtitle">
                핵심 질문: <b>“서울시 25개 자치구의 월세 부담(공급)과 연령·가구원수별 주거 수요는 어떻게 맞물려 있을까?”</b><br>
                왼쪽 사이드바에서 1~4인가구 전용 페이지로 이동하면 연령대별 수요 지도 히트맵과 수요-가격 4분면 분석을 확인할 수 있습니다.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    df_all = load_summary_gu_ym()
    df_filt = df_all[
        df_all["연도"].isin(selected_years) & df_all["건물용도"].isin(selected_buildings)
    ].copy()
    demand_all = load_demand_gu_age()

    if df_filt.empty:
        st.warning("선택한 필터 조건에 해당하는 데이터가 없습니다. 사이드바에서 연도와 건물용도를 선택해 주세요.")
        return

    # 1) Household KPI Summary Cards (4 columns) — Supply + Demand combined!
    hh_agg = aggregate_metrics(df_filt, ["가구유형"], stat_mode=stat_mode)
    hh_map = {r["가구유형"]: r for _, r in hh_agg.iterrows()}
    demand_hh_totals = demand_all.groupby("가구유형")["가구수"].sum().to_dict()
    total_demand = sum(demand_hh_totals.values())

    cols = st.columns(4)
    for idx, hh in enumerate(HOUSEHOLD_ORDER):
        info = HOUSEHOLD_INFO[hh]
        row = hh_map.get(hh)
        hh_display = "4인가구 (4인이상)" if hh == "4인가구" else hh
        d_cnt = int(demand_hh_totals.get(hh, 0))
        d_share = d_cnt / total_demand * 100 if total_demand > 0 else 0
        with cols[idx]:
            if row is not None:
                st.markdown(
                    f"""
                    <div class="hh-card" style="border-top-color: {info['color']};">
                        <div class="hh-card-title">{info['icon']} {hh_display}</div>
                        <div class="hh-card-area">{info['area_label']}</div>
                        <div class="hh-card-price" style="color: {info['color']};">{row[metric_col]:,.1f} <span style="font-size:0.9rem;font-weight:600;color:#475569;">{unit}</span></div>
                        <div class="hh-card-meta">
                            보증금 {stat_mode}: <b>{row['보증금']:,.0f}만원</b> · 환산월세: <b>{row['환산월세']:,.1f}만원</b><br>
                            서울 수요(2025): <b>{d_cnt:,}가구</b> ({d_share:.1f}%)
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.info(f"{hh_display} 데이터 없음")

    # Dynamic overview insight
    if "1인가구" in hh_map and "4인가구" in hh_map:
        v1 = hh_map["1인가구"][metric_col]
        v4 = hh_map["4인가구"][metric_col]
        ratio = v4 / v1 if v1 > 0 else 0
        d1_2024 = int(demand_all[(demand_all["가구유형"] == "1인가구") & (demand_all["연령대"] == "20~24세")]["가구수"].sum())
        d1_2529 = int(demand_all[(demand_all["가구유형"] == "1인가구") & (demand_all["연령대"] == "25~29세")]["가구수"].sum())
        st.markdown(
            f"""
            <div class="insight-box">
                💡 <b>핵심 요약 ({min(selected_years)}~{max(selected_years)}년 · {stat_mode} 기준)</b>:
                서울 전체 <b>{short_label}</b>은 1인가구 <b>{v1:,.1f}{unit}</b>에서 4인가구(4인이상) <b>{v4:,.1f}{unit}</b>로
                약 <b>{ratio:.2f}배</b> 상승합니다. 한편 2025년 서울 1인가구 수요(약 170만 가구)에서는
                <b>20~24세 대학생({d1_2024:,}가구)</b>보다 <b>25~29세 사회초년생({d1_2529:,}가구)</b>이 <b>{d1_2529/max(d1_2024,1):.2f}배</b> 많아
                직주근접 월세 수요가 가격을 강하게 견인합니다.
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 2) Interactive Seoul Map Heatmap with Household Switcher
    st.markdown('<div class="section-title">🗺️ 서울 지도 위 가구별 월세 히트맵</div>', unsafe_allow_html=True)
    c_ctrl1, c_ctrl2 = st.columns([1.4, 1.6])
    with c_ctrl1:
        map_hh = st.radio(
            "지도에 표시할 가구 유형",
            ["전체 가구"] + HOUSEHOLD_ORDER,
            horizontal=True,
            key="overview_map_hh",
        )
    with c_ctrl2:
        map_mode = st.radio(
            "히트맵 표현 방식",
            ["자치구 경계 히트맵 (Choropleth)", "연속 열지도 히트맵 (Density)"],
            horizontal=True,
            key="overview_map_mode",
        )

    map_src = df_filt if map_hh == "전체 가구" else df_filt[df_filt["가구유형"] == map_hh]
    gu_agg = aggregate_metrics(map_src, ["자치구명"], stat_mode=stat_mode)
    geojson = load_seoul_geojson()

    fig_map = build_seoul_map_heatmap(
        gu_df=gu_agg,
        geojson=geojson,
        metric_col=metric_col,
        metric_label=f"{map_hh} {short_label} ({stat_mode})",
        unit=unit,
        map_mode=map_mode,
        colorscale="YlOrRd",
        height=520,
    )
    st.plotly_chart(fig_map, use_container_width=True)

    st.markdown("---")

    # 3) Demand Structure by Age x Household (KOSIS 2025)
    st.markdown('<div class="section-title">👥 가구 규모별 연령대 주거 수요 구조 (2025 KOSIS)</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-caption">대학생(20~24세)과 사회초년생(25~29세)을 분리한 7개 연령 구간별 가구 수요 구성입니다.</div>',
        unsafe_allow_html=True,
    )
    col_dem_l, col_dem_r = st.columns([1.15, 1.0])
    with col_dem_l:
        fig_age_stack = build_age_stacked_bar(demand_all, AGE_ORDER, height=370)
        st.plotly_chart(fig_age_stack, use_container_width=True)
    with col_dem_r:
        dem_rows = []
        for hh in HOUSEHOLD_ORDER:
            sub = demand_all[demand_all["가구유형"] == hh]
            gu_tot = sub.groupby("자치구명")["가구수"].sum().sort_values(ascending=False)
            top3 = ", ".join([f"{g}({v//1000:,}천)" for g, v in gu_tot.head(3).items()])
            age_tot = sub.groupby("연령대")["가구수"].sum()
            top_age = age_tot.idxmax()
            top_age_pct = age_tot.max() / age_tot.sum() * 100
            dem_rows.append(
                {
                    "가구유형": "4인이상" if hh == "4인가구" else hh,
                    "총 가구수(2025)": f"{int(sub['가구수'].sum()):,}",
                    "최대 연령층": f"{top_age} ({top_age_pct:.1f}%)",
                    "수요 TOP 3 자치구": top3,
                }
            )
        st.dataframe(pd.DataFrame(dem_rows), use_container_width=True, hide_index=True)
        st.info(
            "**1인가구 대학생(20-24세) vs 사회초년생(25-29세) 입지 차이**\n"
            "- **20~24세 TOP 3**: 관악구(15,622), **성북구(11,805), 동대문구(11,457)** → 대학가 밀집\n"
            "- **25~29세 TOP 3**: 관악구(42,354), **강서구(17,968), 동작구(16,825)** → 업무지구 통근권 이동"
        )

    st.markdown("---")

    # 4) Matrix Heatmap (25 Gu x 4 Households) + Yearly Trend Comparison
    col_left, col_right = st.columns([1.25, 1.0])

    with col_left:
        st.markdown('<div class="section-title">🔥 25개 자치구 × 가구유형 가격 히트맵 매트릭스</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="section-caption">각 자치구에서 1~4인가구로 커질수록 {short_label}({unit})이 어떻게 상승하는지 한눈에 비교합니다.</div>',
            unsafe_allow_html=True,
        )
        matrix_df = aggregate_metrics(df_filt, ["자치구명", "가구유형"], stat_mode=stat_mode)
        fig_matrix = build_overview_matrix_heatmap(matrix_df, metric_col, short_label, unit, height=640)
        st.plotly_chart(fig_matrix, use_container_width=True)

    with col_right:
        st.markdown('<div class="section-title">📈 연도별 가구유형 월세 추이 (2021~2025)</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="section-caption">전체 연도 흐름을 기준으로 가구 규모별 가격 상승 폭을 비교합니다.</div>',
            unsafe_allow_html=True,
        )
        df_bldg = df_all[df_all["건물용도"].isin(selected_buildings)]
        trend_hh = aggregate_metrics(df_bldg, ["연도", "가구유형"], stat_mode=stat_mode)
        trend_hh["연도_str"] = trend_hh["연도"].astype(str) + "년"
        fig_trend = build_trend_chart(
            trend_hh,
            x_col="연도_str",
            metric_col=metric_col,
            metric_label=short_label,
            unit=unit,
            color_col="가구유형",
            height=330,
        )
        st.plotly_chart(fig_trend, use_container_width=True)

        st.markdown('<div class="section-title">🏆 가구유형별 최고가 · 최저가 자치구 요약</div>', unsafe_allow_html=True)
        summary_rows = []
        for hh in HOUSEHOLD_ORDER:
            sub = matrix_df[matrix_df["가구유형"] == hh]
            if not sub.empty:
                top_r = sub.loc[sub[metric_col].idxmax()]
                bot_r = sub.loc[sub[metric_col].idxmin()]
                gap = top_r[metric_col] / bot_r[metric_col] if bot_r[metric_col] > 0 else 0
                summary_rows.append(
                    {
                        "가구유형": "4인이상" if hh == "4인가구" else hh,
                        "최고가 자치구": f"{top_r['자치구명']} ({top_r[metric_col]:,.1f})",
                        "최저가 자치구": f"{bot_r['자치구명']} ({bot_r[metric_col]:,.1f})",
                        "지역 격차": f"{gap:.2f}배",
                    }
                )
        if summary_rows:
            st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)


st.markdown("---")
st.caption(
    "⚠️ **데이터의 한계:** "
    "① 2025년 월세 파일은 3월(8건) 및 9-12월이 누락된 부분 집계치이며, "
    "② 실거래가에 거주 인원수가 없어 전용면적 구간을 대리 변수로 사용했습니다. "
    "③ KOSIS 가구 수는 2025년 단일 시점의 일반가구(자가·전세 포함) 기준입니다."
)
