# Blika Weather – Home Assistant (0.1.0-beta.5)

Óopinber Home Assistant viðbót fyrir veðurspár Bliku. Umsjónarmaður verkefnisins hefur fengið leyfi fyrir API-notkun. Þetta er sjálfstætt samfélagsverkefni en ekki opinber vara Bliku. API-gagnasnið og aðgengi geta breyst.

## Uppsetning og uppfærsla

1. Opnaðu **HACS → ⋮ → Custom repositories**.
2. Sláðu inn `https://github.com/Klaufi/blika-weather-integration` og veldu flokkinn **Integration**.
3. Veldu **Blika Weather → Download** og `main` ef engin sérstök útgáfa er tiltæk.
4. Endurræstu Home Assistant.
5. Opnaðu **Settings → Devices & services → Add integration → Blika Weather**.
6. Leitaðu fyrst í reitnum **Bæir og þorp** og veldu einn eða fleiri staði. Notaðu **Aðrir spástaðir** fyrir sveitabæi, götur og aðra staði. Veldu aftur til að bæta öðrum stað við. Hver staður fær eigið weather entity og tæki.
7. Virkjaðu raunmælingar ef óskað er eftir því og vistaðu.

Þetta er sérsniðin HACS-geymsla, ekki enn hluti af sjálfgefnu HACS-úrvali. Miðað er við Home Assistant 2025.12 eða nýrra. Samhæfi við raunverulegt HA þarf enn að prófa.

**Eldri uppsetningar:** Sæktu nýjustu útgáfu af `main` í HACS (Redownload) og endurræstu. Ekki eyða integrationinu. Sjálfvirk yfirfærsla beta.1 og beta.2 varðveitir skráða entity ID-ið og síðast valinn spástað. Eldra handvirkt mælistöðvarnúmer er ekki lengur notað, en ef raunmælingar voru virkjaðar er valið varðveitt með sjálfvirkri tengingu.

Handvirk uppsetning: Afritaðu `custom_components/blika_weather/` úr ZIP-skrá geymslunnar í `/config/custom_components/` og endurræstu Home Assistant.

## Breyta spástöðum

**Settings → Devices & services → Blika Weather → Configure** (eða **⋮ → Reconfigure**).

- Veldu marga staði í efsta leitanlega valreitnum **Bæir og þorp**, t.d. Akureyri, Dalvík og Húsavík. Aðrir spástaðir eru í sérstökum leitanlegum reit neðar á sama skjá svo innbyggð leit Home Assistant blandi ekki sveitabæjum við bæjarmælana. Enginn staður er fjarlægður úr stöðvalistanum.
- Leitaðu eftir staðarheiti, án íslenskra stafa, póstnúmeri þar sem það fylgir heiti eða spástöðvarnúmeri.
- Fjarlægðu valinn stað með krossinum á valinu og bættu nýjum við. Þegar samnefndir staðir eru til er einn aðalspástaður valinn út frá nákvæmu heiti og forgangi Bliku; aðrar færslur eru í neðri reitnum. Eldri valdir staðir birtast sjálfkrafa í réttum reit, án breytinga á entity ID.
- Hver staður í sama integrationi fær sitt veðurentity og tæki. Allt að 20 staðir í hverri uppsetningu til að takmarka álag á API. Bæta má við fleiri hópum sérstaklega.
- Vörn gegn því að sami staður sé uppsettur tvisvar.

Entity ID staða sem haldast valdir eru óbreytt. Ef stakri staðsetningu er skipt fyrir aðra staka staðsetningu helst gamla weather entity ID-ið einnig. Þegar staður er fjarlægður úr hópi eru tengd entity og tæki fjarlægð. Ef staðurinn er síðar valinn að nýju getur hann fengið nýtt entity ID. Slökkt á raunmælingum fjarlægir valfrjálsa mæli-entity; ekki er breytt um entity ID veðurspár við það.

## Veðurspárlíkön

| Spástaður | ID | Líkan |
|---|---:|---|
| Reykjavík | 4 | WN3 |
| Selfoss | 13 | WN3 |
| Akureyri | 26 | WN3 |
| Ísafjörður | 37 | WN3 |
| Egilsstaðir | 52 | WN3 |
| Aðrir staðir | — | Eldra 3/9 km líkan |

Líkan valið sjálfkrafa. Veðurentity sýnir alltaf spá, bæði fyrir núverandi klukkustund og næstu klukkustundir/daga. Spá er ekki tryggð fyrir alla staði í stöðvalistanum; nýr valinn staður er sannreyndur áður en hann er vistaður.

## Raunmælingar

Valið **Virkja raunmælingar** er sjálfgefið óvirkt. Integrationið notar [tengingar Bliku](https://api.blika.is/faGGstodvar) til að finna mælistöðvar sjálfkrafa. Tengdir staðir eru merktir OBS í leitarlistanum.

Dæmi: Akureyri (spástaður 26) tengist mælistöð 3471 við Krossanesbraut og Húsavík (81) tengist mælistöð 3696. Spástaðir án skráðrar gildrar tengingar fá áfram veðurspá en enga mæli-entity. Ekki er giskað á næstu stöð.

Þegar raunmælingar eru virkar verða til sjálfstæðir skynjarar fyrir:

- Mældan hita og loftraka.
- Mældan loftþrýsting.
- Mældan vindhraða, vindhviður og vindátt.
- Síðasta mælitíma.

Nýir vindhraða- og vindhviðuskynjarar nota m/s sem sjálfgefna birtingareiningu. Fyrri einingastillingar haldast; breyta má einingu í stillingum skynjarans. Spá notar m/s sem grunneiningu en Home Assistant stýrir birtingareiningu í stillingum veðurentity.

Mæligildi verða ótiltæk ef þau vantar eða eru eldri en 90 mínútna. Ef fyrirspurn mistekst verða tengdir skynjarar ótiltækir þar til uppfærsla tekst. Síðasti mælitími getur haldist sýnilegur ef einungis mælingin er orðin gömul. Engin staðgengilsgildi úr spá eru notuð í mæli-entity. Úrkomumæli er ekki bætt við fyrr en skilgreining á úrkomutímabili API-sviðsins liggur fyrir.

## Gögn og uppfærslur

- Staðalisti sóttur frá [Bliku](https://static.blika.is/stodvar.json) þegar stillingagluggi er opnaður.
- WN3: `GetWN3ForecastDag`, allt að sex beiðnir á klukkustund fyrir hvern stað.
- Eldra líkan: `GetBlikaForecast1klst`, ein beiðni á klukkustund fyrir hvern stað.
- Spá nær til núverandi dags og fimm næstu daga. Dagaspá er reiknuð úr heilum 24 klukkustundum. Ófullkomnir dagar eru ekki sýndir sem heildstæð dagaspá. Veðurtákn eru reiknuð út frá klukkustundaspá. Úrkomusvið `r` er enn túlkað varfærnislega sem mm/klst. Heildarskýjahula er aðeins sýnd þegar API skilar henni.
- Raunmælingar: `faAthuganir/{mælistöðvarnúmer}` (CSV), uppfærð á tíu mínútna fresti. Sameiginleg mælistöð innan einnar uppsetningar er aðeins sótt einu sinni.
- Tengingar eru sóttar við stillingar og uppsetningu þegar raunmælingar eru virkar. Ef tenginga-API bilar eru áður staðfestar tengingar notaðar ef tiltækar. Annars má endurhlaða integrationinu þegar aðgangur kemst á aftur.
- Aðskilin gagnasöfnun fyrir hverja spá- og mælistöð; bilun á einni hefur ekki áhrif á hinar.
- Allt að þrjár samhliða beiðnir á hvern biðlara. Engin aukaköll við smelli á dashboard.

### Eigindir og prófun

| Eigind | Merking |
|---|---|
| `forecast_station_id` | Númer spástaðar |
| `forecast_model` | WN3 eða legacy |
| `forecast_resolution_km` | Upplausn reikninets (ef tiltæk) |
| `current_data_source` | forecast, forecast_next_hour eða unavailable |
| `forecast_valid_at` | Tímapunktur spár |
| `observation_station_id` | Sjálfvirkt tengt mælistöðvarnúmer |
| `observation_status` | separate_sensors, not_configured, no_link eða mapping_unavailable |
| `incomplete_forecast_dates` | Dagar án fullrar sólarhringsspár |

Mæli-entity gefa upp `observation_station_id`, `observed_at` og `data_source` ásamt mæligildum.

### Dashboard

```yaml
type: weather-forecast
entity: weather.blika_akureyri
show_current: true
show_forecast: true
forecast_type: daily
```

Breyttu entity ID samkvæmt uppsetningu þinni. Valfrjálst [Bubble Card dæmi](examples/bubble-card.yaml) krefst Bubble Card og weather_forecast module.

Veðurentity birtir `forecast_url` (varanlega slóð á spápunkt) og `forecast_today_url` (nákvæma spá fyrir daginn í dag á íslenskum tíma). Vefsíðutengill tækisins notar varanlegu slóðina. Notaðu `forecast_url` úr viðkomandi entity í báðum URL-aðgerðum kortsins; notaðu `forecast_today_url` aðeins með korti sem styður kvikar URL-slóðir.

## Beta-prófanir

49 sjálfstæð próf standast, þar með talin fjölval, yfirfærsla eldri stillinga, hermd keyrsla, einangruð bilun, rétt líkan, sjálfvirkt mælistöðvaval og aðskilin mæligögn. Innbyggð Home Assistant viðmót voru skoðuð í HA 2025.12 frumkóða en integrationið hefur ekki enn verið keyrt í raunverulegu HA tilviki.

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Tilkynntu villur á [GitHub](https://github.com/Klaufi/blika-weather-integration/issues) með útgáfu Home Assistant, integration-útgáfu og viðeigandi stöðvarnúmerum. Fjarlægðu persónugögn úr logs áður en þau eru birt.
