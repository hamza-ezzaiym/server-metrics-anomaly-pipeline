"""Dashboard Streamlit : métrique, incidents réels et alertes levées."""
import plotly.graph_objects as go
import streamlit as st

from anomaly_pipeline import db

st.set_page_config(page_title="Anomalies serveurs", layout="wide")
st.title("Détection d'anomalies sur métriques serveurs")

with db.connect() as conn:
    evaluations = db.query(conn, "SELECT * FROM evaluations ORDER BY f1 DESC")
    if evaluations.empty:
        st.warning("Aucun résultat : lancer « anomaly-pipeline run ».")
        st.stop()
    names = db.query(  # séries de test d'abord, puis les mieux détectées par le meilleur détecteur
        conn,
        """SELECT s.name FROM series s LEFT JOIN alert_details a
           ON a.name = s.name AND a.detector = %s
           GROUP BY s.name, s.split
           ORDER BY s.split DESC, count(*) FILTER (WHERE a.is_true_alert) DESC, s.name""",
        (evaluations["detector"].iloc[0],),
    )["name"]
    left, right = st.columns(2)
    name = left.selectbox("Série", names)
    detector = right.selectbox("Détecteur", evaluations["detector"])
    points = db.query(
        conn,
        """SELECT ts, value FROM measurements m JOIN series s ON s.id = m.series_id
           WHERE name = %s ORDER BY ts""",
        (name,),
    )
    incidents = db.query(
        conn,
        """SELECT starts_at, ends_at FROM incidents i JOIN series s ON s.id = i.series_id
           WHERE name = %s""",
        (name,),
    )
    alerts = db.query(
        conn,
        """SELECT starts_at, ends_at, max_score, is_true_alert FROM alert_details
           WHERE name = %s AND detector = %s ORDER BY starts_at""",
        (name, detector),
    )

row = evaluations.set_index("detector").loc[detector]
a, b, c = st.columns(3)
a.metric("Incidents détectés (test)", f"{int(row.detected)} / {int(row.incidents)}")
b.metric("Fausses alertes par jour et par série", f"{row.false_alerts_per_day:.2f}")
c.metric("F1 (test)", f"{row.f1:.2f}", f"{row.f1 - row.random_f1:+.2f} par rapport au hasard")

fig = go.Figure(
    go.Scatter(x=points["ts"], y=points["value"], name="Mesure", line={"color": "#2a78d6"})
)
for w in incidents.itertuples():
    fig.add_vrect(x0=w.starts_at, x1=w.ends_at, fillcolor="#eda100", opacity=0.25, line_width=0)
marks = points.merge(alerts, left_on="ts", right_on="starts_at")
fig.add_scatter(
    x=marks["ts"], y=marks["value"], mode="markers", name="Début d'alerte",
    marker={"color": "#d03b3b", "size": 10, "symbol": "x"},
)
fig.update_layout(height=450, margin={"t": 20, "b": 20}, yaxis_title="Valeur")
st.plotly_chart(fig)
st.caption("Zones orange : incidents annotés dans le jeu de données.")
st.dataframe(alerts, hide_index=True)
