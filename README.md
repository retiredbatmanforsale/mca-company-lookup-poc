# MCA Company Master Data PoC (via data.gov.in)

Look up any Indian company by **CIN** using official Ministry of Corporate Affairs (MCA) data, published on the Open Government Data Platform India ([data.gov.in](https://data.gov.in)).

- Python 3.8+, standard library only (nothing to install)
- Free, self-serve API key
- About 3.7 million companies, refreshed periodically by MCA

## Data source

| | |
|---|---|
| Platform | Open Government Data Platform India (data.gov.in), NIC / MeitY |
| Dataset | Registrars of Companies (RoC)-wise Company Master Data, published by MCA |
| Resource ID | `4dbe5667-7b6b-41d7-82af-211562424d9a` |
| Endpoint | `GET https://api.data.gov.in/resource/4dbe5667-7b6b-41d7-82af-211562424d9a` |
| Auth | API key as a query parameter (`api-key=...`) |
| License | [Government Open Data License - India](https://data.gov.in/government-open-data-license-india) |

This is a periodic snapshot of the MCA register, not a real-time feed. Directors (DIN), charges, filings and financials are not part of this dataset.

## Setup

1. Sign up at [data.gov.in](https://data.gov.in), then go to **My Account > Generate API key**.
2. Clone this repo and create your `.env`:
   ```bash
   git clone https://github.com/retiredbatmanforsale/mca-company-lookup-poc.git && cd mca-company-lookup-poc
   cp .env.example .env
   # edit .env and set DATA_GOV_IN_API_KEY=<your key>
   ```
3. Check the connection:
   ```bash
   python3 mca_poc.py probe
   ```

Without a key the script falls back to data.gov.in's public sample key, which is capped at 10 records and is often rate-limited (HTTP 429). Use your own key.

## Usage

```bash
python3 mca_poc.py probe                          # dataset title, record count, field list
python3 mca_poc.py cin <CIN>                      # exact lookup by CIN
python3 mca_poc.py name "EXACT REGISTERED NAME"   # exact lookup by company name
python3 mca_poc.py cin <CIN> --save               # also write output/*.csv and *.json
python3 mca_poc.py dump --limit 1000              # save N records to output/
python3 mca_poc.py name infosys --csv master.csv  # partial-name search on a downloaded CSV
```

## Example

```
$ python3 mca_poc.py cin U58201HR2025PTC128914
[info] filters[CIN]=U58201HR2025PTC128914  (0.27s, total=1)

--- record 1 ---
  CIN                             : U58201HR2025PTC128914
  CompanyName                     : LEX AI TECHNOLOGIES PRIVATE LIMITED
  CompanyROCcode                  : ROC Delhi
  CompanyCategory                 : Company limited by shares
  CompanySubCategory              : Non-government company
  CompanyClass                    : Private
  AuthorizedCapital               : 1500000.00
  PaidupCapital                   : 100000.00
  CompanyRegistrationdate_date    : 2025-02-25
  Registered_Office_Address       : ...,Gurgaon,Haryana,122002-India
  Listingstatus                   : Unlisted
  CompanyStatus                   : Active
  CompanyStateCode                : haryana
  ...
```

## Raw API call

```bash
curl -G "https://api.data.gov.in/resource/4dbe5667-7b6b-41d7-82af-211562424d9a" \
  --data-urlencode "api-key=$DATA_GOV_IN_API_KEY" \
  --data-urlencode "format=json" \
  --data-urlencode "limit=10" \
  --data-urlencode "filters[CIN]=U58201HR2025PTC128914"
```

Response shape:

```json
{
  "title": "Registrars of Companies (RoC)-wise Company Master Data",
  "total": 1,
  "count": 1,
  "field": [{"id": "CIN", "name": "CIN", "type": "keyword"}, "..."],
  "records": [{"CIN": "U58201HR2025PTC128914", "CompanyName": "...", "CompanyStatus": "Active", "...": "..."}]
}
```

## Fields returned

`CIN`, `CompanyName`, `CompanyROCcode`, `CompanyCategory`, `CompanySubCategory`, `CompanyClass`, `AuthorizedCapital`, `PaidupCapital`, `CompanyRegistrationdate_date`, `Registered_Office_Address`, `Listingstatus`, `CompanyStatus`, `CompanyStateCode`, `CompanyIndian/Foreign Company`, `nic_code`, `CompanyIndustrialClassification`

## Notes and limits

- API filters are exact match only. For partial name search, download the dataset CSV from data.gov.in and use `--csv`.
- Field IDs are case-sensitive in the API (`CIN`, `CompanyName`). The script detects them automatically from the response.
- For real-time MCA data (directors, charges, filings), use MCA's partner API gateway, which requires formal onboarding with MCA.

## License

Code: MIT. Data: Government Open Data License - India, source MCA via data.gov.in.
