# vertikalgroup-waste-schedule

Preparsed waste collection schedules for Hungarian cities served by [Vertikál Group](https://ugyfelszolgalat-vertikalgroup.hu), published as ICS calendar files.

Used as the data backend for the [hacs_waste_collection_schedule](https://github.com/mampfes/hacs_waste_collection_schedule) generic ICS source.

## Using in Home Assistant

Add to your `configuration.yaml`, replacing `veresegyhaz` with your city slug from [`cities.json`](./cities.json):

```yaml
waste_collection_schedule:
  sources:
    - name: ics
      args:
        url: https://raw.githubusercontent.com/varszegik/vertikalgroup-waste-schedule/main/schedules/2026/veresegyhaz.ics
```

Find your city slug in [`cities.json`](./cities.json).

## Data structure

```
cities.json              # city name → slug + PDF URL per year
schedules/
  2026/
    veresegyhaz.ics
    acsa-acsaujlak.ics
    ...
doc/ics/yaml/
  vertikal_hu.yaml       # HACS ICS source contribution
scripts/
  scrape_vertikal_cities.py   # step 1: update cities.json
  parse_schedules.py          # step 2: download PDFs, write .ics files
```

## Updating annually

1. Update `cities.json` with new PDF URLs:
   ```bash
   pip install requests beautifulsoup4
   python3 scripts/scrape_vertikal_cities.py --year 2027
   ```

2. Parse all PDFs and generate ICS files:
   ```bash
   pip install requests pdfplumber icalendar
   python3 scripts/parse_schedules.py --year 2027
   ```

3. Commit and push — Home Assistant picks up the new calendars automatically.

To parse a single city during testing:
```bash
python3 scripts/parse_schedules.py --year 2026 --city veresegyhaz
```
