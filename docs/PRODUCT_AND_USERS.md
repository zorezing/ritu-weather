# What we provide, who it's for, and why it's needed

## What we provide

ritu-weather provides **locally corrected weather + air-quality
forecasts for 7 points across Delhi NCR** (Safdarjung, Palam,
Gurugram, Noida, Ghaziabad, Faridabad, Greater Noida), at +24 h
and +48 h:

- Corrected temperature, humidity/dewpoint, wind, and rain —
  global-model forecasts with Delhi's measured local bias removed
- **Fog risk** (from corrected temperature–dewpoint spread)
- **PM2.5 / AQI forecast** for tomorrow, per area, not one
  city-wide number
- **Heat stress** (heat index / wet-bulb) for hot months
- A **published scorecard**: how accurate every forecast actually
  was, graded against IMD/CPCB measurements — including when
  we're *not* better than the raw model
- Planned delivery: **decision-ready alerts on WhatsApp**
  ("fog likely till 9 am · AQI severe tomorrow · heat stress
  high by noon") instead of charts people must interpret

## Who the users are, and what each gets

**Primary: NCR households and parents.** Daily decisions: school
run in fog, kids playing outside in bad air, morning walk/run.
They get a straight answer for *their* part of NCR, the evening
before, in plain words.

**Schools.** Fog delays, outdoor-activity calls on severe-AQI
days, heat closures. They get next-day fog/AQI/heat risk early
enough to act.

**Construction and outdoor workers / site managers.** Heat
stress and AQI decide safe working hours. They get heat-index
and AQI forecasts per site area, not a city average.

**Runners, cyclists, asthma and respiratory patients.** AQI and
fog decide whether outdoor exercise is wise. They get
tomorrow's PM2.5 per area plus fog timing.

**RWAs and housing societies.** Common-area decisions, events,
water/heat advisories. They get a shareable daily brief.

**Small logistics, cab/delivery fleets, event organisers.**
Fog timing and rain reliability for routing and scheduling.

**NCR-fringe farmers.** Rain and temperature at their point,
graded against IMD — useful where generic "Delhi" forecasts
don't match field conditions.

**Not our users:** people who only ask "will it rain this
weekend" — Google already serves them fine, and we won't win
there.

## Is it needed? The evidence

1. **The raw models are measurably wrong for Delhi.** In 2024
   data, GFS ran ~4 °C too warm at Safdarjung (+6 °C on night
   minima vs IMD) and far too dry. Apps showing raw output pass
   that error straight to users. Nobody publishes a local
   correction or a local scorecard.
2. **Delhi's costly problems are the ones apps handle worst.**
   Shallow winter fog (flights, trains, highway safety), PM2.5
   spikes (health, school closures), and heat stress are
   decided by local, thin-layer, per-area effects that ~25 km
   global grids can't resolve.
3. **One "Delhi" number hides real differences.** AQI and fog
   vary sharply across NCR on the same morning; per-point
   forecasts match how people actually live and commute.
4. **Delivery matters as much as accuracy.** A correct forecast
   buried in an app nobody opens changes nothing. A short
   WhatsApp brief the evening before changes tomorrow's plan.

Honest limits: ECMWF's raw temperature is already good, so our
gain there is small; the wins are where bias is large (GFS,
night minima, dewpoint/fog) and in pollution/heat products.
We publish the scorecard either way — trust is the product.

## Open decisions before any public launch

- **Commercial vs non-commercial:** Open-Meteo's free tier is
  non-commercial only; a public WhatsApp service needs paid
  data licences and WhatsApp Business API costs.
- **First audience:** households (scale) vs a niche like
  schools/sites (clearer value, easier to reach).
- **Truth data:** IMD hourly + CPCB measured feeds must replace
  stand-ins before public accuracy claims (Gate 0).
