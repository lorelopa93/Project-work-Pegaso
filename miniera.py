"""
SIMULAZIONE PROCESSO PRODUTTIVO NEL SETTORE PRIMARIO: ESTRAZIONE MINERARIA

- 3 output: Minerale di ferro, Minerale di rame, Inerti (pietrisco)
- Quantità generate casualmente (tonnellate)
- Risorse condivise in competizione: manodopera, escavatori, camion, impianto di frantumazione/selezione
- Due linee produttive chiaramente distinte:
    1) SEQUENZIALE A FASI: prima scavo+trasporto di tutto il lotto, poi impianto su tutto il lotto
    2) CONTINUO IN CONTINUITÀ: ogni giorno scavo+trasporto e impianto procedono insieme (con accumulo su piazzale)

Ripetibilità:
- Se rispondi "S" alla domanda sulla ripetibilità, viene usato internamente il codice 2026 per ottenere sempre lo stesso lotto.
- Se rispondi "N", le quantità cambiano a ogni esecuzione.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, Optional, Tuple


# ************************
# STRUTTURE DATI
# ************************

@dataclass(frozen=True)
class ProfiloMateriale:
    nome: str
    # ore per tonnellata (t) richieste da ciascuna risorsa
    ore_escavatore_per_t: float
    ore_camion_per_t: float
    ore_impianto_per_t: float
    ore_addetti_scavo_per_t: float
    ore_addetti_impianto_per_t: float


@dataclass(frozen=True)
class Dotazione:
    addetti: int
    ore_per_addetto_al_giorno: float
    escavatori: int
    ore_escavatore_al_giorno: float
    camion: int
    ore_camion_al_giorno: float
    impianti: int
    ore_impianto_al_giorno: float


# ************************
# LETTURA INPUT (SENZA DEFAULT)
# ************************

def _leggi(testo: str) -> str:
    return input(testo).strip()


def chiedi_sn(domanda: str) -> bool:
    while True:
        s = _leggi(f"{domanda} [S/N]: ").upper()
        if s in ("S", "SI", "SÌ"):
            return True
        if s in ("N", "NO"):
            return False
        print("Rispondere con S oppure N.")


def chiedi_intero(domanda: str, minimo: int = 0) -> int:
    while True:
        s = _leggi(f"{domanda}: ")
        if s == "":
            print("Inserire un valore.")
            continue
        try:
            v = int(s)
        except ValueError:
            print("Inserire un numero intero valido.")
            continue
        if v < minimo:
            print(f"Inserire un valore maggiore o uguale a {minimo}.")
            continue
        return v


def chiedi_reale(domanda: str, minimo: float = 0.0) -> float:
    while True:
        s = _leggi(f"{domanda}: ")
        if s == "":
            print("Inserire un valore.")
            continue
        s = s.replace(",", ".")
        try:
            v = float(s)
        except ValueError:
            print("Inserire un numero valido.")
            continue
        if v < minimo:
            print(f"Inserire un valore maggiore o uguale a {minimo}.")
            continue
        return v


def chiedi_ore_giornaliere(domanda: str) -> float:
    while True:
        v = chiedi_reale(domanda, minimo=0.01)
        if v > 24:
            print("Valore non valido: una giornata ha al massimo 24 ore.")
            continue
        return v


def chiedi_percentuale_10_90(domanda: str) -> float:
    """
    Restituisce una quota tra 0.10 e 0.90.
    Input ammessi: 60, 60%, 0.6 (interpretato come 60%).
    """
    while True:
        s = _leggi(f"{domanda} (da 10% a 90%): ")
        if s == "":
            print("Inserire un valore.")
            continue
        s = s.replace("%", "").replace(",", ".")
        try:
            v = float(s)
        except ValueError:
            print("Inserire una percentuale valida, ad esempio 60 oppure 60%.")
            continue

        if 0 < v <= 1:
            v = v * 100  # 0.6 -> 60

        if v < 10 or v > 90:
            print("Percentuale fuori intervallo: inserire un valore tra 10 e 90.")
            continue

        return v / 100.0


# ************************
# LOTTO CASUALE
# ************************

def genera_lotto(materiali: Tuple[str, ...], t_min: int, t_max: int, seme: Optional[int]) -> Dict[str, float]:
    if seme is not None:
        random.seed(seme)
    return {m: float(random.randint(t_min, t_max)) for m in materiali}


# ************************
# CAPACITÀ GIORNALIERE
# ************************

def ore_manodopera_al_giorno(d: Dotazione) -> float:
    return d.addetti * d.ore_per_addetto_al_giorno


def ore_escavatori_al_giorno(d: Dotazione) -> float:
    return d.escavatori * d.ore_escavatore_al_giorno


def ore_camion_al_giorno(d: Dotazione) -> float:
    return d.camion * d.ore_camion_al_giorno


def ore_impianti_al_giorno(d: Dotazione) -> float:
    return d.impianti * d.ore_impianto_al_giorno


# ************************
# COMPETIZIONE RISORSE
# ************************

def ripartisci(capacita_tot: float, fabbisogni: Dict[str, float]) -> Dict[str, float]:
    totale = sum(max(0.0, v) for v in fabbisogni.values())
    if capacita_tot <= 0 or totale <= 0:
        return {k: 0.0 for k in fabbisogni}
    return {k: capacita_tot * (max(0.0, v) / totale) for k, v in fabbisogni.items()}


def controlla_avanzamento(qta: float, fase: str) -> None:
    if qta <= 1e-9:
        raise RuntimeError(
            f"La simulazione non avanza nella fase '{fase}'. "
            "Aumentare ore, addetti o mezzi, oppure ridurre le ore per tonnellata."
        )


# ************************
# LINEA 1: SEQUENZIALE A FASI
# ************************

def simula_sequenziale(
    lotto_t: Dict[str, float],
    profili: Dict[str, ProfiloMateriale],
    dotazione: Dotazione,
    dettagli: bool
) -> Dict:
    residuo_scavo = {k: float(v) for k, v in lotto_t.items()}
    residuo_impianto = {k: float(v) for k, v in lotto_t.items()}

    giorni = 0
    giorni_scavo = 0
    giorni_impianto = 0
    fine_materiale: Dict[str, int] = {k: 0 for k in lotto_t}

    cap_uomini = ore_manodopera_al_giorno(dotazione)
    cap_esc = ore_escavatori_al_giorno(dotazione)
    cap_cam = ore_camion_al_giorno(dotazione)
    cap_imp = ore_impianti_al_giorno(dotazione)

    # FASE 1: SCAVO + TRASPORTO
    while sum(residuo_scavo.values()) > 1e-9:
        giorni += 1
        giorni_scavo += 1

        fab_esc = {m: residuo_scavo[m] * profili[m].ore_escavatore_per_t for m in residuo_scavo}
        fab_cam = {m: residuo_scavo[m] * profili[m].ore_camion_per_t for m in residuo_scavo}
        fab_uomini = {m: residuo_scavo[m] * profili[m].ore_addetti_scavo_per_t for m in residuo_scavo}

        alloc_esc = ripartisci(cap_esc, fab_esc)
        alloc_cam = ripartisci(cap_cam, fab_cam)
        alloc_uomini = ripartisci(cap_uomini, fab_uomini)

        prodotto_oggi = 0.0
        for m in residuo_scavo:
            p = profili[m]
            t_esc = alloc_esc[m] / p.ore_escavatore_per_t
            t_cam = alloc_cam[m] / p.ore_camion_per_t
            t_uom = alloc_uomini[m] / p.ore_addetti_scavo_per_t
            t_oggi = min(residuo_scavo[m], t_esc, t_cam, t_uom)

            residuo_scavo[m] -= t_oggi
            prodotto_oggi += t_oggi

        controlla_avanzamento(prodotto_oggi, "scavo+trasporto")

        if dettagli:
            print(f"* SEQUENZIALE * Giorno {giorni} * Scavo+Trasporto: {prodotto_oggi:.2f} t * Residuo: {sum(residuo_scavo.values()):.2f} t")

    # FASE 2: IMPIANTO
    while sum(residuo_impianto.values()) > 1e-9:
        giorni += 1
        giorni_impianto += 1

        fab_imp = {m: residuo_impianto[m] * profili[m].ore_impianto_per_t for m in residuo_impianto}
        fab_uomini = {m: residuo_impianto[m] * profili[m].ore_addetti_impianto_per_t for m in residuo_impianto}

        alloc_imp = ripartisci(cap_imp, fab_imp)
        alloc_uomini = ripartisci(cap_uomini, fab_uomini)

        lavorato_oggi = 0.0
        for m in residuo_impianto:
            p = profili[m]
            t_imp = alloc_imp[m] / p.ore_impianto_per_t
            t_uom = alloc_uomini[m] / p.ore_addetti_impianto_per_t
            t_oggi = min(residuo_impianto[m], t_imp, t_uom)

            residuo_impianto[m] -= t_oggi
            lavorato_oggi += t_oggi

            if fine_materiale[m] == 0 and residuo_impianto[m] <= 1e-9:
                fine_materiale[m] = giorni

        controlla_avanzamento(lavorato_oggi, "impianto")

        if dettagli:
            print(f"* SEQUENZIALE * Giorno {giorni} * Impianto: {lavorato_oggi:.2f} t * Residuo: {sum(residuo_impianto.values()):.2f} t")

    return {
        "schema": "sequenziale_a_fasi",
        "giorni_totali": giorni,
        "giorni_scavo_trasporto": giorni_scavo,
        "giorni_impianto": giorni_impianto,
        "lotto_t": lotto_t,
        "fine_materiale": fine_materiale,
    }


# ************************
# LINEA 2: CONTINUO IN CONTINUITÀ
# ************************

def simula_continuo(
    lotto_t: Dict[str, float],
    profili: Dict[str, ProfiloMateriale],
    dotazione: Dotazione,
    quota_uomini_scavo: float,
    dettagli: bool
) -> Dict:
    residuo_scavo = {k: float(v) for k, v in lotto_t.items()}
    residuo_impianto = {k: float(v) for k, v in lotto_t.items()}
    piazzale = {k: 0.0 for k in lotto_t}

    giorni = 0
    fine_materiale: Dict[str, int] = {k: 0 for k in lotto_t}

    cap_uomini_tot = ore_manodopera_al_giorno(dotazione)
    cap_esc = ore_escavatori_al_giorno(dotazione)
    cap_cam = ore_camion_al_giorno(dotazione)
    cap_imp = ore_impianti_al_giorno(dotazione)

    while sum(residuo_impianto.values()) > 1e-9:
        giorni += 1

        cap_uomini_scavo = cap_uomini_tot * quota_uomini_scavo
        cap_uomini_imp = cap_uomini_tot * (1.0 - quota_uomini_scavo)

        # A) SCAVO + TRASPORTO (riempie piazzale)
        fab_esc = {m: residuo_scavo[m] * profili[m].ore_escavatore_per_t for m in residuo_scavo}
        fab_cam = {m: residuo_scavo[m] * profili[m].ore_camion_per_t for m in residuo_scavo}
        fab_uomini_scavo = {m: residuo_scavo[m] * profili[m].ore_addetti_scavo_per_t for m in residuo_scavo}

        alloc_esc = ripartisci(cap_esc, fab_esc)
        alloc_cam = ripartisci(cap_cam, fab_cam)
        alloc_uomini_scavo = ripartisci(cap_uomini_scavo, fab_uomini_scavo)

        estratto_oggi = 0.0
        if sum(residuo_scavo.values()) > 1e-9:
            for m in residuo_scavo:
                p = profili[m]
                t_esc = alloc_esc[m] / p.ore_escavatore_per_t
                t_cam = alloc_cam[m] / p.ore_camion_per_t
                t_uom = alloc_uomini_scavo[m] / p.ore_addetti_scavo_per_t
                t_oggi = min(residuo_scavo[m], t_esc, t_cam, t_uom)

                residuo_scavo[m] -= t_oggi
                piazzale[m] += t_oggi
                estratto_oggi += t_oggi

        # B) IMPIANTO (svuota piazzale)
        fab_imp = {m: piazzale[m] * profili[m].ore_impianto_per_t for m in piazzale}
        fab_uomini_imp = {m: piazzale[m] * profili[m].ore_addetti_impianto_per_t for m in piazzale}

        alloc_imp = ripartisci(cap_imp, fab_imp)
        alloc_uomini_imp = ripartisci(cap_uomini_imp, fab_uomini_imp)

        lavorato_oggi = 0.0
        for m in piazzale:
            if piazzale[m] <= 1e-9 or residuo_impianto[m] <= 1e-9:
                continue

            p = profili[m]
            t_imp = alloc_imp[m] / p.ore_impianto_per_t
            t_uom = alloc_uomini_imp[m] / p.ore_addetti_impianto_per_t
            t_oggi = min(piazzale[m], residuo_impianto[m], t_imp, t_uom)

            piazzale[m] -= t_oggi
            residuo_impianto[m] -= t_oggi
            lavorato_oggi += t_oggi

            if fine_materiale[m] == 0 and residuo_impianto[m] <= 1e-9:
                fine_materiale[m] = giorni

        controlla_avanzamento(estratto_oggi + lavorato_oggi, "continuo(scavo+impianto)")

        if dettagli:
            print(
                f"* CONTINUO * Giorno {giorni} * Estratto: {estratto_oggi:.2f} t * "
                f"Lavorato: {lavorato_oggi:.2f} t * Piazzale: {sum(piazzale.values()):.2f} t"
            )

    return {
        "schema": "continuo_in_continuita",
        "giorni_totali": giorni,
        "quota_uomini_scavo": quota_uomini_scavo,
        "lotto_t": lotto_t,
        "fine_materiale": fine_materiale,
    }


# ************************
# STAMPA RISULTATI
# ************************

def stampa_risultati(ris: Dict) -> None:
    print("\n" + "*" * 78)
    print(f"RISULTATI - {ris['schema'].upper()}")
    print("*" * 78)

    print("Quantità del lotto (t):")
    for m, q in ris["lotto_t"].items():
        print(f"  - {m}: {q:.0f} t")

    print(f"\nGiorni totali necessari: {ris['giorni_totali']}")

    if "giorni_scavo_trasporto" in ris:
        print(f"  - Giorni scavo+trasporto: {ris['giorni_scavo_trasporto']}")
        print(f"  - Giorni impianto: {ris['giorni_impianto']}")

    if "quota_uomini_scavo" in ris:
        print(f"Percentuale manodopera destinata a scavo e trasporto: {ris['quota_uomini_scavo']*100:.0f}%")

    print("\nGiorno di completamento per materiale (prodotto pronto):")
    for m, g in ris["fine_materiale"].items():
        print(f"  - {m}: giorno {g}")

    print("*" * 78)


# ************************
# MAIN
# ************************

def main() -> None:
    materiali = ("Minerale di ferro", "Minerale di rame", "Inerti (pietrisco)")

    # Valori iniziali (ore per tonnellata) - se non personalizzi, restano questi
    profili: Dict[str, ProfiloMateriale] = {
        "Minerale di ferro": ProfiloMateriale(
            nome="Minerale di ferro",
            ore_escavatore_per_t=0.020,
            ore_camion_per_t=0.030,
            ore_impianto_per_t=0.040,
            ore_addetti_scavo_per_t=0.015,
            ore_addetti_impianto_per_t=0.020,
        ),
        "Minerale di rame": ProfiloMateriale(
            nome="Minerale di rame",
            ore_escavatore_per_t=0.030,
            ore_camion_per_t=0.040,
            ore_impianto_per_t=0.055,
            ore_addetti_scavo_per_t=0.020,
            ore_addetti_impianto_per_t=0.030,
        ),
        "Inerti (pietrisco)": ProfiloMateriale(
            nome="Inerti (pietrisco)",
            ore_escavatore_per_t=0.015,
            ore_camion_per_t=0.025,
            ore_impianto_per_t=0.020,
            ore_addetti_scavo_per_t=0.010,
            ore_addetti_impianto_per_t=0.012,
        ),
    }

    print("\n" + "*" * 78)
    print("SIMULAZIONE MINIERA - IMPOSTAZIONI LOTTO")
    print("*" * 78)

    ripetibile = chiedi_sn("Vuoi risultati ripetibili")
    seme = 2026 if ripetibile else None

    t_min = chiedi_intero("Tonnellate minime per materiale", minimo=1)
    while True:
        t_max = chiedi_intero("Tonnellate massime per materiale", minimo=1)
        if t_max < t_min:
            print("Valore non valido: la quantità massima deve essere maggiore o uguale alla quantità minima.")
            continue
        break

    lotto = genera_lotto(materiali, t_min, t_max, seme)

    personalizza = chiedi_sn("Vuoi inserire manualmente le ore per tonnellata dei materiali")
    if personalizza:
        for m in materiali:
            print("\n" + "*" * 78)
            print(f"PARAMETRI - {m.upper()} (ORE PER TONNELLATA)")
            print("*" * 78)
            esc = chiedi_reale("Ore escavatore per tonnellata", minimo=0.0001)
            cam = chiedi_reale("Ore camion per tonnellata", minimo=0.0001)
            imp = chiedi_reale("Ore impianto per tonnellata", minimo=0.0001)
            u_sc = chiedi_reale("Ore addetti scavo per tonnellata", minimo=0.0001)
            u_im = chiedi_reale("Ore addetti impianto per tonnellata", minimo=0.0001)
            profili[m] = ProfiloMateriale(m, esc, cam, imp, u_sc, u_im)

    print("\n" + "*" * 78)
    print("RISORSE - LINEA SEQUENZIALE (A FASI)")
    print("*" * 78)

    addetti_seq = chiedi_intero("Numero addetti", minimo=1)
    ore_addetto_seq = chiedi_ore_giornaliere("Ore di lavoro per addetto al giorno")
    esc_seq = chiedi_intero("Numero escavatori", minimo=1)
    ore_esc_seq = chiedi_ore_giornaliere("Ore escavatore disponibili al giorno per escavatore")
    cam_seq = chiedi_intero("Numero camion", minimo=1)
    ore_cam_seq = chiedi_ore_giornaliere("Ore camion disponibili al giorno per camion")
    imp_seq = chiedi_intero("Numero impianti (frantumazione/selezione)", minimo=1)
    ore_imp_seq = chiedi_ore_giornaliere("Ore impianto disponibili al giorno per impianto")

    dot_seq = Dotazione(
        addetti=addetti_seq,
        ore_per_addetto_al_giorno=ore_addetto_seq,
        escavatori=esc_seq,
        ore_escavatore_al_giorno=ore_esc_seq,
        camion=cam_seq,
        ore_camion_al_giorno=ore_cam_seq,
        impianti=imp_seq,
        ore_impianto_al_giorno=ore_imp_seq,
    )

    print("\n" + "*" * 78)
    print("RISORSE - LINEA CONTINUA (IN CONTINUITÀ)")
    print("*" * 78)

    diversa = chiedi_sn("Vuoi impostare risorse diverse rispetto alla linea sequenziale")
    if diversa:
        addetti_con = chiedi_intero("Numero addetti", minimo=1)
        ore_addetto_con = chiedi_ore_giornaliere("Ore di lavoro per addetto al giorno")
        esc_con = chiedi_intero("Numero escavatori", minimo=1)
        ore_esc_con = chiedi_ore_giornaliere("Ore escavatore disponibili al giorno per escavatore")
        cam_con = chiedi_intero("Numero camion", minimo=1)
        ore_cam_con = chiedi_ore_giornaliere("Ore camion disponibili al giorno per camion")
        imp_con = chiedi_intero("Numero impianti (frantumazione/selezione)", minimo=1)
        ore_imp_con = chiedi_ore_giornaliere("Ore impianto disponibili al giorno per impianto")

        dot_con = Dotazione(
            addetti=addetti_con,
            ore_per_addetto_al_giorno=ore_addetto_con,
            escavatori=esc_con,
            ore_escavatore_al_giorno=ore_esc_con,
            camion=cam_con,
            ore_camion_al_giorno=ore_cam_con,
            impianti=imp_con,
            ore_impianto_al_giorno=ore_imp_con,
        )
    else:
        dot_con = dot_seq

    quota = chiedi_percentuale_10_90("Percentuale di manodopera destinata a scavo e trasporto")
    dettagli = chiedi_sn("Vuoi vedere l'avanzamento giorno per giorno")

    esito_seq = simula_sequenziale(lotto, profili, dot_seq, dettagli=dettagli)
    esito_con = simula_continuo(lotto, profili, dot_con, quota_uomini_scavo=quota, dettagli=dettagli)

    stampa_risultati(esito_seq)
    stampa_risultati(esito_con)


if __name__ == "__main__":
    main()