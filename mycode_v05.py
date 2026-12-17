#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 15 19:41:14 2026

@author: kristianhuchtemann
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, asdict
from pathlib import Path

RHO_ICE = 0.917            # Dichte Eis, t/m³

# https://www.umweltbundesamt.de/klimatische-zwillingsstaedte-in-europa
CITIES = {
    "Erftstadt 2020":     {"file": "Station_KOLN.csv",    "t_ne": -10.0},
    "Erftstadt 2060": {"file": "Station_BORDEAUX.csv", "t_ne": -10.0},
    # "Erftstadt 2100":  {"file": "Station_Firenze-Peretola.csv",  "t_ne": -10.0},
}

# --------------------------------------------------------------------------- #
# Konfiguration
# --------------------------------------------------------------------------- #
@dataclass
class Config:
    # --- Standort / Zeit ---------------------------------------------------
    city: str = "Erftstadt 2020"
    year: int = 2026                      # nur für Wochentage (Nicht-Schaltjahr)
    t_ne: float | None = None             # Norm-Außentemperatur, °C; None -> aus CITIES

    # --- Gebäude / Bedarf --------------------------------------------------
    area_m2: float = 11_000.0             # beheizte/gekühlte Gebäudefläche (Fallstudie CEIN: 11.000 m² NGF), m2
    h_floor: float = 3.0                  # Höhe eines Geschosses, m
    nb_floors: int = 2                    # Anzahl der Geschosse
    c_building: float = 2                 # Volumetrische Wärmespeicherkapazität, Wh/(m3K)
    qdot_inner_gains: float = 10          # Spez. innere Lasten (Personen+Beleuchtung+Geräte)  bezogen auf NGF, W/m2
    # Solare Lasten über die Fenster (quadratischer Grundriss, Fassaden genau nach N/O/S/W)
    solar_gains: bool = True              # solare Lasten im Gebäudemodell berücksichtigen
    building_width_m: float = 74.0        # Kantenlänge des quadratischen Grundrisses, m (Höhe = nb_floors * h_floor)
    window_frac: float = 0.50             # Fensterflächenanteil je Fassade, -
    g_glass: float = 0.55                 # Gesamtenergiedurchlassgrad der Verglasung (ohne Sonnenschutz), -
    shading_G_w_m2: float = 200.0         # Sonnenschutz fährt, wenn Strahlung auf die Fassade diesen Wert übersteigt, W/m2
    F_c_shaded: float = 0.30              # Abminderungsfaktor bei geschlossenem Sonnenschutz, -
    albedo: float = 0.20                  # Bodenreflexion, -
    latitude_deg: float = 50.9            # Standort (Köln/Erftstadt), °N
    longitude_deg: float = 7.0            # °E
    weather_utc_offset_h: float = 0.0     # Zeitzone der Wetterdatei (Station_KOLN: UTC, aus ExtHorRad bestimmt)
    
    # --- Heizung -----------------------------------------------------------
    t_room_heat: float = 21               # Raumtemperatur Soll bei Beheizung
    qdot_heatSpace: float = 20            # Spez. Heizlast bei Norm-Außentemperatur bezogen auf NGF, W/m2
    Qdot_heatBase_kW: float = 10.0         # Grundlast Heizen (Warmwasser/Prozess), konstant
    t_heat_base: float = 60.0             # Temperaturniveau der Grundlast Heizen, °C
    t_hg: float = 15.0                    # Heizgrenze, °C
    preheat_h: int = 2                    # Vorheizzeit vor Belegungsbeginn, h
    t_sup_min: float = 35.0               # Heizkurve: Vorlauf bei Heizgrenze, °C
    t_sup_max: float = 55.0               # Heizkurve: Vorlauf bei Norm-Außentemperatur, °C

    # --- Kühlung ----------------------------------------------------------
    t_room_cool: float = 25               # Raumtemperatur Soll bei Kühlung, °C
    t_cool_limit: float = 16.0            # Kühlgrenztemperatur, °C
    k_cool_spec_w_m2k: float = 1.0        # Kühllast je K über Kühlgrenze, W/(m2 K)
    Qdot_coolBase_kW: float = 40.0          # Grundlast Kühlen (Server, Labore), konstant
    t_chw_sup: float = 14.0               # Kaltwasser-Vorlauf, °C
    
    # --- Heiz- und Kühlperiode ---------------------------------------------
    datestr_stop_heat = "05-15"           # Ende Heizperiode Monat-Tag
    datestr_start_heat = "09-01"          # Start Heizperiode Monat-Tag
    datestr_start_cool = "04-15"          # Start Kühlperiode Monat-Tag
    datestr_stop_cool = "11-15"           # Ende Kühlperiode Monat-Tag
    
    # --- Wärmepumpe --------------------------------------------------------
    hp_share_design: float = 0.9          # Auslegung: Anteil an der gesamt Heizlast
    hp_eta: float = 0.50                  # Gütegrad Wärmepumpe
    hp_dT_cond: float = 3.0               # Kondensator-Grädigkeit, K
    hp_dT_evap: float = 4.0               # Verdampfer-Grädigkeit, K
    hp_cap_slope: float = 0.03            # Leistungsänderung je K Soletemperatur, 1/K
    cop_min: float = 1.5                  # Begrenzung COP 
    cop_max: float = 8.0                  # Begrenzung COP

    # --- Backup-Heater -----------------------------------------------------
    backup_eff: float = 1.0               # Elektro-Heizstab

    # --- Eisspeicher -------------------------------------------------------
    volume_m3: float = 1500.0             # Wasservolumen, m3
    ice_frac_max: float = 0.90            # zulässiger Eisanteil (Masse); Eiszylinder dürfen zusammenwachsen,
                                          # Obergrenze ist die vollständig gefüllte Rasterzelle (ice_frac_cell)
    t_store_init: float = 6               # Starttemperatur, °C
    # Entzugswärmeübertrager: Rohre im quadratischen Raster, um jedes Rohr wächst ein zylindrischer Eismantel
    # (Goeke, Bauphysik 41 (2019), Gl. 1): R'/m = 1/(α_i 2π r_i) + ln(r_a/r_i)/(2π λ_Rohr) + ln(r_Eis/r_a)/(2π λ_Eis)
    pipe_spacing_m: float = 0.35          # Rohrabstand (Raster), m
    pipe_d_in_m: float = 0.050            # Rohr-Innendurchmesser, m
    pipe_wall_m: float = 0.005            # Rohrwandstärke, m
    lambda_pipe: float = 0.4              # Wärmeleitfähigkeit Rohrwand (PE), W/(m K)
    alpha_in_w_m2k: float = 1500.0        # innerer Wärmeübergangskoeffizient (Sole), W/(m2 K)
    lambda_ice: float = 2.2               # Wärmeleitfähigkeit Eis, W/(m K)
    ua_ground_ref_kw_k: float = 0.8       # Erdreichkopplung bei Referenzvolumen
    volume_ref_m3: float = 600.0
    t_ground: float = 9.0                 # Erdreichtemperatur (ungestört), °C
    # Zusätzlicher Erdknoten: Erdreichschale um den Speicher mit Wärmekapazität (Erdreich kühlt aus / erwärmt sich)
    soil_node: bool = True                # False: Erdreich fest bei t_ground (wie bisher)
    soil_shell_m: float = 3.0             # Dicke der beeinflussten Erdreichschale (Eindringtiefe), m
    lambda_soil: float = 1.5              # Wärmeleitfähigkeit Erdreich, W/(m K)
    rho_c_soil_mj_m3k: float = 2.5        # volumetrische Wärmekapazität Erdreich, MJ/(m3 K)
    
    # Regeneration über Luftabsorber, bezogen auf die Wärmepumpenleistung
    A_abs_m2: float = 200.0               # Absorberfläche, m2
    k_abs_W_m2K: float = 15.0             # Absorberleistung pro Fläche und K, W/(m2 K)
    solar_on: bool = True                 # solare Gewinne des Absorbers (benötigt Spalte "GHI" in der Wetterdatei)
    eta0_abs: float = 0.90                # optischer Wirkungsgrad Absorber (Absorptionsgrad), -
    q_reg_max_W_m2: float = 230           # max. Regenerationsleistung relativ zu Absorberfläche, W/m2 
    t_reg_max: float = 8.0                # Regeneration nur bis zu dieser Speichertemperatur, °C
    dT_reg_min: float = 2.0               # Mindest-ΔT Luft/Sole, K
    t_pass_max: float = 14.0              # obere Speichertemperatur (SOC = 100 %), °C
    t_pass_sole_max: float = 14.0         # passive Kühlung: max. Soletemperatur zum Kühlsystem, °C
    # reg_on: bool = 1                    # regeneration aktiv
    reg_on_cool_season: bool = 1      # regeneration in free cooling season 
    reg_on_heat_season: bool = 1      # regeneration in heating season

    hp_cooling: bool = 0                # Sommer: zwischen 12 und 15 Uhr im Juli und August 
                                        # wird die WP zum Kühlen des Speichers genutzt, Wärme zur Umgebung    
    hp_dT_cond_amb: float = 5.0         # Kondensator-Grädigkeit zur Außenluft, K

    # --- Chiller -----------------------------------------------------------
    chiller_margin: float = 1.15          # Auslegung: Faktor auf Kühllastspitze
    pass_cap_share: float = 1.0           # passive Kühlung: Anteil der Kühllastspitze
    chiller_eta: float = 0.40             # Gütegrad Chiller
    chiller_dT_evap: float = 5.0          # Pinch Verdampfer, K
    chiller_dT_cond: float = 10.0          # Luftkühler-Approach, K
    t_cond_min: float = 25.0              # minimale Kondensationstemperatur, °C
    eer_min: float = 2.0
    eer_max: float = 12.0

    # --- Sonstiges ---------------------------------------------------------
    aux_frac: float = 0.015               # Hilfsenergie (Pumpen) je umgewälzter Wärme
    warmup_years: int = 3                 # Einschwingjahre (Erdknoten braucht mehrere, Zeitkonstante ca. 6 Monate)

    def __post_init__(self):
        if self.t_ne is None:
            self.t_ne = CITIES[self.city]["t_ne"]
        self.ice_frac_max = min(self.ice_frac_max, self.ice_frac_cell)

    # --- abgeleitete Größen ------------------------------------------------
    
    # Rohrgeometrie des Entzugsübertragers
    @property
    def pipe_r_in_m(self) -> float:
        return self.pipe_d_in_m / 2.0

    @property
    def pipe_r_out_m(self) -> float:
        return self.pipe_d_in_m / 2.0 + self.pipe_wall_m

    @property
    def ice_frac_max_geo(self) -> float:
        """Eisanteil (Masse), bei dem sich benachbarte Eiszylinder berühren (Radius = halber Rohrabstand).
        Nur Referenzwert; darüber wachsen die Zylinder zusammen, r_ice wird als flächengleicher Zylinder gerechnet.
        Eisfläche je Rasterzelle π(r²−r_a²) gegenüber Zellfläche s²; Masse = Dichte_Eis x Volumen."""
        s, r_a = self.pipe_spacing_m, self.pipe_r_out_m
        return RHO_ICE * np.pi * ((s / 2.0) ** 2 - r_a ** 2) / s ** 2

    @property
    def ice_frac_cell(self) -> float:
        """Eisanteil bei vollständig mit Eis gefüllter Rasterzelle (nur Rohrwand bleibt)."""
        s, r_a = self.pipe_spacing_m, self.pipe_r_out_m
        return RHO_ICE * (1.0 - np.pi * r_a ** 2 / s ** 2)

    # Raum Heizleistung 
    @property
    def Qdot_heatSpace_kW(self) -> float:
        return self.area_m2 * self.qdot_heatSpace / 1000.0
    
    # Kühlung
    @property
    def k_cool_kw_k(self) -> float:
        return self.area_m2 * self.k_cool_spec_w_m2k / 1000.0
    
    # Heat pump design
    @property
    def hp_th_kw(self) -> float:
        return self.hp_share_design * (self.Qdot_heatSpace_kW + self.Qdot_heatBase_kW)
    
    # Innere Lasten bei voller Belegung
    @property 
    def Qdot_innerGainsOcc_kW(self) -> float:
        return self.area_m2 * self.qdot_inner_gains / 1000.0

    @property 
    def UA(self) ->float: # spezifischer Wärmeverlust Gebäude, W/K
        return self.Qdot_heatSpace_kW * 1000 / (self.t_room_heat - self.t_ne)
    
    @property 
    def C(self) ->float: # thermische Wärmekapazität Gebäude aus Volumen * c_building
        return self.area_m2 / self.nb_floors * self.nb_floors * self.h_floor * self.c_building * 3600 # J/K
    
    @property # Wärmeverlust
    def UA_abs(self) ->float: # spezifischer Wärmeverlust Absorber, W/K
        return self.A_abs_m2 * self.k_abs_W_m2K
    
    @property 
    def Qdot_reg_max_kW(self) ->float: # spezifischer Wärmeverlust
        return self.A_abs_m2 * self.q_reg_max_W_m2 / 1000
    
    # @property 
    # def reg_on_cool_season(self) -> bool:
    #     return self.reg_on
    
    # @property 
    # def reg_on_heat_season(self) -> bool:
    #     return self.reg_on
    


STATIC_DIR = Path(__file__).parent / "static"
# STATIC_DIR = Path("/Users/kristianhuchtemann/coding/ice_app") / "static"

cfg = Config()
# --------------------------------------------------------------------------- #
# Wetterdaten, Belegung, Bedarf  (DataFrame -> DataFrame, per .pipe anwendbar)
# --------------------------------------------------------------------------- #
def load_weather(cfg: Config) -> pd.DataFrame:
    # Liest static/<ort>.csv (Spalte DryBulbTemp, 8760 Werte) und liefert Spalte t_out in °C
    path = STATIC_DIR / CITIES[cfg.city]["file"]
    df = pd.read_csv(path)
    if len(df)>8760:
        df = df.iloc[0:8760]
    if "DryBulbTemp" not in df.columns:
        raise ValueError(f"{path.name}: Spalte 'DryBulbTemp' fehlt.")
    if len(df) != 8760:
        raise ValueError(f"{path.name}: erwartet 8760 Zeilen, gefunden {len(df)}.")
    df = df.rename(columns={"DryBulbTemp": "t_out", "GlobHorRad": "GHI"})   # GHI: Globalstrahlung horizontal, W/m2
    df = df[[c for c in ("t_out", "GHI") if c in df.columns]]               # nur benötigte Spalten
    df.index = pd.date_range(f"{cfg.year}-01-01", periods=8760, freq="h", name="zeit")
    return df

# --------------------------------------------------
# NUTZUNGSPROFILE
# --------------------------------------------------
def occupancy(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    # Belegungsfaktor 0..1: Mo–Fr 7–19 Uhr, Sa 8–14 Uhr, Ferien reduziert
    # Spalten: occ (Belegung), occ_pre (Belegung inkl. Vorheizzeit)

    df = df.copy()
    wd = df.index.dayofweek.to_numpy()
    hr = df.index.hour.to_numpy()
    month = df.index.month.to_numpy()
    doy = df.index.dayofyear.to_numpy()

    occ = np.zeros(len(df))
    occ[(wd < 5) & (hr >= 7) & (hr < 19)] = 1.0
    occ[(wd == 5) & (hr >= 8) & (hr < 14)] = 0.3
    occ = np.where((month >= 8) & (month <= 9), occ * 0.5, occ) # Sommerferien (vereinfacht)
    occ = np.where((doy >= 357) | (doy <= 6), occ * 0.2, occ) # Weihnachtspause
    df["occ"] = occ

    # Vorheizen: Maximum der Belegung der nächsten preheat_h Stunden
    df["occ_pre"] = (df["occ"].iloc[::-1]
                     .rolling(cfg.preheat_h + 1, min_periods=1).max()
                     .iloc[::-1])
    
    df["Qdot_kW_innerGains"] = cfg.Qdot_innerGainsOcc_kW * df["occ"]
       
    return df

# --------------------------------------------------
# HEIZ- und KÜHLPERIODE
# --------------------------------------------------
def usage(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    
    t_stop_heat = df.index.get_loc(str(cfg.year)+"-"+cfg.datestr_stop_heat+" 00:00:00")
    t_start_heat = df.index.get_loc(str(cfg.year)+"-"+cfg.datestr_start_heat+" 00:00:00")
    t_start_cool = df.index.get_loc(str(cfg.year)+"-"+cfg.datestr_start_cool+" 00:00:00")
    t_stop_cool = df.index.get_loc(str(cfg.year)+"-"+cfg.datestr_stop_cool+" 00:00:00")

    heating_on = np.zeros(len(df))
    cooling_on = np.zeros(len(df))
    reg_on = np.zeros(len(df))
    for t in range(1, len(df)):
        heating_on[t] = (t < t_stop_heat or t > t_start_heat)
        cooling_on[t] = (t > t_start_cool and t < t_stop_cool)
        if cfg.reg_on_cool_season and cfg.reg_on_heat_season:
            reg_on[t] = True
        elif cfg.reg_on_cool_season and not(cfg.reg_on_heat_season):
            reg_on[t] = True if cooling_on[t] else False
        elif not(cfg.reg_on_cool_season) and cfg.reg_on_heat_season:
            reg_on[t] = True if heating_on[t] else False
        else:
            reg_on[t] = False
    df['heating_on'] = heating_on
    df['cooling_on'] = cooling_on
    df['reg_on'] = reg_on
    
    df['hour'] = df.index.hour.to_numpy()
    df['month'] = df.index.month.to_numpy()
    
    if cfg.hp_cooling:
        df['hp_cooling'] = df.apply(lambda r: True if r['hour']>=12 and r['hour']<15 
                                    and (r['month'] in [6,7,8]) else False, axis = 1)
    else:
        df['hp_cooling'] = False
    return df


# --------------------------------------------------
# SOLARE LASTEN ÜBER DIE FENSTER
# --------------------------------------------------
FASSADEN = {"N": 0.0, "O": 90.0, "S": 180.0, "W": 270.0}     # Azimut der Fassadennormalen, ° (0 = Nord, 90 = Ost)


def sun_vector(index: pd.DatetimeIndex, cfg: Config):
    """Einheitsvektor zur Sonne (Ost, Nord, oben) je Stunde. Zeitstempel = Momentanwert in Zone weather_utc_offset_h."""
    doy = index.dayofyear.to_numpy()
    hour = index.hour.to_numpy()
    B = 2.0 * np.pi * (doy - 1) / 365.0
    decl = (0.006918 - 0.399912 * np.cos(B) + 0.070257 * np.sin(B) - 0.006758 * np.cos(2 * B)
            + 0.000907 * np.sin(2 * B) - 0.002697 * np.cos(3 * B) + 0.00148 * np.sin(3 * B))   # Spencer
    eot_min = 229.18 * (0.000075 + 0.001868 * np.cos(B) - 0.032077 * np.sin(B)
                        - 0.014615 * np.cos(2 * B) - 0.04089 * np.sin(2 * B))                    # Zeitgleichung
    solar_time = hour + (4.0 * (cfg.longitude_deg - 15.0 * cfg.weather_utc_offset_h) + eot_min) / 60.0
    omega = np.radians(15.0 * (solar_time - 12.0))                                               # Stundenwinkel
    phi = np.radians(cfg.latitude_deg)
    east = -np.cos(decl) * np.sin(omega)
    north = np.sin(decl) * np.cos(phi) - np.cos(decl) * np.sin(phi) * np.cos(omega)
    up = np.sin(phi) * np.sin(decl) + np.cos(phi) * np.cos(decl) * np.cos(omega)
    return east, north, up


def solar_load(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Solare Wärmelast durch die Fenster aller vier Fassaden (Qdot_sol_kW) aus DNI, DHI, GHI.
    Strahlung auf die senkrechte Fassade: G = DNI cos(theta) + DHI (1+cos 90°)/2 + GHI rho (1-cos 90°)/2  (isotroper Himmel)
    Nutzwärme: Q = g F_c A_Fenster G, F_c = F_c_shaded bei G > shading_G_w_m2, sonst 1."""
    if not (cfg.solar_gains and {"DNI", "DHI", "GHI"} <= set(df.columns)):
        df["Qdot_sol_kW"] = 0.0
        return df
    dni, dhi, ghi = (df[c].fillna(0.0).to_numpy(dtype=float) for c in ("DNI", "DHI", "GHI"))
    east, north, up = sun_vector(df.index, cfg)
    above = up > 0.0
    a_window = cfg.building_width_m * cfg.nb_floors * cfg.h_floor * cfg.window_frac       # je Fassade, m2
    q_total = np.zeros(len(df))
    for name, az in FASSADEN.items():
        g = np.radians(az)
        cos_theta = np.clip(east * np.sin(g) + north * np.cos(g), 0.0, None) * above
        G = dni * cos_theta + 0.5 * dhi + 0.5 * cfg.albedo * ghi                          # W/m2 auf die Fassade
        f_c = np.where(G > cfg.shading_G_w_m2, cfg.F_c_shaded, 1.0)
        q = cfg.g_glass * f_c * a_window * G / 1000.0                                      # kW
        df[f"G_{name}_W_m2"] = G
        q_total += q
    df["Qdot_sol_kW"] = q_total
    return df

# --------------------------------------------------
# DYNAMISCHES GEBÄUDEMODELL
# --------------------------------------------------
def dyn_building(df:pd.DataFrame, cfg: Config) -> pd.DataFrame:
    
    Qdot_internal = df["Qdot_kW_innerGains"].values*1000
    Qdot_solar = df["Qdot_sol_kW"].values*1000 if "Qdot_sol_kW" in df.columns else np.zeros(len(df))
    
    t_out = df["t_out"].values
    t_set_heat = cfg.t_room_heat
    t_set_cool = cfg.t_room_cool

    dt = 3600

    t_ind = np.zeros(len(df))
    Qdot_heat = np.zeros(len(df))
    Qdot_cool = np.zeros(len(df))

    t_ind[0] = 21
    
    heating_on = df['heating_on'].values
    cooling_on = df['cooling_on'].values

    for t in range(1, len(df)):

        # freie Gebäudedynamik

        Qdot_trans = cfg.UA * (t_out[t-1] - t_ind[t-1])

        Qdot_balance = (
            Qdot_trans
            + Qdot_internal[t-1]
            + Qdot_solar[t-1]
        )

        dT = (Qdot_balance * dt) / cfg.C

        t_free = t_ind[t-1] + dT

        # Heizfall

        if t_free < t_set_heat and heating_on[t]:

            Qdot_heat[t] = (
                (t_set_heat - t_free)
                * cfg.C / dt
            )

            t_ind[t] = t_set_heat

        # Kühlfall

        elif t_free > t_set_cool and cooling_on[t]:

            Qdot_cool[t] = (
                (t_free - t_set_cool)
                * cfg.C / dt
            )

            t_ind[t] = t_set_cool

        else:
            t_ind[t] = t_free
    
    df["t_ind"] = t_ind 
    df["t_out"] = t_out 
    df["Qdot_heatSpace_kW"] = Qdot_heat / 1000
    df["Qdot_coolSpace_kW"] = Qdot_cool / 1000
    df["Qdot_coolBase_kW"] = cfg.Qdot_coolBase_kW
    df["Qdot_cool_kW"] = df["Qdot_coolSpace_kW"] + df["Qdot_coolBase_kW"]
    df["q_internal_kW"] = Qdot_internal / 1000
    df["Qdot_heatBase_kW"] = cfg.Qdot_heatBase_kW
    df["Qdot_heat_kW"] = df["Qdot_heatBase_kW"] + df["Qdot_heatSpace_kW"]
    return df

def supply_temp(df:pd.DataFrame, cfg: Config) -> pd.DataFrame:
    # Heizkurve und mittleres Temperaturniveau (Raumheizung + Grundlast auf höherem Niveau)
    frac = ((cfg.t_hg - df["t_out"]) / (cfg.t_hg - cfg.t_ne)).clip(0.0, 1.0)
    df["t_sup_heatingCurve"] = cfg.t_sup_min + (cfg.t_sup_max - cfg.t_sup_min) * frac
    t_sink = (df["Qdot_heatSpace_kW"] * df["t_sup_heatingCurve"] + df["Qdot_heatBase_kW"] * cfg.t_heat_base) / df["Qdot_heat_kW"]
    df["t_sink"] = t_sink.where(df["Qdot_heat_kW"] > 0, df["t_sup_heatingCurve"])
    
    return df




#%%
K0 = 273.15                # 0 °C in Kelvin
H_LATENT = 334.0 / 3.6     # kWh/t   Schmelzenthalpie Eis (334 kJ/kg; 1 kWh = 3600 kJ)
C_WATER = 4.19 / 3.6       # kWh/(t K)  spez. Wärmekapazität Wasser (4,19 kJ/(kg K))
DH = 1.0                   # Zeitschritt [h]
# --------------------------------------------------------------------------- #
# Anlagenkomponenten
# --------------------------------------------------------------------------- #
class IceStorage:
    # Eisspeicher als durchmischte Zone mit Enthalpie H in kWh relativ zu Wasser bei 0 °C
    # H > 0: flüssiges Wasser (sensible Wärme), H < 0: Eisanteil (latente Wärme)
    # Die Regeneration über einen Luftabsorber ist Teil des Speichers.
    

    def __init__(self, cfg: Config, h_init: float | None = None, t_soil_init: float | None = None):
        self.cfg = cfg
        self.mass_t = cfg.volume_m3                              # 1 m³ ≈ 1 t
        self.h_min = -cfg.ice_frac_max * self.mass_t * H_LATENT  # max. vereist
        self.h_reg_max = self.mass_t * C_WATER * cfg.t_reg_max
        self.h_pass_max = self.mass_t * C_WATER * cfg.t_pass_max
        self.ua_ground = cfg.ua_ground_ref_kw_k * (cfg.volume_m3 / cfg.volume_ref_m3) ** (2.0 / 3.0)
        self.ua_abs = cfg.UA_abs/1000 # kW/K
        self.q_reg_max = cfg.Qdot_reg_max_kW
        self.pipe_len_m = cfg.volume_m3 / cfg.pipe_spacing_m ** 2     # Gesamtrohrlänge Entzugsübertrager, m
        self.h = self.mass_t * C_WATER * cfg.t_store_init if h_init is None else h_init
        # Erdknoten: Speicher -> Knoten -> Fernfeld (t_ground); Reihenschaltung entspricht ua_ground
        self.ua_sn = 2.0 * self.ua_ground                  # Speicher <-> Erdknoten, kW/K
        self.ua_nf = 2.0 * self.ua_ground                  # Erdknoten <-> ungestörtes Erdreich, kW/K
        area_m2 = self.ua_ground * 1000.0 * cfg.soil_shell_m / cfg.lambda_soil   # wirksame Fläche aus ua_ground
        self.c_soil_kwh_k = cfg.rho_c_soil_mj_m3k / 3.6 * area_m2 * cfg.soil_shell_m
        self.t_soil = cfg.t_ground if t_soil_init is None else t_soil_init

    # --- Zustandsgrößen ----------------------------------------------------
    @property
    def t_water(self) -> float:
        return self.h / (self.mass_t * C_WATER) if self.h > 0 else 0.0

    @property
    def ice_fraction(self) -> float:
        return max(0.0, -self.h) / (self.mass_t * H_LATENT)

    @property
    def r_ice_m(self) -> float:
        """Radius des Eismantels um die Rohre [m]: V_Eis = π (r_Eis² − r_a²) L."""
        v_ice = self.ice_fraction * self.mass_t / RHO_ICE
        return float(np.sqrt(self.cfg.pipe_r_out_m ** 2 + v_ice / (np.pi * self.pipe_len_m)))

    @property
    def ua_hx_kw_k(self) -> float:
        """UA des Entzugsübertragers [kW/K]: Reihenschaltung Sole, Rohrwand, zylindrische Eisschicht."""
        c = self.cfg
        r_i, r_a = c.pipe_r_in_m, c.pipe_r_out_m
        r_per_m = (1.0 / (c.alpha_in_w_m2k * 2.0 * np.pi * r_i)
                   + np.log(r_a / r_i) / (2.0 * np.pi * c.lambda_pipe)
                   + np.log(self.r_ice_m / r_a) / (2.0 * np.pi * c.lambda_ice))     # m K/W je m Rohr
        return float(self.pipe_len_m / r_per_m / 1000.0)

    def t_brine_at(self, q_evap_kw: float) -> float:
        """Soletemperatur zur Wärmepumpe bei Entzugsleistung q_evap: t_Wasser − Q/UA [°C]."""
        return self.t_water - q_evap_kw / self.ua_hx_kw_k

    @property
    def soc(self) -> float:
        """Ladezustand 0..1: 0 = max. vereist, 1 = Wasser bei t_pass_max."""
        return (self.h - self.h_min) / (self.h_pass_max - self.h_min)

    # --- Wärmeströme -------------------------------------------------------
    def regeneration_kw(self, t_air: float, reg_on: bool, ghi_w_m2: float = 0.0) -> float:
        # Wärmeeintrag über Luftabsorber, nur bei ausreichendem dT und Speichertemperatur < t_reg_max.
        # Solarstrahlung wirkt wie eine Temperaturanhebung der Luft: q = A[η0 G + k (t_Luft − t_Wasser)]
        t_eff = t_air + self.cfg.eta0_abs * ghi_w_m2 / self.cfg.k_abs_W_m2K
        q = 0.0
        if t_eff > self.t_water + self.cfg.dT_reg_min and self.t_water < self.cfg.t_reg_max and reg_on:
            q = min(self.ua_abs * (t_eff - self.t_water), self.q_reg_max)
        return min(q, max(0.0, (self.h_reg_max - self.h) / DH))

    def ground_gain_kw(self) -> float:
        if not self.cfg.soil_node:
            return self.ua_ground * (self.cfg.t_ground - self.t_water)
        return self.ua_sn * (self.t_soil - self.t_water)

    def passive_cooling_kw(self, q_cool_kw: float, q_in_kw: float, q_cap_kw: float) -> float:
        """Kälte direkt aus dem Speicher. Grenzen: Bedarf, Leistungsgrenze, Platz bis h_pass_max und
        Übertragerleistung: Soletemperatur t_Wasser + Q/UA darf t_pass_sole_max nicht überschreiten."""
        room_kw = max(0.0, (self.h_pass_max - (self.h + q_in_kw * DH)) / DH)
        q_ua_kw = self.ua_hx_kw_k * max(0.0, self.cfg.t_pass_sole_max - self.t_water)
        return min(q_cool_kw, q_cap_kw, room_kw, q_ua_kw)

    def extraction_limit_kw(self, q_in_kw: float) -> float:
        """Maximal mögliche Entzugsleistung im Zeitschritt (bis zum zulässigen Eisanteil)."""
        return max(0.0, (self.h + q_in_kw * DH - self.h_min) / DH)

    def update(self, q_net_kw: float, q_ground_kw: float = 0.0) -> None:
        self.h += q_net_kw * DH
        if self.cfg.soil_node:      # Erdknoten: Zufluss aus Fernfeld, Abfluss an den Speicher
            self.t_soil += DH * (self.ua_nf * (self.cfg.t_ground - self.t_soil) - q_ground_kw) / self.c_soil_kwh_k


class HeatPump:
    # Sole/Wasser-Wärmepumpe, Carnot-Gütegrad

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.q_nom_kw = cfg.hp_th_kw

    def cop(self, t_brine: float, t_sink: float) -> float:
        T_cond = t_sink + self.cfg.hp_dT_cond + K0
        T_evap = t_brine - self.cfg.hp_dT_evap + K0
        cop = self.cfg.hp_eta * T_cond / max(T_cond - T_evap, 5.0)
        return float(np.clip(cop, self.cfg.cop_min, self.cfg.cop_max))

    def capacity_kw(self, t_brine: float) -> float:
        return self.q_nom_kw * float(np.clip(1.0 + self.cfg.hp_cap_slope * t_brine, 0.6, 1.2))

    def operate(self, q_demand_kw: float, t_brine: float, t_sink: float, q_evap_limit_kw: float):
        """Liefert (Wärme, Strom, Verdampferleistung, COP); begrenzt durch Leistung und Speicherinhalt."""
        cop = self.cop(t_brine, t_sink)
        q_hp = min(q_demand_kw, self.capacity_kw(t_brine))
        q_evap = q_hp * (1.0 - 1.0 / cop)
        if q_evap > q_evap_limit_kw:
            q_evap = q_evap_limit_kw
            q_hp = q_evap / (1.0 - 1.0 / cop)
        return q_hp, q_hp / cop, q_evap, cop
    
    def operate_amb(self, t_brine: float, t_sink: float, q_evap_limit_kw: float):
        """ Kühlt speicher und Gibt Wärme an die Umgebung ab"""
        cop = self.cop(t_brine, t_sink)
        q_hp = self.capacity_kw(t_brine)
        q_evap = q_hp * (1.0 - 1.0 / cop)
        
        if q_evap > q_evap_limit_kw:
            q_evap = q_evap_limit_kw
            q_hp = q_evap / (1.0 - 1.0 / cop)
        
        return q_hp, q_hp / cop, q_evap, cop


class Chiller:
    # Luftgekühlte Kältemaschine (Rückkühlung an Außenluft) für den Rest der Kühllast
    def __init__(self, cfg: Config, q_max_kw: float):
        self.cfg = cfg
        self.q_max_kw = q_max_kw

    def eer(self, t_air: float) -> float:
        T_evap = self.cfg.t_chw_sup - self.cfg.chiller_dT_evap + K0
        T_cond = max(t_air + self.cfg.chiller_dT_cond, self.cfg.t_cond_min) + K0
        eer = self.cfg.chiller_eta * T_evap / max(T_cond - T_evap, 5.0)
        return float(np.clip(eer, self.cfg.eer_min, self.cfg.eer_max))

    def operate(self, q_demand_kw: float, t_air: float):
        q = min(q_demand_kw, self.q_max_kw)
        return q, (q / self.eer(t_air) if q > 0 else 0.0), self.eer(t_air)


class BackupHeater:
    # Elektro-Heizstab für die Wärme, die die Wärmepumpe nicht liefern kann
    def __init__(self, cfg: Config):
        self.eff = cfg.backup_eff

    def operate(self, q_demand_kw: float) -> float:
        """Liefert den Strombedarf [kW]."""
        return q_demand_kw / self.eff
    
# --------------------------------------------------------------------------- #
# Simulation
# --------------------------------------------------------------------------- #
_OUT_KEYS = ["h_store", "t_store", "ice_frac", "soc", "t_brine", "dT_hx", "cop",
             "q_hp", "q_backup", "q_evap", "q_evap2", "p_hp2", "q_reg", "q_reg_sun", "q_ground", "t_soil", "q_pass", "q_chiller",
             "q_cool_unmet", "p_hp", "p_backup", "p_chiller", "p_aux", "p_el_total",
             "eer"
             ]


def _simulate_year(df: pd.DataFrame, cfg: Config, h_init: float, t_soil_init: float | None = None):
    storage = IceStorage(cfg, h_init, t_soil_init)
    heat_pump = HeatPump(cfg)
    q_cool_peak = float(df["Qdot_cool_kW"].max())
    chiller = Chiller(cfg, cfg.chiller_margin * q_cool_peak)
    backup = BackupHeater(cfg)
    q_pass_cap = cfg.pass_cap_share * q_cool_peak

    t_out = df["t_out"].to_numpy()
    q_heat = df["Qdot_heat_kW"].to_numpy()
    t_sink = df["t_sink"].to_numpy()
    q_cool = df["Qdot_cool_kW"].to_numpy()
    out = {k: np.zeros(len(df)) for k in _OUT_KEYS}
    reg_on = df["reg_on"].to_numpy()
    if cfg.solar_on and "GHI" in df.columns:
        ghi = df["GHI"].to_numpy(dtype=float)
    else:
        ghi = np.zeros(len(df))
    hp_cooling = df["hp_cooling"].to_numpy()

    for i in range(len(df)):
        # Zustand zu Stundenbeginn
        t_water, ice, soc = storage.t_water, storage.ice_fraction, storage.soc

        # Zuflüsse in den Speicher
        q_reg = storage.regeneration_kw(t_out[i], reg_on[i], ghi[i])
        q_reg_sun = q_reg - storage.regeneration_kw(t_out[i], reg_on[i], 0.0)
        q_ground = storage.ground_gain_kw()
        q_pass = storage.passive_cooling_kw(q_cool[i], q_reg + q_ground, q_pass_cap)

        # Kühlung: Rest über Chiller
        q_chill, p_chill, eer = chiller.operate(q_cool[i] - q_pass, t_out[i])
        q_unmet = q_cool[i] - q_pass - q_chill

        # Heizen: Wärmepumpe (begrenzt durch Speicherinhalt), Rest Backup
        q_evap_limit = storage.extraction_limit_kw(q_reg + q_ground + q_pass)
        # Soletemperatur hängt von der Entzugsleistung ab (ΔT = Q/UA) und umgekehrt: Fixpunktiteration
        q_evap = 0.0
        for _ in range(10):
            t_brine = storage.t_brine_at(q_evap)
            q_hp, p_hp, q_evap_neu, cop = heat_pump.operate(q_heat[i], t_brine, t_sink[i], q_evap_limit)
            converged = abs(q_evap_neu - q_evap) < 1e-3
            q_evap = q_evap_neu
            if converged:
                break
        q_bu = q_heat[i] - q_hp
        p_bu = backup.operate(q_bu)
        p_aux = cfg.aux_frac * (q_evap + q_reg + q_pass)
        
        if hp_cooling[i] and soc >0.5:
            # Wärmepumpe wird zur Kühlung des Speichers benutzt
            q_evap2 = 0.0
            for _ in range(10):
                t_brine2 = storage.t_brine_at(q_evap + q_evap2)
                _, p_hp2, q_evap2_neu, cop2 = heat_pump.operate_amb(t_brine2, t_out[i]+cfg.hp_dT_cond_amb , q_evap_limit)
                converged = abs(q_evap2_neu - q_evap2) < 1e-3
                q_evap2 = q_evap2_neu
                if converged:
                    break
        else:
            _, p_hp2, q_evap2, cop2 = 0,0,0,0
        
        storage.update(q_reg + q_ground + q_pass - q_evap - q_evap2, q_ground)

        vals = dict(h_store=storage.h, t_store=t_water, ice_frac=ice, soc=soc, t_brine=t_brine, dT_hx=t_water - t_brine,
                    cop=cop, q_hp=q_hp, q_backup=q_bu, q_evap=q_evap, q_evap2=q_evap2, p_hp2=p_hp2, q_reg=q_reg, q_reg_sun=q_reg_sun,
                    q_ground=q_ground, t_soil=storage.t_soil, q_pass=q_pass, q_chiller=q_chill, q_cool_unmet=q_unmet,
                    p_hp=p_hp, p_backup=p_bu, p_chiller=p_chill, p_aux=p_aux,
                    p_el_total=p_hp + p_bu + p_chill + p_aux, eer=eer)
        for k, v in vals.items():
            out[k][i] = v
    return out, storage.h, storage.t_soil


def simulate(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Rechnet das Jahr (nach Einschwingjahren) und hängt die Ergebnisse an df an."""
    h = cfg.volume_m3 * C_WATER * cfg.t_store_init
    t_soil = cfg.t_ground
    for _ in range(cfg.warmup_years):
        _, h, t_soil = _simulate_year(df, cfg, h, t_soil)
    h_start = h
    out, h_end, t_soil_end = _simulate_year(df, cfg, h, t_soil)
    res = df.join(pd.DataFrame(out, index=df.index))
    res.attrs["h_start"], res.attrs["h_end"] = h_start, h_end
    res.attrs["t_soil_start"], res.attrs["t_soil_end"] = t_soil, t_soil_end
    return res


def run_simulation(cfg: Config) -> pd.DataFrame:
    """Wetter laden -> Belegung -> Bedarf -> Anlagensimulation."""
    df = (load_weather(cfg)
          .pipe(occupancy, cfg)
          .pipe(usage,cfg)
          .pipe(solar_load, cfg)
          .pipe(dyn_building,cfg)
          .pipe(supply_temp, cfg)
          )
    return simulate(df, cfg)


# --------------------------------------------------------------------------- #
# Kennzahlen
# --------------------------------------------------------------------------- #
KPI_LABELS = {
    "Wel_total_MWh": "Gesamtstromverbrauch, MWh/a",
    "Wel_hp_MWh": "Wärmepumpe, MWh/a",
    "Wel_backup_MWh": "Zusatzheizung, MWh/a",
    "Wel_chiller_MWh": "Kaltwassersatz, MWh/a",
    "Wel_aux_MWh": "Hilfsenergie, MWh/a",
    "Q_heat_MWh": "Heizwärmebedarf, MWh/a",
    "Q_cool_MWh": "Kältebedarf, MWh/a",
    "hp_share_pct": "Deckungsanteil Wärmepumpe, %",
    "jaz_heat": "JAZ Heizen = Wärme / (Strom WP+Zusatzheizung+Hilfsenergie)",
    "q_pass_share_pct": "Anteil passive Kühlung, %",
    "ice_max_pct": "Maximaler Eisanteil, %",
    "t_brine_min": "Minimale Soletemperatur, °C",
    "backup_hours": "Stunden mit Zusatzheizung, h",
    "Qdot_hp_th_kW": "Wärmepumpe thermisch (ausgelegt), kW",
    "Qdot_heat_peak_kW": "Heizlastspitze, kW",
    "Qdot_cool_peak_kW": "Kühllastspitze, kW",
}


def summarize(res: pd.DataFrame, cfg: Config) -> dict:
    mwh = lambda s: float(s.sum()) / 1000.0
    q_heat, q_cool = mwh(res["Qdot_heat_kW"]), mwh(res["Qdot_cool_kW"])
    p_hp, p_bu, p_ch, p_aux = (mwh(res[c]) for c in ("p_hp", "p_backup", "p_chiller", "p_aux"))
    return {
        "Wel_total_MWh": p_hp + p_bu + p_ch + p_aux,
        "Wel_hp_MWh": p_hp, 
        "Wel_backup_MWh": p_bu, 
        "Wel_chiller_MWh": p_ch, 
        "Wel_aux_MWh": p_aux,
        "Q_heat_MWh": q_heat, 
        "Q_cool_MWh": q_cool,
        "hp_share_pct": 100.0 * mwh(res["q_hp"]) / q_heat if q_heat else float("nan"),
        "jaz_heat": q_heat / (p_hp + p_bu + p_aux) if (p_hp + p_bu + p_aux) else float("nan"),
        "q_pass_share_pct": 100.0 * mwh(res["q_pass"]) / q_cool if q_cool else float("nan"),
        "ice_max_pct": 100.0 * float(res["ice_frac"].max()),
        "t_brine_min": float(res["t_brine"].min()),
        "backup_hours": int((res["q_backup"] > 1e-3).sum()),
        "Qdot_hp_th_kW": cfg.hp_th_kw,
        "Qdot_heat_peak_kW": float(res["Qdot_heat_kW"].max()),
        "Qdot_cool_peak_kW": float(res["Qdot_cool_kW"].max()),
    }


def energy_check(res: pd.DataFrame) -> dict:
    """Kontrollbilanzen (müssen ~0 sein): Wärmedeckung und Speicher-Energiebilanz über das Jahr."""
    heat_gap_kw = float((res["Qdot_heat_kW"] - res["q_hp"] - res["q_backup"]).abs().max())
    d_store = res.attrs["h_end"] - res.attrs["h_start"]
    flows = float((res["q_reg"] + res["q_ground"] + res["q_pass"] - res["q_evap"] - res["q_evap2"]).sum() * DH)
    return {"heat_gap_kw": heat_gap_kw, "storage_gap_kwh": float(d_store - flows)}



#%% manual execution and plots
if 0:
    import matplotlib.pyplot as plt
    df = run_simulation(cfg)
    
    
    # --------------------------------------------------
    # PLOTS
    # --------------------------------------------------
    # --------------------------------------------------
    # PLOTS
    # --------------------------------------------------
    
    fig, ax = plt.subplots(4,1,figsize=(14,8))
    
    df["Qdot_heat_kW"].plot(
        ax=ax[0],
        label="Heizung"
    )
    
    df["Qdot_cool_kW"].plot(
        ax=ax[0],
        label="Kühlung"
    )
    
    # df["t_out"].plot(
    #     ax=ax[1],
    #     label="Außentemperatur"
    # )
    
    # df["t_ind"].plot(
    #     ax=ax[1],
    #     label="Raumtemperatur"
    # )
    # Jahresenergiemengen

    heat_energy_MWh = df["Qdot_heat_kW"].sum() / 1000
    cool_energy_MWh = df["Qdot_cool_kW"].sum() / 1000

    print(f"Heizenergie: {heat_energy_MWh:.1f} MWh")
    print(f"Kühlenergie: {cool_energy_MWh:.1f} MWh")
    print(f"Heizlast: {cfg.Qdot_heatSpace_kW:.1f} kW")
    
    ax[0].set_ylabel("Leistung, kW")
    ax[0].legend()
    
    # ax[1].set_ylabel("Temperatur, °C")
    # ax[1].legend()
    
    
    
    df["soc"].plot(
        ax=ax[1],
        label="soc"
    )
    
    
    df["t_store"].plot(
        ax=ax[2],
        label="Speichertemperatur"
    )
    
    df["q_hp"].plot(
        ax=ax[3],
        label="Wärmeleistung Wärmepumpe"
    )
    
    df["q_backup"].plot(
        ax=ax[3],
        label="Wärmeleistung Backup-heater"
    )
    
    df["q_reg"].plot(
        ax=ax[3],
        label="Wärmeleistung Regeneration"
    )
    
    df["q_ground"].plot(
        ax=ax[3],
        label="Wärmeleistung Regeneration Boden"
    )
    
    df["q_pass"].plot(
        ax=ax[3],
        label="Wärmeleistung passives Kühlen"
    )
    
    df["q_chiller"].plot(
        ax=ax[3],
        label="Wärmeleistung aktives Kühlen"
    )
    
    ax[1].set_ylabel("Speicherzustand")
    ax[1].legend()
    
    ax[2].set_ylabel("Temperatur, °C")
    ax[2].legend()
    
    ax[3].set_ylabel("Leistung, kW")
    ax[3].legend()
    
    plt.tight_layout()
    plt.show()
else:
    pass
    