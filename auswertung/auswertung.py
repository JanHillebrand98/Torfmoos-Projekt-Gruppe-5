"""
Auswertung der Messdaten der Sphagnum-Box (Kapitel 5 der Fallstudie).

Eingaben
  --daten        Ordner mit den Rohdaten (daten/roh/*_sensoren.csv), werden NICHT verändert
  --protokoll    Systemprotokoll vom Pi (protokolle.txt, journalctl-Ausgabe)
  --ereignisse   optional: daten/manuell/ereignisprotokoll.csv
                 Spalten: datum,uhrzeit,ereignis,quelle,rekonstruiert
  --start/--ende Auswertungszeitraum (Start = Einsetzen des Mooses)
  --out          Ausgabeordner (z. B. daten/verarbeitet)
  --grenzen-ab  optional: Zeitpunkt, ab dem die Sicherheitsgrenzen der Bewässerung galten;
                 die aktive Phase wird dort in "vor" und "nach" geteilt
  --wasser-ungueltig-ab  optional: Zeitpunkt, ab dem der Wasserstandssensor als
                 ausgefallen gilt (Begründung siehe Kapitel 5.2). Die Werte werden
                 auf NaN gesetzt, nicht ersetzt.

Es werden keine Werte ergänzt oder interpoliert. Ungültige Werte werden
auf NaN gesetzt und in tabelle_bereinigung.csv gezählt.
"""
import argparse
import glob
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 12, "axes.labelsize": 12, "xtick.labelsize": 11,
                     "ytick.labelsize": 11, "legend.fontsize": 10})
import numpy as np
import pandas as pd

# ---------------------------------------------------------------- Parameter
JAHR = 2026
ZIEL_MIN_MM, ZIEL_MAX_MM = 50, 55          # Regelung: nachfüllen ab <= 50 mm bis 55 mm
RH_ZIEL = (80, 85)                          # Zielbereich Luftfeuchte in %
T_ZIEL = (15, 25)                           # Zielbereich Temperatur in °C
ML_PRO_STOSS = 53                           # Pumpenkalibrierung (pumpe_kalibrieren.py)
EINGEFROREN_MIN = 6 * 60                    # gleicher Wert >= 6 h gilt als eingefroren

GUELTIG = {                                 # physikalisch plausible Bereiche
    "temperatur_dht22": (0, 35),          # Box im Labor, Werte darüber sind Störungen (z. B. 110 °C am 31.10.)
    "luftfeuchte": (0.01, 100),
    "luftdruck": (800, 1100),
    "co2": (300, 10000),
    "licht": (0, 100000),
    "wasserstand_mm": (0, 100),
}
SENSOR_NAME = {
    "temperatur_dht22": "Temperatur (DHT22)",
    "luftfeuchte": "Luftfeuchte (DHT22)",
    "luftdruck": "Luftdruck (BMP280)",
    "co2": "CO2 (MH-Z19B)",
    "licht": "Licht (BH1750)",
    "wasserstand_mm": "Wasserstand (Grove)",
}
# Wasserstand: kein Eingefroren-Kriterium (5-mm-Stufen, Messung alle 10 min)
EINGEFROREN_PRUEFEN = ["temperatur_dht22", "luftfeuchte", "luftdruck", "co2", "licht"]


# ---------------------------------------------------------------- Einlesen
def lade_rohdaten(ordner):
    teile = []
    for f in sorted(glob.glob(os.path.join(ordner, "*_sensoren.csv"))):
        df = pd.read_csv(f)
        if len(df):
            teile.append(df)
    df = pd.concat(teile, ignore_index=True)
    df["zeit"] = pd.to_datetime(df["zeit"])
    df = df.sort_values("zeit", kind="stable")
    n_dup = int(df["zeit"].duplicated().sum())
    df = df.drop_duplicates("zeit", keep="first").set_index("zeit")
    return df, n_dup


def lade_protokoll(pfad):
    muster = re.compile(r"^(\w{3} \d{2} \d{2}:\d{2}:\d{2}) \S+ (\S+?)(?:\[\d+\])?: (.*)$")
    zeilen = []
    with open(pfad, encoding="utf-8", errors="replace") as fh:
        for z in fh:
            m = muster.match(z.rstrip("\n"))
            if m:
                t = pd.to_datetime(f"{JAHR} {m.group(1)}", format="%Y %b %d %H:%M:%S")
                zeilen.append((t, m.group(2), m.group(3)))
    return pd.DataFrame(zeilen, columns=["zeit", "prozess", "text"])


def lade_ereignisse(pfad):
    if not pfad or not os.path.exists(pfad):
        return pd.DataFrame(columns=["zeit", "ereignis", "quelle", "rekonstruiert"])
    e = pd.read_csv(pfad)
    e["zeit"] = pd.to_datetime(e["datum"].astype(str) + " " + e["uhrzeit"].fillna("12:00").astype(str))
    return e


def manuelle_wasserstaende(ereignisse):
    """Manuelle Kontrollen des Wasserstands durch das Team (nicht vom Pi erfasst)."""
    spalten = ["zeit", "ohne_uhrzeit", "mm", "mm_min", "mm_max", "ereignis", "quelle"]
    if not len(ereignisse):
        return pd.DataFrame(columns=spalten)
    txt = ereignisse["ereignis"].astype(str)
    e = ereignisse[txt.str.contains("Wasserstand", case=False) & txt.str.contains("manuell", case=False)
                   & ~ereignisse["quelle"].astype(str).str.contains("Pi-Protokoll|Messdaten")].copy()
    e["ohne_uhrzeit"] = e["uhrzeit"].isna()
    werte = e["ereignis"].str.extract(r"(\d+)\s*(?:bis\s*(\d+))?\s*mm")
    e["mm_min"] = pd.to_numeric(werte[0], errors="coerce")
    e["mm_max"] = pd.to_numeric(werte[1], errors="coerce").fillna(e["mm_min"])
    e["mm"] = (e["mm_min"] + e["mm_max"]) / 2
    return e.dropna(subset=["mm"])[spalten]


def vergleich_manuell_sensor(manuell, roh, d):
    """Manuelle Kontrolle neben dem Sensorwert (Stunden- bzw. Tagesmedian)."""
    roh_h = roh["wasserstand_mm"].resample("1h").median()
    gueltig_h = d["wasserstand_mm"].resample("1h").median()
    roh_tag = roh["wasserstand_mm"].groupby(roh.index.date).median()
    gueltig_tag = d["wasserstand_mm"].groupby(d.index.date).median()
    zeilen = []
    for _, m in manuell.iterrows():
        if m["ohne_uhrzeit"]:
            tag = m["zeit"].date()
            sensor, gueltig, zp = roh_tag.get(tag, np.nan), gueltig_tag.get(tag, np.nan), m["zeit"].strftime("%d.%m. (Tag)")
        else:
            t = m["zeit"].floor("h")
            sensor, gueltig, zp = roh_h.get(t, np.nan), gueltig_h.get(t, np.nan), m["zeit"].strftime("%d.%m. %H:%M")
        zeilen.append({"Zeitpunkt": zp, "manuelle Kontrolle": m["ereignis"], "Sensor (mm, Median)": sensor,
                       "Sensorwert gültig": "ja" if pd.notna(gueltig) else "nein (Sensorausfall)", "Quelle": m["quelle"]})
    return pd.DataFrame(zeilen)


# ---------------------------------------------------------------- Bereinigung
def laengen_gleicher_werte(s):
    gruppe = (s != s.shift()).cumsum()
    return s.groupby(gruppe).transform("size")


def bereinigen(df, wasser_ungueltig_ab=None, wasser_gueltig_ab=None):
    d = df.copy()
    n_ausfall_wasser = 0
    n_test_wasser = 0
    if wasser_gueltig_ab is not None:              # Testbetrieb des Sensors (Glas, Umbauten)
        maske = (d.index < wasser_gueltig_ab) & d["wasserstand_mm"].notna()
        n_test_wasser = int(maske.sum())
    if wasser_ungueltig_ab is not None:
        maske = (d.index >= wasser_ungueltig_ab) & d["wasserstand_mm"].notna()
        n_ausfall_wasser = int(maske.sum())
    zeilen = []
    for spalte, (lo, hi) in GUELTIG.items():
        s = d[spalte]
        n_vorhanden = int(s.notna().sum())
        fehl = s.notna() & ~s.between(lo, hi)
        d.loc[fehl, spalte] = np.nan

        eingefroren = pd.Series(False, index=d.index)
        if spalte in EINGEFROREN_PRUEFEN:
            s2 = d[spalte]
            lang = laengen_gleicher_werte(s2) >= EINGEFROREN_MIN
            eingefroren = s2.notna() & lang
            if spalte == "licht":                      # nachts sind 0 lx normal
                eingefroren &= s2 != 0
            d.loc[eingefroren, spalte] = np.nan

        if spalte == "wasserstand_mm" and wasser_gueltig_ab is not None:
            d.loc[d.index < wasser_gueltig_ab, spalte] = np.nan
        if spalte == "wasserstand_mm" and wasser_ungueltig_ab is not None:
            d.loc[d.index >= wasser_ungueltig_ab, spalte] = np.nan

        ausfall = pd.Series(False, index=d.index)
        if spalte == "licht":                          # LED an, aber 0 lx gemessen
            ausfall = (d["licht_an"] == 1) & (d["licht"] == 0)
            d.loc[ausfall, spalte] = np.nan

        zeilen.append({
            "Sensor": SENSOR_NAME[spalte],
            "Werte vorhanden": n_vorhanden,
            "Fehlwerte (außerhalb Bereich)": int(fehl.sum()),
            "eingefroren (>= 6 h gleich)": int(eingefroren.sum()),
            "0 lx bei eingeschalteter LED": int(ausfall.sum()) if spalte == "licht" else "",
            "Testbetrieb des Sensors": n_test_wasser if spalte == "wasserstand_mm" else "",
            "nach Sensorausfall ungültig": n_ausfall_wasser if spalte == "wasserstand_mm" else "",
            "gültig": int(d[spalte].notna().sum()),
        })
    return d, pd.DataFrame(zeilen)


# ---------------------------------------------------------------- Phasen der Bewässerung
def phasen_aus_protokoll(prot, start, ende):
    b = prot[(prot["prozess"] == "systemd") & prot["text"].str.startswith("Started bewaesserung")]
    g = prot[prot["text"].str.startswith("Gesperrt")]
    wechsel = sorted([(t, "aktiv") for t in b["zeit"]] + [(t, "gesperrt") for t in g["zeit"]])
    grenzen = [(start, "ohne Protokoll")] + [(t, z) for t, z in wechsel if start <= t <= ende]
    phasen = []
    for i, (t, zustand) in enumerate(grenzen):
        t_ende = grenzen[i + 1][0] if i + 1 < len(grenzen) else ende
        if phasen and phasen[-1]["Zustand"] == zustand:
            phasen[-1]["bis"] = t_ende
        elif t_ende > t:
            phasen.append({"Zustand": zustand, "von": t, "bis": t_ende})
    df = pd.DataFrame(phasen)
    return df


def phasen_teilen(phasen, t_grenze):
    """Teilt die Phase, in die t_grenze fällt, in einen Teil davor und danach."""
    if t_grenze is None:
        return phasen
    zeilen = []
    for _, p in phasen.iterrows():
        if p["von"] < t_grenze < p["bis"] and p["Zustand"] == "aktiv":
            zeilen.append({"Zustand": "aktiv (ohne Grenzen)", "von": p["von"], "bis": t_grenze})
            zeilen.append({"Zustand": "aktiv", "von": t_grenze, "bis": p["bis"]})
        elif p["Zustand"] == "aktiv" and p["bis"] <= t_grenze:
            zeilen.append({"Zustand": "aktiv (ohne Grenzen)", "von": p["von"], "bis": p["bis"]})
        else:
            zeilen.append(p.to_dict())
    return pd.DataFrame(zeilen)


def manuelle_eingriffe(ereignisse):
    """Manuelle Eingriffe = Ereignisse, die mit 'Wasser manuell' beginnen (entnommen oder nachgefüllt)."""
    if not len(ereignisse):
        return pd.Series(dtype="datetime64[ns]")
    m = ereignisse["ereignis"].astype(str).str.match(r"Wasser manuell (entnommen|nachgefüllt)", case=False)
    return ereignisse.loc[m, "zeit"]


def kennzahlen_wasserstand(d, phasen, prot, ereignisse):
    stoesse = prot[prot["text"].str.match(r"Sto(ß|ss) \d+: Pumpe")]["zeit"]
    manuell = manuelle_eingriffe(ereignisse)
    zeilen = []
    for _, p in phasen.iterrows():
        w = d.loc[(d.index >= p["von"]) & (d.index < p["bis"]), "wasserstand_mm"]
        g = w.dropna()
        n = len(g)
        rh = d.loc[(d.index >= p["von"]) & (d.index < p["bis"]), "luftfeuchte"].dropna()
        anteil = lambda maske: round(100 * maske.sum() / n, 1) if n else np.nan
        n_st = int(((stoesse >= p["von"]) & (stoesse < p["bis"])).sum())
        zeilen.append({
            "Phase": p["Zustand"],
            "von": p["von"].strftime("%d.%m. %H:%M"),
            "bis": p["bis"].strftime("%d.%m. %H:%M"),
            "Dauer (h)": round((p["bis"] - p["von"]).total_seconds() / 3600, 1),
            "gültige Minuten": n,
            "Median (mm)": g.median() if n else np.nan,
            "Min (mm)": g.min() if n else np.nan,
            "Max (mm)": g.max() if n else np.nan,
            "unter Ziel <50 mm (%)": anteil(g < ZIEL_MIN_MM),
            "im Ziel 50–55 mm (%)": anteil(g.between(ZIEL_MIN_MM, ZIEL_MAX_MM)),
            "über Ziel >55 mm (%)": anteil(g > ZIEL_MAX_MM),
            "Pumpstöße": n_st,
            "Wasser (ml, ca.)": n_st * ML_PRO_STOSS,
            "manuelle Eingriffe": int(((manuell >= p["von"]) & (manuell < p["bis"])).sum()),
            "Luftfeuchte Median (%)": round(rh.median(), 1) if len(rh) else np.nan,
            "Luftfeuchte im Ziel 80–85 % (%)": round(100 * rh.between(*RH_ZIEL).mean(), 1) if len(rh) else np.nan,
        })
    return pd.DataFrame(zeilen), stoesse


def reaktion_auf_stoesse(prot):
    """Wasserstand vor und nach jeder Folge von Pumpstößen (aus dem Protokoll)."""
    t = prot[prot["prozess"] == "python"]
    pegel = t[t["text"].str.match(r"Wasserstand \d+ mm")].copy()
    pegel["mm"] = pegel["text"].str.extract(r"(\d+)").astype(int)
    stoss = t[t["text"].str.match(r"Sto(ß|ss) \d+: Pumpe")].copy()
    stoss["nr"] = stoss["text"].str.extract(r"(\d+)").astype(int)
    serien, aktuelle = [], None
    for _, r in stoss.iterrows():
        if r["nr"] == 1:
            aktuelle = {"Beginn": r["zeit"], "Stöße": 0}
            serien.append(aktuelle)
        aktuelle["Stöße"] += 1
        aktuelle["Ende"] = r["zeit"]
    zeilen = []
    for s in serien:
        vor = pegel[pegel["zeit"] <= s["Beginn"]]["mm"]
        nach = pegel[(pegel["zeit"] > s["Ende"]) & (pegel["zeit"] <= s["Ende"] + pd.Timedelta("5min"))]["mm"]
        endtext = t[(t["zeit"] > s["Ende"]) & (t["zeit"] <= s["Ende"] + pd.Timedelta("5min"))
                    & t["text"].str.match(r"Ziel erreicht|Gesperrt")]["text"]
        zeilen.append({
            "Beginn": s["Beginn"].strftime("%d.%m. %H:%M"),
            "Stöße": s["Stöße"],
            "Wasser (ml, ca.)": s["Stöße"] * ML_PRO_STOSS,
            "Wasserstand vorher (mm)": int(vor.iloc[-1]) if len(vor) else "",
            "Wasserstand nachher (mm)": int(nach.iloc[-1]) if len(nach) else "",
            "Ergebnis": endtext.iloc[0] if len(endtext) else "",
        })
    return pd.DataFrame(zeilen)


# ---------------------------------------------------------------- Verfügbarkeit und Sensorfehler
def verfuegbarkeit_tag(d, start, ende):
    index = pd.date_range(start.floor("min"), ende, freq="1min", inclusive="left")
    voll = d.reindex(index)
    v = voll[list(GUELTIG)].notna().groupby(voll.index.date).mean() * 100
    v.columns = [SENSOR_NAME[c] for c in v.columns]
    return v.round(1)


def sensorfehler_tag(prot):
    t = prot[prot["prozess"] == "python"]
    fehler = t[t["text"].str.contains("Errno|nicht auf", regex=True)].copy()
    fehler["sensor"] = fehler["text"].str.extract(r"^(\w+):")
    return fehler.groupby([fehler["zeit"].dt.date, "sensor"]).size().unstack(fill_value=0)


def wasserstand_spruenge_tag(d, schwelle=30):
    """Sprünge >= schwelle mm zwischen zwei aufeinanderfolgenden Messungen (alle 10 min)."""
    w = d["wasserstand_mm"].dropna()
    w = w[w != w.shift()]                       # nur Wertwechsel
    dt = w.index.to_series().diff()
    sprung = (w.diff().abs() >= schwelle) & (dt <= pd.Timedelta("15min"))
    return sprung.groupby(w.index.date).sum().rename(f"Sprünge >= {schwelle} mm")


def klima_tag(d):
    rh = d["luftfeuchte"]
    t = d["temperatur_dht22"]
    g = d.groupby(d.index.date)
    return pd.DataFrame({
        "Luftfeuchte Median (%)": g["luftfeuchte"].median().round(1),
        "Luftfeuchte im Ziel 80–85 % (%)": (rh.between(*RH_ZIEL).groupby(d.index.date).sum()
                                             / rh.notna().groupby(d.index.date).sum() * 100).round(1),
        "Temperatur Median (°C)": g["temperatur_dht22"].median().round(1),
        "Temperatur im Ziel 15–25 °C (%)": (t.between(*T_ZIEL).groupby(d.index.date).sum()
                                            / t.notna().groupby(d.index.date).sum() * 100).round(1),
    })


# ---------------------------------------------------------------- Grafiken
FARBE = {"aktiv (ohne Grenzen)": "#fff3c4", "aktiv": "#c8e6c9", "gesperrt": "#ffcdd2", "ohne Protokoll": "#eeeeee"}


def grafik_wasserstand(d, phasen, stoesse, prot, manuell, roh, w_ab, pfad):
    fig, ax = plt.subplots(figsize=(10, 5.2))
    for _, p in phasen.iterrows():
        ax.axvspan(p["von"], p["bis"], color=FARBE.get(p["Zustand"], "#eeeeee"), lw=0)
    ax.axhspan(ZIEL_MIN_MM, ZIEL_MAX_MM, color="#2e7d32", alpha=0.15, lw=0, label="Zielbereich 50–55 mm")
    ax.plot(d.index, d["wasserstand_mm"], color="#90caf9", lw=0.6, label="Wasserstand (Minutenwerte)")
    h = d["wasserstand_mm"].resample("1h").median()
    ax.plot(h.index, h.values, color="#0d47a1", lw=1.4, label="Wasserstand (Stundenmedian)")
    if len(stoesse):
        ax.scatter(stoesse, [ZIEL_MAX_MM + 40] * len(stoesse), marker="v", color="#1565c0", s=40, label="Pumpstoß")
    sperren = prot[prot["text"].str.startswith("Gesperrt")]["zeit"]
    for t in sperren:
        ax.axvline(t, color="#c62828", lw=1, ls="--")
    if w_ab is not None:
        ungueltig = roh.loc[roh.index >= w_ab, "wasserstand_mm"].resample("1h").median()
        ax.plot(ungueltig.index, ungueltig.values, color="#9e9e9e", lw=0.9, ls="--",
                label="Sensor nach Ausfall (ungültig, nicht ausgewertet)")
    if len(manuell):
        ax.errorbar(manuell["zeit"], manuell["mm"],
                    yerr=[manuell["mm"] - manuell["mm_min"], manuell["mm_max"] - manuell["mm"]],
                    fmt="D", color="#ef6c00", ms=6, capsize=3, lw=1.2, zorder=5, label="manuelle Kontrolle (Team)")
    for z, f in FARBE.items():
        ax.fill_between([], [], color=f, label=f"Bewässerung {z}")
    ax.plot([], [], color="#c62828", ls="--", label="Sperre")
    ax.set_ylabel("Wasserstand (mm)")
    ax.set_ylim(0, 105)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, frameon=False)
    ax.grid(alpha=0.3)
    import matplotlib.dates as mdates
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
    fig.tight_layout()
    fig.savefig(pfad, dpi=200)
    plt.close(fig)


def grafik_verfuegbarkeit(v, d, pfad):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.4), sharex=False,
                                   gridspec_kw={"height_ratios": [3, 1.3]})
    im = ax1.imshow(v.T.values, aspect="auto", cmap="RdYlGn", vmin=0, vmax=100)
    ax1.set_yticks(range(len(v.columns)), v.columns, fontsize=11)
    ax1.set_xticks([])
    fig.colorbar(im, ax=ax1, label="gültige Minuten (%)", fraction=0.03)
    rh = d["luftfeuchte"].groupby(d.index.date).median().reindex(v.index)
    ax2.plot(range(len(rh)), rh.values, color="#1565c0", lw=1.2, marker="o", ms=3)
    ax2.axhspan(*RH_ZIEL, color="#2e7d32", alpha=0.15, lw=0)
    ax2.set_xlim(-0.5, len(rh) - 0.5)
    ax2.set_xticks(range(len(rh)), [t.strftime("%d.%m.") for t in rh.index], rotation=90, fontsize=10)
    ax2.set_ylabel("Luftfeuchte\nTagesmedian (%)", fontsize=11)
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(pfad, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- Hauptprogramm
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--daten", required=True)
    ap.add_argument("--protokoll", required=True)
    ap.add_argument("--ereignisse", default=None)
    ap.add_argument("--start", required=True, help="Einsetzen des Mooses, z. B. 2026-10-30")
    ap.add_argument("--ende", default="2026-11-25 10:48")
    ap.add_argument("--out", required=True)
    ap.add_argument("--wasser-gueltig-ab", default=None, help="z. B. '2026-11-02 13:20' (Ende Testbetrieb Sensor)")
    ap.add_argument("--grenzen-ab", default=None, help="z. B. '2026-11-02 15:42'")
    ap.add_argument("--wasser-ungueltig-ab", default=None,
                    help="z. B. '2026-11-05 08:44' (Wasserstandssensor ausgefallen)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    start, ende = pd.Timestamp(a.start), pd.Timestamp(a.ende)

    roh, n_dup = lade_rohdaten(a.daten)
    roh = roh[(roh.index >= start) & (roh.index < ende)]
    prot = lade_protokoll(a.protokoll)
    ereignisse = lade_ereignisse(a.ereignisse)

    w_ab = pd.Timestamp(a.wasser_ungueltig_ab) if a.wasser_ungueltig_ab else None
    w_gueltig = pd.Timestamp(a.wasser_gueltig_ab) if a.wasser_gueltig_ab else None
    d, bereinigung = bereinigen(roh, w_ab, w_gueltig)
    erwartet = int((ende - start).total_seconds() // 60)
    bereinigung.insert(1, "Minuten im Zeitraum", erwartet)
    bereinigung["Datenverfügbarkeit (%)"] = (bereinigung["gültig"] / erwartet * 100).round(1)

    phasen = phasen_aus_protokoll(prot, start, ende)
    phasen = phasen_teilen(phasen, pd.Timestamp(a.grenzen_ab) if a.grenzen_ab else None)
    tf2, stoesse = kennzahlen_wasserstand(d, phasen, prot, ereignisse)
    reaktion = reaktion_auf_stoesse(prot)
    verf = verfuegbarkeit_tag(d, start, ende)
    fehler = sensorfehler_tag(prot)
    fehler = fehler.join(wasserstand_spruenge_tag(d), how="outer").fillna(0).astype(int)
    klima = klima_tag(d)

    d.to_csv(os.path.join(a.out, "messdaten_bereinigt.csv"))
    bereinigung.to_csv(os.path.join(a.out, "tabelle_bereinigung.csv"), index=False)
    tf2.to_csv(os.path.join(a.out, "tabelle_tf2_wasserstand_phasen.csv"), index=False)
    reaktion.to_csv(os.path.join(a.out, "tabelle_tf2_pumpserien.csv"), index=False)
    verf.to_csv(os.path.join(a.out, "tabelle_tf3_verfuegbarkeit_tag.csv"))
    fehler.to_csv(os.path.join(a.out, "tabelle_tf3_sensorfehler_tag.csv"))
    klima.to_csv(os.path.join(a.out, "tabelle_klima_tag.csv"))
    manuell = manuelle_wasserstaende(ereignisse)
    vergleich = vergleich_manuell_sensor(manuell, roh, d)
    vergleich.to_csv(os.path.join(a.out, "tabelle_tf3_manuell_vs_sensor.csv"), index=False)
    grafik_wasserstand(d, phasen, stoesse, prot, manuell, roh, w_ab, os.path.join(a.out, "abb_wasserstand_phasen.png"))
    grafik_verfuegbarkeit(verf, d, os.path.join(a.out, "abb_verfuegbarkeit.png"))

    pd.set_option("display.width", 200)
    print(f"Zeitraum {start} bis {ende}, doppelte Zeitstempel entfernt: {n_dup}\n")
    print("BEREINIGUNG\n", bereinigung.to_string(index=False), "\n")
    print("TF2 WASSERSTAND JE PHASE\n", tf2.to_string(index=False), "\n")
    print("TF2 PUMPSERIEN\n", reaktion.to_string(index=False), "\n")
    print("TF3 SENSORFEHLER IM PROTOKOLL JE TAG\n", fehler.to_string(), "\n")
    print("TF3 MANUELLE KONTROLLE VS. SENSOR\n", vergleich.to_string(index=False), "\n")
    print("KLIMA JE TAG\n", klima.to_string())


if __name__ == "__main__":
    main()
