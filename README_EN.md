# Medical Insurance Material Tariff - Billing/Reimbursement Discrepancy Auto-Check Platform

```
╔═══════════════════════════════════════════════════════════════╗
║                                                               ║
║     耗 材 口 径 差 自 动 比 对 台   v1.0                      ║
║     Medical Insurance Material Tariff Checker                ║
║                                                               ║
║     Automatic Detection and Visualization of Discrepancies   ║
║     Between Medical Insurance Material Billing and            ║
║     Reimbursement Catalogs                                    ║
║                                                               ║
╚═══════════════════════════════════════════════════════════════╝
```

> Automatic detection and visualization of discrepancies between hospital HIS material billing data and national/provincial medical insurance reimbursement catalogs.

## Quick Start

This tool helps hospital medical insurance offices quantify material reimbursement losses in 3 steps:

### Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 2: Prepare Data

Prepare two CSV/Excel files:
- **HIS Billing Data** (required fields): Billing serial number, Patient ID, Visit date, Department, Material name, Specification, Billing code (HIS), National medical insurance material code, Unit price, Quantity, Amount
- **Medical Insurance Reimbursement Catalog** (required fields): National medical insurance material code, Material name, Specification, Reimbursement category, Reimbursement ratio, Reference price, Provincial supplement flag

See "Data Format Specification" below for detailed field descriptions.

### Step 3: Run Comparison

```bash
# Use built-in sample data
python src/cli.py

# Specify data files
python src/cli.py --his-file data/his_material_billing_sample.csv --catalog-file data/insurance_material_catalog_sample.csv --output-dir output

# Specify provincial catalog
python src/cli.py --province zhejiang
```

After running, the following files are generated in `output/`:
- `report_YYYYMMDD_HHMMSS.html`: HTML visualization report
- `diff_account_YYYYMMDD_HHMMSS.csv`: Discrepancy account CSV

## Project Overview

This tool automatically compares hospital HIS system material billing data with national/provincial medical insurance reimbursement catalogs, identifies discrepancy items, generates discrepancy accounts, loss estimates, and HTML visualization reports. It helps hospital medical insurance offices quantify material reimbursement losses and provides data support for preparing appeal materials.

## Core Features

- **Precise Matching**: Using national medical insurance material codes as keys to quickly identify billing records with exact code matches
- **Fuzzy Matching**: For records without exact code matches, use NLP similarity algorithms (name + specification) for secondary matching
- **Discrepancy Classification**: Classify discrepancies into types such as name similarity differences, price differences, and complete missing items
- **Loss Estimation**: Quantify potential reimbursement losses caused by catalog discrepancies
- **Visualization Report**: Generate HTML reports containing statistical cards, discrepancy detail tables, and department distribution charts
- **CSV Account**: Export discrepancy account CSV for further analysis and appeal material preparation by medical insurance offices
- **Provincial Catalog Support**: Support comparison of national and provincial supplement catalogs

## Tech Stack

- Python 3
- pandas: Data processing
- rapidfuzz: Fuzzy matching
- jinja2: HTML report templates
- openpyxl: Excel support

## Data Format Specification

### HIS Billing Data

| Field | Description | Example |
|-------|-------------|---------|
| Billing serial number | Unique identifier | BL2024010001 |
| Patient ID | Patient number | P001234 |
| Visit date | Date format | 2024-01-15 |
| Department | Department name | Cardiology |
| Material name | Medical material name | Cardiac stent |
| Specification | Specification description | 10cm×10cm |
| Billing code (HIS) | Hospital billing code | HIS001 |
| National medical insurance material code | Insurance catalog code | A123456789 |
| Unit price | Amount | 5000.00 |
| Quantity | Quantity | 2 |
| Amount | Total amount | 10000.00 |

### Medical Insurance Reimbursement Catalog

| Field | Description | Example |
|-------|-------------|---------|
| National medical insurance material code | Insurance catalog code | A123456789 |
| Material name | Catalog name | Cardiac stent |
| Specification | Catalog specification | 10*10cm |
| Reimbursement category | Category | Class A / Class B / Class C |
| Reimbursement ratio | Percentage | 80% |
| Reference price | Catalog price | 4800.00 |
| Provincial supplement flag | Provincial supplement identifier | Yes/No |

## Discrepancy Type Specification

| Type | Description | Handling Recommendation |
|------|-------------|------------------------|
| Complete match | Code + name + specification + price all match | No action needed |
| Name similarity difference | Code matches, but name/specification has minor differences | Requires manual verification |
| Price difference | Code + name match, but price does not match | Can appeal for recovery |
| Complete missing | HIS has billing but catalog has no corresponding code | Need to confirm if within catalog scope |

## FAQ

### What is the fuzzy matching threshold?

The default threshold is 0.85 (85% similarity). Items below this threshold are considered "unable to match."

### What should I pay attention to when appealing?

- Discrepancy reports generated by this tool are for internal reference only
- Appeal materials shall be subject to official responses from the medical insurance bureau
- It is recommended to communicate with the medical insurance bureau to confirm the catalog before appealing

### Which provinces are supported?

Currently, national catalog and Zhejiang Province catalog are supported. To add other provincial catalogs, please refer to the sample data format for self-service addition.

## Directory Structure

```
medical-insurance-material-tariff-checker/
├── src/                    # Source code
│   ├── __init__.py
│   ├── cli.py              # CLI entry
│   ├── main.py             # Main program entry
│   ├── data_loader.py      # Data loading
│   ├── precise_matcher.py  # Precise matching
│   ├── fuzzy_matcher.py    # Fuzzy matching
│   ├── diff_calculator.py  # Discrepancy calculation
│   ├── report_generator.py # Report generation
│   ├── csv_exporter.py     # CSV export
│   └── logger.py           # Logging module
├── data/                   # Sample data
├── templates/              # HTML templates
├── output/                 # Output directory
├── .gitignore
├── requirements.txt
└── README.md
```

## Disclaimer

This tool is for internal work assistance only and does not constitute any medical or legal advice. Discrepancy appeals shall be subject to official responses from the medical insurance bureau.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
