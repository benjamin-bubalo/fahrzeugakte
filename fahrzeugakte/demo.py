"""Erzeugt eine eigenständige Demo-Seite (docs/index.html) aus den Ergebnissen beider Teile.

Die Seite braucht weder Python noch ein Sprachmodell: Dokumentbilder, Ergebnisse und
Kennzahlen sind eingebettet. Über GitHub Pages (Ordner /docs) lässt sie sich als Link teilen.
"""
from __future__ import annotations

import base64
import io
import json
from datetime import date
from pathlib import Path

from .auswerten import gleich
from .schema import EVIDENZ, FELDER


def _bild_pdf(pfad: Path, unten: float) -> tuple[str, float, float]:
    import fitz

    seite = fitz.open(pfad)[0]
    hoehe = min(seite.rect.height, unten + 30)
    clip = fitz.Rect(0, 0, seite.rect.width, hoehe)
    pix = seite.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), clip=clip, colorspace=fitz.csGRAY)
    return "data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode(), seite.rect.width, hoehe


def _bild_png(pfad: Path, unten: float) -> tuple[str, float, float]:
    from PIL import Image

    bild = Image.open(pfad).convert("L")
    w, h = bild.size
    hoehe = min(h, unten + 80)
    bild = bild.crop((0, 0, w, int(hoehe)))
    faktor = 950 / w
    bild = bild.resize((950, int(hoehe * faktor)))
    puffer = io.BytesIO()
    bild.save(puffer, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(puffer.getvalue()).decode(), w, hoehe


def _dokumente(wurzel: Path, satz: str, backend: str) -> list[dict]:
    ordner = wurzel / "daten" / satz / "dokumente"
    referenz = json.loads((wurzel / "daten" / satz / "referenz.json").read_text(encoding="utf-8"))["dokumente"]
    felder = json.loads((wurzel / "ergebnisse" / satz / backend / "felder.json").read_text(encoding="utf-8"))
    docs = []
    for e in felder:
        pfad = next(ordner.glob(f"{e['dokument']}.*"))
        boxen = [f["evidenz"]["bbox"] for f in e["felder"].values() if f["evidenz"]["bbox"]]
        unten = max((b[3] for b in boxen), default=300)
        src, w, h = (_bild_pdf if pfad.suffix == ".pdf" else _bild_png)(pfad, unten)
        soll = referenz.get(e["dokument"], {})
        liste = []
        for name in FELDER:
            f = e["felder"][name]
            liste.append({
                "name": name, "wert": f["wert"], "konfidenz": f["konfidenz"], "evidenzgrad": f["evidenzgrad"],
                "beleg": f["evidenz"]["beleg"], "zitat": f["evidenz"]["zitat"], "zeile": f["evidenz"]["zeile"],
                "bbox": f["evidenz"]["bbox"], "probleme": f["probleme"], "pruefen": f["pruefen"],
                "richtig": gleich(name, f["wert"], soll.get(name)), "soll": soll.get(name),
            })
        docs.append({"id": e["dokument"], "satz": satz, "scan": pfad.suffix != ".pdf", "bild": src,
                     "w": w, "h": h, "hinweise": e["hinweise"], "felder": liste})
    return docs


def erzeugen(wurzel: Path, backend: str) -> Path:
    erg = wurzel / "ergebnisse"
    kennzahlen = {}
    for satz in ("entwicklung", "test"):
        p = erg / satz / backend / "kennzahlen.json"
        if p.exists():
            kennzahlen[satz] = json.loads(p.read_text(encoding="utf-8"))
    alle_laeufe = []
    for p in sorted(erg.glob("*/*/kennzahlen.json")):
        if p.parent.parent.name in ("entwicklung", "test"):
            m = json.loads(p.read_text(encoding="utf-8"))
            alle_laeufe.append({"satz": p.parent.parent.name, "backend": p.parent.name, "treffer": m["trefferquote"],
                                "auto": m["auto_uebernommen"], "still": m["stille_fehler"], "pruef": m["pruefschleife"]})
    preis = erg / "preis"
    karte = json.loads(next(preis.glob("modelle/*/modellkarte.json")).read_text(encoding="utf-8")) if preis.exists() else None
    daten = {
        "backend": backend,
        "erstellt": date.today().isoformat(),
        "evidenz": EVIDENZ,
        "dokumente": _dokumente(wurzel, "entwicklung", backend) + (
            _dokumente(wurzel, "test", backend) if (erg / "test" / backend).exists() else []),
        "kennzahlen": kennzahlen,
        "laeufe": alle_laeufe,
        "akten": json.loads((erg / "entwicklung" / backend / "akten.json").read_text(encoding="utf-8")),
        "preis": None if karte is None else {
            "karte": {k: karte[k] for k in ("version", "modelltyp", "parameter", "trainingsdaten", "bereinigung", "koeffizienten")},
            "backtest": json.loads((preis / "backtest.json").read_text(encoding="utf-8")),
            "bewertungen": json.loads((preis / "bewertungen.json").read_text(encoding="utf-8")),
            "monitoring": json.loads((preis / "monitoring.json").read_text(encoding="utf-8")),
        },
    }
    ziel = wurzel / "docs" / "index.html"
    ziel.parent.mkdir(exist_ok=True)
    json_text = json.dumps(daten, ensure_ascii=False, default=str).replace("</", "<\\/")
    ziel.write_text(VORLAGE.replace("__DATEN__", json_text), encoding="utf-8")
    return ziel


VORLAGE = r"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fahrzeugakte – Demo</title>
<style>
:root{--bg:#f7f6f3;--fl:#ffffff;--tx:#1d1d1b;--mut:#6b6a66;--li:#e3e1db;--ak:#1f5f8b;--ok:#2e7d4f;--okb:rgba(46,125,79,.16);
--pr:#b7791f;--prb:rgba(183,121,31,.20);--er:#b3261e;--erb:rgba(179,38,30,.10);--code:#efede8}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fl:#201f1d;--tx:#ecebe7;--mut:#a3a19b;--li:#36342f;--ak:#6fb0e0;
--ok:#5fc08a;--okb:rgba(95,192,138,.18);--pr:#e0a54a;--prb:rgba(224,165,74,.22);--er:#ef7a72;--erb:rgba(239,122,114,.12);--code:#2a2926}}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{padding:40px 16px 24px;max-width:1180px;margin:auto}
h1{font-size:30px;margin:0 0 6px;letter-spacing:-.01em}h2{font-size:22px;margin:0 0 4px}h3{font-size:16px;margin:18px 0 8px}
.sub{color:var(--mut);max-width:760px}
nav{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(6px);border-bottom:1px solid var(--li)}
nav div{max-width:1180px;margin:auto;padding:10px 16px;display:flex;gap:18px;overflow-x:auto;white-space:nowrap}
nav a{color:var(--mut);text-decoration:none;font-size:14px}nav a:hover{color:var(--tx)}
section{max-width:1180px;margin:auto;padding:34px 16px 10px}
.karte{background:var(--fl);border:1px solid var(--li);border-radius:12px;padding:18px}
.raster{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
.zahl{font-size:26px;font-weight:650;letter-spacing:-.01em}.zahl small{font-size:14px;color:var(--mut);font-weight:400}
.lbl{color:var(--mut);font-size:13px}
.zwei{display:grid;gap:16px;grid-template-columns:1fr 1fr}@media(max-width:860px){.zwei{grid-template-columns:1fr}}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--li);vertical-align:top}
th{color:var(--mut);font-weight:500;font-size:13px}td.r,th.r{text-align:right;font-variant-numeric:tabular-nums}
.tw{overflow-x:auto}.viewer>*,.zwei>*,.raster>*{min-width:0}
.viewer{display:grid;grid-template-columns:230px 1fr;gap:16px}@media(max-width:860px){.viewer{grid-template-columns:1fr}}
.liste button{display:block;width:100%;text-align:left;background:none;border:1px solid transparent;border-radius:8px;padding:7px 9px;color:var(--tx);font:inherit;font-size:14px;cursor:pointer}
.liste button:hover{background:var(--code)}.liste button.an{background:var(--fl);border-color:var(--li);font-weight:600}
.liste .grp{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.06em;margin:12px 0 4px 9px}
.badge{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;background:var(--code);color:var(--mut);margin-left:6px;font-weight:500}
.dok svg{width:100%;height:auto;display:block;border:1px solid var(--li);border-radius:8px;background:#fff}
.dok rect{fill:transparent;stroke-width:1.5}.dok rect.ok{fill:var(--okb);stroke:var(--ok)}.dok rect.pr{fill:var(--prb);stroke:var(--pr)}
.dok rect.hl{stroke-width:4}
tr.feld{cursor:default}tr.feld:hover,tr.feld.hl{background:var(--code)}
.st{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}.st.ok{background:var(--ok)}.st.pr{background:var(--pr)}
.falsch{color:var(--er);font-weight:600}.grau{color:var(--mut)}
.leg{display:flex;flex-wrap:wrap;gap:16px;color:var(--mut);font-size:13px;margin:8px 0 4px}
code{background:var(--code);padding:1px 5px;border-radius:5px;font-size:13px}
.balken{display:grid;grid-template-columns:minmax(150px,1.3fr) 2fr 70px;gap:8px;align-items:center;font-size:14px;margin:5px 0}
.bb{height:14px;position:relative;background:var(--code);border-radius:3px}.bb i{position:absolute;top:0;bottom:0;border-radius:3px}
.mitte{position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--mut)}
.preis{font-size:32px;font-weight:700;letter-spacing:-.02em}
.warn{border-left:3px solid var(--pr);padding:6px 10px;background:var(--prb);border-radius:4px;margin:6px 0;font-size:14px}
.hinweis{color:var(--mut);font-size:13px}
select{max-width:100%;font:inherit;padding:6px 8px;border-radius:8px;border:1px solid var(--li);background:var(--fl);color:var(--tx)}
footer{max-width:1180px;margin:30px auto 40px;padding:0 16px;color:var(--mut);font-size:13px}
</style>
</head>
<body>
<header>
<h1>Fahrzeugakte</h1>
<div class="sub">Von den Belegen eines Sammlerfahrzeugs zu einer geprüften Akte und einer Bewertung mit Evidenz.
Teil 1 macht aus Rechnungen, Serviceheften, Kaufverträgen und Zertifikaten belegte Daten. Teil 2 bewertet die Fahrzeuge
auf Basis bereinigter Marktdaten, mit Backtest, Kalibrierung und Monitoring.
<br><b>Alle Dokumente und Marktdaten sind fiktiv.</b> <span id="meta"></span></div>
</header>
<nav><div><a href="#ueberblick">Überblick</a><a href="#dokumente">Dokumente</a><a href="#akten">Fahrzeugakten</a>
<a href="#bewertung">Bewertung</a><a href="#backtest">Backtest</a><a href="#monitoring">Monitoring</a></div></nav>

<section id="ueberblick"><h2>Überblick</h2><p class="sub">Gemessen gegen von Hand geprüfte Referenzwerte bzw. gegen die verborgene Wahrheit der Simulation.</p>
<div class="raster" id="kacheln"></div>
<h3>Teil 1 – alle Läufe</h3><div class="karte tw"><table id="laeufe"></table></div></section>

<section id="dokumente"><h2>Teil 1: Dokumente zu Daten</h2>
<p class="sub">Links ein Dokument wählen. Jede Markierung zeigt, wo im Dokument der Beleg für ein Feld steht. Fährt man über eine
Tabellenzeile, wird die Stelle hervorgehoben. Die Spalte „Referenz“ zeigt, ob der Wert stimmt.</p>
<div class="leg"><span><span class="st ok"></span>automatisch übernommen</span><span><span class="st pr"></span>Prüfschleife (Mensch schaut drauf)</span>
<span><span class="falsch">✗</span> falsch laut Referenz</span></div>
<div class="viewer"><div class="liste" id="liste"></div><div><div class="dok karte" id="dok"></div></div></div></section>

<section id="akten"><h2>Teil 1: Fahrzeugakten</h2><p class="sub">Dokumente werden über die Fahrgestellnummer zusammengeführt.
Duplikate, sinkende Kilometerstände und abweichende Nummern werden gemeldet statt still entschieden.</p><div id="aktenliste"></div></section>

<section id="bewertung"><h2>Teil 2: Bewertung mit Evidenz</h2><p class="sub">Eine Zahl je Fahrzeug – mit dem, was sie trägt:
Beiträge der Merkmale, früherer Verkauf, Vergleichsverkäufe und Vorbehalte aus der Akte.</p>
<div class="karte"><label class="lbl" for="wahl">Fahrzeug </label><select id="wahl"></select><div id="bew"></div></div></section>

<section id="backtest"><h2>Teil 2: Backtest</h2><p class="sub">Monat für Monat ab 2023: trainiert nur mit Verkäufen <i>vor</i> dem Monat,
dann jeder Verkauf des Monats bewertet. Die beiden ⚠-Zeilen zeigen typische Datenlecks – sie sehen besser aus, die Genauigkeit gibt es im Betrieb aber nicht.</p>
<div class="zwei"><div class="karte tw"><table id="bt"></table></div><div class="karte tw"><table id="kal"></table></div></div>
<div class="zwei" style="margin-top:16px"><div class="karte tw"><h3 style="margin-top:0">Was das Modell gelernt hat</h3><table id="koef"></table></div>
<div class="karte tw"><h3 style="margin-top:0">Datenbereinigung</h3><table id="ber"></table></div></div></section>

<section id="monitoring"><h2>Teil 2: Monitoring</h2><div class="karte" id="mon"></div></section>
<footer>Fiktive Daten. Die Kennzahlen zeigen die Methode, nicht die Genauigkeit am echten Markt.
Quellcode und Bericht: siehe Repository (README).</footer>

<script id="daten" type="application/json">__DATEN__</script>
<script>
const D=JSON.parse(document.getElementById('daten').textContent);
const $=s=>document.querySelector(s);
const pz=(x,n=0)=>x==null?'–':(x*100).toFixed(n)+' %';
const chf=x=>x==null?'–':'CHF '+Math.round(x).toLocaleString('de-CH').replace(/[’,]/g,"'");
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const BACK={regel:'Regex-Baseline (ohne Sprachmodell)',ollama:'lokales Sprachmodell (Ollama, qwen2.5:7b)',anthropic:'Claude (API)',openai:'OpenAI (API)'};
$('#meta').textContent=`Teil 1 in dieser Ansicht: ${BACK[D.backend]||D.backend}. Stand ${D.erstellt}.`;

// Überblick
const k=D.kennzahlen, bt=D.preis&&D.preis.backtest.hauptmodell;
const kach=[];
if(k.entwicklung)kach.push(['Trefferquote Teil 1',pz(k.entwicklung.trefferquote),'Entwicklungssatz']);
if(k.test)kach.push(['Trefferquote Teil 1',pz(k.test.trefferquote),'zurückgehaltener Testsatz']);
if(k.test)kach.push(['Stille Fehler',`${k.test.stille_fehler} <small>von ${k.test.auto_uebernommen}</small>`,'automatisch übernommene Felder, Testsatz']);
if(bt){kach.push(['Bewertungsfehler (Median)',pz(bt.median_abweichung,1),`Basislinie ${pz(bt.basislinie_median_abweichung,1)}`]);
kach.push(['Kalibrierung',pz(bt.intervall_abdeckung),'Treffer im 80-%-Bereich (Ziel 80 %)']);}
$('#kacheln').innerHTML=kach.map(([a,b,c])=>`<div class="karte"><div class="lbl">${a}</div><div class="zahl">${b}</div><div class="lbl">${c}</div></div>`).join('');
$('#laeufe').innerHTML='<tr><th>Satz</th><th>Backend</th><th class="r">Trefferquote</th><th class="r">automatisch</th><th class="r">davon falsch</th><th class="r">Prüfschleife</th></tr>'+
 D.laeufe.map(l=>`<tr><td>${l.satz}</td><td>${BACK[l.backend]||l.backend}</td><td class="r">${pz(l.treffer)}</td><td class="r">${l.auto}</td><td class="r">${l.still}</td><td class="r">${l.pruef}</td></tr>`).join('');

// Dokumente
let aktiv=null;
function liste(){let h='',satz='';for(const d of D.dokumente){if(d.satz!==satz){satz=d.satz;h+=`<div class="grp">${satz==='test'?'Testsatz':'Entwicklungssatz'}</div>`}
 const offen=d.felder.filter(f=>f.pruefen).length;h+=`<button data-id="${d.id}">${esc(d.id)}${d.scan?'<span class="badge">Scan</span>':''}${offen?`<span class="badge">${offen} prüfen</span>`:''}</button>`}
 $('#liste').innerHTML=h;$('#liste').querySelectorAll('button').forEach(b=>b.onclick=()=>zeige(b.dataset.id));}
function wert(f){if(f.wert==null)return '<span class="grau">–</span>';if(f.name==='betrag')return Number(f.wert).toLocaleString('de-CH');return esc(f.wert)}
function zeige(id){aktiv=D.dokumente.find(d=>d.id===id);document.querySelectorAll('#liste button').forEach(b=>b.classList.toggle('an',b.dataset.id===id));
 const d=aktiv;let rects='';const zeilen={};d.felder.forEach((f,i)=>{if(!f.bbox)return;const key=f.bbox.join();(zeilen[key]=zeilen[key]||[]).push(i)});
 for(const [key,idx] of Object.entries(zeilen)){const b=key.split(',').map(Number);const pr=idx.some(i=>d.felder[i].pruefen);
  rects+=`<rect class="${pr?'pr':'ok'}" data-i="${idx.join(' ')}" x="${b[0]-3}" y="${b[1]-2}" width="${b[2]-b[0]+6}" height="${b[3]-b[1]+4}" rx="3"/>`}
 const t=d.felder.map((f,i)=>`<tr class="feld" data-i="${i}"><td><span class="st ${f.pruefen?'pr':'ok'}"></span>${f.name}</td><td>${wert(f)}</td>
 <td class="r">${f.konfidenz.toFixed(2)}</td><td title="${esc(D.evidenz[f.evidenzgrad])}">${f.evidenzgrad}</td>
 <td>${f.zitat?`<code>${esc(f.zitat)}</code>`:''}${f.beleg==='unscharf'?' <span class="grau">(unscharf)</span>':''}${f.probleme.length?`<div class="hinweis">${esc(f.probleme.join('; '))}</div>`:''}</td>
 <td>${f.richtig?'<span class="grau">✓</span>':`<span class="falsch">✗</span> <span class="grau">${esc(f.soll??'–')}</span>`}</td></tr>`).join('');
 $('#dok').innerHTML=`<svg viewBox="0 0 ${d.w} ${d.h}" role="img" aria-label="Dokument ${esc(d.id)}"><image href="${d.bild}" x="0" y="0" width="${d.w}" height="${d.h}"/>${rects}</svg>
 ${d.hinweise.length?`<div class="hinweis" style="margin-top:6px">${esc(d.hinweise.join(' · '))}</div>`:''}
 <div class="tw" style="margin-top:12px"><table><tr><th>Feld</th><th>Wert</th><th class="r">Konfidenz</th><th>Evidenz</th><th>Beleg im Dokument</th><th>Referenz</th></tr>${t}</table></div>`;
 const hl=(i,an)=>{$('#dok').querySelectorAll('rect').forEach(r=>{if(r.dataset.i.split(' ').includes(String(i)))r.classList.toggle('hl',an)});
  $('#dok').querySelectorAll('tr.feld').forEach(r=>{if(r.dataset.i===String(i))r.classList.toggle('hl',an)})};
 $('#dok').querySelectorAll('tr.feld').forEach(r=>{r.onmouseenter=()=>hl(r.dataset.i,true);r.onmouseleave=()=>hl(r.dataset.i,false)});
 $('#dok').querySelectorAll('rect').forEach(r=>{r.onmouseenter=()=>r.dataset.i.split(' ').forEach(i=>hl(i,true));r.onmouseleave=()=>r.dataset.i.split(' ').forEach(i=>hl(i,false))});}
liste();zeige(D.dokumente[0].id);

// Akten
function kmSvg(h){if(h.length<2)return '';const W=520,H=150,p=34;const xs=h.map(x=>new Date(x.datum).getTime()),ys=h.map(x=>x.km);
 const x0=Math.min(...xs),x1=Math.max(...xs),y0=0,y1=Math.max(...ys)*1.1;const X=v=>p+(v-x0)/(x1-x0||1)*(W-2*p),Y=v=>H-22-(v-y0)/(y1-y0)*(H-40);
 const pts=h.map((x,i)=>`${X(xs[i])},${Y(ys[i])}`).join(' ');
 return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:560px;height:auto"><polyline points="${pts}" fill="none" stroke="var(--ak)" stroke-width="2"/>
 ${(()=>{let letzt=-1e9;return h.map((x,i)=>{const fall=i>0&&ys[i]<Math.max(...ys.slice(0,i));const eng=X(xs[i])-letzt<44;letzt=eng?letzt:X(xs[i]);
 return `<circle cx="${X(xs[i])}" cy="${Y(ys[i])}" r="4.5" fill="${fall?'var(--er)':'var(--ak)'}"/>
 <text x="${X(xs[i])}" y="${eng?Y(ys[i])+17:Y(ys[i])-9}" font-size="11" text-anchor="middle" fill="${fall?'var(--er)':'var(--mut)'}">${(ys[i]/1000).toFixed(1).replace('.0','')}k</text>
 ${eng?'':`<text x="${X(xs[i])}" y="${H-5}" font-size="11" text-anchor="middle" fill="var(--mut)">${x.datum.slice(0,4)}</text>`}`}).join('')})()}</svg>`}
$('#aktenliste').innerHTML=D.akten.akten.map(a=>{const sd=a.stammdaten;const s=n=>sd[n]?esc(sd[n].wert):'–';
 const meld=[...a.konflikte.map(k=>k.text),...a.pruefpunkte.map(p=>p.text),...a.duplikate.map(d=>`Duplikat: ${d.join(' = ')} (nur einmal gezählt)`)];
 return `<div class="karte" style="margin-bottom:14px"><h3 style="margin-top:0">${s('marke')} ${s('modell')} <span class="grau" style="font-weight:400">· Baujahr ${s('baujahr')} · <code>${esc(a.fahrgestellnummer)}</code></span></h3>
 <div class="zwei"><div><div class="lbl">Dokumente</div>${a.dokumente.map(esc).join('<br>')}</div><div><div class="lbl">Kilometer-Historie (in km)</div>${kmSvg(a.km_historie)||'<span class="grau">weniger als zwei Punkte</span>'}</div></div>
 ${meld.map(m=>`<div class="warn">${esc(m)}</div>`).join('')}</div>`}).join('')+
 (D.akten.nicht_zugeordnet.length?`<div class="karte"><div class="lbl">Nicht automatisch zugeordnet</div>${D.akten.nicht_zugeordnet.map(p=>`<div class="warn">${esc(p.dokument)}: ${esc(p.text)}</div>`).join('')}</div>`:'');

// Bewertung
if(D.preis){const B=D.preis.bewertungen.filter(b=>b.bewertung_chf);$('#wahl').innerHTML=B.map((b,i)=>`<option value="${i}">${esc(b.fahrzeug)}</option>`).join('');
 const zeigeB=i=>{const b=B[i];const max=Math.max(40,...b.beitraege.map(t=>Math.abs(t.effekt_prozent)));
 const bal=b.beitraege.map(t=>{const w=Math.abs(t.effekt_prozent)/max*50;return `<div class="balken"><span>${esc(t.faktor)}</span><div class="bb"><span class="mitte"></span>
  <i style="${t.effekt_prozent>=0?`left:50%;width:${w}%;background:var(--ok)`:`left:${50-w}%;width:${w}%;background:var(--er)`}"></i></div><span class="r" style="text-align:right">${t.effekt_prozent>0?'+':''}${t.effekt_prozent.toFixed(1)} %</span></div>`}).join('');
 const u=b.interne_unsicherheit;
 $('#bew').innerHTML=`<div class="zwei" style="margin-top:12px"><div><div class="lbl">HICON-PRICE · Stichtag ${b.stichtag}</div><div class="preis">${chf(b.bewertung_chf)}</div>
 <div class="hinweis">Marktniveau Referenzfahrzeug (Zustand 2, typische Laufleistung): ${chf(b.marktniveau_referenzfahrzeug_chf)}<br>
 Interne Unsicherheit (80 %): ${u?chf(u.von_chf)+' – '+chf(u.bis_chf):'–'}<br>Modellversion <code>${esc(b.modellversion)}</code></div>
 <h3>Was die Zahl trägt</h3>${bal}
 ${b.vorverkauf?`<p class="hinweis">Früherer Verkauf: ${b.vorverkauf.datum}, ${chf(b.vorverkauf.preis_chf)} – ${esc(b.vorverkauf.quelle)}; ${b.vorverkauf.relativ_zum_segment_prozent>0?'+':''}${b.vorverkauf.relativ_zum_segment_prozent} % gegenüber dem damaligen Segment-Median.</p>`:''}
 <p class="hinweis">Dokumentation aus der Akte: ${esc(b.dokumentation)}<br>Zustand/matching: ${esc(b.eingaben.zustand_quelle)}</p></div>
 <div><h3 style="margin-top:0">Vorbehalte</h3>${b.vorbehalte.length?b.vorbehalte.map(v=>`<div class="warn">${esc(v)}</div>`).join(''):'<span class="grau">keine</span>'}
 <h3>Vergleichsverkäufe</h3><div class="tw"><table><tr><th>Datum</th><th class="r">Preis</th><th class="r">auf Stichtag</th><th class="r">Zustand</th><th class="r">km</th></tr>
 ${b.vergleichsverkaeufe.map(c=>`<tr><td>${c.datum}<div class="hinweis">${esc(c.quelle)}</div></td><td class="r">${chf(c.preis_chf)}</td><td class="r">${chf(c.auf_stichtag_chf)}</td><td class="r">${c.zustand}</td><td class="r">${c.km.toLocaleString('de-CH')}</td></tr>`).join('')}</table></div></div></div>`};
 $('#wahl').onchange=e=>zeigeB(+e.target.value);zeigeB(0);

 const T=D.preis.backtest,h=T.hauptmodell;
 const zeile=(n,x,fett)=>`<tr><td>${fett?'<b>'+n+'</b>':n}</td><td class="r">${pz(x.median_abweichung,1)}</td><td class="r">${pz(x.anteil_innerhalb_10)}</td><td class="r">${(x.verzerrung*100).toFixed(1)} %</td></tr>`;
 $('#bt').innerHTML=`<tr><th>Variante (${h.anzahl} Verkäufe)</th><th class="r">Median-Abw.</th><th class="r">±10 %</th><th class="r">Verzerrung</th></tr>
 <tr><td>Basislinie: Median desselben Modells, 12 Monate</td><td class="r">${pz(h.basislinie_median_abweichung,1)}</td><td class="r">–</td><td class="r">–</td></tr>`+
 zeile('Hauptmodell',h,true)+zeile('ohne Vorverkaufs-Merkmal',T.ohne_vorverkauf)+zeile('⚠ Leck: Vorverkauf aus der Zukunft',T.leck_vorverkauf_aus_zukunft)+zeile('⚠ Leck: zufällige Aufteilung',T.leck_zufallssplit);
 $('#kal').innerHTML='<tr><th>Jahr</th><th class="r">Verkäufe</th><th class="r">Median-Abw.</th><th class="r">Abdeckung (Ziel 80 %)</th></tr>'+
 Object.entries(T.je_jahr).map(([j,x])=>`<tr><td>${j}</td><td class="r">${x.anzahl}</td><td class="r">${pz(x.median_abweichung,1)}</td><td class="r">${pz(x.intervall_abdeckung)}</td></tr>`).join('')+
 `<tr><td><b>gesamt</b></td><td class="r">${h.anzahl}</td><td class="r">${pz(h.median_abweichung,1)}</td><td class="r"><b>${pz(h.intervall_abdeckung)}</b></td></tr>`;
 const K=D.preis.karte.koeffizienten,eff=v=>((Math.exp(v)-1)*100).toFixed(0)+' %';
 $('#koef').innerHTML=[['Zustandsnote 1 statt 2',K.zustand_1],['Zustandsnote 3 statt 2',K.zustand_3],['Zustandsnote 4 statt 2',K.zustand_4],['matching numbers',K.matching],
 ['Dokumentation 1.0 statt 0.0',K.dokumentation],['doppelte Laufleistung',K.laufleistung_log2]].map(([n,v])=>`<tr><td>${n}</td><td class="r">${v>0?'+':''}${eff(v)}</td></tr>`).join('')+
 `<tr><td colspan="2" class="hinweis">${esc(D.preis.karte.modelltyp)} · Version <code>${esc(D.preis.karte.version)}</code></td></tr>`;
 const R=D.preis.karte.bereinigung,M=R.messung;
 $('#ber').innerHTML=[['Roh-Einträge',R.roh],['unverkaufte Lose (entfernt)',R.nicht_verkauft],['Händler-Angebote (getrennt)',R.angebote],['doppelt erfasste Lose (entfernt)',R.duplikate],
 ['<b>Verkäufe für das Modell</b>',`<b>${R.verkaeufe}</b>`],['Fahrzeuge / Wiederverkäufe',`${R.fahrzeuge} / ${R.wiederverkaeufe}`]].map(([a,b])=>`<tr><td>${a}</td><td class="r">${b}</td></tr>`).join('')+
 `<tr><td colspan="2" class="hinweis">Gegen die Wahrheit der Simulation: Duplikate ${M.duplikate_erkannt}/${M.duplikate_echt} erkannt, ${M.duplikate_fehlalarm} Fehlalarme; Wiederverkaufs-Paare ${M.wiederverkauf_paare_richtig} richtig, ${M.wiederverkauf_paare_falsch} falsch, ${M.wiederverkauf_paare_verpasst} verpasst.</td></tr>`;
 const Mo=D.preis.monitoring,F=Mo.fehler;
 $('#mon').innerHTML=`<p class="hinweis">Referenz: ${esc(Mo.referenz)} · Aktuell: ${esc(Mo.aktuell)}</p>
 <div class="zwei"><div class="tw"><table><tr><th>Signal</th><th class="r">Wert</th></tr><tr><td>PSI Zustand</td><td class="r">${Mo.psi.zustand}</td></tr><tr><td>PSI Modellmix</td><td class="r">${Mo.psi.segmentmix}</td></tr>
 <tr><td>PSI Laufleistung</td><td class="r">${Mo.psi.laufleistung}</td></tr><tr><td>Median-Abweichung Referenz → aktuell</td><td class="r">${pz(F.median_abweichung_referenz,1)} → ${pz(F.median_abweichung_aktuell,1)}</td></tr>
 <tr><td>Verzerrung aktuell</td><td class="r">${F.verzerrung_aktuell==null?'–':(F.verzerrung_aktuell*100).toFixed(1)+' %'}</td></tr></table>
 <p class="hinweis">PSI über 0.25 gilt als deutliche Verschiebung, 0.10–0.25 als beobachten.</p></div>
 <div><div class="lbl">Zustandsanteile Referenz → aktuell</div><table><tr><th>Note</th><th class="r">Referenz</th><th class="r">aktuell</th></tr>
 ${[1,2,3,4].map(n=>`<tr><td>${n}</td><td class="r">${pz(Mo.zustand_anteile.referenz[n])}</td><td class="r">${pz(Mo.zustand_anteile.aktuell[n])}</td></tr>`).join('')}</table>
 <h3>Meldungen</h3>${Mo.meldungen.map(m=>`<div class="warn">${esc(m)}</div>`).join('')}</div></div>`;
}
</script>
</body>
</html>
"""
