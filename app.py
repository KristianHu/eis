import pandas as pd
import streamlit as st
import altair as alt
import mycode_v02 as m2
import mycode_v05 as m5

st.set_page_config(page_title="Wärmepumpe + Eisspeicher", page_icon="🧊", layout="wide")

st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 1.9rem; }
[data-testid="stMetricValue"] > div { white-space: normal; overflow: visible; text-overflow: clip; }
[data-testid="stColumn"] [data-testid="stColumn"] [data-testid="stMetricValue"],
[data-testid="column"] [data-testid="column"] [data-testid="stMetricValue"] { font-size: 1.35rem; }
[data-testid="stMetricLabel"] p { font-size: 0.85rem; }
</style>
""", unsafe_allow_html=True)

FARBEN = {
    # Wärmepumpe (Blau): Strom dunkel, Kondensator (Heizleistung) mittel, Verdampfer hell
    "WP el.":         "#00406B",
    "WP Kondensator": "#0072B2",
    "WP Verdampfer":  "#56B4E9",
    # Backup-Heizstab (Orange) und Kaltwassersatz (Zinnober)
    "Zusatzheizung":         "#E69F00",
    "Kaltwassersatz": "#D55E00",
    # Passive Kühlung (Grün)
    "Passiv":         "#009E73",
    # Regeneration (Purpur): Absorber hell, Boden dunkel
    "Reg. Absorber":  "#CC79A7",
    "Reg. Erdreich":     "#8E4C73",
    # Neutrale Größen
    "Hilfsenergie":   "#7F7F7F",
    "SOC":            "#44565F",
    "Außen":          "#999999",
    "Speicher":       "#44565F",
    "Heizbedarf":     "#6B6B6B",
    "Kältebedarf":    "#A8A8A8",
}

def de(x: float, digits: int = 0) -> str:
    """Zahl im deutschen Format (Tausenderpunkt, Dezimalkomma)."""
    return f"{x:,.{digits}f}".replace(",", "§").replace(".", ",").replace("§", ".")


@st.cache_data(show_spinner="Simulation läuft …")
def run(city: str, 
        volume_m3: float, 
        Qdot_coolBase_kW: float, 
        Qdot_heatBase_kW: float,
        A_abs_m2: float,
        # reg_on: bool,
        reg_on_cool_season: bool,
        reg_on_heat_season: bool,
        hp_share_design: float,
        qdot_heatSpace: float,
        hp_cooling: bool,
        window_frac: float,
        sim_detailed: bool,
        ):
    if sim_detailed:
        cfg = m5.Config(city=city, 
                   volume_m3=volume_m3,
                   Qdot_coolBase_kW=Qdot_coolBase_kW, 
                   Qdot_heatBase_kW=Qdot_heatBase_kW,
                   A_abs_m2=A_abs_m2,
                   # reg_on = reg_on,
                   reg_on_cool_season=reg_on_cool_season,
                   reg_on_heat_season=reg_on_heat_season,
                   hp_share_design=hp_share_design,
                   qdot_heatSpace=qdot_heatSpace,
                   hp_cooling = hp_cooling,
                   window_frac=window_frac,
                   )
        res = m5.run_simulation(cfg)
        summary = m5.summarize(res, cfg)
        check = m5.energy_check(res)
    else:
        cfg = m2.Config(city=city, 
                   volume_m3=volume_m3,
                   Qdot_coolBase_kW=Qdot_coolBase_kW, 
                   Qdot_heatBase_kW=Qdot_heatBase_kW,
                   A_abs_m2=A_abs_m2,
                   # reg_on = reg_on,
                   reg_on_cool_season=reg_on_cool_season,
                   reg_on_heat_season=reg_on_heat_season,
                   hp_share_design=hp_share_design,
                   qdot_heatSpace=qdot_heatSpace,
                   hp_cooling = hp_cooling,
                   window_frac=window_frac,
                   )
        res = m2.run_simulation(cfg)
        summary = m2.summarize(res, cfg)
        check = m2.energy_check(res)
    return res, summary, check

# Callback function
def update_from_master():
    st.session_state.check1 = st.session_state.master
    st.session_state.check2 = st.session_state.master
def update_master():
    st.session_state.master = (
        st.session_state.check1
        and st.session_state.check2
    )
# --------------------------------------------------------------------------- #
# Eingaben
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("Parameter")
    city = st.radio("Wetterdaten", list(m2.CITIES), index=0)
    volume_m3 = st.slider("Volumen Eisspeicher, m³", min_value=500, max_value=3000, value=1500, step=500)
    reg_on = st.checkbox("Regeneration aktiv", value = True, key='master',on_change=update_from_master)
    with st.expander("Weitere Parameter (Anlage)"):
        hp_cooling = st.checkbox("WP nutzt Stromüberschuss zum Kühlen", value = False)
        st.checkbox("Regeneration aktiv in Kühlperiode", value=True, key='check1',on_change=update_master)
        st.checkbox("Regeneration aktiv in Heizperiode", value=True, key='check2',on_change=update_master)
        A_abs_m2 = st.slider("Absorberfläche, m²", min_value=0, max_value=500, value=100, step=50)
        hp_share_design = st.slider("Auslegung Wärmepumpe: Anteil an der Heizlast", min_value=0.5, max_value=1.0, value=0.9, step=0.1)
    with st.expander("Weitere Parameter (Gebäude)"):
        qdot_heatSpace = st.slider("Spez. Heizlast bezogen auf NGF, W/m2", min_value=10, max_value=60, value=20, step=5)
        Qdot_coolBase_kW = st.slider("Grundlast Kühlen, kW", min_value=0, max_value=50, value=10, step=5)
        Qdot_heatBase_kW = st.slider("Grundlast Heizen, kW", min_value=0, max_value=50, value=10, step=5)
        window_frac = st.slider("Fensterflächenanteil",min_value=0.0,max_value=1.0,value=0.0,step=0.1)
    with st.expander("Weitere Parameter (Simulation)"):
        sim_detailed = st.checkbox("Detailliertes Modell", value = False)
reg_on_cool_season = st.session_state.check1
reg_on_heat_season = st.session_state.check2
# --------------------------------------------------------------------------- #
# Rechnung
# --------------------------------------------------------------------------- #
res, kpi, check = run(city, 
                      volume_m3, 
                      Qdot_coolBase_kW, 
                      Qdot_heatBase_kW,
                      A_abs_m2,
                      # reg_on,
                      reg_on_cool_season,
                      reg_on_heat_season,
                      hp_share_design,
                      qdot_heatSpace,
                      hp_cooling,
                      window_frac,
                      sim_detailed,
                      )
st.subheader("Wärmeversorgung mit Wärmepumpe und Eisspeicher")

# --------------------------------------------------------------------------- #
# Kennzahl
# --------------------------------------------------------------------------- #
# st.metric("Gesamtstromverbrauch", f"{de(kpi['Wel_total_MWh'])} MWh/a")


col_metric, col_bar = st.columns([1, 2])

with col_metric:
    st.metric("Gesamtstromverbrauch, MWh/a", f"{de(kpi['Wel_total_MWh'])}")
    
    col_metric_a, col_metric_b = st.columns([1,1])
    with col_metric_a:
        # st.metric("Heizbedarf, MWh/a", f":yellow[{de(kpi['Q_heat_MWh'])}]")
        st.metric("Heizbedarf, MWh/a", f"{de(kpi['Q_heat_MWh'])}")
    with col_metric_b:
        # st.metric("Kältebedarf, MWh/a", f":blue[{de(kpi['Q_cool_MWh'])}]")
        st.metric("Kältebedarf, MWh/a", f"{de(kpi['Q_cool_MWh'])}")


with col_bar:
    parts = pd.DataFrame({
        "Komponente": ["Wärmepumpe", "Zusatzheizung", "Kaltwassersatz", "Hilfsenergie"],
        "MWh/a": [kpi["Wel_hp_MWh"], 
                  kpi["Wel_backup_MWh"],
                  kpi["Wel_chiller_MWh"],
                  kpi["Wel_aux_MWh"], 
                  ],
    })
    chart = (alt.Chart(parts).mark_bar()
             .encode(y=alt.Y("Komponente:N", sort=None, title=None),
                     x=alt.X("MWh/a:Q"),
                     color=alt.Color("Komponente:N", legend=None,
                         scale=alt.Scale(domain=list(parts["Komponente"]),
                                         range=[FARBEN["WP el."], 
                                                FARBEN["Zusatzheizung"], 
                                                FARBEN["Kaltwassersatz"], 
                                                FARBEN["Hilfsenergie"]])))
             .properties(height=180))
    # st.bar_chart(parts, y="MWh/a", color="Komponente", # x="Komponente"
    #              horizontal=True, height=220) #horizontal=True, 
    st.altair_chart(chart, use_container_width=True)
# --------------------------------------------------------------------------- #
# Verlauf: stündliche Leistung oder monatliche Energie
# --------------------------------------------------------------------------- #
MONATE = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]


def monthly_energy(cols: dict) -> pd.DataFrame:
    """Stündliche Leistungen [kW] -> Monatsenergien [MWh] (Zeitschritt 1 h, daher kW·h = kWh)."""
    df = pd.DataFrame(cols)
    if not isinstance(df.index, pd.DatetimeIndex):          # Sicherheitsnetz, falls kein Zeitindex vorliegt
        df.index = pd.date_range("2023-01-01", periods=len(df), freq="h")
    mon = df.resample("MS").sum() / 1000.0
    mon.insert(0, "Monat", [MONATE[i - 1] for i in mon.index.month])
    return mon.reset_index(drop=True)


def monthly_bar(cols: dict, colors: list, height: int = 260):
    """Gruppiertes Balkendiagramm: je Monat ein Balken pro Größe, Einheit MWh/Monat."""
    mon = monthly_energy(cols)
    long = mon.melt("Monat", var_name="Größe", value_name="MWh/Monat")
    return (alt.Chart(long).mark_bar()
            .encode(x=alt.X("Monat:N", sort=MONATE, title=None, axis=alt.Axis(labelAngle=0)),
                    # xOffset=alt.XOffset("Größe:N", sort=list(cols)),
                    y=alt.Y("MWh/Monat:Q", title="Energie, MWh/Monat"),
                    color=alt.Color("Größe:N", sort=list(cols),
                                    legend=alt.Legend(orient="bottom", title=None),
                                    scale=alt.Scale(domain=list(cols), range=colors)),
                    tooltip=["Monat", "Größe", alt.Tooltip("MWh/Monat:Q", format=",.1f")])
            .properties(height=height))


def hourly_line(cols: dict, colors: list, unit: str, height: int = 260, y_domain=None):
    """Liniendiagramm über das Jahr; die x-Achse zeigt nur Monatsnamen, keine Jahreszahl."""
    df = pd.DataFrame(cols)
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.date_range("2023-01-01", periods=len(df), freq="h")
    long = df.rename_axis("Zeit").reset_index().melt("Zeit", var_name="Größe", value_name="Wert")
    return (alt.Chart(long).mark_line(strokeWidth=1.2)
            .encode(x=alt.X("Zeit:T", title=None,
                            axis=alt.Axis(format="%b", tickCount="month", labelAngle=0, grid=False)),
                    y=alt.Y("Wert:Q", title=unit,
                            scale=alt.Scale(domain=y_domain) if y_domain else alt.Scale()),
                    color=alt.Color("Größe:N", sort=list(cols),
                                    legend=alt.Legend(orient="bottom", title=None),
                                    scale=alt.Scale(domain=list(cols), range=colors)),
                    tooltip=[alt.Tooltip("Zeit:T", format="%d. %b, %H:%M"), "Größe",
                             alt.Tooltip("Wert:Q", title=unit, format=",.1f")])
            .properties(height=height))


ansicht = st.radio("Darstellung",["Stündliche Leistung", "Monatliche Energie"], 
                   horizontal=True, key="ansicht",label_visibility="visible",#"hidden",
                   index=1)
# st.subheader("Jahresverlauf (8760 h)" if ansicht == "Stündliche Leistung" else "Monatliche Energien")

# (Titel, Einheit, Größen, Farben, ist_Energiegröße)
groups = [
    # ("Bedarfe", "Leistung, kW",
    #  {"Heizen": res["Qdot_heat_kW"], "Kühlen": -res["Qdot_cool_kW"]},
    #  [FARBEN["Heizbedarf"], FARBEN["Kältebedarf"]], True,
    #  ),
    ("Bilanz Gebäude, kW", "Leistung, kW",
     {"Wärmepumpe": res["q_hp"],
      "Zusatzheizung": res["q_backup"],
      "Passives Kühlen": -res["q_pass"],
      "Kaltwassersatz": -res["q_chiller"],
      },
     [FARBEN["WP Kondensator"], FARBEN["Zusatzheizung"], FARBEN["Passiv"], FARBEN["Kaltwassersatz"]], True,
     ),
    ("Bilanz Eisspeicher, kW", "Leistung, kW",
     {"Reg. Erdreich": res["q_ground"],
      "Reg. Absorber": res["q_reg"],
      "Passives Kühlen": res["q_pass"],
      "Verdampfer WP": -res["q_evap"],
      },
     [FARBEN["Reg. Erdreich"], FARBEN["Reg. Absorber"], FARBEN["Passiv"], FARBEN["WP Verdampfer"]], True,
     ),
    ("SOC, % (100%: 14 °C, 0%: 90% vereist)", "SOC, %",
     {"SOC": 100 * res["soc"],
      },
     [FARBEN["SOC"]], False, [0,100]
     ),
    # ("Temperaturen, °C", "Temperatur, °C",
    #  {"Außen": res["t_out"],
    #   "Speicher": res["t_store"]
    #   },
    #  [FARBEN["Außen"], FARBEN["Speicher"]], False),
]

for title, unit, cols, colors, is_energy, *rest in groups:
    y_domain = rest[0] if rest else None
    if ansicht == "Monatliche Energie":
        if not is_energy:              # SOC und Temperaturen sind keine Energien: im Balkenmodus weglassen
            st.markdown(f"**{title}**")
            # st.line_chart(pd.DataFrame(cols), y_label=unit, color=colors, height=260)
            st.altair_chart(hourly_line(cols, colors, unit,y_domain=y_domain), 
                            use_container_width=True)
        else:
            st.markdown(f"**{title.replace(', kW', ', MWh/Monat')}**")
            st.altair_chart(monthly_bar(cols, colors), use_container_width=True)
    else:
        st.markdown(f"**{title}**")
        # st.line_chart(pd.DataFrame(cols), y_label=unit, color=colors, height=260)
        st.altair_chart(hourly_line(cols, colors, unit), use_container_width=True)


with st.expander("Weitere Kennzahlen"):
    rows = []
    for key, label in m2.KPI_LABELS.items():
        value = kpi[key]
        digits = 2 if key == "jaz_heat" else (0 if key == "backup_hours" else 1)
        rows.append({"Kennzahl": label.strip(), "Wert": de(value, digits)})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(
        f"Kontrollbilanzen: max. Wärmedeckungslücke {check['heat_gap_kw']:.1e} kW, "
        f"Speicherbilanz-Abweichung {check['storage_gap_kwh']:.1e} kWh."
    )
