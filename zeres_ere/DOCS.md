# ERE doorgeven voor Zeres

## Instellen

Vul bij **Configuration** in:

| Veld | Wat |
|---|---|
| E-mailadres | Het adres waarmee je inlogt bij Mijn Zeres |
| Sensor met de meterstand | De oplopende kWh-stand van de MID-meter in je laadpaal |
| Telefoon voor de meldingen | De notify-actie van je telefoon, bijvoorbeeld `notify.mobile_app_mijn_telefoon` |
| Tijd van de melding | Vanaf dit tijdstip op de eerste dag van een nieuw kwartaal |
| Naam van de laadpaal | Alleen nodig bij meer dan één laadpaal, precies zoals in het portaal |
| Proefdraaien | Alles invullen, maar niet versturen |

Start de app en zet **Show in sidebar** aan. Je kunt alles ook op die pagina doen, zonder telefoon.

## Eerst proefdraaien

Proefdraaien staat aan. Druk op **Start**, vul de code uit de mail in en vergelijk het ingevulde formulier met je eigen cijfers. Klopt het, zet proefdraaien dan uit en herstart de app.

## Hoe de kWh worden berekend

De app kijkt in het portaal tot welke dag je al hebt doorgegeven. Daarna telt hij in de statistieken van Home Assistant wat er is geladen vanaf de dag erna tot en met de laatste dag van het kwartaal. Er wordt naar beneden afgerond op één decimaal.

Staat er nog geen opgave in het portaal, dan telt de app vanaf 1 januari van dat jaar.

Gaan de statistieken niet ver genoeg terug, dan stopt de app en geef je die periode zelf door.

## Als het misgaat

- **Zeres vraagt om een wachtwoord:** de app werkt alleen met inloggen via een code per mail.
- **Er staat dat de opgave niet in de lijst staat:** kijk eerst zelf in het portaal voordat je het opnieuw probeert.
- **Het formulier wordt niet gevonden:** waarschijnlijk is het portaal veranderd. Geef de laadstroom met de hand door en meld het op GitHub.
