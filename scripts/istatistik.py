"""GitHub istatistiklerini çekip docs/istatistik klasörüne iki SVG kart yazar.

Yalnızca herkese açık veriler kullanılır, ek paket gerekmez.
"""
import json
import os
import urllib.request
from html import escape
from pathlib import Path

KULLANICI = "Semiheren05"
KLASOR = Path(__file__).resolve().parent.parent / "docs" / "istatistik"
DIL_SAYISI = 6

SORGU = """
query($login: String!, $after: String) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount } }
      }
    }
    repositories(first: 100, after: $after, ownerAffiliations: OWNER,
                 isFork: false, privacy: PUBLIC) {
      totalCount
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


def sorgula(after=None):
    govde = json.dumps({"query": SORGU, "variables": {"login": KULLANICI, "after": after}})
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


def verileri_topla():
    kullanici = sorgula()
    depolar = list(kullanici["repositories"]["nodes"])
    sayfa = kullanici["repositories"]["pageInfo"]
    while sayfa["hasNextPage"]:
        ek = sorgula(sayfa["endCursor"])["repositories"]
        depolar += ek["nodes"]
        sayfa = ek["pageInfo"]

    katki = kullanici["contributionsCollection"]
    takvim = katki["contributionCalendar"]
    gunler = [g["contributionCount"] for h in takvim["weeks"] for g in h["contributionDays"]]
    ozet = [
        ("Toplam katkı", takvim["totalContributions"]),
        ("Commit", katki["totalCommitContributions"]),
        ("Aktif gün", sum(1 for g in gunler if g)),
        ("Herkese açık repo", kullanici["repositories"]["totalCount"]),
    ]

    diller = {}
    for depo in depolar:
        if depo["name"] == KULLANICI:  # bu betik dil oranlarını etkilemesin
            continue
        for kenar in depo["languages"]["edges"]:
            ad = kenar["node"]["name"]
            boyut, _ = diller.get(ad, (0, None))
            diller[ad] = (boyut + kenar["size"], kenar["node"]["color"] or "#8b949e")
    return ozet, diller


def kart(baslik, icerik, genislik=400, yukseklik=170):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{genislik}" height="{yukseklik}" viewBox="0 0 {genislik} {yukseklik}" role="img" aria-label="{escape(baslik)}" font-family="{FONT}">
<rect x="0.5" y="0.5" width="{genislik - 1}" height="{yukseklik - 1}" rx="8" fill="{ARKA}" stroke="{CERCEVE}"/>
<text x="24" y="35" font-size="17" font-weight="600" fill="{BASLIK}">{escape(baslik)}</text>
{icerik}
</svg>
"""


def sayi(n):
    return f"{n:,}".replace(",", ".")


def ozet_karti(ozet):
    parcalar = []
    for i, (ad, deger) in enumerate(ozet):
        x, y = 24 + (i % 2) * 185, 80 + (i // 2) * 56
        parcalar.append(f'<text x="{x}" y="{y}" font-size="24" font-weight="700" fill="{DEGER}">{sayi(deger)}</text>')
        parcalar.append(f'<text x="{x}" y="{y + 19}" font-size="13" fill="{YAZI}">{escape(ad)}</text>')
    return kart("Son 1 yılda GitHub", "\n".join(parcalar))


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


def main():
    ozet, diller = verileri_topla()
    KLASOR.mkdir(parents=True, exist_ok=True)
    (KLASOR / "ozet.svg").write_text(ozet_karti(ozet), encoding="utf-8")
    (KLASOR / "diller.svg").write_text(dil_karti(diller), encoding="utf-8")


if __name__ == "__main__":
    main()
