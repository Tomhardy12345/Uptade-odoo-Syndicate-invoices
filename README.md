# Odoo Invoice Batch Updater

This script connects to an Odoo database using JSON-RPC and adds 6 specific service products to all draft customer invoices from the years 2024 and 2025. 

To prevent server timeout issues (especially on Odoo.sh staging or production servers), the script processes the invoices in batches of 200. It is also designed to be idempotent—meaning if the script is stopped and rerun, it will automatically skip any invoices that have already been updated.

## Features
- **Batch Processing**: Prevents HTTP 502/504 timeout errors by updating 200 records per request.
- **Idempotent**: Safe to run multiple times; skips already updated invoices.
- **Zero Quantity & Unit Price**: Adds specified products with `quantity = 0.0` and `price_unit = 0.0`.
- **Works with Odoo 15, 16, 17+**: Uses universally compatible Odoo ORM JSON-RPC API methods.

## Setup & Configuration
Open the `odoo_batch_update.py` file and modify the configuration section at the top:

```python
URL = 'https://your-odoo-domain.com/jsonrpc'
DB = 'your-database-name'
USERNAME = 'admin'
PASSWORD = 'your-password'

TARGET_PRODUCT_NAMES = [
    "اشتراك نقابة عامة 100",
    "اشتراك نقابة عامة 140",
    # ...
]
```

## Running the Script
Run the script using python 3:
```bash
python odoo_batch_update.py
```
