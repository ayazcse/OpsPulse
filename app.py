from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "raw"

st.set_page_config(page_title="OpsPulse | Operations Intelligence", page_icon="◉", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
:root { --ink:#eaf0ff; --muted:#8e9ab5; --panel:#111a2d; --line:rgba(148,163,184,.14); --cyan:#56d6e8; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background: radial-gradient(ellipse at 85% 0%, #192c4b 0%, #0a1020 42%, #080d19 100%); color:var(--ink); }
.block-container { max-width:1480px; padding-top:2rem; padding-bottom:3rem; }
h1,h2,h3 { font-family:'Space Grotesk',sans-serif !important; letter-spacing:-.04em; }
[data-testid="stSidebar"] { background:#0d1526; border-right:1px solid var(--line); }
[data-testid="stMetric"] { background:linear-gradient(145deg,rgba(22,35,59,.96),rgba(15,24,42,.96)); border:1px solid var(--line); border-radius:16px; padding:17px 18px; }
[data-testid="stMetricLabel"] { color:#9aa8c2 !important; font-size:12px; }
[data-testid="stMetricValue"] { color:#f4f7ff !important; font-family:'Space Grotesk',sans-serif; }
[data-testid="stMetricDelta"] { font-size:12px; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-color:var(--line); }
.stSelectbox label,.stMultiSelect label,.stDateInput label { color:#aebbd2 !important; }
.stTabs [data-baseweb="tab-list"] { gap:8px; }
.stTabs [data-baseweb="tab"] { background:#111a2d; border-radius:9px; padding:8px 16px; }
div[data-testid="stPlotlyChart"] { background:rgba(17,26,45,.72); border:1px solid var(--line); border-radius:15px; padding:8px; }
.op-eyebrow { color:#65d8e8; font-size:11px; letter-spacing:.18em; font-weight:700; text-transform:uppercase; }
.op-sub { color:#9aa8c2; font-size:14px; }
.op-card { background:linear-gradient(145deg,rgba(21,34,57,.96),rgba(13,22,39,.96)); border:1px solid var(--line); border-radius:16px; padding:18px 20px; }
.op-kicker { color:#8e9ab5; font-size:11px; text-transform:uppercase; letter-spacing:.12em; }
.op-value { color:#f5f8ff; font-family:'Space Grotesk'; font-size:25px; font-weight:700; margin-top:5px; }
.op-note { color:#9aa8c2; font-size:12px; margin-top:4px; }
</style>
""", unsafe_allow_html=True)

@st.cache_data(show_spinner="Loading operational data…")
def load_data():
    tickets = pd.read_csv(DATA/"fact_ticket.csv", low_memory=False)
    cats = pd.read_csv(DATA/"dim_category.csv")
    priorities = pd.read_csv(DATA/"dim_priority.csv")
    teams = pd.read_csv(DATA/"dim_team.csv")
    employees = pd.read_csv(DATA/"dim_employee.csv", usecols=["employee_id","full_name","team_id","designation","is_active"])
    tickets["created_ts"] = pd.to_datetime(tickets["created_ts"], errors="coerce")
    tickets["resolved_ts"] = pd.to_datetime(tickets["resolved_ts"], errors="coerce")
    tickets["resolution_hours"] = (tickets["resolved_ts"]-tickets["created_ts"]).dt.total_seconds()/3600
    tickets = tickets.merge(cats[["category_id","category_name"]],on="category_id",how="left")
    tickets = tickets.merge(priorities[["priority_id","priority_name"]],on="priority_id",how="left")
    tickets = tickets.merge(teams[["team_id","team_name","team_type"]],left_on="current_team_id",right_on="team_id",how="left")
    tickets = tickets.merge(employees[["employee_id","full_name"]],left_on="current_assignee_employee_id",right_on="employee_id",how="left",suffixes=("","_employee"))
    return tickets, employees, teams

tickets, employees, teams = load_data()
st.sidebar.markdown('<div class="op-eyebrow">OPSPULSE / CONTROL ROOM</div>', unsafe_allow_html=True)
st.sidebar.markdown("## Operations intelligence")
st.sidebar.caption("VaultServe Technologies · Synthetic demo environment")
page = st.sidebar.radio("WORKSPACE",["Executive Overview","SLA & Risk","Workforce Analytics","Customer Experience","Data Quality"],label_visibility="visible")
st.sidebar.divider()
min_d, max_d = tickets.created_ts.min().date(), tickets.created_ts.max().date()
date_range = st.sidebar.date_input("Reporting period", value=(min_d,max_d), min_value=min_d, max_value=max_d)
if isinstance(date_range,tuple) and len(date_range)==2:
    start_date,end_date=date_range
else:
    start_date,end_date=min_d,max_d
team_options=sorted(tickets.team_name.dropna().unique())
priority_options=sorted(tickets.priority_name.dropna().unique())
selected_teams=st.sidebar.multiselect("Operational teams",team_options,default=team_options)
selected_priorities=st.sidebar.multiselect("Ticket priorities",priority_options,default=priority_options)
channels=sorted(tickets.channel.dropna().unique())
selected_channels=st.sidebar.multiselect("Channels",channels,default=channels)
mask=tickets.created_ts.dt.date.between(start_date,end_date)
if selected_teams: mask &= tickets.team_name.isin(selected_teams)
if selected_priorities: mask &= tickets.priority_name.isin(selected_priorities)
if selected_channels: mask &= tickets.channel.isin(selected_channels)
df=tickets.loc[mask].copy()
st.sidebar.divider()
st.sidebar.caption(f"Showing {len(df):,} of {len(tickets):,} tickets")
st.sidebar.caption("All records are synthetic and reproducible.")

st.markdown('<div class="op-eyebrow">OPERATIONS PERFORMANCE / LIVE ANALYTICS</div>',unsafe_allow_html=True)
st.title("OpsPulse")
st.markdown('<div class="op-sub">A unified command view of service performance, workforce capacity and customer outcomes.</div>',unsafe_allow_html=True)
st.write("")
if df.empty:
    st.warning("No records match the selected filters. Expand the reporting period or selections.")
    st.stop()

total=len(df)
evaluated=df.sla_breached.notna().sum()
breach_rate=df.sla_breached.mean()*100 if evaluated else 0
resolved=df.resolved_ts.notna().sum()
avg_resolution=df.resolution_hours.dropna().mean()
open_tickets=total-resolved
c1,c2,c3,c4,c5=st.columns(5)
c1.metric("Tickets in scope",f"{total:,}")
c2.metric("SLA breach rate",f"{breach_rate:.1f}%",help=f"Share of evaluated tickets flagged as SLA breached ({evaluated:,} evaluated; null SLA outcomes excluded).")
c3.metric("Resolved tickets",f"{resolved:,}",f"{resolved/total*100:.1f}% of scope")
c4.metric("Avg. resolution time",f"{avg_resolution:.1f} hrs" if pd.notna(avg_resolution) else "—")
c5.metric("Unresolved",f"{open_tickets:,}")
st.write("")

if page=="Executive Overview":
    left,right=st.columns([1.55,1])
    with left:
        st.subheader("Ticket demand · monthly")
        trend=df.assign(month=df.created_ts.dt.to_period("M").dt.to_timestamp()).groupby("month").size().reset_index(name="tickets")
        fig=px.area(trend,x="month",y="tickets",template="plotly_dark",color_discrete_sequence=["#55d6e8"])
        fig.update_traces(line_width=2,fillcolor="rgba(85,214,232,.13)")
        fig.update_layout(height=330,margin=dict(l=12,r=12,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis_title="",yaxis_title="Tickets")
        st.plotly_chart(fig,use_container_width=True)
    with right:
        st.subheader("SLA performance by priority")
        p=df.groupby("priority_name",dropna=False).agg(tickets=("ticket_id","count"),breach=("sla_breached","mean")).reset_index()
        p["breach_pct"]=p.breach*100
        fig=px.bar(p.sort_values("priority_name"),x="priority_name",y="breach_pct",text=p.sort_values("priority_name").breach_pct.round(1),color="breach_pct",color_continuous_scale=["#39b8ca","#f0b35b","#f06b78"],template="plotly_dark")
        fig.update_traces(texttemplate="%{text}%",textposition="outside")
        fig.update_layout(height=330,margin=dict(l=8,r=8,t=20,b=8),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis_title="",yaxis_title="Breach rate (%)",coloraxis_showscale=False)
        st.plotly_chart(fig,use_container_width=True)
    a,b=st.columns(2)
    with a:
        st.subheader("Operational load by team")
        team=df.groupby("team_name").agg(tickets=("ticket_id","count"),breach_rate=("sla_breached","mean")).reset_index().sort_values("tickets",ascending=False).head(12)
        fig=px.bar(team.sort_values("tickets"),x="tickets",y="team_name",orientation="h",color="breach_rate",color_continuous_scale="Tealrose",template="plotly_dark")
        fig.update_layout(height=390,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis_title="Tickets",yaxis_title="",coloraxis_showscale=False)
        st.plotly_chart(fig,use_container_width=True)
    with b:
        st.subheader("Ticket mix by category")
        cat=df.groupby("category_name").size().reset_index(name="tickets").sort_values("tickets",ascending=False).head(9)
        fig=px.pie(cat,names="category_name",values="tickets",hole=.62,template="plotly_dark",color_discrete_sequence=px.colors.qualitative.Safe)
        fig.update_layout(height=390,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",legend_title_text="")
        st.plotly_chart(fig,use_container_width=True)
elif page=="SLA & Risk":
    st.subheader("Service-level risk monitor")
    left,right=st.columns(2)
    with left:
        byteam=df.groupby("team_name").agg(tickets=("ticket_id","count"),breach_rate=("sla_breached","mean")).reset_index()
        byteam["Breach rate (%)"]=byteam.breach_rate*100
        fig=px.bar(byteam.sort_values("Breach rate (%)"),x="Breach rate (%)",y="team_name",orientation="h",color="Breach rate (%)",color_continuous_scale=["#3ac8d7","#e9a65c","#f06b78"],template="plotly_dark",hover_data=["tickets"])
        fig.update_layout(height=500,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",yaxis_title="",coloraxis_showscale=False)
        st.plotly_chart(fig,use_container_width=True)
    with right:
        st.markdown("#### Breach trend")
        monthly=df.assign(month=df.created_ts.dt.to_period("M").dt.to_timestamp()).groupby("month").sla_breached.mean().mul(100).reset_index(name="breach_pct")
        fig=px.line(monthly,x="month",y="breach_pct",markers=True,template="plotly_dark",color_discrete_sequence=["#f0ad66"])
        fig.update_layout(height=260,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis_title="",yaxis_title="Breach (%)")
        st.plotly_chart(fig,use_container_width=True)
        st.markdown("#### Risk by channel")
        ch=df.groupby("channel").sla_breached.mean().mul(100).sort_values(ascending=False).reset_index(name="breach_pct")
        fig=px.bar(ch,x="channel",y="breach_pct",template="plotly_dark",color_discrete_sequence=["#58c8d8"])
        fig.update_layout(height=210,margin=dict(l=10,r=10,t=10,b=5),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis_title="",yaxis_title="Breach (%)")
        st.plotly_chart(fig,use_container_width=True)
    st.subheader("Priority exposure")
    priority_table=df.groupby("priority_name").agg(Tickets=("ticket_id","count"),Breach_rate=("sla_breached",lambda s:f"{s.mean()*100:.1f}%"),Avg_resolution_hours=("resolution_hours","mean")).reset_index().rename(columns={"Breach_rate":"Breach rate","Avg_resolution_hours":"Avg resolution (hrs)"})
    st.dataframe(priority_table,use_container_width=True,hide_index=True)
elif page=="Workforce Analytics":
    st.subheader("Workforce capacity & allocation")
    try:
        work=pd.read_csv(DATA/"fact_employee_workload.csv",low_memory=False)
        work=work.merge(employees[["employee_id","full_name","team_id"]],on="employee_id",how="left").merge(teams[["team_id","team_name"]],on="team_id",how="left")
        work=work[work.team_name.isin(selected_teams)] if selected_teams else work.iloc[0:0]
        work["date"]=pd.to_datetime(work.date_key.astype(str),format="%Y%m%d",errors="coerce")
        work=work[work.date.dt.date.between(start_date,end_date)]
        x,y,z=st.columns(3)
        x.metric("Employees represented",f"{work.employee_id.nunique():,}")
        y.metric("Tickets assigned",f"{work.tickets_assigned_during_day.sum():,.0f}")
        z.metric("Tickets resolved",f"{work.tickets_resolved_during_day.sum():,.0f}")
        a,b=st.columns(2)
        with a:
            w=work.groupby("team_name").tickets_assigned_during_day.sum().sort_values(ascending=False).head(12).reset_index()
            fig=px.bar(w,x="tickets_assigned_during_day",y="team_name",orientation="h",template="plotly_dark",color_discrete_sequence=["#59d1df"])
            fig.update_layout(height=420,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis_title="Assigned tickets",yaxis_title="")
            st.plotly_chart(fig,use_container_width=True)
        with b:
            load=work.groupby("full_name").agg(assigned=("tickets_assigned_during_day","sum"),resolved=("tickets_resolved_during_day","sum"),hours=("hours_logged","mean")).sort_values("assigned",ascending=False).head(15).reset_index()
            fig=px.bar(load,x="assigned",y="full_name",orientation="h",template="plotly_dark",color="hours",color_continuous_scale="Tealrose",hover_data=["resolved","hours"])
            fig.update_layout(height=420,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis_title="Assigned tickets",yaxis_title="",coloraxis_showscale=False)
            st.plotly_chart(fig,use_container_width=True)
        st.caption("Workload measures are aggregated from daily employee activity records; they are not a performance rating.")
    except Exception as e:
        st.error(f"Workforce data could not be loaded: {e}")
elif page=="Customer Experience":
    st.subheader("Voice of the customer")
    try:
        csat=pd.read_csv(DATA/"fact_customer_satisfaction.csv",low_memory=False)
        csat=csat[csat.ticket_id.isin(df.ticket_id)]
        scores=csat.dropna(subset=["csat_score"]).copy()
        a,b,c=st.columns(3)
        a.metric("Surveys sent",f"{len(csat):,}")
        b.metric("Responses",f"{len(scores):,}",f"{len(scores)/max(len(csat),1)*100:.1f}% response rate")
        c.metric("Average CSAT",f"{scores.csat_score.mean():.2f} / 5")
        l,r=st.columns(2)
        with l:
            dist=scores.csat_score.value_counts().sort_index().reset_index()
            dist.columns=["Score","Responses"]
            fig=px.bar(dist,x="Score",y="Responses",text="Responses",template="plotly_dark",color="Score",color_continuous_scale="Tealrose")
            fig.update_layout(height=350,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",coloraxis_showscale=False)
            st.plotly_chart(fig,use_container_width=True)
        with r:
            merged=scores.merge(df[["ticket_id","resolution_hours","reopen_count","is_escalated"]],on="ticket_id",how="inner")
            merged["Resolution band"]=pd.cut(merged.resolution_hours,[-1,4,12,24,48,1e6],labels=["0–4h","4–12h","12–24h","24–48h","48h+"])
            band=merged.groupby("Resolution band",observed=True).csat_score.mean().reset_index()
            fig=px.line(band,x="Resolution band",y="csat_score",markers=True,template="plotly_dark",color_discrete_sequence=["#5bd2e2"])
            fig.update_layout(height=350,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",yaxis_title="Average CSAT",xaxis_title="")
            st.plotly_chart(fig,use_container_width=True)
    except Exception as e:
        st.error(f"Customer satisfaction data could not be loaded: {e}")
else:
    st.subheader("Data quality observability")
    checks=pd.DataFrame([
        ["Ticket ID",int(df.ticket_id.isna().sum()),"Primary key completeness"],
        ["Ticket number",int(df.ticket_number.isna().sum()),"Business identifier completeness"],
        ["Created timestamp",int(df.created_ts.isna().sum()),"Event timestamp completeness"],
        ["First response timestamp",int(df.first_response_ts.isna().sum()),"Expected nulls are tracked"],
        ["Resolution timestamp",int(df.resolved_ts.isna().sum()),"Open tickets may be unresolved"],
        ["SLA policy",int(df.sla_policy_id.isna().sum()),"Missing policy assignments"],
        ["Assignee",int(df.current_assignee_employee_id.isna().sum()),"Unassigned ticket records"],
    ],columns=["Field","Null records","Interpretation"])
    st.dataframe(checks,use_container_width=True,hide_index=True)
    dup=int(df.ticket_number.duplicated(keep=False).sum())
    a,b,c=st.columns(3)
    a.metric("Rows analysed",f"{len(df):,}")
    b.metric("Duplicate ticket numbers",f"{dup:,}")
    c.metric("Missing SLA policy",f"{df.sla_policy_id.isna().sum():,}")
    st.info("The source dataset intentionally contains injected data-quality defects for analysis practice. Missing values and duplicate business identifiers should be investigated, not silently overwritten.")

st.divider()
st.markdown('<div class="op-sub">OPSPULSE · Decision support for service operations · Dataset is fully synthetic · Built for analytical demonstration</div>',unsafe_allow_html=True)
