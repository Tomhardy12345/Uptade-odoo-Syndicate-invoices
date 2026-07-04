import json
import urllib.request
import sys
import time

# ==================== CONFIGURATION ====================
URL = 'https://alexsyndicate-testing-33204956.dev.odoo.com/jsonrpc'
DB = 'alexsyndicate-testing-33204956'
USERNAME = 'admin'
PASSWORD = '123456'

# Products to add to the draft invoices
TARGET_PRODUCT_NAMES = [
    "اشتراك نقابة عامة 100",
    "اشتراك نقابة عامة 140",
    "اشتراك نقابة عامة 200",
    "اشتراك نقابة عامة 250",
    "اشتراك نقابة فرعية 50",
    "تكافل ضد الكوارث التى تواجه الصيدلى"
]
# ========================================================

def json_rpc(service, method, *args):
    payload = {
        "jsonrpc": "2.0",
        "method": "call",
        "params": {
            "service": service,
            "method": method,
            "args": args
        },
        "id": 1
    }
    req = urllib.request.Request(
        URL, 
        data=json.dumps(payload).encode('utf-8'), 
        headers={'Content-Type': 'application/json'}
    )
    with urllib.request.urlopen(req) as response:
        reply = json.loads(response.read().decode('utf-8'))
        if reply.get('error'):
            raise Exception(reply['error'])
        return reply['result']

def main():
    try:
        print("Connecting to Odoo...")
        uid = json_rpc('common', 'authenticate', DB, USERNAME, PASSWORD, {})
        if not uid:
            print("Authentication failed!")
            sys.exit(1)
        print(f"Authenticated successfully. User ID: {uid}")
    except Exception as e:
        print(f"Error during authentication: {e}")
        sys.exit(1)

    # 1. Get Product IDs
    print("Searching for product IDs...")
    product_ids = []
    for name in TARGET_PRODUCT_NAMES:
        p_ids = json_rpc('object', 'execute_kw', DB, uid, PASSWORD, 
            'product.product', 'search', [[('name', '=', name)]])
        if p_ids:
            product_ids.append(p_ids[0])
            print(f"Found product: '{name}' -> ID {p_ids[0]}")
        else:
            p_ids = json_rpc('object', 'execute_kw', DB, uid, PASSWORD, 
                'product.product', 'search', [[('name', 'ilike', name)]])
            if p_ids:
                product_ids.append(p_ids[0])
                print(f"Found product (partial match): '{name}' -> ID {p_ids[0]}")
            else:
                print(f"WARNING: Product not found: {name}")

    if not product_ids:
        print("Error: None of the target products were found!")
        sys.exit(1)

    # 2. Get all target invoice IDs (Drafts of 2024 & 2025)
    domain = [
        ('state', '=', 'draft'),
        ('move_type', '=', 'out_invoice'),
        '|',
        '&', ('invoice_date', '>=', '2024-01-01'), ('invoice_date', '<=', '2025-12-31'),
        '&', ('create_date', '>=', '2024-01-01 00:00:00'), ('create_date', '<=', '2025-12-31 23:59:59')
    ]

    print("Searching for all draft invoices (2024 & 2025)...")
    all_invoice_ids = json_rpc('object', 'execute_kw', DB, uid, PASSWORD, 
        'account.move', 'search', [domain])
    print(f"Total matching draft invoices in database: {len(all_invoice_ids)}")

    if not all_invoice_ids:
        print("No invoices to update.")
        sys.exit(0)

    # 3. Filter out already updated invoices (Idempotency)
    print("Checking which invoices already have these products...")
    lines = json_rpc('object', 'execute_kw', DB, uid, PASSWORD, 
        'account.move.line', 'search_read', 
        [[('product_id', 'in', product_ids), ('move_id.state', '=', 'draft')]], 
        {'fields': ['move_id']})

    already_updated_ids = set()
    for line in lines:
        if line.get('move_id'):
            already_updated_ids.add(line['move_id'][0])

    print(f"Invoices already containing these products: {len(already_updated_ids)}")

    invoice_ids_to_update = [inv_id for inv_id in all_invoice_ids if inv_id not in already_updated_ids]
    total_to_update = len(invoice_ids_to_update)
    print(f"Remaining invoices to update: {total_to_update}")

    if total_to_update == 0:
        print("All invoices are already updated. Nothing to do.")
        sys.exit(0)

    # 4. Prepare invoice lines (Quantity = 0, Price = 0)
    lines_to_add = []
    for pid in product_ids:
        lines_to_add.append((0, 0, {
            'product_id': pid,
            'quantity': 0.0,
            'price_unit': 0.0,
        }))

    # 5. Process updates in batches of 200
    batch_size = 200
    success_count = 0

    print(f"Starting batch updates (Batch size: {batch_size})...")
    for i in range(0, total_to_update, batch_size):
        batch = invoice_ids_to_update[i:i+batch_size]
        print(f"Processing batch {i//batch_size + 1}/{(total_to_update + batch_size - 1)//batch_size} (Size: {len(batch)})...")
        
        start_time = time.time()
        try:
            json_rpc('object', 'execute_kw', DB, uid, PASSWORD, 
                'account.move', 'write', [batch, {'invoice_line_ids': lines_to_add}])
            success_count += len(batch)
            elapsed = time.time() - start_time
            print(f"Batch updated successfully in {elapsed:.2f} seconds. Progress: {success_count}/{total_to_update}")
        except Exception as e:
            print(f"ERROR updating batch: {e}")
            time.sleep(2)

    print(f"Finished! Successfully updated {success_count} invoices out of {total_to_update} targets.")

if __name__ == '__main__':
    main()
