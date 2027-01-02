# ERE doorgeven voor Zeres

## Instellen

Start de app, zet **Show in sidebar** aan en open de pagina in de zijbalk. Vul bij **Instellingen** in:

| Veld | Wat |
|---|---|
| E-mailadres | Het adres waarmee je inlogt bij Mijn Zeres |
| Sensor met de meterstand | Kies de oplopende kWh-stand van de MID-meter in je laadpaal |
| Telefoon voor de meldingen | Kies je telefoon uit de lijst, of Geen meldingen |
| Tijd van de melding | Vanaf dit tijdstip op de eerste dag van een nieuw kwartaal |
| Laadpaal bij Zeres | Verschijnt alleen als er na het inloggen meer dan één laadpaal blijkt te zijn |
| Proefdraaien | Alles invullen, maar niet versturen |

Wijzigingen gelden meteen. Je kunt dezelfde instellingen ook op het tabblad **Configuration** aanpassen, maar dan zonder keuzelijsten en moet je de app daarna herstarten. Doorgeven kan ook helemaal op de pagina, zonder telefoon.

## Eerst proefdraaien

Proefdraaien staat aan. Druk op **Start**, vul de code uit de mail in en vergelijk het ingevulde formulier met je eigen cijfers. Klopt het, zet proefdraaien dan uit bij **Instellingen**.

## Hoe de kWh worden berekend

De app kijkt in het portaal tot welke dag je al hebt doorgegeven. Daarna telt hij in de statistieken van Home Assistant wat er is geladen vanaf de dag erna tot en met de laatste dag van het kwartaal. Er wordt naar beneden afgerond op één decimaal.

Staat er nog geen opgave in het portaal, dan telt de app vanaf 1 januari van dat jaar.

Gaan de statistieken niet ver genoeg terug, dan stopt de app en geef je die periode zelf door.

## Zelf al doorgegeven

De app ziet pas na het inloggen wat er in het portaal staat. Heb je een kwartaal zelf in het portaal ingevuld, tik dan op **Al doorgegeven** in de melding of op de pagina. Je krijgt dan pas in het volgende kwartaal weer een melding.

## Als het misgaat

- **Zeres vraagt om een wachtwoord:** de app werkt alleen met inloggen via een code per mail.
- **Er staat dat de opgave niet in de lijst staat:** kijk eerst zelf in het portaal voordat je het opnieuw probeert.
- **Het formulier wordt niet gevonden:** waarschijnlijk is het portaal veranderd. Geef de laadstroom met de hand door en meld het op GitHub.
