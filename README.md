# 2:14 UHR – Cartoon-Drama-Serie (9:16)

Street-Drama unter Jungs aus Frankfurt, als 2D-Cartoon mit Stimmen. Themen: Loyalität, Brüder, Ehre, Familie, Schulden.

## Figuren
**Sami** (Hauptfigur) · **Karim** (sein „Bruder“) · **Mert** (sein bester Freund) · **Dragan** (Karims Schatten) · **Cengiz** (Samis Vater, ab Teil 2)
Details: [`serie/charaktere.md`](serie/charaktere.md)

## Folgen
| Teil | Titel | Video | Drehbuch |
|---|---|---|---|
| 1 | Die Sprachnachricht | `folgen/teil-01_cartoon.mp4` | [`teil-01/drehbuch.md`](teil-01/drehbuch.md) |
| 2 | Der Anhänger | in Arbeit | [`teil-02/drehbuch.md`](teil-02/drehbuch.md) |

## Story-Bogen
- **Teil 1:** Karim schickt Mert um 2:14: „Sag ihm nix.“ Sami fühlt sich von seinen zwei engsten Jungs verraten und bricht mit Karim. Dragan: „…dass es um seinen Vater geht.“
- **Teil 2:** Sami findet Karims Tasche bei seinem Vater: Geld und „Letzte Rate. Freitag.“ Um 02:14 klingelt es: Karim blutet. „Sie wissen, wo ihr wohnt.“
- **Teil 3 (geplant):** Merts großer Bruder Burak ist der Geldverleiher. Karim zahlt heimlich Babas Schulden ab, um Sami zu schützen.

## Produktion
- `python3 produktion/folge_cartoon.py teil-01`: zeichnet und animiert die Folge, erzeugt die Stimmen (Piper), Lippensync, Sound und den Export
- `produktion/cartoon.py`: Figuren, Hintergründe, Mimik

---

# 16 BARS – Serie 2 (Cartoon, 9:16)

Rapper Mo (19) bekommt sein erstes Label-Angebot: 50.000 für eine Unterschrift. Nur: Wer bezahlt hier eigentlich wen?
Storyline, Figuren und Drehbuch: [`serie-2/storyline.md`](serie-2/storyline.md)

| Teil | Titel | Video |
|---|---|---|
| 1 | Das Angebot | `folgen/16bars-teil-01_cartoon.mp4` |
| 2 | Freitag | `folgen/16bars-teil-02_cartoon.mp4` |
| 3 | Letzte Strophe | `folgen/16bars-teil-03_cartoon.mp4` |
| S2 · 1 | Noch 7 Tage | `folgen/16bars-s2-folge-01_cartoon.mp4` |
| S2 · 2 | Noch 6 Tage | `folgen/16bars-s2-folge-02_cartoon.mp4` |
| S2 · 3 | Noch 5 Tage | `folgen/16bars-s2-folge-03_cartoon.mp4` |
| S2 · 4 | Noch 4 Tage | `folgen/16bars-s2-folge-04_cartoon.mp4` |

- `python3 produktion/folge_cartoon.py 16bars-teil-01`: baut die Folge mit ElevenLabs-Stimmen (eleven_v3 + Emotions-Tags)
- Stimmen pro Figur: `serie-2/stimmen.json`, Hörproben in `serie-2/hoerproben/`
- Jede Zeile wird nur einmal erzeugt und in `serie-2/audio/teil-01/` gespeichert (Dateiname = Hash aus Stimme, Tag, Text)
