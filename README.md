# ERE doorgeven voor Zeres

Home Assistant-app die elk kwartaal je laadstroom doorgeeft in het portaal van [Zeres](https://www.zeres.nl), voor de ERE-vergoeding op thuisladen. Bedoeld voor laadpalen die niet aan Zeres gekoppeld zijn en waarvan je de kWh nu met de hand invult.

**Onofficieel:** dit project hoort niet bij Zeres en is niet door Zeres goedgekeurd. Zeres heeft geen openbare API, dus de app bedient het portaal met een onzichtbare browser. Verandert het portaal, dan kan de app tijdelijk niet werken.

*English: Home Assistant app that reports your quarterly EV charging kWh in the portal of the Dutch ERE registrar Zeres. Unofficial. The interface is in Dutch.*

## Zo werkt het

1. Op de eerste dag van een nieuw kwartaal krijg je een melding op je telefoon. Je tikt op **Start**.
2. Zeres mailt je een code. Die vul je in de volgende melding in.
3. De app vult het formulier in en laat zien wat er wordt doorgegeven. Pas na jouw **Doorgeven** wordt het verstuurd.

Het kan ook op de pagina van de app in Home Assistant:

| Code invullen | Controleren en doorgeven |
|---|---|
| ![Code invullen](docs/code.png) | ![Controleren en doorgeven](docs/confirm.png) |

*Voorbeeldgegevens uit een nagebouwd portaal.*

## Wat heb je nodig

- Home Assistant met apps (Home Assistant OS), op amd64 of aarch64.
- Een account bij Zeres waarmee je inlogt via een code per mail.
- Een sensor met de **oplopende kWh-stand van de MID-meter in je laadpaal**. Het merk maakt niet uit.
- Voor de meldingen: de Home Assistant-app op Android of iPhone.

## Installeren

1. Ga naar **Settings > Apps**, open de app-winkel en voeg via het menu bij **Repositories** toe: `https://github.com/sanderlv/ha-zeres-ere`
2. Installeer **ERE doorgeven voor Zeres**. Dat duurt een paar minuten, want de browser wordt mee geïnstalleerd (enkele honderden MB).
3. Start de app, zet **Show in sidebar** aan en open de pagina in de zijbalk.
4. Kies bij **Instellingen** je sensor en telefoon uit de lijst en vul je e-mailadres in.

![Instellingen](docs/settings.png)

Proefdraaien staat standaard aan: alles wordt ingevuld, maar niets verstuurd. De uitleg per instelling staat in de [documentatie](zeres_ere/DOCS.md).

## Goed om te weten

- **Jij blijft verantwoordelijk** voor wat je doorgeeft. Controleer het getal voordat je bevestigt.
- **Bewijs:** Zeres kan om bewijs vragen, zoals een export van je laadsessies. Dat stuurt deze app niet mee.
- **Privacy:** de app bewaart geen code en geen inlogsessie. Hij praat alleen met je eigen Home Assistant en met Zeres.

## Ontwikkelen

```
pip install -r zeres_ere/requirements.txt pytest pytest-asyncio
playwright install chromium
pytest
```

De tests doorlopen de hele route met een echte browser tegen een nagebouwd portaal.

## Licentie

[GPL-3.0](LICENSE)
