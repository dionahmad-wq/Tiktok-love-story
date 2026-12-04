# 16 BARS – Storyline (Entwurf zum Abnicken)

## Regeln für jede neue Folge
- **Länge: maximal 1:10 Minuten**, inklusive Endkarte.
- **Call to Action am Ende:** z. B. „Folge für Teil 2 ✅“, als Text auf der Endkarte und am besten auch gesprochen.
- Keine Instrumente: Beat nur als Beatbox, Atmo aus Stadt und Wind, Geräusche statt Drone oder Bass.
- **Ab Teil 3: keine Spannungsgeräusche** (kein Wind, Donner, Uhr …). Spannung entsteht nur über das Bild: Bei spannenden Momenten wackelt die Kamera (`sfx=False, tension_wobble=True` in der Folge).
- **Ab Teil 3 spricht Mo mit der Stimme „Lucius“** (tiefer, männlicher): `voice_override={"Mo": voices["Mo_ab_teil3"]}`. Teil 1 und 2 bleiben mit der alten Stimme.
- Zeitsprünge zwischen Szenen einblenden („AM NÄCHSTEN TAG“ …).

## Figuren
| Figur | Wer | Cartoon-Look | Stimme |
|---|---|---|---|
| **Mo** (19) | Rapper aus dem Block, Hauptfigur | schmal, dunkelrote Beanie, olivgrüner Hoodie, weißes Shirt, kaum Bart · Name orange | jung, aber klar männlich, etwas rau, hungrig |
| **Hakan** (38) | Crew-Boss, hat Mo großgezogen, als Mos Vater weg war | Glatze, dichter schwarz-grauer Vollbart, schwarzer Mantel über Rollkragen, Goldkette · Name gold | sehr tief, ruhig, langsam: wenn er leise wird, wird's gefährlich |
| **Tarek** (24) | Mos Cousin, der Hitzkopf | Fade mit Linie, Stoppelbart, roter Trainingsanzug, Silberkette · Name rot | rau, schnell, laut |
| **Jonas „Beatz“** (21) | Producer, Mos bester Freund | wuschelige helle Haare, Kopfhörer um den Hals, grauer Hoodie · Name hellblau | locker, warm, eher leise |
| **Vito** (45) | „Label-Mann“ von *Nachtwerk Records* (fiktiv) | zurückgegelte Haare, Spitzbart, beiger Anzug, offenes weißes Hemd · Name lila | glatt, freundlich, kalt darunter |

## Story-Bogen
**Teil 1 – Das Angebot**
Mo rappt im Hof, Jonas filmt, das Video geht durch die Decke. Am nächsten Abend steht Vito da: „Morgen. Studio Elf. Fünfzigtausend.“ Tarek traut ihm nicht, aber Hakan sagt sofort: „Geh hin.“ Im Studio stellt Vito die Bedingung: Mo unterschreibt allein, ohne die Jungs. Mo lehnt ab. Vito: „Freitag. Sonst zahlt jemand anders dafür.“ Tarek steckt Mo, dass Hakan Schulden hat.
**Cliffhanger:** Im Parkhaus sieht Mo, wie Hakan und Vito sich die Hand geben. Vito: „Freitag unterschreibt er.“ Hakan: „…Dann sind wir quitt.“

**Teil 2 – Freitag**
Mo spielt mit und sagt niemandem, was er gesehen hat. Jonas liest das Kleingedruckte: Der Vorschuss geht „direkt an Dritte“, und alle Rechte an Mos Songs gehören dem Label, für immer. Mo stellt Hakan zur Rede. Hakan leugnet nichts: „Ich hab dich großgezogen. Jetzt bist du mal dran.“ Tarek will Vito „besuchen“, Mo hält ihn auf.
**Cliffhanger:** Vito sagt Mo ins Gesicht: „Hakan? Der ist nur der Bote. Frag mal deinen Cousin, wessen Schulden das sind.“

**Teil 3 – Letzte Strophe**
Die Wahrheit: Tarek hat das Geld verzockt. Hakan hat die Schulden auf sich genommen, um Tarek zu schützen, und dafür Mo verkauft. Jeder hat jeden verraten, aus „Loyalität“. Mo unterschreibt nicht. Er rappt die ganze Geschichte auf Jonas' Beat und stellt sie selbst online, ohne Label und ohne Namen. Der Song explodiert, Vito ist verbrannt. Hakan tritt ab und gibt Mo die Kette.
**Schluss-Cliffhanger (Staffel 2):** Jonas' Handy klingelt. Vito: „Neues Angebot. Nur für dich.“ Jonas schaut zu Mo … und geht ran.

---

## Drehbuch Teil 1 – „Das Angebot“ (ca. 75 Sek.)
**Hook-Text oben:** „Ein Fremder bietet mir 50.000 für eine Unterschrift. Meine Crew sagt nein. Mein Boss sagt ja.“

### Szene 1 – Hof vor dem Block, Nacht
*Ein Beat aus Jonas' Handy-Box. Mo rappt, Jonas filmt, Tarek nickt mit.*
- **MO** [confident, rhythmic]: „Grauer Beton, doch mein Kopf ist in Farbe – kein Cent auf dem Konto, nur Hunger und Narben.“
- **MO** [rhythmic, intense]: „Sie reden von Ehre, doch keiner hält Wort – ich nehm' meine Jungs mit, sonst geh' ich nicht fort.“
- **TAREK** [laughs, excited]: „Bruder, das ist Feuer! Lad das hoch, jetzt!“
- **JONAS** [grinning]: „Schon drin. Zwölftausend Views. In einer Stunde.“

### Szene 2 – Hof, Scheinwerfer
*Autolicht streift die Wand. Vito kommt ins Bild.*
- **VITO** [smooth, friendly]: „Mo, richtig? Ich hab dein Video gesehen.“
- **TAREK** [aggressive]: „Und wer bist du? Wir kennen dich nicht.“
- **VITO** [amused, calm]: „Noch nicht.“
- *Großaufnahme Visitenkarte: VITO · NACHTWERK RECORDS*
- **VITO** [smooth]: „Morgen. Studio Elf. Fünfzigtausend auf den Tisch.“
- *Stiller Blick: Mo. Herzschlag.*
- **JONAS** [whispers, shocked]: „…Fünfzig?“

### Szene 3 – Hakans Hinterzimmer
*Teegläser, eine Lampe. Hakan sitzt, Tarek tigert herum.*
- **TAREK** [angry]: „Hakan, sag ihm, dass der Typ ein Fake ist.“
- **HAKAN** [calm, deep]: „Geh hin. Hör dir an, was er will.“
- **TAREK** [shouting]: „Seit wann schicken wir unsere Jungs zu Fremden?!“
- **HAKAN** [cold, quiet]: „Seit ich es sage.“
- *Stille. Tarek senkt den Blick. Mo schaut Hakan an. Hakan schaut weg.*

### Szene 4 – Studio Elf
*Mischpult-Lichter, Mikro. Vertrag auf dem Tisch.*
- **VITO** [smooth]: „Fünfzigtausend. Studio, Video, alles.“
- **MO** [suspicious]: „Und wo ist der Haken?“
- **VITO** [smirking]: „Kein Haken. Nur du. Ohne die Jungs aus dem Block.“
- *Jonas schaut zu Mo.*
- **MO** [firm]: „Ich geh nirgendwo hin ohne meine Jungs.“
- **VITO** [cold, threatening]: „Freitag. Unterschreib … oder jemand anders bezahlt dafür.“

### Szene 5 – Treppenhaus, Nacht
- **TAREK** [whispers]: „Hör zu. Hakan hat Schulden. Bei Leuten, die man nicht warten lässt.“
- **MO** [confused]: „Was hat das mit mir zu tun?“
- **TAREK** [serious]: „Frag dich mal, warum er so schnell ja gesagt hat.“

### Szene 6 – Parkhausdach, Nacht
*Mo kommt die Rampe hoch. Unten am Auto: Hakan und Vito. Handschlag.*
- **VITO** [satisfied]: „Freitag unterschreibt er.“
- **HAKAN** [low, tired]: „…Dann sind wir quitt.“
- *Großaufnahme Mo, Schock. Bass-Hit.*
- **Endkarte:** „Teil 2 folgt…“

---

## Drehbuch Teil 2 – „Freitag“ (55 Sek. inkl. Call to Action)
**Hook-Text oben:** „Ich hab gesehen, wie mein Boss mich verkauft. Heute ist Freitag.“

### Szene 1 – Studio, Jonas liest den Vertrag
- **JONAS** [nervous, reading]: „Bruder… hier steht: Vorschuss geht direkt an Dritte.“
- **MO** [cold]: „An wen?“
- **JONAS** [quiet, worried]: „Steht nicht drin. Und alle deine Songs gehören denen. Für immer.“

### Szene 2 – Hakans Hinterzimmer
- **MO** [angry, hurt]: „Ich hab euch gesehen. Dich und Vito. Im Parkhaus.“
- **HAKAN** [calm, deep]: „…Dann weißt du ja Bescheid.“
- **MO** [shouting, hurt]: „Du verkaufst mich?!“
- **HAKAN** [cold, quiet]: „Ich hab dich großgezogen. Jetzt bist du mal dran.“

### Szene 3 – Hof
- **TAREK** [furious]: „Ich fahr jetzt zu diesem Vito. Allein.“
- **MO** [firm]: „Bleib hier. Ich regel das.“
- **TAREK** [hesitant, nervous]: „…Mo. Du weißt nicht alles.“

### Szene 4 – Zeitsprung „FREITAG, 23:40 UHR“ · Studio Elf
- **VITO** [smirking]: „Na? Stift dabei?“
- **MO** [threatening, low]: „Ich unterschreib gar nix. Nicht für Hakans Schulden.“
- **VITO** [laughs softly, cold]: „Hakan? Der ist nur der Bote.“
- **VITO** [whispers, threatening]: „Frag mal deinen Cousin, wessen Schulden das sind.“
- *Mo geschockt (Windböe) → Tarek senkt den Blick.*

**Endkarte:** „Teil 3 folgt…“ · „Folge, damit du's nicht verpasst“ · pulsierender „+ FOLGEN“-Button · **MO** [whispers]: „Folg uns, wenn du wissen willst, wie's ausgeht.“

---

## Drehbuch Teil 3 – „Letzte Strophe“ (Finale, 64 Sek. inkl. Call to Action)
Mo ab hier mit Stimme „Lucius“. Keine Spannungsgeräusche, Spannung = Kamera wackelt. Beatbox nur unter dem Rap.
**Hook-Text oben:** „Mein Cousin wusste es die ganze Zeit.“

### Szene 1 – Hof, Nacht
- **MO** [cold]: „Wessen Schulden, Tarek?“
- **TAREK** [ashamed, voice breaking]: „Meine. Ich hab's verzockt. Alles.“
- **TAREK** [desperate]: „Hakan hat's auf sich genommen. Für mich.“
- **MO** [hurt, quiet]: „Und bezahlen sollte ich.“

### Szene 2 – Hakans Hinterzimmer
- **HAKAN** [tired, deep]: „Ich wollte ihn schützen. Dich hätte ich danach rausgeholt.“
- **MO** [cold, angry]: „Loyalität, Hakan? Ihr habt mich verkauft. Alle beide.“

### Szene 3 – „2 UHR NACHTS“ · Studio
- **JONAS** [serious]: „Was machst du?“
- **MO** [determined]: „Ich unterschreib nicht. Ich erzähl's.“
- **MO ♪** [rapping, intense]: „Sie nannten es Ehre, doch es war nur 'ne Rechnung – Bruder gegen Bruder, und ich war die Zahlung.“
- **MO ♪** [rapping, powerful]: „Kein Vertrag, kein Label, kein Preis für mein' Namen – ich hab' alles verloren, doch mich selbst nicht verraten.“

### Szene 4 – „DREI TAGE SPÄTER“ · Hof
- **JONAS** [amazed]: „Eine Million Views. In drei Tagen.“
- **HAKAN** [quiet, respectful] (hält Mo seine Goldkette hin): „Die gehört jetzt dir.“
- **MO** [cold, firm]: „Ich will keine Kette. Ich will meine Jungs zurück.“

### Szene 5 – Cliffhanger
- **VITO (Telefon)** [smooth, quiet]: „Jonas. Neues Angebot. Nur für dich.“
- *Mo lächelt im Hintergrund, ahnungslos.*
- **JONAS** [whispers]: „…Ich hör zu.“

**Endkarte:** „Staffel 2 folgt…“ · „Folge, damit du Staffel 2 nicht verpasst“ · „+ FOLGEN“ · **MO** [low, serious]: „Folg uns. Das war erst der Anfang.“
