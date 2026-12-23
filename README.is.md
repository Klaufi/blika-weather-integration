# Blika Weather – Home Assistant (0.1.0-beta.1)

Óopinber Home Assistant custom integration fyrir veðurspár Bliku. Umsjónarmaður verkefnisins hefur fengið leyfi fyrir API-notkun. Þetta er sjálfstætt samfélagsverkefni, ekki opinber vara Bliku. Gagnagjafinn er Blika (https://www.blika.is/). Fyrsta útgáfan er beta til prófunar. API-gagnasnið og aðgengi geta breyst.

## Uppsetning með HACS

1. Opnaðu **HACS → ⋮ → Custom repositories**.
2. Sláðu inn `https://github.com/Klaufi/blika-weather-integration` og veldu flokkinn **Integration**.
3. Veldu **Blika Weather → Download**, og veldu `main` ef engin útgáfa er tiltæk.
4. Endurræstu Home Assistant.
5. Farðu í **Settings → Devices & services → Add integration → Blika Weather**.
6. Leitaðu að staðarheiti, póstnúmeri eða stöðvarnúmeri og veldu réttan stað.

Þetta er sérsniðin HACS-geymsla, ekki enn hluti af sjálfgefnu HACS-úrvali. Gert er ráð fyrir Home Assistant 2025.12 eða nýrra; samhæfi þarf að staðfesta í beta-prófun.

## Handvirk uppsetning

1. Taktu afrit af Home Assistant áður en ný custom integration er sett upp.
2. Sæktu ZIP-skrá af geymslunni (Code → Download ZIP) og afþjappaðu henni. Afritaðu möppuna `custom_components/blika_weather/` í `/config/custom_components/blika_weather/`.
3. Gakktu úr skugga um að `/config/custom_components/blika_weather/manifest.json` sé til (engin tvöföld undirmappa).
4. Endurræstu Home Assistant.
5. Opnaðu **Settings → Devices & services → Add integration → Blika Weather**.
6. Leitaðu eftir staðarheiti, póstnúmeri eða spástöðvarnúmeri. Veldu rétta niðurstöðu. Allur stöðvalistinn er sóttur beint frá Bliku, ekki hardkóðaður; leit skilar allt að 80 bestu niðurstöðum og þú getur þrengt leitina eða slegið inn nákvæmt númer.
7. Skildu reitinn fyrir mælistöð auðan til að nota eingöngu spá. Ef þú hefur staðfest mælistöðvarnúmer geturðu slegið það inn og staðfest síðan heiti þess. Mæli- og spástöðvarnúmer eru **ekki** sama talnakerfið.
8. Í Developer tools → States skaltu finna `weather.blika_...` og athuga eigindirnar. Dæmi fyrir Akureyri: `weather.blika_akureyri`. Nákvæmt entity ID getur verið annað ef nafn árekstur er til staðar.

Bættu við annarri staðsetningu á sama hátt. Hver staðsetning fær eigin config entry og weather entity. Sama spástöðvarnúmer er ekki hægt að bæta við tvisvar.

### Akureyri

- Spástöðvarnúmer: **26**, eða leitaðu að Akureyri.
- Valfrjálst mælistöðvarnúmer: **3471** (raunmælingar Akureyrar, aðskilin API-slóð). Staðfestu við uppsetningu að mælistöðin sé rétt.

### Íslenskir stafir

Bæði `nafn` og `nafnleit` eru leiðrétt áður en þau eru birt eða notuð í leit. UTF-8 er lesið beint, og texti sem hefur þegar skemmst við Latin-1 / Windows-1252 afkóðun er lagaður ef hann er endurheimtanlegur. T.d. verður HofsÃ³s að Hofsós, Ã“lafsfjÃ¶rÃ°ur að Ólafsfjörður. Leita má að Reykjavík eða Reykjavik, Þórshöfn eða Thorshofn. Stöðvarnúmer og póstnúmer hjálpa við samnefnda staði.

### Dashboard

`examples/bubble-card.yaml` er valfrjálst Bubble Card sýnidæmi. Krafist er Bubble Card og `weather_forecast` module. Settu YAML-kóðann í Manual card og breyttu öllum tilvikum af `weather.blika_akureyri` ef entity ID þitt er annað.

Einnig er hægt að prófa innbyggða kortið án HACS-viðbóta:

```yaml
type: weather-forecast
entity: weather.blika_akureyri
show_current: true
show_forecast: true
forecast_type: daily
```

## Hvernig gögnin virka

- Staðalisti: https://static.blika.is/stodvar.json — 9.327 einstök spástöðvarnúmer á þeim tíma sem listinn var skoðaður (23. desember 2026). Listinn er sóttur þegar þú leitar í nýju uppsetningarferli; ekki verið að sækja spár fyrir allar stöðvarnar.
- Líkan: `https://api.blika.is/GetWN3ForecastDag/{stodid}/{year}/{month}/{day}/` — nýja WN3 klukkustundaspáin (2,5 km reikninet staðfest fyrir Akureyri). Núverandi dagur og fimm næstu dagar, ein uppfærsla á klukkustund fyrir hverja uppsetta staðsetningu. Engar auka beiðnir við smelli á kort eða beiðni um forecast. Ef þjónustan bilar stöðvast fleiri beiðnir í þeirri keyrslu og Home Assistant reynir síðar.
- Klukkustundaspá: tiltækir spápunktar frá núverandi klukkustund. Spáin er ekki mæling.
- Dagaspá: reiknuð úr 24 klukkustundarpunktum hvers heils sólarhrings. Hæsti/lægsti hiti, algengasta veðurtákn 08–19 (jafntefli nálægt hádegi) og summa úrkomugilda ef öll eru tiltæk. Úrkomusvið `r` er túlkað sem mm á klukkustund í þessari beta; nákvæm skilgreining þarf staðfestingu hjá Bliku. Óheill dagur er ekki látinn líta út fyrir að vera heil dagaspá. Sé spá aðeins til frá 06:00 í dag birtast næstu heilu dagar í dagaspá. Tákn fyrir dagaspá getur því verið frábrugðið vef Bliku.
- Núverandi veður: gildi fyrir núverandi klukkustund úr spánni, nema valkvæð raunmælistöð veiti gilda mælingu sem er innan 90 mínútna. Veðurtákn og skýjahula koma alltaf úr spánni; það á einnig við þótt hitastig og vindur séu mæld. Engin gömul mæling er sögð ný. Ef mælistöðin bilar eða verður of gömul er sjálfkrafa farið yfir í spá.
- Raunmæligögn: `https://api.blika.is/faAthuganir/{vistod}` (CSV). Sæki aðeins sérstaklega valda mælistöð. API skilar nokkurra daga mæligögnum, en aðeins nýjasta nothæfa gildið er geymt. Ef vantar gild mæligögn á nýjasta tímapunkti getur eldra gilt hitagildi verið valið, innan fyrrgreindra aldursmarka. 
- Engin persónugögn frá Home Assistant (húsnúmer, GPS heimilis eða fólk) eru send í leit; aðeins þegar spá er sótt er fyrirliggjandi opinbert stöðvarnúmer sent til Bliku.

### Eigindir til prófunar

| Eigind | Merking |
|---|---|
| `forecast_station_id` | Númer spástaðar |
| `forecast_station` | Heiti spástaðar |
| `forecast_model` | WN3 |
| `current_data_source` | observation, forecast eða unavailable |
| `condition_data_source` | forecast eða unavailable |
| `forecast_model_run` | Tími keyrslu veðurlíkans fyrir núverandi klukkustund |
| `forecast_valid_at` | Tímapunktur klukkustundaspár |
| `forecast_symbol` | Óbreytt Blika-tákn (gagnlegt við prófanir) |
| `observation_station_id` | Valfrjálst mælistöðvarnúmer |
| `observation_station` | Heiti raunmælistöðvar ef mæligögn eru tiltæk |
| `observation_time` | Síðasta nothæfa mæling |
| `observation_status` | not_configured, fresh, stale eða error |
| `last_fetch` | Síðasti árangursríki gagnasöfnunartími |
| `incomplete_forecast_dates` | Dagar án 24 gildra klukkustundarpunkta eða án aðgangs að spá |

Skoðaðu dagaspá og klukkustundaspá í **Developer tools → Actions**, t.d.:

```yaml
action: weather.get_forecasts
target:
  entity_id: weather.blika_akureyri
data:
  type: daily
```

Breyttu `type` í `hourly` til að prófa klukkustundaspána.

## Beta-prófun og næstu skref

18 sjálfstæð próf á gagnavinnslu og hermdu HTTP-viðmóti stóðust. Allar Python-skrár voru syntax-prófaðar. JSON þýðingar og YAML-prufukort voru lesin. Home Assistant Core er ekki uppsett í þróunarumhverfinu, þannig að samþættingin hefur ekki verið keyrð í raunverulegu HA tilviki. Veðurspár Akureyrar og stöðvalistinn voru skoðuð með lifandi API-svörum; ekki er fullyrt að spá sé tiltæk fyrir alla 9.327 staðina. Við uppsetningu er valinn staður sannreyndur sérstaklega. Beta-kóðinn er tiltækur á `main` í þessari geymslu.

Prófaðu fyrst Akureyri með og án raunmælinga (fjarlægðu og bættu staðnum aftur við til að breyta mælistöð), síðan aðra staðsetningu, t.d. Reykjavík, og berðu saman við blika.is. Athugaðu sérstaklega dagaspá, núverandi hitastig, veðurtákn og íslensk heiti. Athugasemdir í Settings → System → Logs hjálpa ef uppsetning tekst ekki. HACS-notendur fjarlægja fyrst config entries og síðan integrationið í HACS, og endurræsa Home Assistant.

### Prófa gagnavinnsluna utan Home Assistant

Úr rót geymslunnar með Python 3.11+ og aiohttp:

```sh
python -m unittest discover -s tests -v
```

Prófanir innihalda sýnishorn af raunverulegu gagnasniði og sérsmíðuð jaðartilvik; þær þurfa ekki aðgang að netinu.
