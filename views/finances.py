import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import PALETTE
from styles import fmt_k, kpi_card, progress_bar, style_plotly


def render(ctx: dict) -> None:
    goals_df = ctx["goals_df"]
    monthly_df = ctx["monthly_df"]
    accounts_df = ctx["accounts_df"]
    tbills_df = ctx["tbills_df"]
    inv_df = ctx["inv_df"]
    tx_df = ctx["tx_df"]
    total_saved = ctx["total_saved"]
    total_target = ctx["total_target"]
    remaining = ctx["remaining"]
    pct_done = ctx["pct_done"]
    k100_note = ctx["k100_note"]

    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(kpi_card("Overall Saved", fmt_k(total_saved), f"{pct_done:.1f}% of target", "pill-green"), unsafe_allow_html=True)
    c2.markdown(kpi_card("Remaining to Target", fmt_k(remaining), f"Goal {fmt_k(total_target)}", "pill-indigo"), unsafe_allow_html=True)
    c3.markdown(kpi_card("Jan–Feb Outflow Cap", "K10,000", "Incl. K2,300 investments", "pill-amber"), unsafe_allow_html=True)
    c4.markdown(kpi_card("Goals Allocation", "K6,900/mo", "Living ≈ K2,683/mo", "pill-pink"), unsafe_allow_html=True)

    st.markdown(
        progress_bar(
            f"K100,000 Overall Progress{k100_note}",
            f"{fmt_k(total_saved)} / {fmt_k(total_target)} ({pct_done:.1f}%)",
            pct_done,
        ),
        unsafe_allow_html=True,
    )

    if not goals_df.empty:
        col_l, col_r = st.columns([1.05, 1.25])
        with col_l:
            fig_split = px.pie(
                goals_df,
                names="Goal",
                values="Target (K)",
                hole=0.58,
                title="Target Split (K100,000 Goal)",
                color_discrete_sequence=PALETTE,
            )
            fig_split.update_traces(
                textposition="inside",
                textinfo="percent",
                hovertemplate="<b>%{label}</b><br>Target: K%{value:,.0f} (%{percent})<extra></extra>",
                marker=dict(line=dict(color="#0f172a", width=2)),
            )
            fig_split.add_annotation(
                text=f"<b>{fmt_k(total_target)}</b><br><span style='font-size:11px;color:#94a3b8'>Total Goal</span>",
                x=0.5,
                y=0.5,
                font=dict(size=16, color="#f8fafc"),
                showarrow=False,
            )
            fig_split = style_plotly(fig_split, 380, legend_top=False)
            fig_split.update_layout(margin=dict(l=16, r=140, t=48, b=20))
            st.plotly_chart(fig_split, use_container_width=True)

        with col_r:
            g_sorted = goals_df.sort_values("Target (K)", ascending=True)
            fig_prog = go.Figure()
            fig_prog.add_trace(
                go.Bar(
                    y=g_sorted["Goal"],
                    x=g_sorted["Target (K)"],
                    name="Target",
                    orientation="h",
                    marker=dict(color="rgba(148,163,184,0.28)", line=dict(color="rgba(148,163,184,0.45)", width=1)),
                    hovertemplate="<b>%{y}</b><br>Target: K%{x:,.0f}<extra></extra>",
                )
            )
            fig_prog.add_trace(
                go.Bar(
                    y=g_sorted["Goal"],
                    x=g_sorted["Total Saved (K)"],
                    name="Saved",
                    orientation="h",
                    marker=dict(color="#10b981"),
                    hovertemplate="<b>%{y}</b><br>Saved: K%{x:,.0f}<extra></extra>",
                )
            )
            fig_prog.update_layout(title="Saved vs. Target by Goal", barmode="overlay", xaxis_title="", yaxis_title="", xaxis=dict(tickprefix="K"))
            st.plotly_chart(style_plotly(fig_prog, 380, legend_top=True), use_container_width=True)

    if not monthly_df.empty:
        st.markdown('<div class="section-title">Monthly Allocation & Savings Rate</div>', unsafe_allow_html=True)
        mc1, mc2 = st.columns([1.45, 1.0])
        with mc1:
            stack_cols = [c for c in ["Expenses (K)", "Savings Goals (K)", "Treasury Bills (K)", "Emergency Fund (K)", "NAPSA (K)"] if c in monthly_df.columns]
            m_long = monthly_df.melt(id_vars=["Month"], value_vars=stack_cols, var_name="Category", value_name="Amount (K)")
            fig_m = px.bar(
                m_long,
                x="Month",
                y="Amount (K)",
                color="Category",
                barmode="stack",
                title="Monthly Breakdown (Full Investment Split)",
                color_discrete_map={
                    "Expenses (K)": "#f59e0b",
                    "Savings Goals (K)": "#10b981",
                    "Treasury Bills (K)": "#6366f1",
                    "Emergency Fund (K)": "#06b6d4",
                    "NAPSA (K)": "#a855f7",
                },
            )
            fig_m.update_layout(xaxis_title="", yaxis_title="", yaxis=dict(tickprefix="K"))
            st.plotly_chart(style_plotly(fig_m, 360, legend_top=True), use_container_width=True)
        with mc2:
            fig_sr = px.line(monthly_df, x="Month", y="Savings Rate %", markers=True, title="Savings + Investment Rate (%)", color_discrete_sequence=["#22d3ee"])
            fig_sr.update_yaxes(range=[0, 100], ticksuffix="%")
            fig_sr.update_layout(xaxis_title="", yaxis_title="", showlegend=False)
            st.plotly_chart(style_plotly(fig_sr, 360, legend_top=True), use_container_width=True)

    c_a, c_b = st.columns(2)
    with c_a:
        st.markdown('<div class="section-title">Accounts Breakdown</div>', unsafe_allow_html=True)
        if not accounts_df.empty:
            name_col = "Account" if "Account" in accounts_df.columns else accounts_df.columns[0]
            if "Current Balance (K)" in accounts_df.columns:
                fig_acc = px.pie(accounts_df[accounts_df["Current Balance (K)"] > 0], names=name_col, values="Current Balance (K)", hole=0.52, color_discrete_sequence=PALETTE)
                fig_acc.update_traces(textinfo="percent", marker=dict(line=dict(color="#0f172a", width=2)))
                fig_acc = style_plotly(fig_acc, 280, legend_top=False)
                fig_acc.update_layout(margin=dict(l=12, r=135, t=24, b=16))
                st.plotly_chart(fig_acc, use_container_width=True)
            cols = [c for c in ["Account", "Type", "Current Balance (K)", "Purpose / Notes"] if c in accounts_df.columns]
            st.dataframe(
                accounts_df[cols],
                use_container_width=True,
                hide_index=True,
                column_config={"Current Balance (K)": st.column_config.NumberColumn("Balance", format="K%.2f")},
            )
    with c_b:
        st.markdown('<div class="section-title">Treasury Bills & Investments</div>', unsafe_allow_html=True)
        if not tbills_df.empty:
            st.dataframe(tbills_df, use_container_width=True, hide_index=True)
        if not inv_df.empty:
            st.dataframe(inv_df, use_container_width=True, hide_index=True)

    if not tx_df.empty:
        with st.expander(f"Recent Savings Transactions ({len(tx_df)} records)", expanded=False):
            search_q = st.text_input("Filter transactions", placeholder="Search note, account, or goal...")
            show_tx = tx_df.copy()
            if search_q:
                mask = show_tx.astype(str).apply(lambda r: r.str.contains(search_q, case=False, na=False)).any(axis=1)
                show_tx = show_tx[mask]
            st.dataframe(show_tx, use_container_width=True, hide_index=True)
