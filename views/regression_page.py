import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.data_loader import load_scatter_sample


def _fit_ols(X_df: pd.DataFrame, y: np.ndarray):
    """numpy 기반 다중선형회귀(OLS) 적합"""
    X_mat = np.column_stack([np.ones(len(X_df)), X_df.to_numpy(dtype=float)])
    beta, _, _, _ = np.linalg.lstsq(X_mat, y, rcond=None)
    y_pred = X_mat @ beta

    n, p = len(y), X_df.shape[1]
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    adj_r2 = 1 - (1 - r2) * (n - 1) / max(n - p - 1, 1)
    rmse = float(np.sqrt(np.mean((y - y_pred) ** 2)))

    coef_s = pd.Series(beta[1:], index=X_df.columns)
    return float(beta[0]), coef_s, y_pred, float(r2), float(adj_r2), rmse


def render_regression_page(
    selected_years: list[int],
    selected_buildings: list[str],
):
    st.markdown(
        """
        <div class="hero-banner" style="background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 100%);">
            <div class="hero-badge">Multiple Linear Regression · OLS</div>
            <div class="hero-title">📐 다중선형회귀 기반 월세 결정요인 분석</div>
            <div class="hero-subtitle">임대면적·자치구(입지)·건물용도·연도를 동시에 통제하여 환산월세에 미치는 순수 영향력을 분리합니다.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    df = load_scatter_sample().copy()
    df = df[
        df["연도"].isin(selected_years)
        & df["건물용도"].isin(selected_buildings)
    ].dropna(subset=["환산월세", "임대면적", "연도", "자치구명", "건물용도"])

    if len(df) < 50:
        st.warning("회귀분석을 수행할 표본이 부족합니다. 사이드바 필터를 넓혀 주세요.")
        return

    # 기준(Reference) 범주 설정: 평균 환산월세가 가장 낮은 자치구 및 건물용도
    base_gu = df.groupby("자치구명")["환산월세"].mean().idxmin()
    base_bldg = df.groupby("건물용도")["환산월세"].mean().idxmin()

    # 더미 변수 생성 (기준 범주 제외)
    gu_dummies = pd.get_dummies(df["자치구명"], prefix="자치구", dtype=float)
    bldg_dummies = pd.get_dummies(df["건물용도"], prefix="용도", dtype=float)
    if f"자치구_{base_gu}" in gu_dummies.columns:
        gu_dummies = gu_dummies.drop(columns=[f"자치구_{base_gu}"])
    if f"용도_{base_bldg}" in bldg_dummies.columns:
        bldg_dummies = bldg_dummies.drop(columns=[f"용도_{base_bldg}"])

    year_base = int(df["연도"].min())
    X_df = pd.concat(
        [
            df[["임대면적"]].reset_index(drop=True),
            (df["연도"] - year_base).rename("경과연수").reset_index(drop=True),
            gu_dummies.reset_index(drop=True),
            bldg_dummies.reset_index(drop=True),
        ],
        axis=1,
    )
    y = df["환산월세"].to_numpy(dtype=float)

    intercept, coefs, y_pred, r2, adj_r2, rmse = _fit_ols(X_df, y)

    # 1. 핵심 지표 KPI
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("설명력 (R²)", f"{r2:.3f}", help="독립변수들이 환산월세 변동을 설명하는 비율")
    c2.metric("수정된 R² (Adj. R²)", f"{adj_r2:.3f}", help="변수 개수를 보정한 모델 설명력")
    c3.metric("면적 1㎡당 상승폭", f"+{coefs['임대면적']:.2f}만원", help="입지·건물용도·연도 통제 시 순수 면적 효과")
    c4.metric("평균 예측 오차 (RMSE)", f"{rmse:.1f}만원", help="실제 환산월세와 예측값 간 평균 오차")

    st.caption(
        f"※ 표본 수: **{len(df):,}건** | 기준 범주: 자치구 **{base_gu}**, 건물용도 **{base_bldg}**, 기준연도 **{year_base}년** "
        f"(연도 경과당 평균 **{coefs['경과연수']:+.2f}만원/년**)"
    )

    st.markdown("---")

    # 2. 자치구별 순수 입지 프리미엄 & 실제 vs 예측 산점도
    col_l, col_r = st.columns([1.15, 1.0])

    with col_l:
        st.markdown(f'<div class="section-title">🏙️ 자치구별 순수 입지 프리미엄 ({base_gu} 대비)</div>', unsafe_allow_html=True)
        st.caption("면적·건물용도·연도가 동일할 때, 오직 자치구(입지) 차이로 발생하는 환산월세 격차입니다.")
        gu_coefs = coefs[[c for c in coefs.index if c.startswith("자치구_")]]
        gu_prem = pd.DataFrame(
            {
                "자치구명": [c.replace("자치구_", "") for c in gu_coefs.index] + [base_gu],
                "입지프리미엄(만원)": list(gu_coefs.values) + [0.0],
            }
        ).sort_values("입지프리미엄(만원)", ascending=True)

        fig_prem = px.bar(
            gu_prem,
            x="입지프리미엄(만원)",
            y="자치구명",
            orientation="h",
            color="입지프리미엄(만원)",
            color_continuous_scale="Blues",
            height=520,
        )
        fig_prem.update_layout(coloraxis_showscale=False, margin=dict(l=10, r=15, t=10, b=10))
        st.plotly_chart(fig_prem, use_container_width=True)

    with col_r:
        st.markdown('<div class="section-title">🎯 실제 환산월세 vs 모델 예측값</div>', unsafe_allow_html=True)
        st.caption("점들이 빨간 대각선(y=x)에 가까울수록 모델의 예측 정확도가 높습니다.")
        plot_df = pd.DataFrame({"실제 환산월세": y, "예측 환산월세": y_pred})
        if len(plot_df) > 3000:
            plot_df = plot_df.sample(3000, random_state=42)

        max_val = float(np.percentile(y, 98))
        fig_fit = px.scatter(
            plot_df,
            x="실제 환산월세",
            y="예측 환산월세",
            opacity=0.35,
            color_discrete_sequence=["#2563EB"],
            height=520,
        )
        fig_fit.add_trace(
            go.Scatter(
                x=[0, max_val],
                y=[0, max_val],
                mode="lines",
                name="완벽 예측선 (y=x)",
                line=dict(color="#EF4444", dash="dash", width=2),
            )
        )
        fig_fit.update_layout(
            xaxis=dict(range=[0, max_val]),
            yaxis=dict(range=[0, max_val]),
            margin=dict(l=10, r=15, t=10, b=10),
        )
        st.plotly_chart(fig_fit, use_container_width=True)

    st.markdown("---")

    # 3. 인터랙티브 환산월세 예측기
    st.markdown('<div class="section-title">🧮 내 조건으로 예상 환산월세 계산해보기</div>', unsafe_allow_html=True)
    p1, p2, p3, p4 = st.columns(4)
    sel_gu = p1.selectbox("자치구 선택", sorted(df["자치구명"].unique()), key="reg_gu")
    sel_bldg = p2.selectbox("건물용도 선택", sorted(df["건물용도"].unique()), key="reg_bldg")
    sel_area = p3.slider("전용면적 (㎡)", min_value=15, max_value=120, value=33, step=1, key="reg_area")
    sel_yr = p4.selectbox("계약 연도", sorted(df["연도"].unique(), reverse=True), key="reg_yr")

    pred_val = (
        intercept
        + coefs["임대면적"] * sel_area
        + coefs["경과연수"] * (sel_yr - year_base)
        + coefs.get(f"자치구_{sel_gu}", 0.0)
        + coefs.get(f"용도_{sel_bldg}", 0.0)
    )
    pred_val = max(pred_val, 0.0)

    st.success(
        f"📌 **{sel_yr}년 · {sel_gu} · {sel_bldg} · {sel_area}㎡(약 {sel_area/3.3058:.1f}평)** 기준 "
        f"예상 환산월세는 약 **{pred_val:,.1f}만 원**입니다."
    )
    st.caption(
        "⚠️ **모델 한계:** 본 다중선형회귀는 층화 표본의 면적·자치구·건물용도·연도만 반영한 참고 모델입니다. "
        "실제 월세에 큰 영향을 미치는 역세권 거리, 건축연도(신축 여부), 층수, 관리비 등은 미반영되어 있습니다."
    )
