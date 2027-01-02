"""GitHub istatistiklerini çekip docs/istatistik klasörüne SVG kartlar yazar.

bu-yil.svg ve diller.svg profilde görünür. Her yılın kartı ayrıca <yıl>.svg
olarak saklanır ve docs/istatistik/README.md sayfasında listelenir.
Yalnızca herkese açık veriler kullanılır, ek paket gerekmez.
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

KULLANICI = "Semiheren05"
KLASOR = Path(__file__).resolve().parent.parent / "docs" / "istatistik"
ILK_YIL = 2026
DIL_SAYISI = 6
TURKIYE = timezone(timedelta(hours=3))

YIL_SORGUSU = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalRepositoryContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

DIL_SORGUSU = """
query($login: String!, $after: String) {
  user(login: $login) {
    repositories(first: 100, after: $after, ownerAffiliations: OWNER,
                 isFork: false, privacy: PUBLIC) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""

ARKA, CERCEVE, BASLIK, YAZI, DEGER = "#1a1b26", "#2f334d", "#70a5fd", "#a9b1d6", "#ffffff"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"


def sorgula(sorgu, **degiskenler):
    govde = json.dumps({"query": sorgu, "variables": {"login": KULLANICI, **degiskenler}})
    istek = urllib.request.Request(
        "https://api.github.com/graphql",
        data=govde.encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(istek, timeout=30) as yanit:
        sonuc = json.load(yanit)
    if sonuc.get("errors") or not (sonuc.get("data") or {}).get("user"):
        raise SystemExit(f"GitHub sorgusu başarısız: {sonuc.get('errors')}")
    return sonuc["data"]["user"]


def yil_ozeti(yil):
    katki = sorgula(
        YIL_SORGUSU, **{"from": f"{yil}-01-01T00:00:00Z", "to": f"{yil}-12-31T23:59:59Z"}
    )["contributionsCollection"]
    takvim = katki["contributionCalendar"]
    gunler = [
        g["contributionCount"]
        for h in takvim["weeks"]
        for g in h["contributionDays"]
        if g["date"].startswith(str(yil))
    ]
    return [
        ("Toplam katkı", takvim["totalContributions"]),
        ("Commit", katki["totalCommitContributions"]),
        ("Aktif gün", sum(1 for g in gunler if g)),
        ("Yeni repo", katki["totalRepositoryContributions"]),
    ]


def dilleri_topla():
    depolar, after = [], None
    while True:
        sayfa = sorgula(DIL_SORGUSU, after=after)["repositories"]
        depolar += sayfa["nodes"]
        if not sayfa["pageInfo"]["hasNextPage"]:
            break
        after = sayfa["pageInfo"]["endCursor"]

    diller = {}
    for depo in depolar:
        if depo["name"] == KULLANICI:  # bu betik dil oranlarını etkilemesin
            continue
        for kenar in depo["languages"]["edges"]:
            ad = kenar["node"]["name"]
            boyut, _ = diller.get(ad, (0, None))
            diller[ad] = (boyut + kenar["size"], kenar["node"]["color"] or "#8b949e")
    return diller


def kart(baslik, icerik, genislik=400, yukseklik=170):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{genislik}" height="{yukseklik}" viewBox="0 0 {genislik} {yukseklik}" role="img" aria-label="{escape(baslik)}" font-family="{FONT}">
<rect x="0.5" y="0.5" width="{genislik - 1}" height="{yukseklik - 1}" rx="8" fill="{ARKA}" stroke="{CERCEVE}"/>
<text x="24" y="35" font-size="17" font-weight="600" fill="{BASLIK}">{escape(baslik)}</text>
{icerik}
</svg>
"""


def sayi(n):
    return f"{n:,}".replace(",", ".")


def yil_karti(yil, ozet):
    parcalar = []
    for i, (ad, deger) in enumerate(ozet):
        x, y = 24 + (i % 2) * 185, 80 + (i // 2) * 56
        parcalar.append(f'<text x="{x}" y="{y}" font-size="24" font-weight="700" fill="{DEGER}">{sayi(deger)}</text>')
        parcalar.append(f'<text x="{x}" y="{y + 19}" font-size="13" fill="{YAZI}">{escape(ad)}</text>')
    return kart(str(yil), "\n".join(parcalar))


def dil_karti(diller):
    sirali = sorted(diller.items(), key=lambda d: -d[1][0])[:DIL_SAYISI]
    toplam = sum(boyut for _, (boyut, _) in sirali) or 1
    parcalar = ['<clipPath id="c"><rect x="24" y="52" width="352" height="10" rx="5"/></clipPath>', '<g clip-path="url(#c)">']
    x = 24.0
    for _, (boyut, renk) in sirali:
        w = 352 * boyut / toplam
        parcalar.append(f'<rect x="{x:.2f}" y="52" width="{w:.2f}" height="10" fill="{escape(renk)}"/>')
        x += w
    parcalar.append("</g>")
    for i, (ad, (boyut, renk)) in enumerate(sirali):
        x, y = 24 + (i % 2) * 185, 90 + (i // 2) * 26
        oran = f"{100 * boyut / toplam:.1f}".replace(".", ",")
        parcalar.append(f'<circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{escape(renk)}"/>')
        parcalar.append(f'<text x="{x + 18}" y="{y}" font-size="13" fill="{YAZI}">{escape(ad)} <tspan fill="{DEGER}">%{oran}</tspan></text>')
    return kart("En çok kullanılan diller", "\n".join(parcalar))


def sayfa(yillar):
    satirlar = [
        "<!-- scripts/istatistik.py tarafından üretilir, elle düzenleme. -->",
        "# 📊 GitHub İstatistikleri",
        "",
        "<p>",
        *(f'  <img width="49%" src="{yil}.svg" alt="{yil} GitHub özeti">' for yil in yillar),
        "</p>",
        "",
        f"[← Profile dön](https://github.com/{KULLANICI})",
        "",
    ]
    return "\n".join(satirlar)


def main():
    bu_yil = datetime.now(TURKIYE).year
    yillar = range(bu_yil, ILK_YIL - 1, -1)
    dosyalar = {f"{yil}.svg": yil_karti(yil, yil_ozeti(yil)) for yil in yillar}
    dosyalar["bu-yil.svg"] = dosyalar[f"{bu_yil}.svg"]
    dosyalar["diller.svg"] = dil_karti(dilleri_topla())
    dosyalar["README.md"] = sayfa(yillar)
    KLASOR.mkdir(parents=True, exist_ok=True)
    for ad, icerik in dosyalar.items():
        (KLASOR / ad).write_text(icerik, encoding="utf-8")


if __name__ == "__main__":
    main()
